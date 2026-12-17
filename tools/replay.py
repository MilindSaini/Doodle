"""Synthetic teaching example. Python 3.10+, standard library, no desktop or network APIs.
Only feed fictional, already filtered observations. This is not a privacy filter or production observer.
"""
from collections import deque
from pathlib import Path
import json
import re

def keywords(text):
    # A deliberately small baseline for this English fixture.
    spaced = re.sub(r'(?<=[A-Z])(?=[A-Z][a-z])|(?<=[a-z])(?=[A-Z])', ' ', text)
    return {w for w in re.findall('[a-z0-9]+', spaced.lower())
            if len(w) >= 3 and w not in {'the','fix','for','app','and','com','www','java','code','page','new'}}

class Replay:
    def __init__(self, limit=100):
        self.history = deque(maxlen=limit)
        self.clear()
        self.open = True   # Synthetic fixture starts after simulated consent.

    def clear(self):
        self.open = False
        self.now = self.before = self.mark = None
        self.history.clear()
        self.goal = self.note = ''
        self.last_id = None

    def close_span(self, seconds):
        if self.now is not None:
            self.now['end'] = seconds

    def push(self, i, e):
        op, t = e['op'], e['s']
        if op == 'clear':
            self.clear()
        if not self.open:
            return
        if op == 'focus':
            key = (e['app'], e['window'], e.get('title'))
            self.last_id = i
            if self.now and self.now['key'] == key:
                return
            self.close_span(t)
            if self.now:
                self.before = self.now
            self.now = dict(key=key, start=t, app=e['app'], title=e.get('title'),
                            ref=i, window=e['window'], source='title' if e.get('title') else 'app')
            self.history.append(self.now)
        elif op == 'selection':
            if not self.now or e['for'] != self.last_id or e['window'] != self.now['window']:
                return
            if 'tab' in self.now and self.now['tab'] != e['tab']:
                self.close_span(t)
                self.before = self.now
                self.now = dict(self.now, ref=i, start=t)
                self.now.pop('end')
                self.history.append(self.now)
            self.now.update(tab=e['tab'], label=e['label'], source='selected tab')
        elif op == 'gap':
            self.close_span(t)
            if self.now:
                self.before = self.now
            self.now = self.last_id = None
        elif op == 'mark' and self.now:
            self.mark = self.now.copy()
            self.goal, self.note = e['goal'], e['note']
        elif op == 'ask':
            return self.answer()

    def related(self):
        anchor = keywords(self.goal)
        found = []
        for span in self.history:
            if self.mark and span['ref'] == self.mark['ref']:
                continue
            name = span.get('label') or span.get('title') or ''
            overlap = sorted(anchor & keywords(name))
            if len(overlap) >= 2:
                found.append((span['ref'], name, overlap))
        return found

    def answer(self):
        def label(p):
            return 'unknown' if not p else p['app'] + ' / ' + (p.get('label') or p.get('title') or 'app only')
        if not self.open:
            return 'Paused. Session cleared.'
        summary = ['Now      ' + label(self.now), 'Before   ' + label(self.before)]
        if self.mark:
            summary.append('Marked   ' + label(self.mark) + ' • ' + self.goal)
        elif not self.before:
            summary.append('No earlier place observed.')
        for i,name,why in self.related():
            summary.append(f'Possible link [event {i}]  {name} (shared words: {", ".join(why)})')
        if self.note:
            summary.append('Your next-step note   ' + self.note)
        return '\n'.join(summary)

def example():
    return json.loads(Path(__file__).with_name('scenario.json').read_text(encoding='utf-8'))

if __name__ == '__main__':
    demo = Replay()
    for i,e in enumerate(example()):
        reply = demo.push(i,e)
        if reply:
            print(reply)
    demo.clear()
    print(demo.answer())
