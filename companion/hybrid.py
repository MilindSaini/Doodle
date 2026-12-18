"""Authenticated, ephemeral activity questions on the service's GLib loop."""
from dataclasses import asdict, replace
from functools import partial
from datetime import date, datetime
import time

from gi.repository import GLib
from doodle_hybrid import Engine, Evidence, Result
from doodle_hybrid.engine import clean, MAX_AGE, terms
from doodle_hybrid.history import Permission, project
from . import configuration as cfg
from .adapters import BLOCK, BROWSERS, filtered
from .events import require, TOKEN
from . import answers
from doodle_hybrid.topics import content, validate
from .history import day_value, listen
from .hybrid_worker import controls
from .providers import fixture
from .summaries import reserve
from .worker import Worker

KEYS = ('hybrid-minilm', 'hybrid-reasoning', 'hybrid-sharing')
HOSTED = ('nvidia', 'openrouter')


def live_rows(timeline, book, goal, marked, event):
    view = timeline.view()
    marker = (view.get('mark') or {}).get('event_id')
    rows = view['recent']
    if marked and marker and all(r['event_id'] != marker for r in rows):
        rows.append(view['mark'])
    for row in rows:
        key = row['event_id']
        if ((goal and book.links.get(key) != goal) or (marked and key != marker)
                or (event and key != event) or row['selection'] == 'pending'):
            continue
        label = row['tab_label'] if row['selection'] == 'observed' else None
        yield dict(id=key, start_s=int(datetime.fromisoformat(row['at']).timestamp()),
                   app_id=row['app_id'], app=row['app'], category=row['category'],
                   title=row['title'], tab_label=label, marked=key == marker,
                   seconds=row['seconds'], activity='foreground', segment=str(row['segment']),
                   identity=row['tab_ref'] or row['window_ref'], kind=row['object_kind'],
                   next_step=view['mark']['note'] if key == marker else '',
                   source='selected_label' if label else 'window_title' if row['title'] else 'app_only')


def permitted(rows, *, mode, policy, rules, saved, sharing, action, links, goals, separated, query):
    """Filter on the trusted side. Only a frozen snapshot crosses the writer boundary."""
    for row in rows:
        app = row['app_id']
        explicit = rules.get('levels', {}).get(app)
        level = (explicit or rules.get('fallback','ignore')) if saved else policy.get(app, policy.get('*'))
        if level not in ('apps','titles','labels'):
            continue
        if row['activity'] != 'foreground':
            if action == 'duration' and row['activity'] in ('idle','unknown'):
                yield row, Evidence('', row['start_s'], '')
            continue
        title = (level in ('titles','labels') and mode != 'apps' and action != 'app'
                 and row.get('category') != 'TerminalEmulator'
                 and (not saved or rules.get('titles')) and row['source'] != 'app_only')
        selected = title and level == 'labels' and row['source'] == 'selected_label'
        text = row.get('tab_label') if selected else row.get('title')
        if title and (not text or filtered(text) != text or '[link]' in text):
            continue
        if not title or (saved and not rules.get('notes')):
            row['next_step'] = ''
        cloud = bool(sharing and title and explicit in ('titles','labels') and
                     (not selected or explicit == 'labels'))
        permission = Permission(True,cloud,bool(title),bool(selected))
        record = next(project((row,), lambda _:permission), None)
        if not record:
            continue
        kind = (row.get('kind','selection') if selected else 'window' if title else 'app')
        row['browser'] = (row.get('category') == 'WebBrowser' or
                          app.removesuffix('.desktop').lower() in BROWSERS)
        match, search = content(record.label, row['app'], row['browser']) if title else (record.label,False)
        group = row.get('membership') or links.get(record.ref, '')
        yield row, replace(record, kind=kind, content=match, search=search, model=bool(title),
                           segment=row['segment'], group=group, separate=separated.get(record.ref,()),
                           goal_match=bool(query and query <= goals.get(group,set())))


def scoped(rows, *, action, question, today, saved, **options):
    stream = permitted(rows, action=action, saved=saved, query=answers.keywords(question), **options)
    return answers.select(stream, action, question, today, saved)


class Hybrid:
    def __init__(self, service):
        self.service = service
        self.engine = Engine()
        self.worker = Worker()
        self.waiting = self.plan = self.context = None
        self.timer = self.poll = self.generation = 0
        settings = service.archive.settings
        if settings and settings.props.settings_schema.has_key(KEYS[0]):
            for key in KEYS:
                settings.connect('changed::' + key, lambda *_: self.cancel())

    def cancel(self, notify=True):
        self.generation += 1
        self.engine.invalidate()
        self.worker.cancel()
        for timer in (self.timer, self.poll):
            if timer:
                GLib.source_remove(timer)
        self.timer = self.poll = 0
        clear_ui = notify and self.context and not self.waiting and self.service.owner
        self.plan = self.context = None
        if clear_ui:
            t = self.service.timeline
            try:
                self.service.notify([t.session, t.generation, 'hybrid', 'clear'])
            except GLib.Error:
                pass  # The bus may be closing. The UI also enforces its own deadline.
        self.finish(dict(status='Request cancelled or expired.'))

    def finish(self, result):
        reply, self.waiting = self.waiting, None
        if reply:
            reply(result)

    def snapshot(self):
        s = self.service
        a = s.archive
        prefs = a.settings
        require(s.owner and not a.closing and not a.cleaning and not a.pending())
        modes = (False, 'off', False)
        if prefs and prefs.props.settings_schema.has_key(KEYS[0]):
            modes = (prefs.get_boolean(KEYS[0]), prefs.get_string(KEYS[1]), prefs.get_boolean(KEYS[2]))
        try:
            config = cfg.load() if modes[1] != 'off' else cfg.defaults()
        except (ValueError, OSError, TypeError):
            config = cfg.defaults()
            modes = (False, 'off', False)
        return (s.owner, s.timeline.session, s.timeline.generation, a.epoch, a.book.revision,
                modes, config)

    def fresh(self):
        try:
            return (self.context and self.context['scope'] == self.snapshot()
                    and time.monotonic() < self.context['deadline']
                    and time.time() < self.context['expires'])
        except Exception:
            return False

    def arm(self, expiry):
        if self.timer:
            GLib.source_remove(self.timer)
        self.context['expires'] = expiry
        self.context['deadline'] = time.monotonic() + min(90, expiry-time.time())
        def expire():
            self.timer = 0
            self.cancel()
            return False
        self.timer = GLib.timeout_add(max(1, int(1000*(self.context['deadline']-time.monotonic()))), expire)

    def run(self, job, callback):
        generation = self.generation
        def done(result):
            if generation != self.generation:
                return False
            try:
                require(self.fresh())
                callback(result)
            except Exception:
                self.cancel()
            return False
        self.worker.start('companion.hybrid_worker', job, lambda r: GLib.idle_add(done, r),
                          70000 if job['action'] == 'confirm' else 30000)

    def request(self, data, reply):
        try:
            action = data['action']
            if action == 'cancel':
                self.cancel(notify=False)
                reply({})
                return
            if self.waiting:
                reply(dict(status='One request is already running. Cancel it first.'))
                return
            if action in ('confirm', 'exclude'):
                fields = {'op', 'action', 'session', 'generation', 'ticket'}
                if action == 'exclude':
                    fields.add('index')
                require(data.keys() == fields and self.fresh() and self.plan and
                        (data['session'], data['generation']) == self.context['scope'][1:3] and
                        data['ticket'] == self.plan.nonce)
                self.waiting = reply
                self.consume(data)
                return
            self.cancel(notify=False)
            self.waiting = reply
            require(action in ('search', 'demo', 'last', 'duration', 'mark', 'object', 'compare'))
            scope = self.snapshot()
            require((data['session'], data['generation']) == scope[1:3])
            demo = action == 'demo'
            q = data.get('question','') if action in ('search','compare') else ''
            if demo:
                q = fixture()['task']
            require(type(q) is str)
            if action in ('search','compare','demo'):
                q = clean(q, 300)
                if not q or not terms(q) or BLOCK.search(q):
                    self.finish(dict(status='Use a short, non-sensitive question without links or paths.'))
                    return
            if action == 'search':
                action = answers.route(q)
                if action == 'clarify':
                    self.finish(dict(status='Which local date and hours did you mean? Select the day and rephrase in English.'))
                    return
            semantic, provider, sharing = scope[-2]
            profile = scope[-1]['profiles'].get(provider)
            if action not in ('search','demo','compare'):
                provider = 'off'
            hosted = provider in HOSTED
            active = provider != 'off' and bool(profile) and (not hosted or demo or sharing)
            warning = ''
            if provider != 'off' and not active:
                warning = 'Save this provider’s profile first.' if not profile else 'Hosted sharing is off. Local search only.'
            self.context = dict(scope=scope, provider=provider if active else 'off', profile=profile,
                                semantic=semantic, started=time.monotonic(), demo=demo, question=q, warning=warning, action=action)
            self.arm(time.time()+90)
            def watch():
                if self.fresh():
                    return True
                self.poll = 0
                self.cancel()
                return False
            self.poll = GLib.timeout_add(1000, watch)
            if demo:
                if not active:
                    self.finish(dict(status='Choose reasoning and save its model under AI Models first.'))
                    self.cancel(notify=False)
                    return
                rows = [Evidence(e['id'], int(time.time()), e['category'] + ' · ' + ' '.join(e['topics']), True, True)
                        for e in fixture()['events']]
                # Use only the reconstructed fixture, including a fixed query.
                self.rank(rows, ' '.join(fixture()['events'][0]['topics']))
                return
            self.fetch(data)
        except Exception:
            if not self.waiting:
                self.waiting = reply
            self.cancel()

    def fetch(self, data):
        a, t = self.service.archive, self.service.timeline
        c = self.context
        goal, event = data.get('goal'), data.get('event')
        a.book.prune()
        require(not goal or goal in a.book.goals)
        require(not event or TOKEN.fullmatch(event))
        if c['action'] == 'object':
            require(event)
        if c['action'] == 'compare':
            require(goal)
        if goal:
            self.arm(min(c['expires'], a.book.goals[goal]['saved'] + MAX_AGE))
        saved = bool(data.get('first'))
        marked = c['action'] == 'mark'
        duration = c['action'] == 'duration'
        if c['action'] == 'continue':
            current = a.book.goals.get(goal) if goal else a.book.current()
            if current and current.get('note') and t.mode == 'titles' and not saved:
                self.arm(min(c['expires'], current['note_saved']+MAX_AGE))
                c['next'] = clean(current['note'], 200)
        pairs = list(a.book.separate)
        if t.mark:
            pairs.extend({t.mark['event_id'], k} for k,v in t.corrections.items() if v == 'separate')
        separated = {}
        for pair in pairs:
            group = {a.span_ids.get(k,k) if saved else k for k in pair}
            for k in group:
                separated.setdefault(k,set()).update(group-{k})
        select = partial(scoped, mode=t.mode, policy=t.policy.copy(), rules=a.rules,
                         saved=saved, sharing=c['scope'][-2][2], action=c['action'],
                         question=c['question'], today=date.today(), links=a.book.links.copy(),
                         goals={k:terms(g['name']) for k,g in a.book.goals.items()},
                         separated={k:tuple(v) for k,v in separated.items()})
        if not saved:
            return self.process(*select(live_rows(t, a.book, goal, marked, event)))
        if not a.enabled or not a.writer or a.failed:
            self.finish(dict(status='Saved history unavailable. Choose Live session or check History settings.'))
            self.cancel(notify=False)
            return
        require(not event)
        first, last = day_value(data['first']), day_value(data['last'])
        require(first <= last)
        generation = self.generation
        def received(job):
            if generation != self.generation:
                return
            try:
                require(self.fresh())
                self.process(*job.result())
            except Exception:
                self.cancel()
        listen(a.writer.request('hybrid_rows', first=first, last=last, marked=marked,
                                goal=goal, duration=duration, select=select), received)

    def process(self, records, extra):
        c = self.context
        if c['action'] == 'duration':
            if extra:
                self.arm(min(c['expires'], extra + MAX_AGE))
            fact = (f'{records//60} min {records%60} s of recorded foreground time.'
                    if records else 'No measured foreground time. Observation times alone don’t show duration.')
            return self.show(Result((), 'direct'), duration=fact)
        if c['action'] not in ('search', 'compare'):
            c['note'] = extra or ''
            return self.show(Result(tuple(records), 'direct'))
        if extra == 'sample':
            c['warning'] += ' Sampled this interval.'
        if not records:
            c['warning'] += ' No eligible evidence.'
            return self.show(Result((), 'lexical'))
        if not any(r.model for r in records):
            if c['semantic'] or c['provider'] != 'off':
                c.update(provider='off', semantic=False, warning='No model-eligible labels. Keyword search only.')
        self.rank(records, c['question'])

    def rank(self, records, question):
        c = self.context
        by_id = {r.ref:r for r in records}
        c['corpus'] = records
        def ranked(value):
            if 'refs' not in value:
                # No additional model attempt after a process timeout.
                if c['semantic']:
                    reason = 'timed out' if value.get('status') == 'Provider timed out' else 'unavailable'
                    c.update(semantic=False, warning='Keyword search used · local model ' + reason)
                    self.rank(records, question)
                    return
                raise ValueError
            refs = value['refs']
            require(len(refs) <= 4 and len(set(refs)) == len(refs))
            require(set(refs) <= by_id.keys())
            hits = tuple(by_id[k] for k in refs)
            # Input is newest first. Preserve observation order for same-second visits.
            if not c['demo']:
                hits = tuple(r for r in reversed(records) if r.ref in refs)
            result = Result(tuple(sorted(hits, key=lambda r:r.at)), value['retrieval'], warning=value['warning'])
            self.show(result, preview=True)
        self.run(dict(action='rank', question=question, rows=[asdict(r) for r in records],
                      semantic=c['semantic'], broad=answers.broad(question),
                      keywords=sorted(answers.keywords(question))), ranked)

    def show(self, result, preview=False, decision=None, duration=''):
        c = self.context
        require(self.fresh())
        expiry = min([c['expires']] + [r.at+MAX_AGE for r in result.hits])
        require(expiry > time.time())
        self.arm(expiry)
        provider = c['provider']
        review = tuple(r for r in result.hits if r.model and (provider not in HOSTED or r.cloud_allowed))
        warning = ' '.join(filter(None,[c['warning'], result.warning])).strip()
        if preview and provider != 'off' and len(review) < len(result.hits):
            warning += ' Sharing blocked for some or all labels.'
        retrieval = {'direct':'Local history','lexical':'Keyword search','local-minilm':'Local MiniLM'}[result.retrieval]
        reasoning = cfg.PROVIDERS[provider] if decision else 'Local'
        status = ' '.join(filter(None, ['Fictional test.' if c['demo'] else '', result.retrieval,
                      warning, '' if result.hits or duration else 'No matching permitted observations.']))
        elapsed = int((time.monotonic()-c['started'])*1000)
        answer = answers.compose(result.hits,c['action'],c['question'],decision,c.get('note',''),
                                 c.get('corpus',()), retrieval=retrieval, reasoning=reasoning,
                                 fallback=warning, latency_ms=elapsed)
        def line(r):
            return ('' if c['demo'] else answers.stamp(r)+' · ') + r.kind + ' · ' + r.label
        facts = [line(r) for r in result.hits]
        if duration:
            answer = replace(answer, fact=duration, explanation='Overlapping intervals count once. Idle and unknown time are excluded.')
            facts = [duration]
        if c.get('next') and not c.get('note') and not any(r.marked for r in result.hits):
            answer = replace(answer, fact='Your current activity has a saved next step.',
                             suggestion=c['next'], explanation='From your confirmed activity note.')
        if c['demo']:
            answer = replace(answer, fact='Fictional test only. These are example labels.')
        if decision and not decision.evidence:
            answer = replace(answer, fact='There isn’t enough supporting evidence to answer.', interpretation='', suggestion='')
        details = [retrieval, 'Reasoning · '+reasoning, f'{elapsed} ms']
        if result.retrieval == 'lexical' and not c['scope'][-2][0]:
            details.append('Local embeddings disabled')
        if not result.hits and not duration:
            details.append('No eligible matches')
        if result.retrieval != 'direct':
            details.append('Selected matches only · up to four observations')
        if warning:
            details.append(warning)
        if provider != 'off' and result.retrieval != 'direct':
            details.append('Configured · '+cfg.PROVIDERS[provider]+' · '+c['profile']['model'])
        out = dict(status=status, facts=facts, expires=expiry, suggestion=answer.suggestion,
                   answer=asdict(answer), details=details, demo=c['demo'])
        if preview and review and provider != 'off':
            self.plan = self.engine.prepare(c['question'], replace(result,hits=review), provider=provider,
                model=c['profile']['model'], cloud_enabled=c['demo'] or c['scope'][-2][2],
                controls=controls(provider,c['profile']))
            p = self.plan
            c['elapsed'] = elapsed
            out.update(ticket=p.nonce, preview=p.payload.decode(), endpoint=p.endpoint,
                       review=[line(r) for r in review], model=p.model, provider=p.provider, question=c['question'])
        self.finish(out)

    def consume(self, data):
        c, plan = self.context, self.plan
        self.plan = None
        self.engine.invalidate()
        result = plan.fallback
        c['started'] = time.monotonic() - c['elapsed']/1000
        if data['action'] == 'exclude':
            i = data['index']
            require(type(i) is int and 0 <= i < len(result.hits))
            hits = result.hits[:i]+result.hits[i+1:]
            c['corpus'] = hits
            warning = result.warning.replace('Several plausible topics.', '').strip()
            return self.show(replace(result, hits=hits, warning=warning), preview=True)
        require(self.fresh())
        config = c['scope'][-1]
        try:
            reserve(config['daily_request_limit'])
        except (ValueError, OSError):
            self.show(replace(result, warning='Daily limit or counter unavailable. No send.'))
            return
        def answered(value):
            aliases = {f'e{i}':r for i,r in enumerate(result.hits,1)}
            try:
                require(value.get('source') == plan.provider)
                decision = validate(value.get('decision'), aliases)
            except (TypeError,ValueError,KeyError):
                warning = value.get('warning', value.get('status'))
                if warning not in ('Rate limited', 'Key rejected', 'Access denied', 'Credits required',
                                   'Model missing from catalogue', 'Endpoint or model unavailable','Provider timed out'):
                    warning = 'No verified model answer. Showing local matches.'
                return self.show(replace(result,warning=' '.join([result.warning,warning])))
            hits = tuple(r for k,r in aliases.items() if k in decision.evidence)
            self.show(replace(result,hits=hits or result.hits), decision=decision)
        self.run(dict(action='confirm', deadline=c['deadline'], provider=plan.provider,
                      question=c['question'], profile=c['profile'], config=config, payload=plan.payload.decode(),
                      cloud=c['demo'] or c['scope'][-2][2], retrieval=result.retrieval,
                      rows=[asdict(r) for r in result.hits]), answered)
