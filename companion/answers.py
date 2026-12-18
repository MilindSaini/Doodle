"""Bounded, local Ask Doodle routing and fact rendering. No model or desktop I/O."""
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
import re
from doodle_hybrid.engine import terms, clean, MAX_ROWS
from doodle_hybrid.topics import shared


def route(question):
    q = ' '.join(question.casefold().strip(' ?!.').split())
    if re.search(r'\b(kal|shaam|yesterday evening|last night)\b|कल|शाम', q):
        return 'clarify'
    if re.match(r'how (long|much time)\b|daily total|total time', q):
        return 'duration'
    if q.startswith('when '):
        return 'when'
    if 'before ' in q or 'previous' in q or q == 'before':
        return 'previous'
    if re.search(r'\b(continue|resume)\b', q):
        return 'continue'
    if 'marked' in q or q == 'what did i mark':
        return 'mark'
    if re.search(r'\b(browser|app|application)\b', q) and re.search(r'\b(which|active|what|last)\b', q):
        return 'app'
    if q in ('where was i','what was i doing','last place','last activity') or (
            'last' in q.split() and re.search(r'\b(tab|window|see|view|active|opened)\b', q)):
        return 'last'
    return 'search'


# Question grammar, independent of professions, topics and application names.
FILLER = set('what which was were my i am did doing do me a an the in on at for of and about '
             'learning studying reading viewing exploring researching working watching earlier '
             'recent recently today yesterday this morning afternoon evening when see viewed open opened '
             'how much long time spend spent on active daily total foreground work show summarize '
             'activity activities compare to with look looking do using use used read visit visited'.split())


def keywords(q):
    return terms(q) - FILLER


def broad(q):
    return not keywords(q) and bool(terms(q) & {'what','summarize','activity','activities','show'})


def within(at, q, today):
    dt = datetime.fromtimestamp(at)
    if 'today' in q and dt.date() != today:
        return False
    if 'yesterday' in q and dt.date() != today - timedelta(days=1):
        return False
    return not (('morning' in q and dt.hour >= 12) or ('afternoon' in q and not 12 <= dt.hour < 18)
                or ('evening' in q and dt.hour < 18))


def select(stream, action, question, today, saved):
    """Stream permitted (row, Evidence) pairs. Only a bounded shortlist leaves the writer."""
    q = terms(question)
    topic = keywords(question)
    anchor = re.split(r'\bbefore\s+', question.casefold())[-1] if 'before' in q else ''
    anchor = re.sub(r'^(?:i )?(?:returned|went back|switched|opened|saw)(?: to)? ', '', anchor).strip(' ?.')
    previous = None
    first = None
    last = None
    count = 0
    pool, buckets, matches = [], {}, []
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
        if action == 'duration':
            # Saved spans arrive in ascending start order. Between two starts only
            # the furthest foreground and unavailable ends affect the union.
            if raw['activity'] != 'foreground':
                blocked_end = raw['end_s']
            elif topic and not topic <= terms(r.content or r.label) | terms(raw['app']):
                continue
            else:
                blocked_end = 0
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
                if r.segment != newer.segment or (saved and raw['end_s'] != newer.at):
                    break
                if identity and identity == raw.get('identity') and r.label == newer.label:
                    continue
                return [r], None
            if not anchor or anchor == 'that' or anchor in (
                    r.content.casefold(),r.label.casefold(),raw['app'].casefold()):
                previous = (r,raw.get('identity'))
            continue
        if action == 'last' and 'tab' in q and r.kind != 'tab' and (
                r.kind not in ('window','selection') or not raw.get('browser')):
            continue
        if action == 'app' and 'browser' in q and not raw.get('browser'):
            continue
        if action == 'when':
            if topic <= terms(r.content or r.label) | terms(raw['app']):
                first = r
                last = last or r
            continue
        if action == 'continue':
            last = last or r
            if not r.marked:
                continue
            return [r], clean(raw.get('next_step'), 200)
        if action in ('last','mark','object','app'):
            return [r], None
        # Keep recent records, time-stratified representatives and query matches.
        count += 1
        if len(pool) < MAX_ROWS:
            pool.append(r)
        hour = r.at//3600
        buckets.setdefault(hour, r)
        score = len(topic & terms(r.content or r.label))
        if score or r.goal_match or r.marked:
            matches.append(((r.goal_match, score, r.marked, r.at),r))
            if len(matches) > MAX_ROWS:
                matches.sort(key=lambda x:x[0], reverse=True)
                del matches[64:]
    if action == 'duration':
        return int(seconds + max(0,active-max(cursor,blocked))), oldest
    if action == 'when':
        return ([first,last] if first != last else [last] if last else []), None
    if action == 'continue':
        return ([last] if last else []), ''
    matches.sort(key=lambda x:x[0], reverse=True)
    priority = [r for _,r in matches]
    hours = list(buckets.values())
    sampled = hours[::max(1,len(hours)//24)] + hours[-1:]
    candidates = priority[:48] + sampled + pool[:12] + priority + pool
    distinct = {r.ref:r for r in candidates}
    if count <= MAX_ROWS:
        return pool, None
    return sorted(list(distinct.values())[:MAX_ROWS], key=lambda r:-r.at), 'sample'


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
                     explanation={'previous':'Previous permitted focus within the same observed sequence.',
                                  'mark':'You marked this observation.',
                                  'object':'Your selected observation.'}.get(action,'Latest matching observation in this scope.'))
    if action == 'when':
        return reply('Matching observations · ' + ', '.join(stamp(r) for r in rows),
                     explanation='First and last matches in this scope. Time between them may include gaps.')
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
