"""Session-only spans. No desktop APIs, persistence or inference."""
from collections import deque
import re
import time

from .adapters import filtered, ceiling
from .core import local_time
from .context import related
from .events import begin, envelope, normalize, require, token


class Timeline:
    def __init__(self, capacity=100, clock=time.monotonic, wall=local_time):
        require(2 <= capacity <= 100)
        self.clock, self.wall = clock, wall
        self.spans = deque(maxlen=capacity)
        self.reset()

    def reset(self):
        self.timing = True
        self.broad = False
        self.context_all = False
        self.mode = 'off'
        self.policy = {}
        self.session = self.since = self.lookup = self.mark = None
        self.seq = self.generation = 0
        self.gap = self.waiting = False
        self.segment = 0
        self.spans.clear()
        self.corrections = {}

    @property
    def current(self):
        return self.spans[-1] if self.spans and not self.gap else None

    def set_timing(self, foreground):
        if self.since is not None and self.timing != foreground:
            now = self.clock()
            if self.timing:
                self.current['seconds'] += max(0, now - self.since)
            self.since = now
            self.timing = foreground

    def close(self):
        if self.since is not None and self.timing:
            self.current['seconds'] += max(0, self.clock() - self.since)
        if self.since is not None and self.current:
            self.current['end_at'] = self.wall()
        self.since = self.lookup = None
        self.timing = True

    def focus(self, data):
        try:
            row, self.lookup = normalize(data, self.policy, self.mode, self.wall(), broad=self.broad,
                                         context_all=self.context_all)
        except (KeyError, TypeError, ValueError):
            self.close()
            self.segment += 1
            self.gap = True
            raise
        last = self.spans[-1] if self.spans else None
        row.update(segment=self.segment, end_at=None, generation=self.generation, object_kind='window')
        if last and last['segment'] == self.segment and all(row[k] == last[k] for k in ('window_ref', 'app_id', 'title')):
            for key in ('monitor', 'workspace', 'selection', 'app', 'category'):
                last[key] = row[key]
            last.update(end_at=None, generation=self.generation)
            if not self.lookup:
                last.update(object_kind='window', page=None)
                last.update(tab_label=None, tab_ref=None, source=row['source'])
        else:
            self.spans.append(row)
        self.gap = self.waiting = False
        self.since = self.clock()

    def key(self):
        if self.current and self.since is not None:
            return (self.session, self.generation, self.current['window_ref'], self.current['event_id'])

    def enrich(self, key, result):
        row = self.current
        if (not key or key != self.key() or self.mode != 'titles' or
                ceiling(row['app_id'], row['category'], row['app']) != 'titles' or
                self.policy.get(row['app_id']) != 'labels' or not self.lookup):
            return False
        label, ref = result.get('label'), result.get('ref')
        if (not label or label != filtered(label) or
                (ref is not None and not re.fullmatch('[0-9a-f]{32}', ref))):
            row['selection'] = 'inaccessible' if result.get('status') == 'inaccessible' else 'unknown'
            row.update(tab_ref=None, tab_label=None, page=None, object_kind='window',
                       source='window title' if row['title'] else 'app only')
            return False
        kind = result.get('kind', 'tab')
        if kind not in ('document', 'file', 'tab'):
            return False
        if ((ref and row['tab_ref'] and row['tab_ref'] != ref) or
                (not ref and row['tab_label'] and row['tab_label'] != label)):
            # Two confirmed selections can share one window title.
            lookup = self.lookup
            self.close()
            self.lookup = lookup
            self.since = self.clock()
            row = dict(row, event_id=token(), at=self.wall(), end_at=None, seconds=0.0)
            self.spans.append(row)
        elif ref and not row['tab_ref'] and len(self.spans) > 1:
            old = self.spans[-2]
            if (old['segment'] == row['segment'] and old['tab_ref'] == ref and old['window_ref'] == row['window_ref']
                    and old['app_id'] == row['app_id']):
                # A title counter changed on the same confirmed tab.
                self.spans.pop()
                row.update(at=old['at'], event_id=old['event_id'],
                           seconds=old['seconds'] + row['seconds'])
                self.spans[-1] = row
        page = result.get('page')
        page = page if kind == 'document' and type(page) is int and 0 < page <= 1000000 else None
        row.update(tab_label=label, tab_ref=ref, object_kind=kind, page=page,
                   source='selected label' if kind == 'tab' else kind + ' label',
                   selection='observed' if ref or kind != 'tab' else 'tab unknown')
        return True

    def view(self, *, restricted=False):
        recent = [dict(r) for r in reversed(self.spans)]
        if self.since is not None and self.timing:
            recent[0]['seconds'] += max(0, self.clock() - self.since)
        self.corrections = {r['event_id']: self.corrections[r['event_id']] for r in recent
                            if r['event_id'] in self.corrections}
        before = 0 if self.gap else 1
        mark = self.mark
        if restricted and self.broad:
            # Activity storage and legacy summaries never inherit live Ask access.
            def limit(row):
                if row and row['category'] in ('WebBrowser', 'TerminalEmulator', 'Other'):
                    return dict(row, title='', source='app only')
                return row
            recent = [limit(row) for row in recent]
            mark = limit(mark)
        links = related(mark, recent, self.corrections)
        suggestions = links if self.mark else related(recent[0] if recent else None, recent, {})
        suggestion = ''
        if suggestions:
            first = suggestions[0]
            target = next(row for row in recent if row['event_id'] == first['event_id'])
            suggestion = f"Revisit {target['app']} · {target['event_id'][:6]} · {first['reason']}"
        elif self.mark:
            suggestion = 'Resume ' + self.mark['app'] + (' · ' + self.mark['note'] if self.mark['note'] else '')
        elif recent:
            suggestion = 'Mark your work to find it again when you switch apps.'
        return dict(version=2, mode=self.mode, session=self.session, seq=self.seq,
                    generation=self.generation, active=self.since is not None,
                    current=None if self.gap or not recent else recent[0],
                    previous=recent[before] if len(recent) > before else None,
                    mark=mark, recent=recent, corrections=self.corrections.copy(),
                    links=links, suggestions=suggestions, suggestion=suggestion)

    def dispatch(self, request, extra=None):
        require(type(request) is dict and type(request.get('version')) is int
                and request['version'] == 2)
        op = request.get('op')
        if op == 'off':
            require(request.keys() == {'version', 'op'})
            self.reset()
        elif op == 'start':
            mode, policy = begin(request)
            self.reset()
            self.session, self.mode, self.policy = token(), mode, policy
            self.broad = request.get('broad', False)
            self.context_all = request.get('context_all', False)
        else:
            data = envelope(request, self.session, self.seq, self.generation)
            if op == 'invalidate' and not data:
                if self.waiting:
                    self.segment += 1
                self.close()
                self.waiting = True
            elif op == 'gap' and self.waiting and not data:
                self.segment += 1
                self.gap, self.waiting = True, False
            elif op == 'focus' and self.waiting:
                self.focus(data)
            elif op == 'mark':
                require(self.current and data == {'event_id': self.current['event_id']})
                if not self.mark or self.mark['event_id'] != data['event_id']:
                    self.corrections.clear()
                    self.mark = dict(self.view()['current'], marked_at=self.wall(), goal='', note='')
                elif (self.key() and self.mark['selection'] == 'tab unknown'
                      and self.current['object_kind'] == 'tab' and self.current['selection'] == 'observed'
                      and self.current['tab_ref'] and all(self.mark[k] == self.current[k]
                          for k in ('app_id', 'window_ref', 'title', 'tab_label'))):
                    # Only an explicit re-mark can confirm a previously label-only
                    # selection. Keep the user's notes and original mark time.
                    self.mark.update(tab_ref=self.current['tab_ref'], selection='observed')
            elif op == 'unmark':
                # Older clients send an empty object.
                require(not data or (self.mark and data == {'event_id': self.mark['event_id']}))
                self.mark = None
                self.corrections.clear()
            elif op == 'correct':
                require(self.mark and data.keys() == {'event_id', 'choice'})
                event, choice = data['event_id'], data['choice']
                require(event != self.mark['event_id'] and choice in ('related', 'separate', 'undo')
                        and any(row['event_id'] == event for row in self.spans))
                if choice == 'undo':
                    self.corrections.pop(event, None)
                else:
                    self.corrections[event] = choice
            elif op == 'notes':
                require(self.mark and data.keys() == {'goal', 'note'})
                for text in data.values():
                    require(type(text) is str and len(text) <= 120 and text == filtered(text))
                self.mark.update(data)
            elif op != 'recall' or data:
                require(extra and extra(op, data))
            self.seq, self.generation = request['seq'], request['generation']
        return self.view()
