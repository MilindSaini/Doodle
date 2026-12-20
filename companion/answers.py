"""Bounded, local Ask Doodle routing and fact rendering. No model or desktop I/O."""
from dataclasses import dataclass, replace
from hashlib import sha256
from collections import deque
from datetime import datetime, timedelta
import re
from doodle_hybrid.engine import terms, clean, MAX_ROWS, matching_terms
from doodle_hybrid.topics import shared


def canonical_question(question):
    """Recognize common time questions locally. Never rewrite a hosted question."""
    q = ' '.join(question.casefold().strip(' ?!.।').split())
    if re.search(r'\bkal\b|कल', q):
        return question
    for pattern, template in (
            (r'(?:maine |mene )?(.+?) (?:ko )?(?:pehli|pahli) baar kab dekha(?: tha)?', 'when did i first see {}'),
            (r'(?:maine |mene )?(.+?) (?:par|pe) kitna (?:samay|time|waqt)(?: bitaya| laga| spend kiya)?', 'how long on {}'),
            (r'(?:मैंने )?(.+?) (?:को )?पहली बार कब देखा(?: था)?', 'when did i first see {}'),
            (r'(?:मैंने )?(.+?) पर कितना (?:समय|वक्त|टाइम)(?: बिताया| लगा)?', 'how long on {}')):
        m = re.fullmatch(pattern, q)
        if m:
            subject = m[1]
            return template.format('it' if subject in {'ye','ise','isse','is','us','इसे','यह','इस','उस'} else subject)
    return question


QUOTED = re.compile(r"""["“‘']([^"”’']+)["”’']""")
RELATIONS = {'which activities might be related','what connects these activities',
             'what goes together','which activities are related','what activities are related'}


@dataclass(frozen=True)
class Query:
    original: str
    text: str
    intent: str
    topic: frozenset
    literal: str
    referent: bool
    periods: tuple
    first: str | None
    last: str | None
    goal: str | None
    words: frozenset

    @property
    def broad(self):
        return not self.topic and bool(self.words & BROAD)

    @property
    def identity(self):
        # Compare named follow-ups without retaining question text.
        return sha256(repr((sorted(self.topic),self.literal,self.periods)).encode()).digest()


def plan(question, action, data):
    text = canonical_question(question) if action in ('search','compare') else question
    intent = route(text) if action == 'search' else action
    if action == 'compare' and route(text) == 'summary':
        intent = 'summary'
    quoted = QUOTED.search(text)
    words = terms(QUOTED.sub('',text))
    return Query(question,text,intent,frozenset(keywords(text)),quoted[1].casefold() if quoted else '',
                 bool(words & {'it','them','that','this','those'}),
                 tuple(sorted(words & {'morning','evening','afternoon'})),
                 data.get('first'),data.get('last'),data.get('goal'),frozenset(words))


def route(question):
    q = ' '.join(question.casefold().strip(' ?!.').split())
    q = QUOTED.sub('subject',q)
    if q in RELATIONS:
        return 'relationship'
    if re.search(r'\b(kal|shaam|yesterday evening|last night)\b|कल|शाम', q):
        return 'clarify'
    if re.match(r'how (long|much time)\b|daily total|total time|time spent|foreground time', q):
        return 'duration'
    if q.startswith(('when ', 'what time ', 'at what time ')) or 'first seen' in q or 'last seen' in q:
        return 'when'
    if re.search(r'\b(?:before|previous)\b', q):
        return 'previous'
    if re.search(r'\b(continue|resume)\b', q):
        return 'continue'
    if 'marked' in q or q == 'what did i mark':
        return 'mark'
    if re.search(r'\b(browser|app|application)\b', q) and re.search(r'\b(which|active|what|last)\b', q):
        return 'app'
    if q in ('last','where was i','what was i doing','last place','last activity') or (
            'last' in q.split() and re.search(r'\b(tab|window|see|view|active|opened)\b', q)):
        return 'last'
    if re.search(r'\b(summarize|summarise|summary|overview)\b', q):
        return 'summary'
    return 'search'


# Question grammar, independent of professions, topics and application names.
FILLER = set('what which was were my i am did doing do me a an the in on at for of and about '
             'learning studying reading viewing exploring researching working watching earlier '
             'recent recently today yesterday this morning afternoon evening when see viewed open opened '
             'how much long time spend spent both on active daily total foreground work show summarize '
             'activity activities compare to with look looking do using use used read visit visited'.split())


def keywords(q):
    quoted = QUOTED.search(q)
    if quoted:
        return terms(quoted[1])
    if ' '.join(q.casefold().strip(' ?!.').split()) in RELATIONS:
        return set()
    return terms(q) - FILLER - {'saw','encounter','find','found','first','seen','last','it','that','them','summarise','summary',
                                'overview','related','windows','comparing','two','please','during',
                                'connects','these','those','between','connection','might','suggest'}


def topic_overlap(topic, row, app=''):
    """Count named terms, with conservative singular/plural matching for direct queries."""
    actual = terms(row.content or row.label) | terms(app)
    if not topic or topic <= actual:
        return topic
    available = matching_terms(actual)
    return {w for w in topic if matching_terms((w,)) <= available}


def remember_match(stats, row):
    # Both newest-first searches and oldest-first interval scans use this.
    # Keep the earliest reference even if it falls outside the bounded set.
    matching = stats.setdefault('matching', {})
    if len(matching) < MAX_ROWS:
        matching[row.ref] = row.at
    else:
        stats['truncated_refs'] = True
    if 'earliest' not in stats or row.at < stats['earliest'][1]:
        stats['earliest'] = row.ref, row.at


BROAD = {'which','what','summarize','summarise','summary','overview','activity','activities','show'}


def broad(q):
    return not keywords(q) and bool(terms(q) & BROAD)


def within(at, q, today):
    dt = datetime.fromtimestamp(at)
    if 'today' in q and dt.date() != today:
        return False
    if 'yesterday' in q and dt.date() != today - timedelta(days=1):
        return False
    return not (('morning' in q and dt.hour >= 12) or ('afternoon' in q and not 12 <= dt.hour < 18)
                or ('evening' in q and dt.hour < 18))


class Shortlist:
    """Bounded selection per projection. Visit the entire scope before ranking."""
    def __init__(self, topic):
        self.topic = matching_terms(topic)
        self.count = 0
        self.pool, self.buckets, self.matches = deque(maxlen=MAX_ROWS), {}, []
        self.near = deque(maxlen=24)
        self.previous = None

    def add(self, row):
        self.count += 1
        self.pool.appendleft(row)
        if self.previous and (row.direct or self.previous.direct):
            self.near.extend((self.previous,row))
        self.previous = row
        self.buckets.setdefault(row.at//3600, row)
        score = len(self.topic & matching_terms(terms(row.content or row.label))) if self.topic else 0
        if score or row.goal_match or row.marked:
            self.matches.append(((row.goal_match, score, row.marked, row.at),row))
            if len(self.matches) > MAX_ROWS:
                self.matches.sort(key=lambda x:x[0], reverse=True)
                del self.matches[64:]

    def finish(self):
        if self.count <= MAX_ROWS:
            return list(self.pool)
        priority = [r for _,r in sorted(self.matches, key=lambda x:x[0], reverse=True)]
        hours = list(self.buckets.values())
        sampled = hours[::max(1,len(hours)//24)] + hours[-1:]
        candidates = priority[:40] + list(self.near) + sampled + list(self.pool)[:12] + priority + list(self.pool)
        distinct = {r.ref:r for r in candidates}
        return sorted(list(distinct.values())[:MAX_ROWS], key=lambda r:-r.at)


def select(stream, action, plan, today, saved, stats):
    """Direct lookups and interval arithmetic never enter the model path."""
    question, q, topic = plan.text, plan.words, plan.topic
    anchor = re.split(r'\bbefore\s+', question.casefold())[-1] if 'before' in q else ''
    anchor = re.sub(r'^(?:i )?(?:returned|went back|switched|opened|saw)(?: to)? ', '', anchor).strip(' ?.')
    anchor = re.split(r'[,?]|\s+and (?:why|what|explain|interpret)\b',anchor)[0]
    anchor = re.sub(r' (?:today|yesterday|this morning|this afternoon|this evening)$','',anchor)
    anchor = re.sub(r'^(?:the|a|an) ', '', anchor).strip()
    if plan.literal:
        anchor = plan.literal
    previous = None
    partial = partial_last = None
    best = 0
    first = None
    last = None
    seconds = active = blocked = cursor = 0
    oldest = None
    for raw,r in stream:
        if action == 'duration' and saved and q & {'morning','afternoon','evening'}:
            # History already splits at local midnight. Clip spans crossing a sub-day boundary.
            dt = datetime.fromtimestamp(r.at)
            start, stop = (0,12) if 'morning' in q else (12,18) if 'afternoon' in q else (18,24)
            midnight = dt.replace(hour=0, minute=0, second=0, microsecond=0)
            lo = max(r.at, int((midnight+timedelta(hours=start)).timestamp()))
            hi = min(raw['end_s'], int((midnight+timedelta(hours=stop)).timestamp()))
            if lo >= hi:
                continue
            raw['end_s'] = hi
            r = replace(r, at=lo)
        if not within(r.at, q, today):
            continue
        if raw['activity'] == 'foreground':
            stats['candidates'] += 1
            stats['sources'].add(r.kind)
        if action == 'duration':
            # Saved spans arrive in ascending start order. Between two starts only
            # the furthest foreground and unavailable ends affect the union.
            if raw['activity'] != 'foreground':
                blocked_end = raw['end_s']
            elif topic and topic_overlap(topic, r, raw['app']) != topic:
                continue
            else:
                blocked_end = 0
                if topic:
                    remember_match(stats, r)
                oldest = r.at if oldest is None else min(oldest, r.at)
            if not saved:
                seconds += raw['seconds']
                continue
            seconds += max(0, min(r.at,active) - max(cursor,blocked))
            cursor = r.at
            if blocked_end:
                blocked = max(blocked,blocked_end)
            else:
                active = max(active,raw['end_s'])
            continue
        if action == 'previous':
            if previous:
                newer, identity = previous
                if r.segment != newer.segment:
                    break
                if identity and identity == raw.get('identity') and r.label == newer.label:
                    continue
                gap = saved and raw['end_s'] < newer.at
                return [r], 'There was a gap before the next observation.' if gap else None
            pronoun = not plan.literal and anchor in ('it', 'that', 'this')
            if (pronoun and r.ref == stats.get('anchor')) or (
                    not pronoun and (not anchor or anchor in (
                    r.content.casefold(),r.label.casefold(),raw['app'].casefold()))):
                previous = (r,raw.get('identity'))
            continue
        if action == 'last' and 'tab' in q and r.kind != 'tab' and (
                r.kind not in ('window','selection') or not raw.get('browser')):
            continue
        if action == 'app' and 'browser' in q and not raw.get('browser'):
            continue
        if action == 'when':
            matched = topic_overlap(topic, r, raw['app'])
            if matched == topic:
                if topic:
                    remember_match(stats, r)
                first = r
                last = last or r
            elif (not last and len(matched)*2 >= len(topic) and len(matched) >= best
                  and any(len(w) >= 3 for w in matched)):
                # Never backdate an exact query to a merely related hit.
                if len(matched) > best:
                    best = len(matched)
                    partial_last = r
                partial = r
            continue
        if action == 'continue':
            last = last or r
            if not r.marked:
                continue
            return [r], clean(raw.get('next_step'), 200)
        if action in ('app','last'):
            target = topic - {'where','app','application','browser','tab','window','place','which'}
            if not target <= terms(raw['app']) | terms(r.content or r.label):
                continue
        if action in ('last','mark','object','app'):
            return [r], None
    if action == 'duration':
        return int(seconds + max(0,active-max(cursor,blocked))), oldest
    if action == 'when':
        if last is None and partial:
            return [partial_last if 'last' in q else partial], 'partial'
        if 'first' in q or 'last' in q:
            return ([first if 'first' in q else last] if last else []), None
        return ([first,last] if first != last else [last] if last else []), None
    if action == 'continue':
        return ([last] if last else []), ''
    return [], None


@dataclass(frozen=True)
class Answer:
    fact: str
    interpretation: str = ''
    suggestion: str = ''
    evidence: tuple = ()
    retrieval: str = 'Local history'
    reasoning: str = 'Local'
    fallback: str = ''
    latency_ms: int = 0
    explanation: str = ''


def stamp(r):
    return datetime.fromtimestamp(r.at).strftime('%b %d %H:%M')


def compose(rows, action, question, decision=None, note='', corpus=(), **details):
    def reply(fact, interpretation='', suggestion='', explanation=''):
        return Answer(fact, interpretation, suggestion, tuple(range(len(rows))),
                      explanation=explanation, **details)
    if not rows and action == 'previous':
        return reply('Which exact title did you mean? I found no earlier permitted visit for that anchor.')
    if not rows:
        return reply('I couldn’t find a permitted observation for that question.')
    last = rows[-1]
    title = last.content or last.label
    item = f'{last.kind} “{title}”'
    if action == 'continue':
        return reply(f'You marked {item}.' if last.marked else f'I last saw {item}.',
                     suggestion=f'Your next step · {note}' if note else 'Want to return to it?')
    if action in ('last','mark','previous','app','object'):
        return reply(f'I saw the {item} at {stamp(last)}.',
                     explanation={'previous':note or 'Previous permitted focus within the same observed sequence.',
                                  'mark':'You marked this observation.',
                                  'object':'Your selected observation.'}.get(action,'Latest matching observation in this scope.'))
    if action == 'when':
        if note == 'partial':
            return reply(f'Only a partial match · {stamp(last)} · {last.label}',
                         explanation='Some search terms were missing. This does not establish when you first saw the full topic.')
        if 'first' in terms(question):
            return reply(f'First seen in available history · {stamp(rows[0])} · {rows[0].label}',
                         explanation='Earliest matching observation in this scope. The actual start may have been earlier.')
        return reply('Matching observations · ' + ', '.join(stamp(r) for r in rows),
                     explanation='First and last matches in this scope. Time between them may include gaps.')
    if action == 'summary' and not decision:
        return reply(' · '.join(dict.fromkeys(r.content or r.label for r in rows)),
                     explanation='Representative foreground observations in time order.')
    step = decision.next_step if decision else None
    suggestion = {'review_last':'Want to revisit the last observation?',
                  'ask_clarification':'Which title did you mean?', 'none':''}.get(step,'')
    if decision and decision.relation != 'same_topic' and len(rows) > 1:
        return reply('I can’t establish a common topic from these observations.', suggestion=suggestion,
                     explanation='These matches don’t give me enough verified evidence to connect them.')
    source = None
    if decision and decision.topic_source:
        source = rows[sorted(decision.evidence).index(decision.topic_source)]
    topic = shared(rows, terms(question), corpus or rows, source)
    if topic:
        start = rows[0]
        first = 'search title' if start.search else start.kind
        end = 'search title' if last.search else last.kind
        return reply(f'I saw a {first} at {stamp(start)} and a {end} at {stamp(last)}.',
                     f'You may have been exploring “{topic}”.',
                     suggestion if decision else 'Want to revisit the last observation?',
                     f'The titles share “{topic}”. This doesn’t establish continuous activity.')
    if len(rows) > 1:
        return reply('I found several possibilities. Which did you mean?',
                     suggestion=' · '.join(dict.fromkeys('“'+(r.content or r.label)[:52]+'”' for r in rows)))
    return reply(f'I saw the {item} at {stamp(last)}.',
                 explanation='One matching observation. It doesn’t establish what you completed.',
                 suggestion=suggestion if decision else 'Is that the one you meant?' if broad(question) else '')
