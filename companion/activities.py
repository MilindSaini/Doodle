"""Local, user-directed activities. No model, filesystem or desktop dependencies."""
from collections import Counter
from copy import deepcopy
from datetime import datetime
import re
import time
import unicodedata

from .events import evidence, require, token
from .adapters import BLOCK
from doodle_memory.store import RETENTION, _ref

# UI boilerplate, not a vocabulary of activities. Unsupported scripts remain intact.
UI = set('the and for with from that this about new tab page home untitled document window '
         'open download search results online file copy link www com para con los las una '
         'les des une pour und die der das'.split())


def words(text):
    text = unicodedata.normalize('NFKC', text).casefold()
    text = re.sub(r'(?<=\w)\.[a-z0-9]{1,10}\b', ' ', text)
    parts = ''.join(c if unicodedata.category(c)[0] in 'LMN' else ' ' for c in text).split()
    return {w for w in parts if 3 <= len(w) <= 48 and w not in UI and any(c.isalpha() for c in w)}


def terms(item):
    if item['source'] == 'app only':
        return set()
    return words(item['approved_label']) - words(item['origin_app'] or '')


def goal_text(text, optional=False):
    require(type(text) is str and len(text) <= 160 and (optional or text.strip())
            and not BLOCK.search(text) and not re.search(r'://|www\.|[\x00-\x1f\x7f]', text))
    return text.strip()


def recent(view, auxiliary):
    # A checkpoint updates an interval in place. Only spend the last 900 active seconds.
    remaining = 900
    items = []
    for row in view['recent']:
        item = evidence(row)
        if not item['eligible']:
            continue
        item['seconds'] = min(remaining, item['seconds'])
        remaining -= item['seconds']
        items.append(item)
        if len(items) == 30 or remaining <= 0:
            break
    return items + [dict(e) for e in auxiliary if e['eligible']][-12:]


class Activities:
    def __init__(self, wall=time.time, clock=time.monotonic):
        self.wall, self.clock = wall, clock
        self.goals, self.links = {}, {}
        self.reset_session()

    def reset_session(self):
        self.revision = token()
        self.undo = None
        self.undo_until = 0
        self.asked, self.separate = set(), set()
        self.asked_labels = set()
        self.last_prompt = -float('inf')
        self.count = 0
        self.links = {k:v for k,v in self.links.items() if len(k) == 32}

    def prune(self):
        cut = self.wall() - RETENTION
        if self.undo and self.clock() >= self.undo_until:
            self.undo = None
        for key, g in list(self.goals.items()):
            if g['saved'] <= cut:
                self.drop(key)
            elif g['note_saved'] <= cut:
                g['note'] = ''

    def drop(self, key):
        del self.goals[key]
        self.links = {e:g for e,g in self.links.items() if g != key}

    def switch(self, key):
        for goal in self.goals.values():
            if goal['state'] == 'current':
                goal['state'] = 'paused'
        self.goals[key].update(state='current', selected=self.wall())

    def current(self):
        return next((g for g in self.goals.values() if g['state'] == 'current'), None)

    def propose(self, items, segment):
        # Only foreground observations establish continuity. Require two different labels,
        # never use a category, time of day, or file type as evidence of intent.
        rows = []
        seen = set()
        for item in items:
            if (item['focus_state'] != 'foreground' or item['segment'] != segment
                    or item['seconds'] < 5 or item['event_id'] in self.links):
                continue
            tokens = terms(item)
            identity = frozenset(tokens)
            if not tokens or identity in seen:
                continue
            seen.add(identity)
            rows.append((item, tokens))
        if len(rows) < 2:
            return
        first, clue = rows[0]
        frequency = Counter(w for _, tokens in rows for w in tokens)
        matches = []
        for other, tokens in rows[1:]:
            common = clue & tokens
            if len(rows) >= 5:
                common = {w for w in common if frequency[w] <= len(rows) * .6}
            if not common:
                continue
            ids = [first['event_id'], other['event_id']]
            if any(set(ids) <= rejected for rejected in self.separate):
                continue
            matches.append((common, ids, tokens))
        if not matches:
            return
        # Aggregate supporting intervals once, even when several words overlap.
        durations = {row['event_id']:row['seconds'] for row, _ in rows}
        groups = {}
        for shared, pair, tokens in matches:
            for word in shared:
                groups.setdefault(word, []).append((pair[1], tokens, len(shared)))
        ranked = []
        for word, related in groups.items():
            total = first['seconds'] + sum(durations[e] for e, _, _ in related)
            if total >= 120:
                ranked.append((max(score for _, _, score in related), len(related), len(word), word))
        if not ranked:
            return
        ranked.sort(reverse=True)
        topic = ranked[0][-1]
        ids = [first['event_id']] + [e for e, _, _ in groups[topic]]
        if any(rank[:2] == ranked[0][:2] and not any(e in ids for e, _, _ in groups[rank[-1]])
               for rank in ranked[1:]):
            return
        common = {topic}
        combined = clue.union(*(tokens for _, tokens, _ in groups[topic]))
        current = self.current()
        paused = []
        for key, goal in self.goals.items():
            if goal['state'] != 'paused':
                continue
            support = words(goal['name'])
            for item in items:
                if self.links.get(item['event_id']) == key:
                    support |= terms(item)
            if len(combined & support) >= 2 and common & support:
                paused.append(key)
        if len(paused) > 1:
            return
        question = f'Keep these “{topic}” items together?'
        if paused:
            question = 'Resume “' + self.goals[paused[0]]['name'] + '”?'
        elif current:
            question = ('Keep these items with your current goal?' if words(current['name']) & common
                        else 'Is this part of your current goal?')
        return dict(question=question, topic=topic, ids=ids, resume=paused[0] if paused else None)

    def review(self, items, segment, proactive=False, defer=None):
        self.prune()
        guess = self.propose(items, segment)
        if proactive:
            if not guess or not items or items[0]['event_id'] not in guess['ids']:
                return {}
            if self.count >= 3 or self.clock() - self.last_prompt < 1800:
                return {}
            key = frozenset(guess['ids'])
            # A revisit can have new event IDs. Suppress a repeat only for
            # the same pair of normalized labels within this observation session.
            labels = frozenset(_ref(i['origin_app'], sorted(terms(i))) for i in items
                               if i['event_id'] in key)
            if (any(len(key & asked) >= 2 for asked in self.asked) or
                    any(len(labels & asked) >= 2 for asked in self.asked_labels)):
                return {}
            def commit():
                self.asked.add(key)
                self.asked_labels.add(labels)
                self.last_prompt = self.clock()
                self.count += 1
            if defer is None:
                commit()
            else:
                defer.append(commit)
        return dict(revision=self.revision, goals=sorted(self.goals.values(),
                    key=lambda g: -g['selected']), candidate=guess, undo=bool(self.undo),
                    items=[dict(i, activity=self.links.get(i['event_id'])) for i in items])

    def change(self, data, items, session):
        self.prune()
        require(data.get('revision') == self.revision)
        op, key = data['action'], data.get('id')
        ids = data.get('items', [])
        require(type(ids) is list and len(ids) <= 42 and
                set(ids) <= {i['event_id'] for i in items if i['eligible']})
        now = self.wall()
        require(len(ids) == len(set(ids)))
        if op in ('assign', 'create', 'merge', 'split'):
            proposed = set(ids)
            if op in ('merge', 'assign'):
                proposed.update(e for e, goal in self.links.items()
                                if goal == key or (op == 'merge' and goal == data.get('other')))
            # A session separation vetoes a contradictory new assignment.
            require(not any(len(proposed & pair) > 1 for pair in self.separate))
        if op == 'separate' and frozenset(ids) in self.separate:
            # Repeating the same edit must not consume the original undo.
            return
        if op == 'later':
            require(2 <= len(ids) and len(self.asked) < 100)
            self.asked.add(frozenset(ids))
            self.revision = token()
            return
        if op == 'undo':
            require(self.undo)
            self.goals, self.links, self.separate = self.undo
            self.undo = None
            self.prune()
        else:
            before = deepcopy((self.goals, self.links, self.separate))
            if op in ('create', 'split'):
                require(len(self.goals) < 32)
                if op == 'split':
                    require(ids and key in self.goals and all(self.links.get(e) == key for e in ids))
                name = goal_text(data.get('name'), bool(ids))
                key = token()
                self.goals[key] = dict(id=key, name=name, saved=now, note='', note_saved=now,
                    day=datetime.fromtimestamp(now).date().isoformat(), selected=now,
                    session=_ref(session), state='paused')
                self.switch(key)
                self.links.update(dict.fromkeys(ids, key))
            elif op == 'separate':
                require(len(ids) >= 2 and len(self.separate) < 100)
                self.separate.add(frozenset(ids))
            else:
                require(key in self.goals)
                goal = self.goals[key]
                if op == 'rename':
                    goal.update(name=goal_text(data.get('name')), saved=now,
                                day=datetime.fromtimestamp(now).date().isoformat())
                elif op == 'note':
                    goal.update(note=goal_text(data.get('name'), True), note_saved=now)
                elif op == 'switch':
                    self.switch(key)
                elif op in ('finish','pause'):
                    goal['state'] = 'finished' if op == 'finish' else 'paused'
                elif op == 'assign':
                    require(ids)
                    self.links.update(dict.fromkeys(ids, key))
                elif op == 'detach':
                    require(ids and all(self.links.get(e) == key for e in ids))
                    for e in ids:
                        del self.links[e]
                elif op == 'merge':
                    other = data['other']
                    require(other in self.goals and other != key)
                    if self.goals[other]['state'] == 'current':
                        self.switch(key)
                    self.links.update({e:key for e,g in self.links.items() if g == other})
                    self.drop(other)
                elif op == 'delete':
                    self.drop(key)
                else:
                    raise ValueError('Unknown action')
            self.undo = None if op == 'delete' else before
            self.undo_until = self.clock() + 600
        self.revision = token()
