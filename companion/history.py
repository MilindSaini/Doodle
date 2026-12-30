"""Local history bridge. Main-loop state only; the Writer owns SQLite."""
from pathlib import Path
from datetime import date, datetime, timedelta
import json
from types import SimpleNamespace
from .summaries import Summaries
from .activities import Activities, recent, goal_text
from copy import deepcopy
import re
import time

from gi.repository import Gio, GLib
from doodle_memory import FocusTracker, GLibHeartbeat, Writer, default_root, RETENTION
from doodle_memory.store import _ref
from .events import ID, require, token, TOKEN, integer
from .proactive import Returns, Away
from . import reminder_preferences as timing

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
    def __init__(self, service, *, history_root=None):
        self.history_root = history_root
        self.service = service
        self.returns = Returns(lambda: time.monotonic_ns() // 1000000)
        self.away = Away(self.returns)
        self.local_time = datetime.now
        self.timing = timing.DEFAULT
        self.clear_activities()
        self.settings = preferences()
        self.writer = self.tracker = self.timer = self.session = self.marker = None
        self.erase_ticket = None
        self.quarantined_erase = None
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
            if self.settings.props.settings_schema.has_key(timing.KEY):
                self.settings.connect('changed::' + timing.KEY, self.timing_changed)
                self.timing_changed()
            if self.settings.props.settings_schema.has_key('return-assistance'):
                self.settings.connect('changed::return-assistance', self.return_mode)
                self.settings.connect('changed::mute-suggestions', self.return_mode)
                if self.settings.props.settings_schema.has_key('away-assistance'):
                    self.settings.connect('changed::away-assistance', self.return_mode)
                self.return_mode()
            for key in KEYS:
                self.settings.connect('changed::' + key, self.configure)
            self.configure()

    def timing_changed(self, *_):
        value = timing.read_preferences(self.settings)
        if value != self.timing:
            self.timing = value
            self.returns.timing(value or timing.DEFAULT)
            self.suspend_reminders(self.quiet_reason() or 'timing_changed')

    def quiet_reason(self):
        if self.timing is None:
            return 'invalid_timing'
        if self.timing.quiet and self.timing.is_quiet(self.local_time()):
            return 'quiet_hours'
        return None

    def work_scope(self):
        t = self.service.timeline
        if t.session:
            if t.mark:
                return t.session, 'mark', t.mark['event_id']
            goal = self.book.current()
            if goal:
                return t.session, 'goal', goal['id']
        return None

    def muted_work(self):
        if self.work_mute and self.work_mute[0] != self.work_scope():
            self.work_mute = None
        return self.work_mute

    def suspend_reminders(self, reason):
        # Invalidate capability tokens and elapsed time without touching history,
        # anchors, scoped decisions, an existing break or the real display budget.
        r, a = self.returns, self.away
        self.candidate = self.away_token = self.choice = None
        # A work mute is narrower than quiet hours. Keep any independent
        # daily check-in reservation, if one is in flight.
        if reason != 'work_muted' or not self.prompt:
            self.prompt = r.real.hold = None
        r.cancel()
        r.away = r.completed = r.stable_completed = 0
        r.reason = reason
        a.clear(reason)
        a.undo = a.feedback = None

    def reminder_options(self, kind):
        value = self.timing
        work = self.work_scope()
        later = value.longer(kind) if value and not self.returns.quick else None
        if later and not timing.writable(self.settings):
            later = None
        return dict(ok=True, quick=self.returns.quick, away=kind == 'away',
                    scope=work[1] if work else None,
                    longer=later.threshold_ms(kind)//60000 if later else None)

    def feedback(self, kind, action):
        # Only reached after validating the displayed cue and its current evidence.
        if action == 'mute-work':
            scope = self.work_scope()
            if not scope:
                return {}
            self.work_mute = scope, token()
            self.suspend_reminders('work_muted')
        else:
            if self.returns.quick or not self.timing:
                return {}
            updated = self.timing.longer(kind)
            if not updated or timing.read_preferences(self.settings) != self.timing:
                return {}
            if not timing.apply_preferences(self.settings, updated):
                return dict(error='timing_unwritable')
            self.timing_changed()
        return dict(stats=self.return_stats())

    def reset_returns(self):
        self.work_mute = None
        self.cancel_return()
        self.away.break_until = 0
        self.away.mode(self.away.setting)
        self.away.shadow = type(self.away.shadow)()
        self.returns.set_quick(False)
        self.returns.real.count = 0
        self.returns.shadow.count = 0
        self.returns.shadow.last = -1800000
        self.returns.snooze = None

    def cancel_return(self, reason='context_changed'):
        self.candidate = self.prompt = None
        self.returns.real.hold = None
        self.returns.reset(reason)
        self.away.reset(reason)
        self.choice = self.away_token = None

    def return_mode(self, *_):
        self.cancel_return('muted' if self.settings.get_boolean('mute-suggestions') else 'no_anchor')
        if self.settings.props.settings_schema.has_key('away-assistance'):
            self.away.mode(self.settings.get_string('away-assistance'))
        mode = self.settings.get_string('return-assistance')
        if self.returns.quick:
            self.returns.set_quick(False)
        self.returns.mode(mode if mode in ('evaluate','cue') else 'off')

    def reminders_on(self):
        return self.returns.setting != 'off' or self.away.setting != 'off'

    def arm_away(self,view):
        a = self.away
        if a.deadline is not None and a.key:
            if not self.candidate:
                self.away_token = token()
                self.candidate = self.away_token,'waiting',a.deadline+self.returns.cue_limit
            view['reminder'] = dict(kind='away',candidate=self.away_token,window=True,
                delay=max(1,a.deadline-self.returns.clock()),limit=self.returns.cue_limit)
        elif self.candidate and self.away_token:
            view['returnActive'] = self.away_token

    def accept_return(self, op, view):
        r = self.returns
        if op in ('start','off'):
            self.reset_returns()
        if op in ('mark','unmark','goal'):
            self.muted_work()
        if not self.reminders_on() or op == 'recall':
            return
        if op == 'gap':
            self.cancel_return('gap')
            view['returnStats'] = self.return_stats()
            return
        if op not in ('invalidate','focus','enrich','mark','notes','unmark','goal','correct'):
            self.cancel_return()
            return
        if op != 'enrich':
            self.release_candidate()
        t,a = self.service.timeline,self.away
        old = a.key
        r.accept(t, op, self.book)
        a.accept(t,op,self.book)
        if old != a.key or op != 'enrich':
            self.choice = token() if a.key else None
            if self.away_token:
                self.release_candidate()
        if a.breaking():
            r.pending = None
            r.away = 0
            r.since = None
            r.reason = 'break'
        blocked = self.quiet_reason() or ('work_muted' if self.muted_work() else None)
        if self.settings and self.settings.get_boolean('mute-suggestions'):
            self.cancel_return('muted')
        elif blocked:
            self.suspend_reminders(blocked)
        view['returnStats'] = self.return_stats()
        goal = self.book.current()
        if op in ('goal','notes','mark') and (r.anchor or a.anchor) and goal:
            r.goal_expiry = min(goal['saved'], goal['note_saved'] if goal['note'] else goal['saved']) + RETENTION
        if a.deadline is not None or self.away_token:
            self.arm_away(view)
        elif not r.key:
            self.release_candidate()
        elif self.candidate and not r.pending:
            view['returnActive'] = self.candidate[0]
        elif r.pending:
            if not self.candidate:
                self.candidate = token(), 'waiting', r.pending + 5000
            view['reminder'] = dict(candidate=self.candidate[0], window=r.window_match, delay=max(1,r.pending-r.clock()))

    def release_candidate(self):
        if self.away_token:
            if self.candidate and self.candidate[1]=='shown':
                self.away.counts['ignored'] += 1
            self.away_token = None
            if self.candidate:
                self.returns.real.finish(self.returns.clock(),self.candidate[0],False)
                self.candidate = None
            return
        if self.candidate:
            self.returns.real.finish(self.returns.clock(), self.candidate[0], False)
            if self.candidate[1] == 'shown':
                self.returns.stats['ignored'] += 1
            self.candidate = None

    def return_stats(self):
        r = self.returns
        quiet = self.quiet_reason()
        muted = self.muted_work()
        if quiet:
            self.suspend_reminders(quiet)
        else:
            for engine in (r, self.away):
                if engine.reason == 'quiet_hours':
                    engine.reason = 'quiet_ended'
        stats = r.snapshot(self.service.timeline)
        if muted:
            stats.update(workMute=muted[0][1], muteRevision=muted[1], reason='work_muted')
        if quiet:
            stats.update(quiet=quiet, reason=quiet)
        if self.away.setting != 'off' or self.away.breaking():
            stats['away'] = self.away.snapshot()
            stats['choice'] = self.choice
            stats['undo'] = bool(self.away.undo)
        if self.settings and self.settings.get_boolean('mute-suggestions') and r.setting != 'off':
            stats['reason'] = 'muted'
        return stats

    def reminder(self, data):
        action = data['action']
        fields = {'op','action'}
        r, t = self.returns, self.service.timeline
        now = r.clock()
        if action == 'stats':
            require(set(data) == fields)
            return self.return_stats()
        fields.update(('session','generation'))
        require(integer(data['generation']) and data['generation'] == t.generation and
                data['session'] == t.session)
        if action == 'unmute-work':
            require(t.session and t.mode == 'titles' and set(data) == fields | {'revision'}
                    and type(data['revision']) is str and TOKEN.fullmatch(data['revision']))
            if self.muted_work() and self.work_mute[1] == data['revision']:
                self.work_mute = None
                self.suspend_reminders('timing_changed')
            return self.return_stats()
        quiet = self.quiet_reason()
        if quiet:
            self.suspend_reminders(quiet)
        if data.get('kind') == 'away':
            return self.away_action(data)
        if action in ('quick-start','quick-stop'):
            require(set(data) == fields and t.session and t.mode == 'titles' and
                    self.reminders_on() and not self.pending())
            self.release_candidate()
            self.away.mode(self.away.setting)
            self.choice = None
            r.set_quick(action == 'quick-start')
            return self.return_stats()
        if action in ('cancel','abort') and 'reason' in data:
            fields.add('reason')
            require(data['reason'] in ('focus_changed','idle','overview','fullscreen','sharing',
                    'hidden','busy','dnd','muted','no_monitor','context_changed','cooldown',
                    'no_indicator','menu','check_failed','cue_expired','closed','selection_changed'))
        if action == 'cancel':
            require(set(data) == fields)
            self.cancel_return(data.get('reason','context_changed'))
            return {}
        fields.add('candidate')
        key = data['candidate']
        require(type(key) is str and TOKEN.fullmatch(key))
        if action in ('commit-prompt','abort-prompt'):
            require(set(data) == fields)
            if self.prompt and key == self.prompt[0]:
                _, deferred, scope, expiry, revision = self.prompt
                self.prompt = None
                shown = (action == 'commit-prompt' and now < expiry and revision == self.book.revision
                         and scope == (t.session,t.generation))
                if r.real.finish(now,key,shown) or (shown and not self.reminders_on()):
                    for commit in deferred:
                        commit()
                    if not self.reminders_on():
                        r.real.last = now
                        r.real.last_test = False
                        r.real.count += 1
            return {}
        fields.add('event')
        require(set(data) == fields and action in ('check','shown','abort','review','later','dismiss','open',
                                                      'mute-work','longer')
                and type(data['event']) is str and TOKEN.fullmatch(data['event']))
        if self.away_token or not self.candidate or key != self.candidate[0] or not t.key() or data['event'] != t.key()[-1]:
            return {}
        _, stage, expiry = self.candidate
        s = self.service
        goal = self.book.current()
        remaining = (r.goal_expiry - self.book.wall()) if r.goal_expiry else 120
        registry = getattr(s, 'registry', None)
        row = t.current
        reason = None
        allowed = (t.policy.get(row['app_id'], t.policy.get('*')) in ('titles', 'labels')
                   if r.window_match and t.broad else t.policy.get(row['app_id']) == 'labels')
        if now >= expiry:
            reason = 'cue_expired' if stage in ('shown','reviewed') else 'expired'
        elif not allowed or (registry and registry(row['app_id'],row['app']) != (
                'apps' if r.window_match and t.broad and row['category'] in
                ('WebBrowser','TerminalEmulator') else 'titles')):
            reason = 'permission'
        elif r.key != t.key() or s.pending:
            reason = 'selection_changed'
        elif self.pending() or self.saving or self.cleaning or self.failed:
            reason = 'storage_busy'
        elif not self.settings or self.settings.get_boolean('mute-suggestions'):
            reason = 'muted'
        elif (s.summaries.ticket or self.model.ticket or self.waiting or
              getattr(getattr(s,'hybrid',None),'context',None)):
            reason = 'review_busy'
        elif remaining <= 0 or (goal and min(goal['saved'], goal['note_saved'] if goal['note']
                                             else goal['saved']) + RETENTION <= self.book.wall()):
            reason = 'goal_expired'
        if reason:
            if stage in ('waiting','reserved'):
                r.stats['unsafe'] += 1
            self.release_candidate()
            r.reset(reason)
            return dict(stats=self.return_stats()) if action == 'check' and r.quick else {}
        r.accept(t,'enrich',self.book)
        if not r.key:
            self.release_candidate()
            return {}
        if action == 'abort':
            if stage in ('waiting','reserved'):
                r.stats['unsafe'] += 1
            r.reason = data.get('reason','focus_changed')
            self.release_candidate()
            r.cancel()
        elif action == 'check' and stage == 'waiting':
            if r.pending and now < r.pending:
                return dict(delay=r.pending-now)
            if remaining < r.cue_limit / 1000 + 6:
                self.release_candidate()
                r.reset('goal_expired')
                return {}
            if r.check() and r.real.reserve(now,key,r.quick):
                self.candidate = key,'reserved',now+5000
                return dict(offer=True, lifetime=r.cue_limit, quick=r.quick)
            self.candidate = None
            return dict(stats=self.return_stats()) if r.quick else {}
        elif action == 'shown' and stage == 'reserved' and r.real.finish(now,key,True,r.quick):
            r.reason = 'shown'
            self.candidate = key,'shown',now+r.cue_limit
            r.stats['shown'] += 1
            return dict(ok=True)
        elif stage in ('shown','reviewed'):
            if action == 'open':
                return self.reminder_options('return')
            if action in ('mute-work','longer'):
                return self.feedback('return', action)
            if action == 'review':
                if stage == 'shown':
                    r.stats['reviewed'] += 1
                self.candidate = key,'reviewed',expiry
                r.reason = 'reviewed'
                if r.window_match:
                    return dict(reminderRef=(t.mark or goal).get('event_id') or (t.mark or goal)['id'],
                            quick=r.quick, minutes=r.preferences.return_minutes, marked=True, window=True, place=t.mark['title'],
                                note=t.mark['note'])
                return dict(reminderRef=(t.mark or goal).get('event_id') or (t.mark or goal)['id'],
                            quick=r.quick, minutes=r.preferences.return_minutes, marked=bool(t.mark), place=t.mark['tab_label'] if t.mark else '',
                            note=(t.mark or goal)['note'])
            if action in ('later','dismiss'):
                if action == 'later':
                    r.snooze = r.anchor, now+(30000 if r.quick else 1800000)
                r.reason = action
                r.stats[action] += 1
                self.candidate = None
        return {}

    def away_action(self,data):
        a,r,t = self.away,self.returns,self.service.timeline
        now = r.clock()
        action = data['action']
        fields = {'op','action','kind','generation','session'}
        require(t.session and data['op']=='reminder')
        if action=='end-break':
            require(set(data)==fields)
            if a.break_until:
                a.break_until = 0
                self.cancel_return('break_ended')
            return dict(stats=self.return_stats())
        fields.update(('candidate','event'))
        if action=='abort' and 'reason' in data:
            fields.add('reason')
            require(data['reason'] in ('focus_changed','idle','overview','fullscreen','sharing','hidden',
                'busy','dnd','muted','no_monitor','context_changed','cooldown','no_indicator','menu',
                'check_failed','cue_expired','closed','selection_changed','waiting_pause','idle_unknown'))
        require(set(data)==fields and action in ('separate','related','undo','check','abort',
                'shown','open','review','working','break','dismiss','mute-work','longer') and
                all(type(data[k]) is str and TOKEN.fullmatch(data[k]) for k in ('event','candidate')))
        key = data['candidate']
        choosing = action in ('separate','related','undo')
        if (not t.key() or t.key()!=a.key or data['event']!=a.key[-1] or
                key != (self.choice if choosing else self.away_token)):
            return {}
        registry = getattr(self.service,'registry',None)
        def allowed(row):
            if not row:
                return False
            app = row['app_id']
            level = t.policy.get(app,t.policy.get('*'))
            cap = 'apps' if row['category'] in ('WebBrowser','TerminalEmulator') else 'titles'
            return (level in ('labels','titles') and (not row['tab_ref'] or level=='labels')
                    and (cap=='titles' or t.broad) and (not registry or registry(app,row['app'])==cap))
        base = t.mark or next((x for x in t.spans if x['event_id']==a.anchor),None)
        goal = self.book.current()
        if (not allowed(base) or not allowed(t.current) or self.service.pending or
                self.pending() or self.failed or self.saving or self.cleaning or
                self.settings.get_boolean('mute-suggestions') or self.service.summaries.ticket or
                self.model.ticket or self.waiting or getattr(getattr(self.service,'hybrid',None),'context',None)
                or (goal and min(goal['saved'],goal['note_saved'] if goal['note'] else goal['saved'])
                    + RETENTION <= self.book.wall()+r.cue_limit/1000+5)):
            self.cancel_return('unsafe')
            return dict(stats=self.return_stats())
        a.accept(t,'enrich',self.book)
        if not a.key or a.breaking():
            self.release_candidate()
            return {}
        if choosing:
            a.choose(t,self.book,action)
            self.release_candidate()
            self.choice = token()
            result = dict(stats=self.return_stats())
            self.arm_away(result)
            return result
        _,stage,expiry = self.candidate
        if (action=='abort' and stage=='waiting' and data.get('reason')=='focus_changed'
                and now < a.deadline):
            # Shell cancels its timer just before sending invalidate. Suspend
            # the interval once, preserving only explicit pair continuity.
            a.accept(t,'invalidate',self.book)
            self.choice = None
            self.release_candidate()
        elif now >= expiry or action=='abort':
            reason = 'expired' if now>=expiry else data.get('reason','closed')
            if reason in ('idle','no_monitor','idle_unknown','overview'):
                self.cancel_return(reason)
                return dict(stats=self.return_stats())
            a.finish(reason)
            self.release_candidate()
        elif action=='check' and stage=='waiting':
            if now < a.deadline:
                return dict(delay=a.deadline-now)
            if a.check() and r.real.reserve(now,key,r.quick):
                self.candidate = key,'reserved',now+5000
                return dict(offer=True,lifetime=r.cue_limit)
            self.release_candidate()
        elif action=='shown' and stage=='reserved' and r.real.finish(now,key,True,r.quick):
            self.candidate = key,'shown',now+r.cue_limit
            a.consumed = True
            a.finish('shown')
            return dict(ok=True)
        elif stage in ('shown','reviewed'):
            if action=='open':
                return self.reminder_options('away')
            if action in ('mute-work','longer'):
                return self.feedback('away', action)
            if action=='review':
                if stage=='shown':
                    a.counts['reviewed'] += 1
                self.candidate = key,'reviewed',expiry
                return dict(reminderRef=(t.mark or goal).get('event_id') or (t.mark or goal)['id'],
                    away=True,quick=r.quick,seconds=a.elapsed//1000,window=a.window,
                    marked=bool(t.mark),place='' if a.window or not t.mark else base['tab_label'],
                    note=(t.mark or goal)['note'])
            if action not in ('working','break','dismiss'):
                return {}
            if action=='working':
                a.choose(t,self.book,action)
            if action=='break':
                a.break_until = now+(30000 if r.quick else 1800000)
                r.reset('break')
            a.finish(action)
            self.away_token = self.candidate = None
        else:
            return {}
        return dict(stats=self.return_stats())

    def pending(self):
        return self.settings.get_string('pending-erase') if self.settings else ''

    def _parse_pending(self, raw=None):
        raw = self.pending() if raw is None else raw
        if not raw:
            return None, None
        try:
            data = json.loads(raw)
        except Exception:
            return 'legacy', None
        if (type(data) is dict and data.get('v') == 2 and type(data.get('id')) is str
                and TOKEN.fullmatch(data['id']) and type(data.get('scope')) is dict
                and len(data['scope']) == 1
                and next(iter(data['scope'])) in ('session_hash', 'app_id', 'day', 'everything')):
            return 'confirmed', data['scope']
        return 'legacy', None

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
            # Changing storage preferences while already paused is not a
            # session boundary. Retain only explicit, RAM-only notes.
            self.stop(keep_notes=not self.service.timeline.session and not self.pending())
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
            if not self.writer and (self.enabled or self.pending() or ((self.history_root or default_root())/'history.sqlite3').exists()):
                registry = getattr(self.service, 'registry', None)
                options = {'registry':registry} if registry else {}
                if self.history_root is not None:
                    options['root'] = self.history_root
                self.writer = Writer(**options)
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
            kind, scope = self._parse_pending()
            if kind == 'confirmed' and scope is not None:
                try:
                    self.erase(scope, lambda _: None)
                except Exception:
                    self.fail()
            else:
                # Never auto-execute a legacy or unverifiable pending deletion
                # (especially an ambiguous "everything" scope). Keep retention
                # purge active and require a fresh explicit review in Settings.
                self.quarantined_erase = self.pending()
                self.reconcile(revision)
        else:
            self.quarantined_erase = None
            self.reconcile(revision)

    def reconcile(self, revision):
        def complete(f):
            if revision != self.revision or self.closing:
                return
            if f.exception():
                self.fail()
                return
            # A healthy writer can survive a transient capture failure. Clear
            # the fault only after the current policy and a read both succeed.
            def checked(result):
                if revision != self.revision or self.closing:
                    return
                if result.exception() or self.writer.done.done():
                    self.fail()
                    return
                self.failed = self.cleaning = False
            listen(self.writer.request('resume'), checked)
        listen(self.writer.request('reconcile', **self.rules), complete)

    def ended(self, f):
        if not self.closing and self.writer and f is self.writer.done:
            self.fail()

    def fail(self):
        self.revision = token()
        self.cleaning = False
        self.failed = True
        self.cancel_return()
        self.stop()

    def gap(self):
        self.last = self.signature = None
        if self.timer:
            self.timer.cancel()
            self.tracker.discard()

    def stop(self, *, keep_notes=False):
        if hasattr(self.service, 'hybrid'):
            self.service.hybrid.cancel(keep_notes=keep_notes)
        self.epoch += 1
        self.cancel_preview()
        self.gap()
        if self.writer:
            self.writer.stop_capture()
        self.tracker = self.timer = self.marker = None
        self.live = None
        self.reset_health()

    def status(self):
        if self.quarantined_erase:
            return 'Pending deletion needs review in Settings'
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
        if (data['session'] == t.session and data['generation'] == t.generation and
                activity in ('idle','unknown','gap') and self.reminders_on()):
            self.cancel_return('idle' if activity == 'idle' else 'gap')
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
        if row['category'] == 'Other' or (app.startswith('window-') and row['app'] == 'Unregistered window'):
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
        unknown = 'I couldn’t confirm whether the deletion finished. Check saved history when the service reconnects.'
        self.stop()
        self.cleaning = True
        if not self.writer or self.writer.done.done():
            self.failed = True
            reply(dict(status='Deletion unconfirmed', detail=unknown))
            return
        self.revision = token()
        revision = self.revision
        def committed(f):
            if f.exception() or self.closing or revision != self.revision:
                reply(dict(status='Deletion unconfirmed', detail=unknown))
                return
            if not self.settings.set_string('pending-erase', ''):
                self.fail()
                reply(dict(status='Deletion unconfirmed', detail=unknown))
                return
            self.quarantined_erase = None
            self.failed = False
            self.reconcile(revision)
            reply(dict(status='Deletion confirmed · paused', quarantined=False))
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
        if op == 'presentation':
            require(data.get('action') in ('commit-prompt','abort-prompt'))
            reply(self.reminder(data))
            return
        if op == 'reminder':
            reply(self.reminder(data))
            return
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
        if hasattr(self.service, 'hybrid') and (op in ('preview', 'confirm', 'forget', 'confirm-forget') or
                op == 'activities' and data.get('action', 'list') not in ('list', 'check')):
            self.service.hybrid.cancel(keep_notes=op in ('activities','preview','confirm'))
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
        if op == 'cancel-forget':
            self.erase_ticket = None
            reply(dict(status=self.status()))
            return
        if op == 'clear-quarantine':
            require(set(data) == {'op'})
            if self.quarantined_erase and self.settings:
                if self.settings.set_string('pending-erase', ''):
                    self.quarantined_erase = None
                    reply(dict(status=self.status(), cleared=True, quarantined=False))
                else:
                    reply(dict(status='Could not clear legacy pending deletion', quarantined=True))
            else:
                reply(dict(status=self.status()))
            return
        if op == 'prepare-forget':
            require(set(data) == {'op', 'scope'})
            scope = data['scope']
            require(type(scope) is dict and len(scope) == 1)
            key, value = next(iter(scope.items()))
            if key == 'day':
                day_value(value)
                label = value
            elif key == 'app_id':
                require(type(value) is str and ID.fullmatch(value))
                label = f'{value} across all saved dates'
            elif key == 'session':
                require(value is True)
                if not self.session:
                    self.erase_ticket = None
                    reply(dict(status='No active saved capture session to delete'))
                    return
                scope = {'session_hash': _ref(self.session)}
                label = 'the current capture session'
            else:
                require(key == 'everything' and value is True)
                label = 'all saved activity'
            if not self.settings:
                reply(dict(status='Deletion unavailable'))
                return
            if not self.writer and not self.failed:
                reply(dict(status='No saved history'))
                return
            ticket = token()
            expires = time.time() + 60
            self.erase_ticket = (ticket, scope, self.epoch, expires)
            reply(dict(ticket=ticket, scope=scope, key=key, label=label, expires=expires,
                       status=self.status()))
            return
        if op == 'confirm-forget':
            require(set(data) == {'op', 'ticket'} and type(data['ticket']) is str and TOKEN.fullmatch(data['ticket']))
            pending_ticket = self.erase_ticket
            self.erase_ticket = None
            if not pending_ticket:
                reply(dict(status='Deletion confirmation required in Settings'))
                return
            ticket, scope, epoch, expires = pending_ticket
            if ticket != data['ticket'] or epoch != self.epoch or time.time() >= expires:
                reply(dict(status='Deletion confirmation expired. Open the dialog again.'))
                return
            if not self.settings:
                reply(dict(status='Deletion unconfirmed'))
                return
            if not self.writer and not self.failed:
                reply(dict(status='No saved history'))
                return
            if self.pending():
                kind, existing = self._parse_pending()
                if kind == 'confirmed' and scope != existing:
                    reply(dict(status='Deletion unconfirmed · retry original scope first'))
                    return
            envelope = json.dumps({'v': 2, 'id': ticket, 'scope': scope})
            require(self.settings.set_string('pending-erase', envelope))
            self.quarantined_erase = None
            self.service.reset()
            self.erase(scope, reply)
            return
        if op == 'forget':
            # Bare confirm:true deletion is disabled in 6.6.1; require two-step prepare+confirm.
            self.erase_ticket = None
            reply(dict(status='Open Settings → History to confirm deletion'))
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
            reply(dict(status=self.status(), quarantined=bool(self.quarantined_erase)))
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
        self.work_mute = None
        self.erase_ticket = None
        self.cancel_return()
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
        view = t.view(restricted=True) if t.broad else t.view()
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
            deferred = []
            automatic = data.get('automatic') if action in ('list','check') else None
            if automatic and self.quiet_reason():
                return reply({})
            state = book.review(items, t.segment, action == 'check', deferred if automatic else None)
            if state and automatic:
                if (automatic != ('login' if action == 'list' else 'guess') or not self.settings or
                        self.settings.get_boolean('mute-suggestions') or
                        (action == 'list' and not self.settings.get_boolean('daily-check-in'))):
                    return reply({})
                r = self.returns
                reservation = token()
                if self.reminders_on() and not r.real.reserve(r.clock(), reservation):
                    return reply({})
                self.prompt = (reservation, deferred, scope, r.clock()+5000, book.revision)
                state['reservation'] = reservation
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
            self.muted_work()
            self.cancel_return()
            if data.get('action') == 'detach':
                for event in data['items']:
                    book.links.pop(self.span_ids.get(event), None)
        except (ValueError, KeyError, TypeError):
            unavailable()
            return
        def rebind():
            if fresh() and action in ('assign','create','split','merge') and t.key() and t.key()[-1] in data.get('items', []):
                self.accept_return('goal', {})
        if not persistent or action in ('later', 'separate'):
            rebind()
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
                    rebind()
            show()
        listen(self.writer.request('save_goals', goals=deepcopy(book.goals), links=links), saved)

    def save_standalone_note(self, text, *, label='', goal_id=None, callback):
        """Persist one explicit note through the serialized writer without switching active goal."""
        if self.pending() or self.quarantined_erase:
            callback(dict(ok=False, error='pending_deletion',
                          status='A deletion is pending review or completion. Wait until it finishes.'))
            return
        if not self.enabled or not self.rules.get('notes'):
            callback(dict(ok=False, error='notes_disabled',
                          status='Turn on saved history and saved notes under Memory first.'))
            return
        if not self.writer or self.failed or self.cleaning or self.saving:
            callback(dict(ok=False, error='writer_unavailable',
                          status='I couldn’t save that. Your draft is still here.'))
            return
        try:
            clean_note = goal_text(text)
            clean_label = goal_text(label or clean_note[:48], True)
        except (ValueError, TypeError):
            callback(dict(ok=False, error='invalid_note',
                          status='Use a short, non-sensitive note up to 160 characters.'))
            return
        book = self.book
        epoch, revision = self.epoch, book.revision
        def valid():
            return (self.book is book and self.epoch == epoch and book.revision == revision and
                    self.saving_goals() and not self.pending() and not self.cleaning and not self.closing)
        def commit_after_load():
            if not valid() or self.saving or self.quarantined_erase:
                callback(dict(ok=False, error='writer_unavailable',
                              status='I couldn’t save that. Your draft is still here.'))
                return
            book.prune()
            now = time.time()
            goals = deepcopy(book.goals)
            if goal_id:
                if goal_id not in book.goals:
                    callback(dict(ok=False, error='goal_missing',
                                  status='That saved activity expired or was removed.'))
                    return
                target = goals[goal_id]
                target['note'] = clean_note
                target['note_saved'] = now
                expires_at = min(target['saved'], target['note_saved']) + RETENTION
                saved_id = goal_id
            else:
                if len(book.goals) >= 32:
                    callback(dict(ok=False, error='goals_full',
                                  status='Saved notes and activities are full (32 max). Remove one in Memory first.'))
                    return
                saved_id = token()
                goals[saved_id] = dict(
                    id=saved_id, name=clean_label or 'Saved note', saved=now,
                    note=clean_note, note_saved=now,
                    day=datetime.fromtimestamp(now).date().isoformat(),
                    selected=now, session=_ref(self.session or self.manual_session),
                    state='paused',
                )
                expires_at = now + RETENTION
            links = {e: k for e, k in book.links.items() if len(e) == 32}
            links.update({self.span_ids[e]: k for e, k in book.links.items() if e in self.span_ids})
            if len(links) > 512:
                return callback(dict(ok=False, error='full', status='Activity links are full. Manage them in Memory.'))
            self.saving = True
            def done(job):
                if self.book is book:
                    self.saving = False
                if not valid():
                    return callback(dict(ok=False, error='changed', status='Check Memory before trying again.'))
                if job.exception():
                    self.loaded = False
                    callback(dict(ok=False, error='commit_failed',
                                  status='I couldn’t save that. Your draft is still here.'))
                    return
                book.goals, stored, self.places = job.result()
                book.links = {**stored, **{e: k for e, k in book.links.items() if len(e) != 32}}
                # Rebase the previous activity edit on the committed standalone
                # note. Undo must keep that note and the original Undo deadline.
                if book.undo:
                    prior = book.undo[0]
                    if (not goal_id and saved_id in book.goals and len(prior) < 32
                            and book.clock() < book.undo_until):
                        prior[saved_id] = deepcopy(book.goals[saved_id])
                    else:
                        # A full pre-merge book cannot also hold a 33rd goal.
                        book.undo = None
                book.revision = token()
                if saved_id not in book.goals or book.goals[saved_id]['note'] != clean_note:
                    return callback(dict(ok=False, error='expired', status='The activity expired. Save a separate note.'))
                callback(dict(ok=True, id=saved_id, note=clean_note,
                              label=book.goals[saved_id]['name'],
                              expires_at=int(expires_at),
                              expires_text=datetime.fromtimestamp(expires_at).strftime('%b %d at %H:%M')))
            listen(self.writer.request('save_goals', goals=goals, links=links), done)

        if not self.loaded:
            def loaded(job):
                if job.exception() or not valid():
                    callback(dict(ok=False, error='writer_unavailable',
                                  status='I couldn’t save that. Your draft is still here.'))
                    return
                if not self.loaded:
                    book.goals, book.links, self.places = job.result()
                    self.loaded = True
                commit_after_load()
            listen(self.writer.request('load_goals'), loaded)
        else:
            commit_after_load()

    def search_saved_notes(self, query, callback):
        """Return unexpired authorized goal notes without enabling observation."""
        if self.pending() or self.quarantined_erase or not self.enabled or not self.rules.get('notes'):
            callback([])
            return
        if not self.writer or self.failed or self.cleaning:
            callback([])
            return
        book, epoch = self.book, self.epoch
        def valid():
            return (book is self.book and epoch == self.epoch and self.saving_goals()
                    and not self.pending() and not self.saving and not self.closing and not self.cleaning)
        def lookup():
            if not valid():
                return callback([])
            from .answer_policy import note_words
            self.book.prune()
            words = note_words(query or '')
            matches = []
            for g in sorted(self.book.goals.values(), key=lambda x: -x.get('note_saved', x['saved'])):
                text = (g.get('note') or '').strip()
                if not text:
                    continue
                hay = (g.get('name', '') + ' ' + text).casefold()
                if not words or any(w in hay for w in words):
                    matches.append(dict(
                        id=g['id'], label=g.get('name', ''), text=text,
                        expires_at=int(min(g['saved'], g.get('note_saved', g['saved'])) + RETENTION),
                        storage='saved',
                    ))
            callback(matches)
        if not self.loaded:
            def loaded(job):
                if job.exception() or not valid():
                    callback([])
                    return
                if not self.loaded:
                    self.book.goals, self.book.links, self.places = job.result()
                    self.loaded = True
                lookup()
            listen(self.writer.request('load_goals'), loaded)
        else:
            lookup()

    def shutdown(self, done, confirmed=False):
        self.reset_returns()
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
