"""Bounded, local Ask Doodle routing and fact rendering. No model or desktop I/O."""
from dataclasses import dataclass, replace
from hashlib import sha256
from collections import deque
from datetime import datetime, timedelta
import re
from doodle_hybrid.engine import terms, clean, MAX_ROWS, matching_terms
from doodle_hybrid.topics import shared, document_title


def canonical_question(question):
    """Recognize common time questions locally. Never rewrite a hosted question."""
    q = ' '.join(question.casefold().strip(' ?!.।').split())
    if re.search(r'\bkal\b|कल', q):
        return question
    if QUOTED.search(q):
        return question
    words = terms(q)
    if 'aaj' in words and {'kya','kiya'} <= words:
        return 'summarize today'
    if {'zyada','time'} <= words:
        return 'most time'
    if 'संबंधित' in words:
        return 'which activities are related'
    if {'isse','pehle'} <= words:
        return 'before that'
    if re.fullmatch(r'(?:मैंने )?कितना समय(?: बिताया)?',q):
        return 'how long on it'
    for pattern, template in (
            (r'how much time (?:maine |mene )?(.+?) (?:mein|pe|par) spend kiya', 'how long on {}'),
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
def relation(q):
    words = terms(q)
    return bool(words & {'related','relate','connection','connections','connects','connect','together'}
                and words & {'these','those','them','activities','what','which'})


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
    language: str = 'unspecified'
    pair: tuple = ()
    exclusions: tuple = ()
    phrase: str = ''

    @property
    def broad(self):
        return not self.topic and (self.intent == 'relationship' or bool(self.words & BROAD))

    @property
    def identity(self):
        # Compare named follow-ups without retaining question text.
        topic = matching_terms(self.topic) if self.language == 'en' else self.topic
        return sha256(repr((sorted(topic),self.literal,self.periods,self.exclusions,self.language)).encode()).digest()


def plan(question, action, data):
    english = data.get('englishVersion') == 1
    text = question if english or action not in ('search','compare') else canonical_question(question)
    exclusions = ()
    if english:
        # Mask quoted ranges without changing offsets in the original text.
        plain = QUOTED.sub(lambda m: '_' * len(m[0]), text)
        negative = re.search(r'\s+(?:excluding|except|without|not)\s+', plain, re.I)
        if negative:
            term = text[negative.end():].strip(' ?!.“”"').casefold()
            exclusions = (term,) if term else ()
            text = text[:negative.start()]

    intent = route(text,english) if action == 'search' else action
    if action == 'compare' and route(text,english) == 'summary':
        intent = 'summary'
    quoted = QUOTED.search(text)
    words = terms(QUOTED.sub('',text))
    language = 'en' if english else ('hi' if re.search('[अ-ॿ]',question) else 'hi-Latn'
                if terms(question) & {'maine','mene','kitna','aaj','kal','pehli','kiya'} else 'unspecified')
    pair = data.get('pair',[])
    if type(pair) is not list or (pair and (intent!='relationship' or len(pair)!=2)):
        raise ValueError
    topic = keywords(text)
    if intent == 'interruptions':
        topic -= {'interrupted','interrupt','interruptions','unrelated','research','task'}
    if intent == 'compare_days':
        words -= {'today','yesterday'}
        topic = set()
    if not quoted and intent in ('after','apps','recent_member','main','overview','largest'):
        topic = set()
    phrase=''
    if intent == 'summary' and 'session' in words and not quoted:
        topic -= {'current', 'this', 'session'}
    if english:
        if intent=='relationship' and 'two' in words and not pair:
            intent='choose_pair'
        if intent=='summary' and (topic=={'day'} or 'day' in words or 'my day' in text.casefold()):
            topic-={'day'}
            if not data.get('first') and 'yesterday' not in words and 'session' not in words:
                words.add('today')
        if intent=='summary' and 'session' in words and not data.get('first'):
            words.discard('today')
            words.discard('yesterday')
        if intent=='continue':
            topic-={'should','continue','resume'}
        if intent=='search' and not topic and not words & BROAD and not quoted:
            intent='rephrase'
        if not quoted and words & {'comparing','researching','working','doing'}:
            topic.discard('while')
        def matching_word(word):
            if word.isascii() and word.isalpha() and word.casefold().endswith('s'):
                return next(iter(matching_terms([word.casefold()])))
            return word
        phrase=' '.join(matching_word(w) for w in text.strip(' ?!').split() if terms(w)&topic)
    return Query(question,text,intent,frozenset(topic),quoted[1].casefold() if quoted else '',
                 bool(words & {'it','them','that','this','those'}),
                 tuple(sorted(words & {'morning','evening','afternoon'})),
                 data.get('first'),data.get('last'),data.get('goal'),frozenset(words),language,tuple(pair),exclusions,phrase)


def route(question, english=False):
    q = ' '.join(question.casefold().strip(' ?!.').split())
    q = QUOTED.sub('subject',q)
    words = terms(q)
    if 'compare' in words and ({'today','yesterday'} <= words or 'days' in words):
        return 'compare_days'
    if words & {'interrupted','interruptions','unrelated','interrupt'}:
        return 'interruptions'
    if relation(q):
        if 'last' in words and 'related' in words:
            return 'recent_member'
        return 'relationship'
    if {'last','related'} <= words:
        return 'recent_member'
    if 'after' in words and words & {'that','it','this','them'}:
        return 'after'
    if words & {'applications','apps'} and words & {'use','used'}:
        return 'apps'
    if words & {'finish','finished','complete','completed','purchase','buy','submit','send'} and 'did' in words:
        return 'unobservable'
    if words & {'inside','contents','written'} and words & {'what','which'}:
        return 'contents'
    if re.search(r'\bwhat (?:did|does) .+ say\b|\bwhat(?:\'s| is) in (?:it|that|this|there)\b|\bwhat is (?:this|that) (?:document|file|page) about\b|\bread (?:it|that|this|the text|the page)\b', q):
        return 'contents'
    if words & {'most','longest'} and words & {'time','spend','spent','longest'}:
        return 'largest'
    if words & {'main','primary','dominant'} and words & {'activity','task','focus','work'}:
        return 'main'
    if re.fullmatch(r"what am i (?:doing|working on)(?: right now| now)?|what(?: is|'s) my (?:current )?context", q):
        return 'current'
    if re.search(r'\bwhat am i (?:looking at|viewing|on)\b', q):
        return 'current'
    if re.search(r'\bwhat (?:have i been|was i just) doing\b', q):
        return 'summary'
    if 'latest' in words or ('last' in words and 'where' in words):
        return 'last'
    if 'where' in words and words & {'leave','left'}:
        return 'last'
    if not english and re.search(r'\b(kal|shaam|yesterday evening|last night)\b|कल|शाम', q):
        return 'clarify'
    if re.match(r'how (long|much time)\b|daily total|total time|time spent|foreground time', q):
        return 'duration'
    if q.startswith(('when ', 'what time ', 'at what time ')) or 'first seen' in q or 'last seen' in q:
        return 'when'
    if re.search(r'\b(?:before|previous)\b', q):
        return 'previous'
    if re.search(r'\b(continue|resume)\b|\b(?:going to|wanted to|need to|supposed to) check\b|\b(?:leave|left) unfinished\b', q) or (
            'next step' in q and not words & {'summarize','summarise','summary','overview'}):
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
    if words & {'today','yesterday','morning','evening','afternoon'} and 'about' not in words and not keywords(q):
        return 'overview'
    return 'search'


# Question grammar, independent of professions, topics and application names.
FILLER = set('what which was were my i am did doing do me a an the in on at for of and about '
             'learning studying reading viewing exploring researching working watching earlier '
             'recent recently today yesterday this morning afternoon evening when see viewed open opened '
             'how much long time spend spent both on active daily total foreground work show summarize '
             'activity activities compare to with look looking do using use used read visit visited '
             'went into go going make making been just have has had get got'.split())


def keywords(q):
    quoted = QUOTED.search(q)
    if quoted:
        return terms(quoted[1])
    if relation(q):
        return set()
    words = terms(q)
    if 'research' in words and (words - FILLER - {'research','where','leave','suggest','next','step'}
                                or 'summarize' in words):
        words -= {'research'}
    if 'leave' in words or 'left' in words:
        words -= {'where','leave','left','off'}
    if 'explain' in words:
        words -= {'explain','simple','english','plain','language'}
    if 'summarize' in words and 'suggest' in words:
        words -= {'next','step'}
    if 'trying' in words:
        words -= {'trying','been','have','achieve'}
    if (re.search(r'\b(?:going to|wanted to|need to|supposed to) check\b', q.casefold()) or
            ('next step' in q.casefold() and not words & {'summarize','summarise','summary','overview'})):
        words -= {'going','wanted','want','need','supposed','check','next','step','note'}
    # A command at the start can also be a noun inside a subject phrase.
    filler = FILLER
    if 'show' in words and re.search(r'\b(?:on|into|about|for|at)\s+[^?!.]*\bshow\b', q, re.I):
        filler = FILLER - {'show'}
    return words - filler - {'latest','where','are','be','preparing','planning','practicing','subject'} - {'saw','encounter','find','found','first','seen','last','it','that','them','summarise','summary',
                                'overview','related','windows','comparing','two','please','during',
                                'connects','these','those','between','connection','might','suggest'}


def topic_overlap(topic, row, app=''):
    """Count named terms, with conservative singular/plural matching for direct queries."""
    actual = terms(row.content or row.label) | terms(app)
    if row.kind=='window' and row.content and row.content!=row.label:
        filename = document_title(row.label,app,keep_extension=True)
        if document_title(filename)==row.content:
            actual |= terms(filename)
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

    def retained_refs(self):
        return ({r.ref for r in self.pool} | {r.ref for r in self.near} |
                {r.ref for r in self.buckets.values()} | {r.ref for _,r in self.matches})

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
    predecessor = None
    candidates = []
    partial = partial_last = None
    best = 0
    first = None
    last = None
    marked_recall = None
    marked_note = ''
    prefer_mark = action == 'last' and 'where' in q and bool(q & {'was', 'leave', 'left'}) and 'latest' not in q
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
        if action == 'after':
            if r.ref == stats.get('anchor'):
                if previous and previous.segment == r.segment and (not saved or raw['end_s'] >= previous.at):
                    return [previous], None
                break
            previous = r
            continue
        if action == 'previous':
            if previous:
                newer, identity = previous
                if r.segment != newer.segment:
                    break
                if identity and identity == raw.get('identity') and r.label == newer.label:
                    continue
                gap = saved and raw['end_s'] < newer.at
                found = ([r], 'There was a gap before the next observation.' if gap else None)
                if plan.language!='en' or pronoun or not anchor:
                    return found
                predecessor=found
                previous=None
            pronoun = not plan.literal and anchor in ('it', 'that', 'this')
            names = {r.content.casefold(),r.label.casefold(),raw['app'].casefold()}
            if plan.language=='en' and r.model:
                names.add(document_title(r.label,raw['app'],keep_extension=True).casefold())
            partial_anchor = (not pronoun and anchor and len(anchor) >= 3 and
                              any(anchor in n for n in (r.content.casefold(), r.label.casefold())))
            if (pronoun and r.ref == stats.get('anchor')) or (
                    not pronoun and (not anchor or anchor in names or partial_anchor)):
                if predecessor:
                    return [], 'Repeated target. Choose a narrower time range.'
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
            if len(candidates) < MAX_ROWS:
                candidates.append(replace(r,seconds=raw['end_s']-r.at if saved else raw['seconds']))
            last = last or r
            if not r.marked:
                continue
            return [r], clean(raw.get('next_step'), 200)
        if action in ('app','last'):
            target = topic - {'where','app','application','browser','tab','window','place','which'}
            if not target <= terms(raw['app']) | terms(r.content or r.label):
                continue
        if action in ('last','mark','object','app','current'):
            if prefer_mark:
                if last is None:
                    last = r
                if r.marked and marked_recall is None:
                    marked_recall = r
                    marked_note = clean(raw.get('next_step'), 200)
                continue
            return [r], None
    if prefer_mark:
        if marked_recall is not None:
            return [marked_recall], marked_note
        return ([last] if last else []), None
    if action == 'previous' and predecessor:
        return predecessor
    if action == 'duration':
        return round(round(seconds + max(0,active-max(cursor,blocked)),3)), oldest
    if action == 'when':
        if last is None and partial:
            return [partial_last if 'last' in q else partial], 'partial'
        if 'first' in q or 'last' in q:
            return ([first if 'first' in q else last] if last else []), None
        return ([first,last] if first != last else [last] if last else []), None
    if action == 'continue':
        from .intelligence import leading
        current = next((r for r in candidates if r.group and r.group == stats.get('active_goal')),None)
        supported = leading(candidates)
        target = current or (supported[-1] if supported else None)
        return ([target] if target else []), ''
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
    if not rows and action == 'continue':
        return reply('Which activity would you like to resume? Mark it or name a goal.')
    if not rows and action == 'after':
        return reply('Which observation did you mean? I found no continuous next visit.')
    if not rows and action == 'previous':
        return reply(note or 'Which exact title did you mean? I found no earlier permitted visit for that anchor.')
    if not rows:
        return reply('I couldn’t find a permitted observation for that question.')
    last = rows[-1]
    title = last.content or last.label
    item = f'{last.kind} “{title}”'
    if action == 'continue':
        return reply(f'You marked {item}.' if last.marked else f'Possible return point · {item}.',
                     suggestion=f'Your next step · {note}' if note else 'Want to return to it?')
    if action in ('last','mark','previous','after','app','object'):
        return reply(f'I saw the {item} at {stamp(last)}.',
                     explanation={'after':'Next permitted focus in this sequence.', 'previous':note or 'Previous permitted focus within the same observed sequence.',
                                  'mark':'You marked this observation.',
                                  'object':'Your selected observation.'}.get(action,'Latest matching observation in this scope.'))
    if action == 'when':
        if terms(question) & {'leave','left'}:
            return reply(f'Last matching observation · {stamp(last)} · {last.label}')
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
