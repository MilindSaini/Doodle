"""Local history bridge. Main-loop state only; the Writer owns SQLite."""
from pathlib import Path
from datetime import date, timedelta
import json
from types import SimpleNamespace
from .summaries import Summaries
from .activities import Activities, recent
from copy import deepcopy
import re
import time

from gi.repository import Gio, GLib
from doodle_memory import FocusTracker, GLibHeartbeat, Writer, default_root, RETENTION
from doodle_memory.store import _ref
from .events import ID, require, token

SCHEMA = 'org.gnome.shell.extensions.where-was-i.privacy'
KEYS = ('history', 'history-titles', 'history-notes', 'permissions', 'all-apps')
LEVELS = ('ignore', 'apps', 'titles', 'labels')
FIELDS = ('id', 'app_id', 'app', 'day', 'local_time', 'start_s', 'seconds', 'source',
          'title', 'tab_label', 'filename', 'marked', 'goal', 'next_step', 'activity')


def preferences():
    path = Path(GLib.get_user_data_dir()) / 'gnome-shell/extensions/where-was-i@companion.local/schemas'
    try:
        source = Gio.SettingsSchemaSource.new_from_directory(str(path), None, False)
        schema = source.lookup(SCHEMA, False)
        if schema and schema.has_key('pending-erase'):
            return Gio.Settings.new_full(schema, None, None)
    except GLib.Error:
        pass
    return None


def listen(future, callback):
    def deliver(f):
        callback(f)
        return False
    future.add_done_callback(lambda f: GLib.idle_add(deliver, f))


def day_value(day):
    require(type(day) is str and len(day) == 10)
    today = date.today()
    require(today - timedelta(days=7) <= date.fromisoformat(day) <= today)
    return day


def project(row):
    if row and time.time() - RETENTION < row['start_s'] < time.time():
        return {k: row[k] for k in FIELDS}


class Archive:
    def __init__(self, service):
        self.service = service
        self.clear_activities()
        self.settings = preferences()
        self.writer = self.tracker = self.timer = self.session = self.marker = None
        self.epoch = 0
        self.model = Summaries()
        self.waiting = self.review_id = None
        self.review_timeout = 0
        self.request_id = 0
        self.failed = self.closing = self.cleaning = False
        self.enabled = False
        self.rules = {}
        self.live = self.last = None
        self.reset_health()
        if self.settings:
            for key in KEYS:
                self.settings.connect('changed::' + key, self.configure)
            self.configure()

    def pending(self):
        return self.settings.get_string('pending-erase') if self.settings else ''

    def reset_health(self):
        self.received = self.accepted = self.started = 0
        self.last_success = None
        self.last_storage = 'Waiting for an approved window'

    def observed(self, accepted):
        # The Shell may have dispatched a focus that the registry turned
        # into an anonymous gap. Never use its text in diagnostics.
        self.received += 1
        if accepted:
            self.accepted += 1
            self.last_success = time.monotonic()
        else:
            self.last_storage = 'Service rejected the window identity or access level'

    def health(self):
        now = time.monotonic()
        def age(stamp):
            return max(0, int(now - stamp)) if stamp is not None else None
        commits, last = 0, None
        if self.writer and self.live and self.session:
            token, count, timestamp = self.writer.commits
            if token == self.session:
                commits, last = count, timestamp
        return dict(received=self.received, accepted=self.accepted, started=self.started,
                    lastObserved=age(self.last_success), committed=commits, lastCommit=age(last),
                    storage=self.status(), detail=self.last_storage if self.enabled else 'Saving is off')

    def configure(self, settings=None, key=None):
        if self.closing:
            return
        # A settings signal can reach the service before Shell sends off.
        # Retire the timeline itself so late callbacks cannot regain authority.
        if key in KEYS and self.service.timeline.session:
            self.service.reset()
        else:
            self.stop()
        self.clear_activities()
        s = self.settings
        self.enabled = s.get_boolean('history')
        levels = s.get_value('permissions').unpack()
        if len(levels) > 128 or any(not ID.fullmatch(k) or v not in LEVELS for k,v in levels.items()):
            self.fail()
            return
        self.rules = dict(levels=levels,
                          fallback='titles' if s.get_boolean('all-apps') else 'ignore',
                          titles=s.get_boolean('history-titles'), notes=s.get_boolean('history-notes'))
        try:
            if self.writer and self.writer.done.done():
                self.writer = None
                self.failed = False
            if not self.writer and (self.enabled or self.pending() or (default_root()/'history.sqlite3').exists()):
                registry = getattr(self.service, 'registry', None)
                self.writer = Writer(registry=registry) if registry else Writer()
                listen(self.writer.done, self.ended)
            if self.writer:
                self.cleaning = True
                self.revision = token()
                revision = self.revision
                if self.writer.ready.done():
                    self.prepare(self.writer.ready, revision)
                else:
                    listen(self.writer.ready, lambda f: self.prepare(f, revision))
        except Exception:
            self.fail()

    def prepare(self, f, revision):
        if self.closing or revision != self.revision:
            return
        if f.exception():
            self.fail()
            return
        if self.pending():
            try:
                scope = json.loads(self.pending())
                require(type(scope) is dict and len(scope) == 1 and
                        next(iter(scope)) in ('session_hash', 'app_id', 'day', 'everything'))
                self.erase(scope, lambda _: None)
            except Exception:
                self.fail()
        else:
            self.reconcile(revision)

    def reconcile(self, revision):
        def complete(f):
            if revision != self.revision or self.closing:
                return
            if f.exception():
                self.fail()
                return
            self.cleaning = False
            # Warm the restart check without retaining a snapshot in the service.
            listen(self.writer.request('resume'), lambda f: self.fail() if f.exception() else None)
        listen(self.writer.request('reconcile', **self.rules), complete)

    def ended(self, f):
        if not self.closing and self.writer and f is self.writer.done:
            self.fail()

    def fail(self):
        self.failed = True
        self.stop()

    def gap(self):
        self.last = self.signature = None
        if self.timer:
            self.timer.cancel()
            self.tracker.discard()

    def stop(self):
        if hasattr(self.service, 'hybrid'):
            self.service.hybrid.cancel()
        self.epoch += 1
        self.cancel_preview()
        self.gap()
        if self.writer:
            self.writer.stop_capture()
        self.tracker = self.timer = self.marker = None
        self.live = None
        self.reset_health()

    def status(self):
        if self.pending():
            return 'Deletion unconfirmed'
        if self.failed:
            return 'History unavailable · saving paused'
        if self.cleaning:
            return 'Checking history'
        if self.tracker and self.tracker.tracking:
            return 'Recording history'
        return 'History paused' if self.enabled else 'History off'

    def probe(self):
        t = self.service.timeline
        if (self.last and self.service.owner and self.live == t.session and self.key == t.key()
                and 0 <= time.monotonic() - self.checked < 5 and not self.service.pending
                and not self.failed and not self.cleaning and self.enabled):
            return self.last
        return None

    def boundary(self, confirmed, transport_ms=0):
        if self.timer:
            self.timer.cancel()
            if confirmed and self.probe():
                self.tracker.finish(transport_ms=transport_ms)
            else:
                self.tracker.discard()
        self.signature = self.last = None

    def change(self, op):
        t = self.service.timeline
        try:
            if op in ('start', 'off'):
                self.stop()
                self.span_ids.clear()
                self.reviewed.clear()
                self.book.reset_session()
                if self.saving_goals():
                    self.clear_activities()
                if op == 'start':
                    self.session = None
                    if self.enabled and not self.failed and not self.pending():
                        self.live = t.session
            elif op in ('invalidate', 'gap'):
                self.cancel_preview()
                self.gap()
            elif op == 'notes' and self.marker and t.mark and self.marker[0] == t.mark['event_id']:
                _, event, start = self.marker
                self.writer.request('annotate', session=self.session, event=event, start=start,
                                    goal=t.mark['goal'], note=t.mark['note'])
            elif op == 'unmark':
                self.marker = None
        except Exception:
            self.fail()

    def pulse(self, data):
        t = self.service.timeline
        require(set(data) == {'op', 'session', 'generation', 'event', 'activity', 'stamp'})
        activity = data['activity']
        require(activity in ('foreground', 'idle', 'unknown', 'boundary', 'gap'))
        require(type(data['stamp']) is int and type(data['generation']) is int)
        if (not self.live or self.live != t.session or self.live != data['session']
                or t.generation != data['generation'] or self.failed):
            return
        if self.cleaning:
            self.last_storage = 'Checking permissions and retention. Waiting for a fresh sample'
            return
        row = t.current
        if not row or data['event'] != row['event_id']:
            return
        # Shell and service both use GLib monotonic microseconds. Only
        # subtract the measured transport delay, never compare wall times.
        transport = GLib.get_monotonic_time() - data['stamp']
        if not 0 <= transport <= 1500000:
            self.last_storage = 'Stale confirmation discarded'
            self.gap()
            return
        if activity in ('boundary', 'gap'):
            self.boundary(activity == 'boundary', transport // 1000)
            return
        if not t.key() or self.service.pending or row['selection'] == 'pending':
            self.last_storage = 'Waiting for a verified selection'
            self.gap()
            return
        app = row['app_id']
        # Temporary grants (including exact-title matches) never authorize disk storage.
        saved = self.rules['levels'].get(app, self.rules['fallback'])
        actual = t.policy.get(app, t.policy.get('*', 'ignore'))
        if app.startswith('window-') and row['app'] == 'Unregistered window':
            self.last_storage = 'Temporary window access is live only'
            self.gap()
            return
        if saved not in LEVELS or actual not in LEVELS:
            self.last_storage = 'No matching saved and live permissions'
            self.gap()
            return
        level = min(LEVELS.index(saved), LEVELS.index(actual))
        from .adapters import ceiling
        terminal = ceiling(app, row['category'], row['app']) != 'titles'
        if terminal or t.mode == 'apps':
            level = min(level, 1)
        if not level:
            self.last_storage = 'Live only. Save app access under Observation to enable history'
            self.gap()
            return
        if not self.tracker:
            self.session = self.writer.begin()
            self.tracker = FocusTracker(self.writer, self.session)
            self.timer = GLibHeartbeat(self.tracker, self.probe, self.gap, self.fail)
        mark = bool(t.mark and row['event_id'] == t.mark['event_id'])
        fields = ['app_id', 'app', 'adapter', 'category', 'workspace', 'monitor']
        if level >= 2 and self.rules['titles']:
            fields += ['title', 'filename', 'project']
            if level == 3 and row['selection'] == 'observed':
                fields += ['tab_label', 'selection']
        event = {k: row[k] for k in fields}
        event['marked'] = mark
        event['segment'] = row['segment']
        signature = (t.key(), row['tab_ref'], tuple(event.items()), activity, self.epoch)
        if self.last and time.monotonic() - self.checked >= 5:
            self.gap()
        self.checked = time.monotonic()
        self.got_confirmation = True
        t.set_timing(activity == 'foreground')
        if self.last and self.signature == signature:
            self.tracker.confirm_first(*self.last)
            if self.tracker.tracking:
                return
            self.gap()
        self.timer.cancel()
        self.signature, self.key = signature, t.key()
        self.last = token(), activity
        notes = self.rules['notes'] and level >= 2 and mark and activity == 'foreground'
        if self.tracker.transition(self.last[0], event, permission=('','app','title','label')[level],
                                   activity=activity, save_notes=notes,
                                   save_titles=self.rules['titles'], terminal=terminal):
            self.started += 1
            field = ('titles' if event.get('title') or event.get('tab_label') else 'app name only')
            self.last_storage = f'Last interval · {activity} · {field}'
            if notes:
                self.marker = (row['event_id'], *self.tracker.reference())
            if activity == 'foreground':
                self.span_ids[row['event_id']] = _ref(self.session, *self.tracker.reference())
                if len(self.span_ids) > 100:
                    del self.span_ids[next(iter(self.span_ids))]
            self.timer.arm()
        else:
            self.last_storage = 'Interval rejected by storage policy'
            self.last = None

    def erase(self, scope, reply):
        self.stop()
        self.cleaning = True
        if not self.writer or self.writer.done.done():
            self.failed = True
            reply(dict(status='Deletion unconfirmed'))
            return
        self.revision = token()
        revision = self.revision
        def committed(f):
            if f.exception() or self.closing or revision != self.revision:
                reply(dict(status='Deletion unconfirmed'))
                return
            if not self.settings.set_string('pending-erase', ''):
                self.fail()
                reply(dict(status='Deletion unconfirmed'))
                return
            self.failed = False
            self.reconcile(revision)
            reply(dict(status='Deletion confirmed · paused'))
        listen(self.writer.request('forget', **scope), committed)

    def cancel_preview(self):
        self.model.clear()
        self.review_id = None
        if self.review_timeout:
            GLib.source_remove(self.review_timeout)
            self.review_timeout = 0
        if self.waiting:
            callback, self.waiting = self.waiting, None
            callback(dict(status='History request cancelled'))

    def preview(self, result):
        """Use the same local gateway and validator as Session, with fresh, aliased topics."""
        context = json.loads(result['context'])
        rows = [dict(event_id=r['id'], adapter=r.get('category') or 'other',
                     tab_label=r.get('tab_label'), title=r.get('title') or '')
                for r in context['evidence'] if r.get('tab_label') or r.get('title')]
        if len(rows) < 2:
            result['status'] = 'Need two permitted titles or labels. Direct recall is available.'
            return
        view = dict(recent=rows, mark=rows[0], links=[dict(event_id=r['event_id']) for r in rows[1:]])
        self.model.handle('preview', {'demo':False}, SimpleNamespace(view=lambda: view), None)
        state = self.model.state
        if not self.model.ticket or self.model.config['provider'] != 'ollama':
            result['status'] = 'Select local Ollama in AI Models for reviewed history suggestions.'
            self.cancel_preview()
            return
        self.review_id = self.model.ticket
        self.deadline = min(result['expires'], time.time()+60)
        self.review_scope = self.service.timeline.session, self.service.timeline.generation
        result.update(ticket=self.review_id, preview=state['preview'], expires=self.deadline,
                      status='Review local Ollama request · first matching title is the reference')
        def expire():
            self.review_timeout = 0
            self.cancel_preview()
            return False
        self.review_timeout = GLib.timeout_add_seconds(60, expire)

    def confirm(self, data, reply):
        t = self.service.timeline
        require(set(data) == {'op','ticket'} and self.review_id and data['ticket'] == self.review_id
                and time.time() < self.deadline and self.review_scope == (t.session, t.generation)
                and self.model.config and self.model.config['provider'] == 'ollama'
                and not self.pending() and not self.cleaning and not self.failed)
        self.waiting = reply
        self.review_id = None

        def done(_):
            if not self.waiting:
                return
            self.waiting = None
            valid = time.time() < self.deadline and self.review_scope == (t.session, t.generation)
            status = self.model.state['status'] if valid else 'Evidence expired'
            self.cancel_preview()
            reply(dict(status=status, expires=self.deadline))

        self.model.handle('confirm', {'ticket':data['ticket']}, t, done)
        if not self.model.ticket:
            done(None)

    def request(self, data, reply):
        op = data['op']
        require(not self.closing)
        if op == 'observation-health':
            # Passive and independent of reads, model approvals and retention.
            require(set(data) == {'op', 'session'} and data['session'] and
                    data['session'] == self.service.timeline.session)
            reply(dict(health=self.health()))
            return
        if op == 'hybrid':
            hybrid = self.service.hybrid
            if data.get('action') != 'cancel' and (self.model.state.get('pending') or
                    self.service.summaries.state.get('pending')):
                reply(dict(status='Another model request is pending.'))
                return
            hybrid.request(data, reply)
            return
        if hasattr(self.service, 'hybrid') and (op in ('preview', 'confirm', 'forget') or
                op == 'activities' and data.get('action', 'list') not in ('list', 'check')):
            self.service.hybrid.cancel()
        if op == 'activities':
            self.activity_request(data, reply)
            return
        if op == 'pulse':
            try:
                self.pulse(data)
            except RuntimeError:
                self.fail()
            reply(dict(status=self.status(), health=self.health()))
            return
        # A read-only speech lookup must not consume a Settings history review.
        passive = data == {'op': 'resume', 'bubble': True}
        if not passive:
            self.request_id += 1
        request_id = self.request_id
        if op == 'confirm':
            self.confirm(data, reply)
            return
        if not passive:
            self.cancel_preview()
        if op == 'forget':
            require(set(data) == {'op', 'scope', 'confirm'} and data['confirm'] is True)
            scope = data['scope']
            require(type(scope) is dict and len(scope) == 1)
            key, value = next(iter(scope.items()))
            if key == 'day':
                day_value(value)
            elif key == 'app_id':
                require(type(value) is str and ID.fullmatch(value))
            elif key == 'session':
                require(value is True and self.session)
                scope = {'session_hash': _ref(self.session)}
            else:
                require(key == 'everything' and value is True)
            self.service.reset()
            if not self.settings:
                reply(dict(status='Deletion unconfirmed'))
                return
            if not self.writer and not self.failed:
                reply(dict(status='No saved history'))
                return
            if self.pending() and key != 'everything' and scope != json.loads(self.pending()):
                reply(dict(status='Deletion unconfirmed · retry original scope or erase all'))
                return
            require(self.settings.set_string('pending-erase', json.dumps(scope)))
            self.erase(scope, reply)
            return
        require(op in ('resume', 'page', 'context', 'preview', 'status'))
        if op in ('resume', 'status'):
            require(passive or set(data) == {'op'})
        else:
            require({'op','day','query','marked'} <= set(data) <= {'op','day','query','marked','before'})
            day = day_value(data['day'])
            require(type(data['query']) is str and len(data['query']) <= 120 and type(data['marked']) is bool)
            args = dict(day=day, query=data['query'], marked_only=data['marked'])
            cursor = data.get('before')
            if cursor is not None:
                require(op == 'page' and type(cursor) is list and len(cursor) == 2 and
                        type(cursor[0]) in (int, float) and 0 < cursor[0] <= time.time() and
                        type(cursor[1]) is str and re.fullmatch('[a-f0-9]{32}', cursor[1]))
        if self.service.timeline.mode == 'apps' and (self.rules.get('titles') or self.rules.get('notes')):
            reply(dict(status='Pause and keep saved history to inspect prior details'))
            return
        if op == 'status' or not self.writer or self.failed or self.cleaning or self.pending():
            reply(dict(status=self.status()))
            return
        epoch = self.epoch
        jobs = {}
        if op == 'resume':
            jobs['resume'] = self.writer.request('resume')
        elif op in ('context', 'preview'):
            jobs['context'] = self.writer.request('context', **args)
        else:
            jobs['summary'] = self.writer.request('summary')
            jobs['apps'] = self.writer.request('breakdown', day=day)
            jobs['rows'] = self.writer.request('recent', **args, before=cursor, limit=21)

        jobs['expires'] = self.writer.request('next_expiry')
        def complete(_):
            result = dict(status=self.status())
            if (epoch == self.epoch and request_id == self.request_id and self.service.owner
                    and not self.closing and not self.failed and not self.cleaning and not self.pending()):
                try:
                    for key, job in jobs.items():
                        require(job.done())
                        result[key] = job.result()
                    result['expires'] = result['expires'] or time.time()+300
                    require(result['expires'] > time.time())
                    if op == 'preview':
                        self.preview(result)
                    if op == 'resume':
                        result['resume'] = {k: project(v) for k,v in result['resume'].items()}
                    elif op == 'page':
                        rows = result['rows']
                        result['rows'] = [project(r) for r in rows[:20] if project(r)]
                        if len(rows)>20:
                            result['before'] = [rows[19]['start_s'], rows[19]['id']]
                except Exception:
                    result = dict(status='History unavailable')
            reply(result)
        listen(list(jobs.values())[-1], complete)

    def clear_activities(self):
        self.book = Activities()
        self.span_ids = {}
        self.loaded = self.saving = False
        self.manual_session = token()
        self.reviewed = {}
        self.places = {}

    def saving_goals(self):
        return bool(self.enabled and self.rules.get('notes') and self.writer and not self.failed)

    def activity_request(self, data, reply):
        t, book = self.service.timeline, self.book
        scope = (t.session, t.generation)
        action = data.get('action', 'list')
        persistent = self.saving_goals()

        def fresh():
            return (self.book is book and t is self.service.timeline and self.service.owner and
                    scope == (t.session, t.generation) and not self.closing and not self.pending())

        def unavailable():
            reply(dict(status='Activities changed or unavailable. Refresh to retry.'))

        if not fresh() or scope != (data.get('session'), data.get('generation')) or self.cleaning or self.saving:
            unavailable()
            return
        if action == 'check' and (not self.settings or not self.settings.get_boolean('suggest-activities')
                or self.settings.get_boolean('mute-suggestions') or not t.key() or not t.timing
                or not t.current['event_id'] == data.get('event') or self.service.pending):
            reply({})
            return
        if persistent and not self.loaded:
            def loaded(job):
                if not fresh() or job.exception():
                    unavailable()
                    return
                if not self.loaded:
                    book.goals, book.links, self.places = job.result()
                    self.loaded = True
                self.activity_request(data, reply)
            listen(self.writer.request('load_goals'), loaded)
            return

        sources = getattr(self.service, 'sources', None)
        view = t.view()
        items = recent(view, sources.events.values() if sources else [])
        # Only the picker is limited to the last 15 active minutes. Preserve
        # existing assignments for the rest of this bounded live timeline.
        live = {i['event_id'] for i in items} | {i['event_id'] for i in view['recent']}
        book.links = {k:v for k,v in book.links.items() if len(k) == 32 or k in live}

        def stamp(item):
            return (item['source'], item['approved_label'], item['opaque_object_ref'])

        def show():
            if not fresh():
                unavailable()
                return
            state = book.review(items, t.segment, action == 'check')
            if state:
                self.reviewed = {item['event_id']: stamp(item) for item in items}
                state['persistent'] = persistent
                # Only live labels, or an app-only return point from the authorized archive.
                places = {k:v for k,v in self.places.items() if v[1] > time.time()}
                state['goals'] = [dict(g, place=next((i['approved_label'] for i in state['items']
                    if i['activity'] == g['id']), places.get(g['id'], ('',))[0])) for g in state['goals']]
                expiry = [v + RETENTION for g in state['goals'] for v in
                          ([g['saved'], g['note_saved']] if g['note'] else [g['saved']])]
                state['expires'] = min(expiry + [v[1] for v in places.values()] + [time.time() + 900])
            reply(state)

        if action in ('list', 'check'):
            show()
            return
        try:
            for item in items:
                if item['event_id'] in data.get('items', []):
                    require(self.reviewed.get(item['event_id']) == stamp(item))
            book.change(data, items, self.session or self.manual_session)
            if data.get('action') == 'detach':
                for event in data['items']:
                    book.links.pop(self.span_ids.get(event), None)
        except (ValueError, KeyError, TypeError):
            unavailable()
            return
        if not persistent or action in ('later', 'separate'):
            show()
            return
        links = {e:key for e,key in book.links.items() if len(e) == 32}
        links.update({self.span_ids[e]:key for e,key in book.links.items() if e in self.span_ids})
        links = dict(list(links.items())[-512:])
        self.saving = True

        def saved(job):
            if self.book is book:
                self.saving = False
                if job.exception():
                    self.clear_activities()
                else:
                    _, stored, self.places = job.result()
                    book.links = {**stored, **{e:k for e,k in book.links.items() if e in live}}
            show()
        listen(self.writer.request('save_goals', goals=deepcopy(book.goals), links=links), saved)

    def shutdown(self, done, confirmed=False):
        self.closing = True
        self.cancel_preview()
        self.epoch += 1
        if self.timer:
            self.timer.cancel()
        if not self.writer:
            done()
            return
        try:
            closing = (self.tracker.shutdown(confirmed=bool(confirmed and self.probe()))
                       if self.tracker else self.writer.request('close'))
        except RuntimeError:
            closing = self.writer.done
        listen(closing, lambda _: done())


if __name__ == '__main__':
    # Optional same-version cleaner. No database creation on a default-off installation.
    import sys
    from doodle_memory import History
    if sys.argv[1:] != ['--purge']:
        raise SystemExit(2)
    if (default_root() / 'history.sqlite3').exists():
        try:
            with History() as store:
                store.purge()
        except Exception:
            raise SystemExit('History cleanup unavailable')
