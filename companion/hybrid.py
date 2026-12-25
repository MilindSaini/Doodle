"""Authenticated, ephemeral activity questions on the service's GLib loop."""
from copy import deepcopy
from dataclasses import asdict, replace
from functools import lru_cache, partial
from datetime import date, datetime, timedelta
import time
import re

from gi.repository import GLib
from doodle_hybrid import Engine, Evidence, InvalidReview, Result
from doodle_hybrid.engine import clean, MAX_AGE, MAX_ROWS, terms
from doodle_hybrid.history import Permission, project
from . import configuration as cfg
from .adapters import BLOCK, BROWSERS, filtered, ceiling
from .events import require, TOKEN, token
from . import answers, intelligence as intel, replies
from doodle_hybrid.topics import (FRAME_ROOTS, Narration, compatible, content, document_title,
                                  masked_document_name, shared, validate)
from .history import day_value, listen
from .hybrid_worker import controls
from .providers import fixture
from .summaries import reserve
from .worker import Worker

KEYS = ('hybrid-minilm', 'hybrid-reasoning', 'hybrid-sharing', 'hybrid-summaries')
HOSTED = ('nvidia', 'openrouter')


def conversation_scope(snapshot):
    # Focus generations protect individual reviews. They are not permissions.
    # Bind references to the owner, session, archive, corrections and policy.
    return snapshot[:2] + snapshot[3:7]


def live_rows(timeline, book, goal, marked, event):
    view = (timeline.view(restricted=True) if getattr(timeline, 'broad', False) else timeline.view())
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


def permitted(rows, *, mode, policy, rules, saved, sharing, action, links, goals, separated, query, registry=None):
    """Filter on the trusted side. Only a frozen snapshot crosses the writer boundary."""
    if registry and not saved:
        registry = lru_cache(maxsize=128)(registry)
    for row in rows:
        app = row['app_id']
        explicit = rules.get('levels', {}).get(app)
        level = (explicit or rules.get('fallback','ignore')) if saved else policy.get(app, policy.get('*'))
        if saved and app in policy:
            levels = ('ignore','apps','titles','labels')
            level = levels[min(levels.index(level),levels.index(policy[app]))]
        if registry and not saved and level in ('titles','labels'):
            current = registry(app,row['app'])
            if current != 'titles':
                level = current
        if level not in ('apps','titles','labels'):
            continue
        if row['activity'] != 'foreground':
            if row['activity'] in ('idle','unknown'):
                yield row, Evidence('', row['start_s'], '')
            continue
        title = (level in ('titles','labels') and mode != 'apps' and action != 'app'
                 and ceiling(app, row.get('category'),row['app']) == 'titles'
                 and (not saved or rules.get('titles')) and row['source'] != 'app_only')
        selected = title and level == 'labels' and row['source'] == 'selected_label'
        text = row.get('tab_label') if selected else row.get('title')
        if title and (not text or filtered(text) != text):
            continue
        masked = title and '[link]' in text
        if masked:
            # Old and new history use the same masked title. Recover only on
            # a local copy, after all title and registry checks, never from a tab.
            if (row['source'] != 'window_title' or
                    row.get('category') not in ('TextEditor', 'Development', 'Office') or
                    clean(text) != text):
                continue
            filename = masked_document_name(text, row['app'])
            if not filename:
                continue
            row = dict(row, title=filename, local_filename=True)
        if not title or (saved and not rules.get('notes')):
            row['next_step'] = ''
        cloud = bool(sharing and title and not masked and explicit in ('titles','labels') and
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


def scoped(rows, *, action, today, saved, provider, references, plan, analyze, anchor=None, active_goal=None, **options):
    topic, words = plan.topic, plan.words
    stream = permitted(rows, action=action, saved=saved, query=topic, **options)
    if plan.exclusions:
        stream = ((raw,r) for raw,r in stream if not r.ref or not any(
            term in r.label.casefold() for term in plan.exclusions))
    if references:
        references = set(references)
        stream = ((raw,r) for raw,r in stream if r.ref in references or not r.ref)
    if plan.language == 'en':
        stream = ((raw,replace(r,content=document_title(r.content,raw['app']))
                   if r.model and r.kind=='window' else r) for raw,r in stream)
    stats = dict(candidates=0, eligible=0, sources=set(), access={})
    stats['active_goal'] = active_goal
    if not analyze:
        stats['anchor'] = anchor
        records, extra = answers.select(stream, action, plan, today, saved, stats)
        return records, extra, stats, []

    # Independent bounded accumulators. Never truncate to the local top N and
    # then remove withheld rows. No goal text, app identity or notes leave here.
    local, remote = answers.Shortlist(topic), answers.Shortlist(topic)
    # Bind reviewed IDs to their desktop entries without sending app identities
    # to the worker or retaining an unbounded map of visits from a day.
    origins = {}
    def prune_origins():
        for ref in origins.keys() - remote.retained_refs():
            del origins[ref]
    daily = action == 'summary' and not topic
    day = intel.Day()
    comparison = []
    if plan.intent == 'compare_days':
        for stamp in (plan.first,plan.last):
            midnight = datetime.fromisoformat(stamp)
            comparison.append((stamp,midnight.timestamp(),(midnight+timedelta(days=1)).timestamp(),intel.Day()))
    blocks = stats['blocks'] = []
    if not saved:
        stream = reversed(list(stream))  # the live timeline is bounded
    for raw, r in stream:
        if saved:
            start,end = intel.clip(raw,r,words)
            if start >= end:
                continue
            r = replace(r,at=start,seconds=end-start)
        else:
            r = replace(r,seconds=raw['seconds'])
        if not answers.within(r.at,words,today):
            continue
        for _,lo,hi,subtotal in comparison:
            a,b = max(lo,r.at), min(hi,r.at+r.seconds)
            if b>a:
                subtotal.add(replace(r,at=a,seconds=b-a),True)
        if not r.ref:
            if daily:
                day.add(r,saved)
            elif blocks and blocks[-1][1] >= r.at:
                blocks[-1] = (blocks[-1][0],max(blocks[-1][1],end))
            elif len(blocks)<2048:
                blocks.append((r.at,end))
            else:
                stats['block_limit'] = True
            continue
        direct = bool(topic and answers.topic_overlap(topic,r,raw['app']) == topic)
        if plan.language=='en' and plan.phrase and any(c in plan.phrase for c in '+#'):
            direct=direct and plan.phrase.casefold() in (r.content or r.label).casefold()
        if plan.literal:
            direct = r.kind != 'app' and bool(re.search(r'(?<!\w)'+re.escape(plan.literal)+r'(?!\w)',r.label.casefold()))
            if not direct:
                continue
        r = replace(r,direct=direct)
        day.add(r,saved,aggregate=daily)
        local.add(r)
        apps = stats.setdefault('apps',{})
        if len(apps)<MAX_ROWS:
            apps[r.ref]=raw['app']
        stats.setdefault('earliest_row',r)
        stats['latest'] = r
        stats.setdefault('oldest',r.at)
        if topic and (direct or r.goal_match):
            answers.remember_match(stats,r)
            stats.setdefault('first_row',r)
        stats['sources'].add(r.kind)
        local_filename = raw.get('local_filename', False)
        eligible = r.model and not local_filename and (
            provider == 'ollama' or (provider in HOSTED and r.cloud_allowed))
        reason = ('local search only' if local_filename else 'yes' if eligible else 'app only' if not r.model else
                  'individual grant required' if provider in HOSTED else 'reasoning or sharing off')
        if len(stats['access']) < 17:
            stats['access'][(raw['app'], 'filename' if local_filename else r.kind)] = reason
        if eligible:
            if len(origins) >= 512:
                prune_origins()
            origins[r.ref] = (raw['app_id'],raw['app'])
            remote.add(replace(r,goal_match=False,marked=False,seconds=0,direct=False))
    stats.update(candidates=local.count,eligible=remote.count,distinct=len(day.distinct),
                 estimate=day.partial)
    records = local.finish()
    if daily:
        overview, examples = day.finish()
        if comparison:
            overview['days'] = {stamp:sub.finish()[0]['seconds'] for stamp,_,_,sub in comparison}
        if local.count:
            overview.update(first=stats['earliest_row'].at,last=stats['latest'].at)
        stats.update(overview=dict(overview,visits=local.count),examples=examples)
        records = list({r.ref:r for r in examples+records}.values())[:MAX_ROWS]
        records.sort(key=lambda r:-r.at)
    elif stats.get('first_row') and stats['first_row'] not in records:
        records[-1] = stats['first_row']
    projection = remote.finish()
    stats['origins'] = {r.ref:origins[r.ref] for r in projection}
    return records, 'sample' if local.count > len(records) else None, stats, projection


def trace(c, result, answer, decision, duration):
    """Local-only diagnostics. Never add this object to the review packet."""
    stats = c['stats']
    prose = isinstance(decision, Narration)
    retrieval, reasoning = answer.retrieval, answer.reasoning
    elapsed, warning = answer.latency_ms, answer.fallback
    details = ['Scope · '+c['label'], retrieval, 'Reasoning · '+reasoning, f'{elapsed} ms',
               'Sources · '+(', '.join(sorted(stats['sources'])) or 'none'),
               f"{stats['candidates']} permitted visits considered · {c.get('shortlist',len(result.hits))} selected",
               f"{stats['eligible']} provider eligible · {c.get('reviewed',0)} in review · {c.get('sent',0)} sent",
               'Answer · '+('AI interpretation and local evidence' if prose else
                           'Local wording with model decision' if decision and decision.evidence else 'Local evidence')]
    details.append('Configured retrieval · ' + {True:'all-minilm:22m',False:'Keywords','bge':'BGE Small English'}[c['scope'][-2][0]])
    if 'distinct' in stats:
        suffix = '+' if stats['estimate'] else ''
        details.append(f"{stats['distinct']}{suffix} distinct eligible labels · {stats.get('shortlist',0)} shortlisted · {stats.get('embedded',0)} embedded")
        details.append(f"{c.get('member_count',0)} group members · {len(result.hits)} visible examples")
        details.append(f"{max(0,stats['distinct']-stats.get('embedded',0))}{suffix} unscored · {stats.get('truncated',0)} truncated inputs")
    if c.get('media'):
        details.append(f"{c['media']} playback signals separately · no foreground time added")
    if stats['access']:
        details.append('App / field · observed · saved · local · provider')
        for (app,kind), reason in sorted(stats['access'].items())[:16]:
            saved = 'yes' if c['bounds'].get('first') else 'unconfirmed'
            details.append(f'{app} / {kind} · yes · {saved} · yes · {reason}')
        if len(stats['access'])>16:
            details.append('Showing the first 16 access rows.')
    if result.retrieval == 'lexical' and not c['scope'][-2][0]:
        details.append('Local embeddings disabled')
    if not result.hits and not duration:
        details.append('Choose visits under Why?' if c.get('choose_group') else 'No eligible matches')
    if result.retrieval != 'direct':
        details.append('Selected matches only · up to four observations')
    metrics = c.get('metrics', {})
    if metrics.get('catalogue') in ('checked','cached'):
        details.append(f"Catalogue · {metrics['catalogue']} · {metrics['catalogue_ms']} ms")
    if 'generation_ms' in metrics:
        details.append(f"Generation · {metrics['generation_ms']} ms")
    if 'validation_ms' in metrics:
        details.append(f"Validation · {metrics['validation_ms']} ms")
    if c.get('subject'):
        details.append('Follow-up · local references rechecked')
    if warning:
        details.append(warning)
    if c['profile']:
        details.append('Configured · '+cfg.PROVIDERS[c['scope'][-2][1]]+' · '+c['profile']['model'])
    return details


class Hybrid:
    def __init__(self, service):
        self.service = service
        self.engine = Engine()
        self.worker = Worker()
        self.waiting = self.plan = self.context = self.prior = None
        self.prior_timer = 0
        self.catalogue = None
        self.timer = self.poll = self.generation = 0
        settings = service.archive.settings
        if settings and settings.props.settings_schema.has_key(KEYS[0]):
            for key in (*KEYS,'hybrid-backend'):
                if settings.props.settings_schema.has_key(key):
                    settings.connect('changed::' + key, lambda *_: self.cancel())

    def forget_prior(self):
        self.prior = None
        if self.prior_timer:
            GLib.source_remove(self.prior_timer)
            self.prior_timer = 0

    def remember(self, hits, decision=None):
        c = self.context
        if c['demo']:
            return
        if c.get('resolution'):
            return self.remember_subject()
        self.forget_prior()
        previous = c.get('subject')
        continuing = previous and c['action'] in ('duration','when')
        if not hits and c['action'] != 'duration':
            return
        refs = {r.ref:r.at for r in hits}
        single = hits[0].ref if len(hits) == 1 else None
        first_match = None
        if continuing:
            # "When did I first see it?" shows one event. Keep the subject
            # for "How long on it?" instead of shrinking to that one visit.
            refs = previous['refs']
            first_match = previous.get('first_match')
        elif (c['stats'].get('earliest') and c['action'] in ('search','when','duration')
              and not c.get('excluded')):
            refs.update(c['stats'].get('matching', {}))
            ref, timestamp = c['stats']['earliest']
            refs[ref] = timestamp
            first_match = ref
        if not refs:
            return
        lifetime = min(600, min(refs.values()) + MAX_AGE - time.time())
        if lifetime <= 0:
            return
        topic = c['query'].topic
        common = set.intersection(*(terms(r.content or r.label) for r in hits)) if hits else set()
        # A broad question may not name a topic. A single validated
        # interpretation can disambiguate only through a term present in
        # every cited title. Retain the IDs, never the model's text.
        common_topic = common & topic
        if isinstance(decision, Narration) and len(decision.interpretations) == 1:
            line = decision.interpretations[0]
            if len(line['evidence']) == len(hits):
                common_topic |= {w for w in common & terms(line['text']) - FRAME_ROOTS if len(w) >= 4}
        ambiguous = len(hits)>1 and (not compatible(hits) or
                     not (common_topic or len({r.label for r in hits}) == 1 or
                          (hits[0].group and all(r.group == hits[0].group for r in hits)) or
                          shared(hits, topic, hits)))
        if len(hits) > 1 and 'both' in c['query'].words:
            ambiguous = True
        self.prior = dict(refs=refs, single=single, first_match=first_match,
                          bounds=c['bounds'], action=c['action'],
                          scope=conversation_scope(c['scope']), deadline=time.monotonic()+lifetime,
                          periods=c.get('periods', ()), partial=c['stats'].get('truncated_refs',False),
                          ambiguous=False if continuing else ambiguous)
        self.schedule_expiry(lifetime)

    def remember_subject(self):
        c = self.context
        subject = c['resolution']
        self.forget_prior()
        rows = [r for r in c['corpus'] if r.ref in subject.reasons]
        if not rows:
            return
        lifetime = min(600, min(r.at for r in rows) + MAX_AGE - time.time())
        if lifetime <= 0:
            return
        refs = {r.ref:r.at for r in rows if r.ref in subject.accepted}
        hits = c.get('trace_group') or c['local'].hits
        previous = c.get('subject') or {}
        self.prior = dict(refs=refs, all_refs=tuple(subject.reasons), resolved=subject, undo=c.get('undo'),
                          lengths={r.ref:r.seconds for r in rows}, cutoff=c['cutoff'],
                          identity=previous.get('identity',c['query'].identity),
                          single=hits[0].ref if len(hits)==1 else None,
                          scope=conversation_scope(c['scope']), bounds=c['bounds'],
                          deadline=time.monotonic()+lifetime, action=c['action'],
                          periods=c['periods'], partial=c.get('partial',False),
                          coverage=c.get('coverage',''), ambiguous=subject.ambiguous or not refs,
                          pending_choices=c.get('pending_choices'),
                          pending_action=c.get('action'),
                          pending_last_single=previous.get('single') or previous.get('pending_last_single'))
        self.schedule_expiry(lifetime)

    def schedule_expiry(self,lifetime):
        def expire():
            self.prior_timer = 0
            self.prior = None
            return False
        self.prior_timer = GLib.timeout_add(max(1,int(lifetime*1000)), expire)

    def cancel(self, notify=True, *, preserve=False):
        if not preserve:
            self.catalogue = None
            self.forget_prior()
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
        modes = (False, 'off', False, False)
        if prefs and prefs.props.settings_schema.has_key(KEYS[0]):
            from .bge_worker import backend
            modes = (dict(keywords=False,minilm=True,bge='bge')[backend(prefs)], prefs.get_string(KEYS[1]), prefs.get_boolean(KEYS[2]),
                     prefs.props.settings_schema.has_key(KEYS[3]) and prefs.get_boolean(KEYS[3]))
        try:
            config = cfg.load() if modes[1] != 'off' else cfg.defaults()
        except (ValueError, OSError, TypeError):
            config = cfg.defaults()
            modes = (False, 'off', False, False)
        return (s.owner, s.timeline.session, s.timeline.generation, a.epoch, a.book.revision,
                (s.timeline.mode, s.timeline.policy.copy(), a.enabled, a.rules.copy(),
                 a.rules.get('levels',{}).copy()), modes, config)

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
            self.cancel(preserve=True)
            return False
        self.timer = GLib.timeout_add(max(1, int(1000*(self.context['deadline']-time.monotonic()))), expire)

    def run(self, job, callback):
        require(self.fresh())
        generation = self.generation
        def done(result):
            if generation != self.generation:
                return False
            try:
                require(self.fresh())
                callback(result)
            except Exception:
                self.cancel(preserve=job['action']=='confirm' and self.context and
                            time.monotonic() >= self.context['deadline'])
            return False
        self.worker.start('companion.hybrid_worker', job, lambda r: GLib.idle_add(done, r),
                          70000 if job['action'] == 'confirm' else 30000)

    def request(self, data, reply):
        try:
            action = data['action']
            if action in ('cancel','dismiss'):
                self.cancel(notify=False, preserve=action == 'dismiss')
                reply({})
                return
            if action == 'abort':
                c = self.context
                if (self.waiting and self.fresh() and c.get('sending') and
                        (data.get('session'),data.get('generation')) == c['scope'][1:3]):
                    c['sending'] = False
                    self.generation += 1
                    self.worker.cancel()
                    c['sent'] = 'unknown'
                    c['outcome'] = 'unknown_dispatch'
                    c['warning'] += ' Cancelled. A transmitted request cannot be recalled.'
                    self.show(c['local'])
                reply({})
                return
            if self.waiting and action == 'exclude':
                # A removal racing a send is a revocation, never a second send.
                self.cancel(notify=False,preserve=True)
                reply(dict(status='Cancelled. A transmitted request cannot be recalled.'))
                return
            if self.waiting and data.get('englishVersion')==1 and action in ('search','summary','compare'):
                self.cancel(notify=False,preserve=True)
            if self.waiting:
                reply(dict(status='One request is already running. Cancel it first.'))
                return
            if action in ('adjust','undo-adjust'):
                c = self.context
                require(self.fresh() and (data['session'],data['generation']) == c['scope'][1:3])
                if data['revision'] != c['revision']:
                    reply(dict(status='Answer replaced. Ask again.'))
                    return
                if action == 'undo-adjust':
                    require('undo' in c)
                    c['resolution'] = c.pop('undo')
                else:
                    index = data['index']
                    require(type(index) is int and 0 <= index < len(c['order']))
                    c['undo'] = deepcopy(c['resolution'])
                    ref = c['order'][index]
                    subject = c['resolution']
                    if data.get('keepSeparate') is True:
                        require(ref in subject.possible)
                        subject.possible.remove(ref)
                        subject.excluded.add(ref)
                        subject.reasons[ref] = 'kept separate by you'
                    elif ref in subject.accepted:
                        subject.excluded.add(ref)
                    else:
                        # Restoring a previously counted direct visit is always
                        # safe in the same revision, even across distinct sessions.
                        if ref not in subject.seeds:
                            require(compatible([r for r in c['corpus'] if r.ref in subject.accepted | {ref}]))
                        if ref in subject.possible or ref in subject.manual or subject.reasons[ref]=='kept separate by you':
                            subject.possible.discard(ref)
                            subject.manual.discard(ref)
                            subject.reasons[ref] = 'included by you'
                        subject.excluded.discard(ref)
                self.engine.invalidate()
                self.plan = None
                self.waiting = reply
                return self.present_subject(c['local'])
            if action in ('confirm', 'exclude'):
                fields = {'op', 'action', 'session', 'generation', 'ticket'}
                if action == 'exclude':
                    fields.add('index')
                require(data.keys() == fields and self.fresh() and self.plan and
                        (data['session'], data['generation']) == self.context['scope'][1:3])
                if data['ticket'] != self.plan.nonce:
                    reply(dict(status='Review replaced. Use the current review.'))
                    return
                self.waiting = reply
                self.consume(data)
                return
            self.cancel(notify=False, preserve=True)
            self.waiting = reply
            require(action in ('interpret', 'summary', 'search', 'demo', 'last', 'current', 'duration', 'mark', 'object', 'compare'))
            scope = self.snapshot()
            require((data['session'], data['generation']) == scope[1:3])
            demo = action == 'demo'
            interpret = action == 'interpret'
            q = data.get('question','') if action in ('search','compare','summary') else ''
            if interpret:
                # The user explicitly chose the one visible observation.
                action, q = 'search', 'What might this activity suggest?'
            if action == 'summary' and not q:
                q = 'Summarize my activities'
            if demo:
                q = fixture()['task']
            require(type(q) is str)
            if action in ('search','compare','summary','demo'):
                q = clean(q, 300)
                if not q or not terms(q) or BLOCK.search(q):
                    self.finish(dict(status='Use a short, non-sensitive question without links or paths.'))
                    return
            query = answers.plan(q, action, data)
            if query.language=='en' and not demo:
                # Retain original reviewed wording separately from local matching.
                raw=data.get('question')
                if raw and action in ('search','compare') and not interpret and len(raw)<=300 and raw.isprintable():
                    query=replace(query,original=raw)
            if query.intent=='choose_pair':
                message = 'Choose two recent observations to compare.'
                return self.finish(dict(status=message,
                    reply=replies.notice('clarify', message, actions=('clarify',))))
            deferred_rephrase = query.intent == 'rephrase'
            if query.intent in ('contents','unobservable'):
                fact = ('Document contents are unavailable. Only permitted labels are observed.'
                        if query.intent == 'contents' else 'I cannot verify actions or completion from observed titles.')
                friendly = ('I can see the title or file name, not what’s written inside.'
                            if query.intent == 'contents'
                            else 'I can’t tell if that was finished from the window title alone.')
                next_hint = ('I can only look at permitted titles and notes right now.'
                             if query.intent == 'contents' else '')
                return self.finish(dict(status=fact,answer=asdict(answers.Answer(fact)),facts=[],
                    reply=replies.notice('contents_unavailable' if query.intent == 'contents' else 'unobservable',
                                         friendly, next_step=next_hint),
                    details=['Local evidence only · no model request'],scope='Local',demo=False))
            if action == 'search' or (action == 'compare' and query.intent == 'summary'):
                if action == 'compare':
                    require(data.get('goal'))
                q = query.text
                action = 'summary' if action == 'compare' else query.intent
                if action == 'compare_days':
                    if not self.service.archive.enabled:
                        message = 'Two-day comparisons require saved history.'
                        return self.finish(dict(status=message,
                            reply=replies.notice('clarify', message, actions=('open_settings',))))
                    if {'today','yesterday'} <= terms(q) or not data.get('first') or data.get('last') == data['first']:
                        data = dict(data,first=(date.today()-timedelta(days=1)).isoformat(),last=date.today().isoformat())
                    action = 'summary'
                if action in ('overview','largest'):
                    action = 'summary'
                if action in ('relationship','main','interruptions'):
                    action = 'search'
            if query.intent=='clarify' or action == 'clarify':
                self.forget_prior()
                message = 'Which local date and hours did you mean? Choose Today or Yesterday in Search in.'
                self.finish(dict(status=message,
                    reply=replies.notice('clarify', 'Which day did you mean?',
                                         next_step='Try today or yesterday, or pick a date in Settings.',
                                         actions=('clarify',))))
                return
            refs, subject, anchor = (), None, None
            words = query.words
            prior = self.prior
            valid_prior = (prior and prior['scope'] == conversation_scope(scope)
                           and prior['deadline'] > time.monotonic())
            anchor_event = data.get('anchorEvent')
            if (anchor_event and isinstance(anchor_event, str) and TOKEN.fullmatch(anchor_event)
                    and not (valid_prior and prior.get('single'))):
                # Honor a single recalled place displayed on the character bubble
                # without trusting arbitrary text or overriding an active Ask anchor.
                valid_prior = True
                prior = dict(refs={anchor_event: time.time()}, single=anchor_event,
                             bounds={}, action='last', periods=(), partial=False,
                             ambiguous=False, scope=conversation_scope(scope),
                             deadline=time.monotonic()+60)
            explicit_ref = query.referent and not (
                words & {'morning','afternoon','evening'} and not words & {'it','them','that','those'})
            short_time = (q and action in ('duration','when') and valid_prior and
                          prior['action'] in ('search','when','duration') and
                          not words & {'daily','total','today','yesterday','morning','evening','afternoon'})
            previous_ref = action in ('after','previous') and explicit_ref and not (query.topic - {'before', 'previous', 'came', 'right', 'just', 'immediately'})
            trace_prior = (query.intent=='interruptions' and valid_prior and
                           (prior.get('resolved') or not prior['ambiguous']) and
                           (not query.topic or prior.get('identity')==query.identity))
            chosen_refs = ()
            chosen_single = False
            if (valid_prior and prior.get('pending_choices') and not demo and not query.pair
                    and not interpret and action in ('search','duration','when','rephrase')):
                opts = prior['pending_choices']
                cleaned = re.sub(r'[^a-z0-9\s]', ' ', q.casefold()).split()
                cleaned_set = set(cleaned)
                choice_words = [w for w in cleaned if w not in {
                    'i','mean','the','one','please','only','want','meant','about','of','them'}]
                from doodle_hybrid.engine import matching_terms as _mt
                count_words = {'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6}
                if cleaned_set == {'both'} or (choice_words == ['both']):
                    if len(opts) == 2:
                        chosen_refs = tuple(o['ref'] for o in opts)
                elif choice_words and choice_words[0] == 'all':
                    want_n = count_words.get(choice_words[1]) if len(choice_words) > 1 else len(opts)
                    if want_n == len(opts):
                        chosen_refs = tuple(o['ref'] for o in opts)
                elif choice_words and 'other' in choice_words:
                    last_single = prior.get('pending_last_single')
                    if len(opts) == 2 and last_single in {o['ref'] for o in opts}:
                        chosen_refs = tuple(o['ref'] for o in opts if o['ref'] != last_single)
                    else:
                        msg = 'Which one did you mean? ' + ' or '.join(f'“{o["label"]}”' for o in opts) + '?'
                        self.finish(dict(status=msg, ambiguous=True,
                            choices=[{'label': o['label'], 'question': f'"{o["label"]}"'} for o in opts],
                            reply=replies.notice('clarify', msg, actions=('clarify',))))
                        return
                elif choice_words and len(choice_words) <= 4:
                    wanted_mt = _mt(choice_words)
                    hits_opt = [o for o in opts if wanted_mt and wanted_mt <= _mt(terms(o['label']))]
                    if len(hits_opt) == 1:
                        chosen_refs = (hits_opt[0]['ref'],)
                if chosen_refs:
                    base_action = prior.get('pending_action') or action
                    if len(chosen_refs) > 1 or base_action == 'duration':
                        action = 'duration'
                    else:
                        action = 'recent_member'
                        chosen_single = True
                    data = {**data, **prior.get('bounds', {})}
                    subject = dict(prior, ambiguous=False, refs={k: 0 for k in chosen_refs},
                                   single=chosen_refs[0] if len(chosen_refs)==1 else None,
                                   resolved=None, all_refs=(), pending_choices=None)
                    query = replace(query, topic=frozenset(), literal='', intent=action)
                    refs = chosen_refs
            if deferred_rephrase and not chosen_refs:
                message = 'Please rephrase in English or name a topic.'
                return self.finish(dict(status=message,
                    reply=replies.notice('clarify', message, actions=('clarify',))))
            if (action == 'search' and words & {'yesterday','today'} and
                    not (words - {'what','about','and','how','today','yesterday','it','that'})):
                message = 'Which topic did you mean? Include the title or activity with the day.'
                self.finish(dict(status=message,
                    reply=replies.notice('clarify', 'Which topic did you mean?',
                                         next_step='Add a title or activity name with the day.',
                                         actions=('clarify',))))
                return
            if query.pair:
                require(all(isinstance(ref,str) and TOKEN.fullmatch(ref) for ref in query.pair)
                        and len(set(query.pair))==2 and not data.get('first'))
                refs = query.pair
            elif chosen_refs:
                pass
            elif trace_prior or (action=='continue' and valid_prior and not query.topic and explicit_ref) or action in ('apps','recent_member') or interpret or previous_ref or ((explicit_ref or short_time) and not demo and not query.topic):
                requested_day = None
                if words & {'today','yesterday'}:
                    requested_day = (date.today()-timedelta(days=int('yesterday' in words))).isoformat()
                if (not valid_prior or prior['ambiguous'] or
                        (requested_day and any(prior['bounds'].get(k)!=requested_day for k in ('first','last'))) or
                        (query.periods and query.periods!=prior['periods']) or
                        any(data.get(k) and data[k] != prior['bounds'].get(k)
                            for k in ('first','last','goal','event'))):
                    self.finish(dict(status='Which observation did you mean? Name a title or activity.'))
                    return
                data = {**data, **prior['bounds']}
                subject = prior
                if trace_prior:
                    # Re-project the entire permitted timeline in the same scope.
                    # Restricting to the remembered IDs hides every detour.
                    query = replace(query,periods=prior['periods'],words=words.union(prior['periods']))
                elif previous_ref:
                    # Locate the anchor in the full permitted stream before walking back one visit.
                    anchor = (max(prior['refs'],key=prior['refs'].get) if action=='after' and prior['refs']
                              else prior['single'])
                    if not anchor:
                        self.finish(dict(status='Which exact title did you mean? I found several visits.'))
                        return
                    data.pop('event', None)
                elif interpret:
                    require(prior['single'] and prior['action'] in ('previous','last','object','when','mark'))
                    refs = (prior['single'],)
                elif prior.get('resolved'):
                    refs = tuple(prior['all_refs'])
                elif (action == 'when' and 'first' in words and prior.get('first_match')
                      and not words & {'morning', 'afternoon', 'evening', 'today', 'yesterday'}):
                    # Related labels may predate the first full topic match.
                    refs = (prior['first_match'],)
                else:
                    refs = tuple(prior['refs'])
                if action in ('when','duration') and prior['periods'] and not words & {'morning','afternoon','evening'}:
                    query = replace(query,periods=prior['periods'],
                                    words=words.union(prior['periods']))
            history_off_day = False
            if not demo:
                want_day = (words & {'today','yesterday'} or (query.intent=='overview' and query.periods))
                if not data.get('first') and want_day:
                    if self.service.archive.enabled:
                        day = date.today()-timedelta(days=int('yesterday' in words))
                        data = dict(data, first=day.isoformat(),last=day.isoformat())
                    elif 'today' in words or 'yesterday' in words:
                        history_off_day = True
            semantic, provider, sharing, summaries = scope[-2]
            if subject and action=='continue':
                action='recent_member'
            if action == 'summary':
                sharing = sharing and summaries
            profile = scope[-1]['profiles'].get(provider)
            if query.intent in ('compare_days','main') or (query.intent=='interruptions' and
                                                          (trace_prior or not query.topic)):
                semantic = False
            if query.intent in ('main','interruptions','compare_days','current') or query.pair:
                provider='off'
            if refs and not interpret and provider in HOSTED:
                # Local referents may depend on evidence withheld from this provider.
                provider = 'off'
            if action not in ('search','demo','compare','summary'):
                provider = 'off'
            if (query.language=='en' and action=='search' and not interpret and
                    not words & {'explain','interpret','suggest','connections','connects','why'}):
                provider='off'
            hosted = provider in HOSTED
            active = provider != 'off' and bool(profile) and (not hosted or demo or sharing)
            warning = ('Name a topic for a fresh provider review.' if refs and not interpret and action in ('search','summary')
                       and scope[-2][1] in HOSTED else '')
            if provider != 'off' and not active:
                warning = 'Save this provider’s profile first.' if not profile else 'Hosted sharing is off. Local search only.'
            if hosted and action == 'summary' and not summaries:
                warning = 'Reviewed hosted summaries are off. Local overview only.'
            bounds = {k:data[k] for k in ('first','last','goal','event') if data.get(k)}
            if (action in ('duration','when') and query.topic and valid_prior and prior.get('resolved')
                    and not prior['ambiguous'] and prior['identity']==query.identity and prior['bounds']==bounds):
                subject,refs = prior,tuple(prior['all_refs'])
            query = replace(query,first=bounds.get('first'),last=bounds.get('last'),goal=bounds.get('goal'))
            analyze = action in ('search','compare','summary','apps','recent_member') or (
                action in ('duration','when') and ((subject and subject.get('resolved')) or
                (query.topic and not query.goal and (query.literal or not (action=='when' and 'last' in words)))))
            self.context = dict(scope=scope, bounds=bounds, query=query, analyze=bool(analyze),
                                cutoff=subject.get('cutoff',time.time()) if subject else time.time(), refs=refs, sharing=sharing, subject=subject, anchor=anchor,
                                periods=query.periods, history_off_day=history_off_day,
                                now_dt=datetime.now(), live_active=bool(self.service.timeline.current and getattr(self.service.timeline, 'active', True)),
                                stats=dict(candidates=0, eligible=0, sources=set(), access={}),
                                label='Fictional connection test' if demo else 'Live session', provider=provider if active else 'off', profile=profile,
                                semantic=semantic, started=time.monotonic(), demo=demo, question=q, warning=warning, action=action,
                                chosen_single=chosen_single)
            if trace_prior:
                self.context['trace_refs'] = set(prior['refs'])
            self.arm(time.time()+90)
            def watch():
                if self.fresh():
                    return True
                self.poll = 0
                self.cancel(preserve=time.monotonic() >= self.context['deadline'])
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
                self.context['stats'].update(candidates=len(rows), eligible=len(rows))
                self.context['projected'] = rows
                self.rank(rows, ' '.join(fixture()['events'][0]['topics']))
                return
            self.fetch(data)
        except Exception:
            if not self.waiting:
                self.waiting = reply
            # A stale approval is unrelated to a still-valid local subject.
            preserve = False
            if self.prior and data.get('action') in ('confirm','exclude'):
                try:
                    preserve = self.prior['scope'] == conversation_scope(self.snapshot())
                except Exception:
                    pass
            self.cancel(preserve=preserve)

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
        if saved:
            c['label'] = data['first'] + (' – '+data['last'] if data['first'] != data['last'] else '')
        for period in ('morning','afternoon','evening'):
            if period in c['query'].words:
                c['label'] += ' · '+period
        if goal:
            c['label'] += ' · selected activity'
        marked = c['action'] == 'mark'
        duration = c['action'] == 'duration' or c['analyze']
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
        rules = dict(a.rules, levels=a.rules['levels'].copy())
        active_goal = a.book.current()
        select = partial(scoped, active_goal=active_goal['id'] if active_goal else None, plan=c['query'], analyze=c['analyze'], mode=t.mode, policy=t.policy.copy(), rules=rules,
                         saved=saved, sharing=c['sharing'], action=c['action'],
                         registry=getattr(self.service,'registry',None),
                         provider=c['provider'], references=c['refs'], anchor=c['anchor'],
                         today=date.today(), links=a.book.links.copy(),
                         goals={k:terms(g['name']) for k,g in a.book.goals.items()},
                         separated={k:tuple(v) for k,v in separated.items()})
        if not saved:
            if not c['demo'] and getattr(self.service,'sources',None):
                c['media'] = sum(1 for e in self.service.sources.events.values()
                                 if e['object_kind']=='media' and answers.within(
                                     datetime.fromisoformat(e['observed_at']).timestamp(),
                                     c['query'].words,date.today()))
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

    def process(self, records, extra, stats, projected):
        c = self.context
        c.update(stats=stats, projected=projected)
        if c.get('subject') and c['subject']['partial'] and not c.get('anchor'):
            c['warning'] += ' Partial follow-up coverage. Name the topic for a full scan.'
            stats['truncated_refs'] = True
        if c.get('analyze'):
            return self.analyze(records,extra)
        if records and c['action'] != 'duration':
            oldest = stats.get('oldest') or min(r.at for r in records)
            self.arm(min(c['expires'], oldest + MAX_AGE))
        if c['action'] == 'duration':
            if extra:
                self.arm(min(c['expires'], extra + MAX_AGE))
            if c.get('refs') and c.get('subject'):
                c['chosen_seconds'] = records
            fact = (f'{records//60} min {records%60} s of recorded foreground time.'
                    if records else 'No measured foreground time. Observation times alone don’t show duration.')
            return self.show(Result((), 'direct'), duration=fact)
        c['note'] = extra or ''
        return self.show(Result(tuple(records), 'direct'))

    def analyze(self,records,extra):
        c = self.context
        stats = c['stats']
        stats['shortlist'] = len({(r.content or r.label).casefold() for r in records if r.model})
        if extra:
            c['warning'] += (' Sampled examples only. Totals cover the full scope.'
                             if 'overview' in stats else ' Sampled this interval.')
        if records:
            self.arm(min(c['expires'],stats['oldest']+MAX_AGE))
        if not records:
            c['warning'] += ' No eligible evidence.'
        c['corpus'] = records
        prior = c.get('subject')
        if c['action'] in ('apps','recent_member'):
            by_id = {r.ref:r for r in records}
            if not prior or not prior['refs'] or not set(prior['refs']) <= by_id.keys():
                return self.finish(dict(status='Which activity did you mean?'))
            ordered = sorted((by_id[k] for k in prior['refs']),key=lambda r:r.at)
            c['apps'] = list(dict.fromkeys(stats['apps'][r.ref] for r in ordered))
            return self.show(Result(tuple(ordered[-4:] if c['action']=='apps' else ordered[-1:]), 'direct'))
        if prior and prior.get('resolved') and c['action'] in ('when','duration'):
            if set(prior['all_refs']) != {r.ref for r in records}:
                self.forget_prior()
                return self.finish(dict(status='Evidence changed. Name the topic again.'))
            c['corpus'] = [replace(r,seconds=prior['lengths'][r.ref]) for r in records]
            c['partial'] = prior['partial']
            c['resolution'] = prior['resolved']
            if prior.get('undo') is not None:
                c['undo'] = prior['undo']
            c['coverage'] = prior.get('coverage','')
            c['warning'] += c['coverage']
            return self.present_subject(Result((),'direct'))
        if 'trace_refs' in c or c['query'].intent=='compare_days' or not records or (c['action'] in ('when','duration') and
                           (not c['semantic'] or c['query'].literal or not any(r.model for r in records)
                            or (c['action']=='duration' and not any(r.seconds for r in records)))):
            return self.resolved(Result((),'direct'),{},None)
        if not any(r.model for r in records):
            if c['semantic'] or c['provider'] != 'off':
                c.update(provider='off',semantic=False,warning='No model-eligible labels. Keyword search only.')
        self.rank(records,c['question'])

    def rank(self, records, question):
        c = self.context
        projected = c['projected']
        c['corpus'] = records

        def selected(rows, value):
            refs = value['refs']
            require(len(refs) <= 4 and len(set(refs)) == len(refs))
            require(set(refs) <= {r.ref for r in rows})
            # Preserve stable order for same-second visits.
            ordered = rows if c['demo'] else reversed(rows)
            hits = tuple(r for r in ordered if r.ref in refs)
            return Result(hits, value['retrieval'], warning=value['warning'])

        def ranked(value):
            if 'refs' not in value:
                if c['semantic']:
                    reason = 'timed out' if value.get('status') == 'Provider timed out' else 'unavailable'
                    c.update(semantic=False, warning='Keyword search used · local model ' + reason)
                    return self.rank(records, question)
                raise ValueError
            result = selected(records,value)
            if c['demo']:
                c['local'] = result
                return self.show(result,preview=True,reviewed=result)
            review = selected(projected,value['review']) if projected else None
            stats = c['stats']
            stats['embedded'] = value.get('embedded',0)
            stats['truncated'] = value.get('truncated',0)
            c['decision'] = value.get('decision')
            if (value.get('decision') and c['query'].broad and not value['decision']['groups']
                    and not result.hits and result.retrieval != 'local-bge'):
                c['warning'] += ' Insufficient evidence for a group. Name a topic or rephrase in English.'
            if result.retrieval in ('local-minilm','local-bge') and stats['embedded'] < stats['distinct']:
                result = replace(result,warning=f"Partial semantic coverage · {stats['embedded']} of {stats['distinct']} distinct labels.")
            self.resolved(result,value.get('signals',{}),review)

        self.run(dict(action='rank', question=question, rows=[asdict(r) for r in records],
                      # Keep correction boundaries in the service for validation.
                      # Provider selection needs no private local group hints.
                      projection=[asdict(replace(r,group='',separate=())) for r in projected]
                                 if not c['demo'] else [],
                      semantic=c['semantic'] if not c['query'].literal else False, english=c['query'].language=='en' and not c['demo'], topic=c['query'].phrase, broad=c['query'].broad,
                      overview='overview' in c['stats'],
                      keywords=sorted(answers.keywords(question) if c['demo'] else c['query'].topic)), ranked)

    def resolved(self, result, signals, review):
        c = self.context
        stats, query, rows = c['stats'],c['query'],c['corpus']
        decision=c.get('decision')
        if decision and decision['groups'] and query.broad:
            c['groups']=[' · '.join(rows[i].label for i in g[:3]) for g in decision['groups']]
        if query.pair or (query.intent=='relationship' and len(rows)==2):
            if len(rows)!=2:
                return self.finish(dict(status='Choose two available foreground visits.'))
            rows=sorted(rows,key=lambda r:r.at)
            linked = compatible(rows) and (bool(shared(rows,set(),rows)) or
                     bool(rows[0].group and rows[0].group==rows[1].group) or
                     bool(decision and decision['groups']) or
                     all(r.ref in signals and signals[r.ref][1]>=.82 for r in rows))
            c['related']=linked
            result=replace(result,hits=tuple(rows))
        elif query.intent in ('main','interruptions'):
            refs = c.get('trace_refs')
            subject = c['subject'].get('resolved') if refs is not None else None
            if query.topic and refs is None:
                subject = intel.resolve(rows,signals,bool(query.literal),decision)
                refs = subject.accepted if not subject.ambiguous else set()
            if refs is not None:
                group = sorted((r for r in rows if r.ref in refs),key=lambda r:r.at)
                if len(group)<2 or not compatible(group) or len(group)!=len(refs):
                    group = []
            else:
                group = intel.leading(rows)
            selected = group
            if query.intent=='interruptions' and group:
                possible = subject.possible if subject else set()
                selected, uncertain = intel.interruptions(rows,group,possible)
                c['trace_group'] = group
                c['trace_uncertain'] = uncertain
                if subject and 'trace_refs' not in c:
                    c['trace_subject'] = subject
            result = replace(result,hits=tuple(selected[-4:]))
        elif 'overview' in stats:
            stats['overview'].update(embedded=stats.get('embedded',0),shortlisted=stats['shortlist'])
            result = replace(result,hits=tuple(sorted(stats['examples'],key=lambda r:r.at)))
            c['member_count'] = sum(g['visits'] for g in stats['overview']['groups'])
        elif query.intent == 'relationship' or (query.broad and (signals or decision)):
            if (query.language == 'en' and not result.hits and query.broad and
                    len(rows)>=3 and all(r.model and len((r.content or r.label).split())==1 for r in rows)):
                c['choice'] = 'Which titles belong together? Name a topic or select two under Choose observations.'
                return self.show(result)
            subject = intel.resolve(rows,signals,decision=decision)
            # An uncertain broad search must still be repairable locally.
            # Manual rows carry zero weight and are never added to review.
            if (query.broad and query.language == 'en' and c['action']=='search'
                    and result.retrieval=='local-bge' and not subject.ambiguous
                    and not query.exclusions and 2 < len(rows) <= 16):
                core = [r for r in rows if r.ref in subject.accepted]
                if not core and not subject.reasons and all(r.model for r in rows) and compatible(rows):
                    c['choose_group'] = True
                    review = None  # No inferred group to review. Keep the picker local.
                if core or c.get('choose_group'):
                    for r in rows:
                        if r.model and r.ref not in subject.reasons and compatible(core+[r]):
                            subject.reasons[r.ref] = 'other observation · unconfirmed'
                            subject.manual.add(r.ref)
            if subject.ambiguous or len(subject.accepted) >= 2 or c.get('choose_group'):
                c['resolution'] = subject
                c['partial'] = stats['candidates'] > len(rows) or bool(c['semantic'] and stats.get('embedded',0)<stats['distinct'])
                return self.present_subject(result,review)
        elif query.topic and c['action'] in ('search','when','duration','summary'):
            subject = intel.resolve(rows,signals,bool(query.literal),decision)
            if query.language=='en' and not query.literal and not subject.ambiguous:
                core=[r for r in rows if r.ref in subject.accepted]
                # A single common generic term shared by distinct titles with
                # disjoint modifiers and no confirmed goal or coherent group
                # (e.g. "Grocery budget" vs "Dinner budget") is ambiguous.
                distinct_core = list({(r.content or r.label).casefold(): r for r in core}.values())
                if (len(query.topic)==1 and len(distinct_core)>=2
                        and not any(r.marked or r.group for r in distinct_core)
                        and not shared(distinct_core,set(),rows)):
                    modifiers = [terms(r.content or r.label)-query.topic for r in distinct_core]
                    bare = (all(r.direct for r in distinct_core)
                            and all(len(m)==1 for m in modifiers)
                            and len(set.union(*modifiers))==len(distinct_core))
                    if len(distinct_core)>=3 and len(core)*2>len(rows):
                        subject.ambiguous = bare or not (decision or {}).get('groups')
                    elif bare:
                        subject.ambiguous = True
                if core and not subject.ambiguous and not query.exclusions:
                    # Offer nearby candidates for manual repair without
                    # granting them inferred membership or possible seconds.
                    for r in rows:
                        if (r.model and r.ref not in subject.reasons and compatible(core+[r])
                                and any(abs(r.at-x.at)<=600 for x in core)
                                and len(subject.reasons)<16):
                            subject.reasons[r.ref]='other observation · unconfirmed'
                            subject.manual.add(r.ref)
            if 'both' in query.words and len(subject.accepted)>1:
                subject.ambiguous = True
            if c['action']=='when' and not subject.reasons and not query.literal:
                # Retain the existing explicitly qualified partial lookup.
                matches = [(answers.topic_overlap(query.topic,r),r) for r in rows]
                choices = [(len(m),-r.at,r) for m,r in matches
                           if len(m)*2 >= len(query.topic) and any(len(w)>=3 for w in m)]
                if choices:
                    c['note'] = 'partial'
                    return self.show(replace(result,hits=(max(choices,key=lambda x:x[:2])[2],)))
            if (c['action'] in ('duration','when') or subject.ambiguous or
                    (subject.reasons and (signals or decision or query.literal or
                     all(r.ref in subject.accepted for r in result.hits)))):
                c['resolution'] = subject
                c['partial'] = (stats.get('truncated_refs',False) or stats['candidates']>len(rows)
                                or bool((signals or stats.get('embedded')) and stats['embedded'] < stats['distinct']))
                c['coverage'] = (' Partial membership. Narrow the scope.' if c['partial'] else
                                 ' Direct evidence only.' if not signals and not stats.get('embedded') and not query.literal else '')
                c['warning'] += c['coverage']
                return self.present_subject(result,review)
        c['local'] = result
        self.show(result,preview=True,reviewed=review)

    def present_subject(self,result,review=None):
        c = self.context
        sub, stats = c['resolution'],c['stats']
        if stats.get('block_limit'):
            self.finish(dict(status='Too many timing gaps. Choose a shorter interval.'))
            return
        rows = sorted((r for r in c['corpus'] if r.ref in sub.reasons),key=lambda r:r.at)
        if sub.ambiguous:
            # Offer distinct alternatives without calculating a combined time.
            seen = {}
            for r in rows:
                seen.setdefault(r.label.casefold(), r)
            opts = list(seen.values())[:6]
            first = opts[0]
            second = next((r for r in opts[1:] if not compatible([first,r])), opts[-1])
            result = replace(result,hits=(first,second))
            if len(opts) == 2:
                c['choice'] = f'I found two matches: “{first.label}” or “{second.label}”. Which did you mean, or both?'
            else:
                names = ', '.join(f'“{r.label}”' for r in opts)
                c['choice'] = f'I found {len(opts)} matches: {names}. Which did you mean?'
            c['pending_choices'] = [{'ref': r.ref, 'label': r.label, 'at': r.at} for r in opts]
            c['choices'] = [{'label': r.label, 'question': f'"{r.label}"'} for r in opts]
        else:
            members,m = intel.measure(rows,stats['blocks'],sub,bool(c['bounds'].get('first')))
            accepted = sub.accepted
            hits = [r for r in rows if r.ref in accepted]
            c.update(members=members,measurement=m,revision=token(),order=[r.ref for r in rows],
                     member_count=len(hits))
            if c['action']=='when' and hits:
                if c['query'].words & {'last','leave','left'}:
                    hits = hits[-1:]
                elif 'first' in c['query'].words or len(hits)==1:
                    hits = hits[:1]
                else:
                    hits = [hits[0],hits[-1]]
            result = replace(result,hits=tuple(hits[-4:]))
        c['local'] = result
        self.show(result,preview=bool(review),reviewed=review)

    def local_facts(self,answer,prose):
        c = self.context
        overview = c['stats'].get('overview')
        if overview:
            lines = [f"{overview['visits']} permitted foreground visits in scope. {intel.elapsed(overview['seconds'])} recorded."]
            if 'days' in overview:
                lines = [f"{day} · {intel.elapsed(seconds)} recorded" for day,seconds in overview['days'].items()]
                return replace(answer,fact='\n'.join(lines),interpretation='',suggestion='',
                               explanation='Separate local days. Zero means no measured time.')
            if 'first' in overview:
                for key,title in [('earliest_row','First'),('latest','Last')]:
                    row = c['stats'][key]
                    lines.append(f"{title} · {answers.stamp(row)} · {row.label}")
            lines.extend(f"{g['label']} · {intel.elapsed(g['seconds'])} ({g['visits']} "
                         + ('visit)' if g['visits']==1 else 'visits)') for g in overview['groups'])
            lines.append('Other / unassigned · '+intel.elapsed(overview['other']))
            if c.get('groups'):
                lines.append('Possible links · ' + ' / '.join(c['groups'][:2]))
            if overview['partial']:
                lines.append('Label limit reached. Extra visits count toward Other.')
            return replace(answer,fact='\n'.join(lines),explanation=answer.explanation+
                           ' Each second counts once. Groups are estimates unless confirmed.')
        if c.get('choice') and not prose:
            return replace(answer,fact=c['choice'],interpretation='',suggestion='')
        if 'measurement' not in c:
            return answer
        m,sub = c['measurement'],c['resolution']
        if c.get('choose_group') and len(sub.accepted) < 2:
            prompt = ('Which visits belong together? Open Why? and include two or more visits.'
                      if not sub.accepted else 'One visit selected. Include another under Why? or undo your selection.')
            return replace(answer,fact=prompt,interpretation='',suggestion='')
        inferred = bool(sub.accepted-sub.seeds)
        fact = answer.fact
        if prose:
            fact = intel.elapsed(m['seconds'])+' recorded for the local group.\n'+fact
        if c['action']=='duration' or (inferred and len(sub.accepted)>1 and c['action']!='when' and not prose):
            fact = (intel.elapsed(m['seconds'])+' of recorded foreground time.' if m['seconds'] else
                    'No measured foreground time. Observation times alone don’t show duration.')
            if c['query'].language=='en' and sub.accepted:
                latest=max((r for r in c['corpus'] if r.ref in sub.accepted),key=lambda r:r.at)
                fact += ' Last observed · '+latest.label
            if inferred:
                visits = 'visit' if len(sub.accepted)==1 else 'visits'
                fact = (fact+f" {len(sub.accepted)} potentially related {visits}."+
                        f" Direct matches ({len(sub.accepted & sub.seeds)}) · {intel.elapsed(m['literal'])}.")
            if c.get('partial'):
                fact += ' Partial result.'
        elif inferred and c['action']=='when':
            fact = 'Inferred group · '+fact
        if c.get('partial') and c['action']=='when':
            fact += ' Partial result.'
        if c['query'].language=='en' and c['action']=='search' and sub.possible and sub.accepted and not inferred and not prose:
            fact=intel.elapsed(m['seconds'])+' recorded. '+fact
        if sub.possible and not sub.accepted:
            fact = 'Only possible matches. Choose which to include under Why?'
        if (len(sub.possible)==1 and sub.accepted and c['query'].broad
                and c['action']=='search' and not prose):
            item = next(r for r in c['corpus'] if r.ref in sub.possible)
            fact += f" Does “{item.label}” belong here? It could add {intel.elapsed(m['possible'])}. See Why?"
        elif sub.possible:
            fact += f" {len(sub.possible)} possible visits could add {intel.elapsed(m['possible'])}. Check under Why?"
        if len(c.get('groups',[]))>1:
            fact += '\nOther possible groups\n'+'\n'.join(c['groups'][1:])
        if c['query'].broad and sub.accepted and not prose and c['action'] not in ('duration','when'):
            group = [r for r in c['corpus'] if r.ref in sub.accepted]
            summary = ' · '.join(dict.fromkeys((r.content or r.label) for r in group[:3]))
            heading = 'Selected by you' if c.get('choose_group') else 'Possibly related'
            fact = heading+' · '+summary+'\n'+fact
            latest = c['stats'].get('latest')
            if latest and latest.ref not in sub.accepted:
                fact += '\nLast switch · '+latest.label
        cutoff = datetime.fromtimestamp(c['cutoff']).strftime('%Y-%m-%d %H:%M:%S')
        why = (f"{c['label']} · cutoff {cutoff}\n{m['seconds']} s included · "
               f"{m['literal']} s direct · {m['excluded']} s removed by exclusions · "
               f"{m['overlap']} s overlap · {m['blocked']} s idle or unknown.")
        return replace(answer,fact=fact,explanation=why+'\n'+answer.explanation,
                       interpretation='' if inferred and not prose and not c['query'].broad else answer.interpretation)

    def show(self, result, preview=False, decision=None, duration='', reviewed=None):
        c = self.context
        require(self.fresh())
        expiry = min([c['expires']] + [r.at+MAX_AGE for r in result.hits])
        require(expiry > time.time())
        self.arm(expiry)
        provider = c['provider']
        review = reviewed.hits if reviewed else ()
        warning = ' '.join(filter(None,[c['warning'], result.warning])).strip()
        if preview and provider != 'off':
            if not review:
                warning += ' No provider-eligible matches. Local evidence only.'
            elif len(review) < len(result.hits):
                warning += ' Some labels are local only.'
        stats = c['stats']
        if ('overview' in stats
                and stats['candidates'] > len(result.hits)):
            warning += ' Showing representatives. Narrow the interval for more detail.'
        prose = isinstance(decision,Narration)
        retrieval = {'direct':'Local history','lexical':'Keyword search','local-minilm':'Local MiniLM','local-bge':'Local BGE Small English'}[result.retrieval]
        reasoning = cfg.PROVIDERS[provider] if decision and decision.evidence else 'Local'
        status = ' '.join(filter(None, ['Fictional test.' if c['demo'] else '', result.retrieval,
                      warning, '' if result.hits or duration or c.get('choose_group')
                      else 'No matching permitted observations.']))
        elapsed = int((time.monotonic()-c['started'])*1000)
        answer = answers.compose(result.hits,c['action'],c['question'],None if prose else decision,c.get('note',''),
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
        if prose:
            # Map support to visible evidence positions, never provider aliases.
            lines = decision.interpretations + ([decision.suggestion] if decision.suggestion else [])
            order = c['citations']
            support = ['Statement '+str(i)+' · observations '+', '.join(str(order[k]) for k in line['evidence'])
                       for i,line in enumerate(lines,1)]
            answer = replace(answer, fact='\n'.join(facts), interpretation='\n'.join(i['text'] for i in decision.interpretations),
                             suggestion=(decision.suggestion or {}).get('text',''),
                             explanation='Supporting titles only. These do not establish intent or completion.\n'+'\n'.join(support))
        if c['action']=='summary' and facts and 'overview' not in stats:
            count = stats['candidates']
            answer = replace(answer, fact=f'{count} permitted foreground visit' +
                             ('s' if count != 1 else '') + ' in scope.\n' + answer.fact)
        if decision and not decision.evidence:
            answer = replace(answer, fact='There isn’t enough supporting evidence to answer.', interpretation='', suggestion='')
        latest = stats.get('latest')
        if (c['query'].broad and 'doing' in c['query'].words and c['action']=='search'
                and not decision and not c.get('resolution') and result.hits and latest
                and all(r.ref != latest.ref for r in result.hits)):
            answer = replace(answer,fact=answer.fact+'\nLast switch · '+latest.label)
        if (not result.hits and c['action']=='search' and c['query'].language=='en'
                and not c.get('resolution') and not decision):
            answer=replace(answer,fact='No supported match. Name a topic or rephrase in English.')
        if c.get('excluded') and not decision:
            # Never imply a reduced set still supports the original interpretation.
            answer = replace(answer, interpretation='',suggestion='')
        answer = self.local_facts(answer,prose)
        if duration or (c['action']=='duration' and 'measurement' in c):
            facts = [answer.fact]
        if preview:
            c['reviewed'] = len(review)
            c['shortlist'] = len(result.hits)
        intent = c['query'].intent
        if 'related' in c and not decision:
            description = ('These visits may be related.' if c['related'] else
                           'The evidence does not establish a common task.')
            answer = replace(answer, fact=description,interpretation='',suggestion='',
                             explanation='Compared the selected evidence using shared phrases, goal links and available similarity.')
        if intent in ('main','interruptions'):
            prompt = 'Possible interruptions' if intent=='interruptions' else 'Possible main activity'
            fact = 'Which activity should I trace?'
            if result.hits:
                fact = prompt+' · '+' · '.join(r.label for r in result.hits)
            elif c.get('trace_group'):
                fact = 'No clear intervening visit found between the observed returns.'
            elif intent=='interruptions' and 'trace_refs' in c:
                fact = 'I need two permitted visits to the same activity to identify a return.'
            if c.get('trace_uncertain'):
                fact += ' Possible group members were left undecided.'
            answer = replace(answer, fact=fact,interpretation='',suggestion='')
        if c['action'] in ('apps','recent_member'):
            answer = replace(answer,fact=('Applications · '+', '.join(c['apps']) if c['action']=='apps'
                              else 'Latest related observation · '+result.hits[-1].label),suggestion='',interpretation='')
        if intent=='interruptions':
            # A detour is not the subject of the next time question.
            if 'trace_subject' in c:
                c['resolution'] = c['trace_subject']
                c['partial'] = stats['candidates']>len(c['corpus'])
                self.remember_subject()
            elif 'trace_refs' not in c and c.get('trace_group'):
                self.remember(c['trace_group'])
        elif c['action'] in ('after','apps','recent_member'):
            if self.prior and result.hits:
                self.prior['single'] = result.hits[-1].ref
                if c.get('chosen_single'):
                    hit = result.hits[-1]
                    self.prior.update(refs={hit.ref: hit.at}, single=hit.ref, ambiguous=False,
                                      resolved=None, all_refs=(), pending_choices=None, action='search')
        else:
            self.remember(result.hits, decision)
        if c.get('subject'):
            c['label'] += ' · follow-up' if ' · follow-up' not in c['label'] else ''
        if prose:
            facts = [f'{i}. {line}' for i,line in enumerate(facts,1)]
        details = trace(c, result, answer, decision, duration)
        out = dict(status=status, facts=facts, expires=expiry, suggestion=answer.suggestion,
                   answer=asdict(answer), details=details, demo=c['demo'], scope=c['label'],
                   summary=c['action']=='summary', duration=c['action']=='duration', ai=prose,
                   interpret=(c['action'] in ('previous','last','object','when','mark')
                              and len(result.hits)==1 and result.hits[0].model and bool(c['profile'])))
        if 'related' in c and not decision:
            out['related']=c['related']
        if 'measurement' in c:
            out.update(measurement=c['measurement'],members=c['members'],revision=c['revision'],canUndo='undo' in c)
        elif 'chosen_seconds' in c:
            secs = c['chosen_seconds']
            out['measurement'] = dict(seconds=secs, literal=secs, excluded=0, overlap=0, blocked=0, possible=0)
        if c.get('choices') and not prose:
            out['choices'] = c['choices']
        if c.get('outcome'):
            out['outcome'] = c['outcome']
        if 'overview' in stats:
            out['overview'] = stats['overview']
        out['ambiguous'] = bool(self.prior and self.prior['ambiguous'])
        if c['query'].language=='en':
            out['englishVersion']=1
        if preview and review and provider != 'off':
            try:
                self.plan = self.engine.prepare(c['query'].original, reviewed, provider=provider,
                    model=c['profile']['model'], cloud_enabled=c['demo'] or c['sharing'],
                    controls=controls(provider,c['profile']))
            except InvalidReview:
                c['reviewed'] = 0
                return self.show(replace(result, warning='Review unavailable. Try a narrower scope.'))
            p = self.plan
            c['elapsed'] = elapsed
            out.update(ticket=p.nonce, preview=p.payload.decode(), endpoint=p.endpoint,
                       review=[line(r) for r in review], model=p.model, provider=p.provider, question=c['query'].original)
        out['reply'] = replies.from_hybrid(
            context=c, answer=answer, hits=result.hits, decision=decision,
            duration=duration, review_ticket=out.get('ticket'),
            note=c.get('note', ''), saved=bool(c['bounds'].get('first')))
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
            c['projected'] = hits
            c['excluded'] = True
            c['stats']['eligible'] -= 1
            review = replace(result,hits=hits)
            return self.show(c['local'],preview=True,reviewed=review)
        require(self.fresh())
        registry = getattr(self.service, 'registry', None)
        if registry and not c['demo']:
            for r in result.hits:
                require(registry(*c['stats']['origins'][r.ref]) == 'titles')
        config = c['scope'][-1]
        try:
            reserve(config['daily_request_limit'])
        except (ValueError, OSError):
            self.show(replace(c['local'], warning='Daily limit or counter unavailable. No send.'))
            return
        # Confined to this service instance. Consume before dispatch so that
        # failed or cancelled checks cannot leave a positive entry behind.
        cached, self.catalogue = self.catalogue, None
        def answered(value):
            c['metrics'] = value.get('metrics', {})
            if plan.provider == 'nvidia' and not c['demo'] and value.get('sent'):
                self.catalogue = value.get('catalogue')
            c['sent'] = (len(result.hits) if value['sent'] else 0) if 'sent' in value else 'unknown'
            aliases = {f'e{i}':r for i,r in enumerate(result.hits,1)}
            try:
                require(value.get('source') == plan.provider)
                decision = validate(value.get('decision'), aliases)
                if isinstance(decision,Narration) and not decision.evidence:
                    c['outcome'] = 'abstained'
                    return self.show(replace(c['local'],warning='Model abstained. Showing local evidence.'))
                c['outcome'] = 'valid'
            except (TypeError,ValueError,KeyError):
                c['outcome'] = value.get('outcome') if value.get('outcome') in replies.VALID_OUTCOMES else 'unverified'
                warning = value.get('warning', value.get('status'))
                if warning not in ('Rate limited', 'Key rejected', 'Access denied', 'Credits required',
                                   'Model missing from catalogue', 'Endpoint or model unavailable','Provider timed out',
                                   'Explanation lacked support in the cited titles. Showing local evidence.',
                                   'Response format or safety check failed. Showing local evidence.',
                                   'Provider unavailable. Showing local evidence.',
                                   'verification blocked: disable Ollama Cloud on the server (OLLAMA_NO_CLOUD=1)',
                                   'verification blocked: this Ollama server cannot confirm local-only mode'):
                    warning = 'No verified model answer. Showing local matches.'
                return self.show(replace(c['local'],warning=' '.join([c['local'].warning,warning])))
            cited = [k for k in aliases if k in decision.evidence]
            c['citations'] = {key:i for i,key in enumerate(cited,1)}
            hits = tuple(aliases[k] for k in cited)
            if not hits:
                c['outcome'] = 'abstained'
                return self.show(replace(c['local'], warning='Not enough model evidence. Showing local matches.'),
                                 decision=decision)
            self.show(replace(c['local'],hits=hits), decision=decision)
        c['sending'] = True
        self.run(dict(action='confirm', deadline=c['deadline'], provider=plan.provider,
                      catalogue=cached if plan.provider=='nvidia' and not c['demo'] else None,
                      question=c['query'].original, profile=c['profile'], config=config, payload=plan.payload.decode(),
                      cloud=c['demo'] or c['sharing'], retrieval=result.retrieval,
                      rows=[asdict(r) for r in result.hits]), answered)
