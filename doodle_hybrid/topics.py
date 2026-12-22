"""Local matching view. Display and review always use the original labels."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import log
import re
import unicodedata

DELIMITER = re.compile(r'\s+[-–—|·]\s+')
SEARCH = re.compile(r'(?:([\w.]+) )?search(?: results)?', re.I)
DOCUMENT = re.compile(r'(?<=\S)\.(?:txt|rtf|od[tsp]|docx?|xlsx?|pptx?|pdf|md|csv)$', re.I)


def masked_document_name(text, app):
    """Recover only a plain basename from 'filename [link] - app'."""
    name, marker, frame = text.partition(' [link]')
    if not marker or not DOCUMENT.search(name):
        return None
    separator = DELIMITER.match(frame)
    if not separator or frame[separator.end():].casefold() != app.casefold():
        return None
    # Never join fragments on opposite sides of a redaction. Reject hidden
    # files, additional markers, URI schemes and ambiguous punctuation.
    if not re.fullmatch(r"[\w][\w .()'’+&,-]*", name):
        return None
    return name


def document_title(text, app='', *, keep_extension=False):
    """Local retrieval copy. Only strip editor chrome on recognizable filenames."""
    name = text.strip()
    suffix = list(DELIMITER.finditer(name))
    if suffix:
        last = suffix[-1]
        app_words = app.casefold().split()
        tail = name[last.end():].casefold()
        # Desktop entries sometimes include a version absent from the frame.
        unversioned = ' '.join(w for w in app_words if not re.fullmatch(r'v?\d+(?:\.\d+)+', w))
        if app_words and (tail in (app.casefold(), app_words[-1], unversioned)
                          or tail.endswith(' '+app.casefold())):
            name = name[:last.start()]
    name = name.strip('*• ').strip()
    name = re.sub(r'\s+(?:\[read[- ]only\]|\(read[- ]only\))$', '', name, flags=re.I)
    ext = DOCUMENT.search(name)
    if not ext:
        return text
    return name if keep_extension else name[:ext.start()]


def content(label, app='', browser=False):
    parts = DELIMITER.split(label)
    end = len(label)
    if len(parts) > 1 and parts[-1].casefold() == app.casefold():
        parts.pop()
        end = list(DELIMITER.finditer(label))[-1].start()
    decoration = SEARCH.fullmatch(parts[-1]) if len(parts) > 1 else None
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
        # A search and the result it led to can share a normalized title.
        # Two file extensions on the same stem are not independent support.
        if not any(rows[i].search != seed.search or
                   (rows[i].content or rows[i].label).casefold() !=
                   (seed.content or seed.label).casefold() for i in ids):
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
    if type(data) is dict and 'interpretations' in data:
        return narration(data, aliases)
    # Compatibility with already deployed decision-only adapters.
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


@dataclass(frozen=True)
class Narration:
    interpretations: list
    suggestion: dict | None

    @property
    def evidence(self):
        lines = self.interpretations + ([self.suggestion] if self.suggestion else [])
        return tuple(dict.fromkeys(k for line in lines for k in line['evidence']))


# A deliberately small language for tentative prose. Every other content word
# must occur in the cited labels. The question itself is never factual support.
FRAME = set("""a an the of for in on to with and or about at from this that these those
    both your you i were are be was been have had may might could seem seems
    suggest suggests suggesting indicate indicates point points possible possibly
    likely perhaps appear appears related relate connected connection shared common
    topic theme interest interested exploring looking comparing researching
    across among regarding relating linked
    concern concerns concerning involve involves involving material subject area
    looks like there is between based information learning more
    focused focus titles title observations observation labels
    label page pages window windows tab tabs document documents activity activities
    revisit review return compare again consider""".split())
TENTATIVE = re.compile(r'\b(?:may|might|could|suggests?|seems?|appears?|indicates?|looks? like|possible|possibly|likely|perhaps)\b', re.I)
UNSAFE = re.compile(r'\b(?:e\d+|read|watch\w*|submit\w*|finish\w*|complet\w*|purchas\w*|'
                    r'buy|bought|paid|sold|ran|run|execut\w*|edit\w*|wrote|sent|download\w*|'
                    r'intend\w*|intention\w*|planned|decided|wanted|ordered|achieved|understood|learned|visited|opened|ignore|click|open|delete|install|send|'
                    r'password|command|script|https?|www|yesterday|today|tomorrow|minutes?|hours?)\b', re.I)


def noun_forms(word):
    """Singular and plural variants for retrieval and exact chronology."""

    yield word
    if not word.isascii() or len(word) < 4 or word in ('news','series','species'):
        return
    if word.endswith("ies") and len(word) > 4:
        yield word[:-3] + "y"
    elif word.endswith(("ches", "shes", "sses", "xes", "zzes")):
        yield word[:-2]
    elif word.endswith("s") and not word.endswith(("ss", "us", "is")):
        yield word[:-1]


def forms(word):
    """Further inflections only for testing support for tentative model prose."""
    yield from noun_forms(word)
    if not word.isascii():
        return
    for suffix in ("ing", "ed", "ion"):
        if word.endswith(suffix) and len(word) >= len(suffix) + 4:
            base = word[:-len(suffix)]
            yield base
            if suffix == "ion":
                continue
            yield base + "e"
            if base[-1] == base[-2]:
                yield base[:-1]


def roots(text):
    # Do not cache private label tokens across turns or after a deletion.
    return {v for w in re.findall(r'[^\W\d_]+', text.casefold()) for v in forms(w)}


# Apply the same normalization to grammatical framing and to the evidence.
# Framing cannot by itself ground a claim or satisfy a citation.
FRAME_ROOTS = frozenset(v for w in FRAME for v in forms(w))


class UnsupportedClaim(ValueError):
    """An explanation is well formed but lacks reviewed title support."""


def grounding(text, rows):
    claims = [set(forms(w)) for w in re.findall(r'[^\W\d_]+', text.casefold())]
    claims = [c for c in claims if c.isdisjoint(FRAME_ROOTS)]
    labels = [roots(r.content or r.label) for r in rows]
    if not claims or not all(any(c & label for label in labels) for c in claims):
        raise UnsupportedClaim
    if not all(any(c & label for c in claims) for label in labels):
        raise UnsupportedClaim


def narration(data, aliases):
    if set(data) != {'interpretations', 'suggestion'}:
        raise ValueError
    lines, step = data['interpretations'], data['suggestion']
    if type(lines) is not list or len(lines) > 2 or (not lines and step is not None):
        raise ValueError
    for i, line in enumerate(lines + ([] if step is None else [step])):
        if type(line) is not dict or set(line) != {'text','evidence'}:
            raise ValueError
        refs, text = line['evidence'], line['text']
        if (type(refs) is not list or not 1 <= len(refs) <= len(aliases)
                or any(type(k) is not str or k not in aliases for k in refs)
                or len(set(refs)) != len(refs) or type(text) is not str
                or not 8 <= len(text) <= 200 or text != text.strip()
                or not re.fullmatch(r"[^\W\d_][^\d_]*[.?]?", text)
                or any(not c.isalpha() and c not in " ,’-'.?" for c in text)
                or '.' in text[:-1] or '?' in text[:-1] or UNSAFE.search(text)):
            raise ValueError
        if i == len(lines):
            if not re.match(r'You (?:could|might) (?:revisit|review|return to|compare) ', text, re.I):
                raise ValueError
        elif not TENTATIVE.search(text):
            raise ValueError
        rows = [aliases[k] for k in refs]
        if not compatible(rows) or any(not r.model or r.kind == 'app' for r in rows):
            raise ValueError
        grounding(text, rows)
    return Narration(lines, step)
