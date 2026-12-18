"""Local matching view. Display and review always use the original labels."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import log
import re
import unicodedata

DELIMITER = re.compile(r'\s+[-–—|·]\s+')
SEARCH = re.compile(r'(?:([\w.]+) )?search(?: results)?', re.I)


def content(label, app='', browser=False):
    parts = DELIMITER.split(label)
    end = len(label)
    if len(parts) > 1 and parts[-1].casefold() == app.casefold():
        parts.pop()
        end = list(DELIMITER.finditer(label))[-1].start()
    decoration = SEARCH.fullmatch(parts[-1]) if browser and len(parts) > 1 else None
    search = bool(decoration and (not decoration[1] or
                  decoration[1].casefold() in app.casefold().split()))
    if search:
        end = list(DELIMITER.finditer(label))[len(parts)-2].start()
    return label[:end] or label, search


def phrases(row):
    if row.kind == 'app':
        return {}
    text = row.content or row.label
    # Keep Unicode combining marks in the displayed phrase.
    mask = ''.join('x' if unicodedata.category(c)[0] in 'LMN' else ' ' for c in text)
    tokens = list(re.finditer('x+',mask))
    result = {}
    for i, token in enumerate(tokens):
        for last in tokens[i:i+5]:
            original = text[token.start():last.end()]
            key = original.casefold()
            if len(key) >= 3 and any(c.isalpha() for c in key):
                result.setdefault(key, original)
    return result


def compatible(rows):
    return (len({r.segment for r in rows}) == 1 and
            len({r.group for r in rows if r.group}) <= 1 and
            not any(set(r.separate).intersection(x.ref for x in rows) for r in rows))


def shared(rows, query, corpus, source=None):
    """Best common phrase in reading order. Metadata and time cannot prove a topic."""
    if len(rows) < 2 or not compatible(rows):
        return ''
    candidates = phrases(source or rows[-1])
    for r in rows:
        other = phrases(r)
        candidates = {k:v for k,v in candidates.items() if k in other}
    if not candidates:
        return ''
    labels = {(r.content or r.label).casefold() for r in corpus if r.kind != 'app'}
    counts = Counter(w for label in labels for w in set(label.split()))
    def score(key):
        tokens = key.split()
        return (sum(w in query for w in tokens),
                sum(1 + log((1+len(labels))/(1+counts[w])) for w in tokens))
    # Single generic words in unrelated titles are weak evidence.
    viable = [k for k in candidates if len(k.split()) > 1 or
              (k in query and len(labels) >= 3 and counts[k] <= len(labels)*.6) or
              all((r.content or r.label).casefold() == k for r in rows)]
    return candidates[max(viable, key=score)] if viable else ''


def clusters(rows, query):
    """Short inverted index, one entry per distinct content phrase and visit."""
    index = defaultdict(list)
    for i,r in enumerate(rows):
        for key in phrases(r):
            if ' ' in key or key in query or key == (r.content or r.label).casefold():
                index[key].append(i)
    groups = {}
    for ids in index.values():
        if len(ids) < 2:
            continue
        seed = rows[ids[0]]
        if not any(rows[i].label.casefold() != seed.label.casefold() for i in ids):
            continue
        chosen = [ids[0]]
        for i in ids[1:]:
            if compatible([rows[j] for j in chosen+[i]]):
                chosen.append(i)
            if len(chosen) == 4:
                break
        if len(chosen) > 1:
            groups[tuple(chosen)] = None
    ranked = []
    for ids in groups:
        group = [rows[i] for i in ids]
        topic = shared(group[::-1], query, rows)
        if topic:
            rank = (len(set(topic.casefold().split()) & query), any(r.group for r in group),
                    any(r.marked for r in group), len(ids))
            ranked.append((rank, ids))
    return sorted(ranked, key=lambda pair:pair[0], reverse=True)


@dataclass(frozen=True)
class Decision:
    relation: str
    evidence: tuple
    topic_source: str | None
    next_step: str


def validate(data, aliases):
    if type(data) is not dict or set(data) != {'relation','evidence','topic_source','next_step'}:
        raise ValueError
    refs, topic = data['evidence'], data['topic_source']
    relation, step = data['relation'], data['next_step']
    if (relation not in ('same_topic','unrelated','unclear') or
            step not in ('review_last','ask_clarification','none') or
            type(refs) is not list or len(refs) > min(4,len(aliases)) or
            any(type(k) is not str or k not in aliases for k in refs) or
            len(set(refs)) != len(refs) or (topic is not None and topic not in refs)):
        raise ValueError
    if not refs and (relation != 'unclear' or step != 'none'):
        raise ValueError
    if relation == 'same_topic':
        if topic is None or not shared([aliases[k] for k in refs], set(), aliases.values()):
            raise ValueError
    elif topic is not None or (relation == 'unrelated' and len(refs) < 2):
        raise ValueError
    return Decision(relation, tuple(refs), topic, step)
