"""Everyday scenarios are synthetic fixtures, never a production taxonomy."""
from datetime import datetime
from pathlib import Path
import tempfile
import time
import unittest
from uuid import uuid4

from companion.activities import Activities, recent
from companion.events import token
from doodle_memory.store import History, RETENTION
from tests.test_events import sample
from tests.test_timeline import Session


def items(*labels, hour=0, app=None, seconds=65):
    return [dict(approved_label=label, origin_app=app or token(), event_id=token(), eligible=True,
                 segment=0, source='window title', focus_state='foreground', seconds=seconds,
                 observed_at=hour*3600+i*seconds) for i, label in enumerate(labels)]


def change(book, action, evidence=(), **kw):
    book.change(dict(action=action, revision=book.revision, **kw), evidence, 'fixture')


CASES = [
    (True, ['Sourdough recipe', 'Sourdough starter instructions']),
    (True, ['Headset comparisons', 'Headset review', 'Invoice 331']),
    (True, ['Biology diagram', 'Biology worksheet']),
    (True, ['Invitation design', 'Invitation export.pdf', 'New download']),
    (True, ['Python habitat', 'Python package manager']),
    (False, ['Article', 'Calculator', 'Music player']),
    (False, ['Video lecture', 'Comedy clip']),
    (False, ['Old.pdf', 'New.pdf']),
    (False, ['Repeated tab', 'Repeated tab']),
    (False, ['孤独', 'مرحبا', '🙂']),
]


def replay():
    positives = misses = false_prompts = negatives = 0
    novel = 'subject' + uuid4().hex
    for expected, names in CASES + [(True, [novel+' αβγ', novel+' 作品集'])]:
        for hour, order in [(1,names), (11, [names[1], names[0], *names[2:]])]:
            rows = items(*order, hour=hour, app='random-'+token())
            result = Activities().review(rows, 0, True).get('candidate')
            if expected:
                positives += 1
                misses += not result
            else:
                negatives += 1
                false_prompts += bool(result)
            if result:
                assert set(result['ids']) == {i['event_id'] for i in rows[:2]}
    return positives, negatives, misses, false_prompts


class Grouping(unittest.TestCase):
    def test_replays(self):
        self.assertEqual(replay(), (12, 10, 0, 0))

    def test_ambiguous_short_background_and_gap(self):
        book = Activities()
        for rows in [items('Shared subject', 'Shared document', seconds=10),
                     items('alpha bravo', 'alpha detail', 'bravo detail'),
                     items('New tab', 'New page')]:
            self.assertFalse(book.propose(rows, 0))
        rows = items('Research abstract', 'Research sketch')
        rows[0]['focus_state'] = 'background'
        self.assertFalse(book.propose(rows, 0))
        rows[0].update(focus_state='foreground', segment=1)
        self.assertFalse(book.propose(rows, 0))
        rows[0].update(segment=0, source='app only')
        self.assertFalse(book.propose(rows, 0))

    def test_aggregate_distinct_short_intervals_once(self):
        rows = items('Group one', 'Group two', 'Group three', seconds=45)
        self.assertFalse(Activities().propose(rows[:2], 0))
        self.assertEqual(len(Activities().propose(rows, 0)['ids']), 3)

    def test_repeat_labels_after_focus_change(self):
        now = 0
        book = Activities(clock=lambda:now)
        labels = ['Lantern drawing', 'Lantern patterns']
        self.assertTrue(book.review(items(*labels, app='A'), 0, True))
        now += 2000
        self.assertFalse(book.review(items(*reversed(labels), app='A'), 0, True))
        self.assertTrue(book.review(items(*labels, app='B'), 0, True))

    def test_suppression_review_and_budget(self):
        rows = items('Freshword résumé', 'Freshword हिन्दी')
        book = Activities(clock=lambda: now)
        now = 0
        self.assertTrue(book.review(rows, 0, True))
        now += 1900
        self.assertFalse(book.review(rows, 0, True))
        self.assertTrue(book.review(rows, 0)['candidate'])
        for _ in range(2):
            self.assertTrue(book.review(items('Other idea','Other plan'), 0, True))
            self.assertFalse(book.review(items('Other idea','Other plan'), 0, True))
            now += 1900
        self.assertFalse(book.review(items('Final idea','Final plan'), 0, True))
        change(book, 'later', rows, items=[i['event_id'] for i in rows])
        self.assertTrue(book.propose(rows, 0))
        change(book, 'separate', rows, items=[i['event_id'] for i in rows])
        self.assertIsNone(book.propose(rows, 0))
        self.assertTrue(book.propose(items('Freshword résumé', 'Freshword हिन्दी'), 0))

    def test_independent_intent_manual_correction_and_undo(self):
        rows = items('Recipe', 'Shopping list','Calculator')
        ids = [i['event_id'] for i in rows]
        for name in ['Bake my first loaf', 'Teach a workshop', '手作りの贈り物 🎁']:
            book = Activities()
            change(book, 'create', rows, name=name, items=ids)
            original = book.current()['id']
            self.assertEqual(book.current()['name'], name)
            change(book, 'split', rows, id=original, items=ids[1:], name='Other')
            second = book.current()['id']
            self.assertEqual(book.goals[original]['state'], 'paused')
            change(book, 'merge', id=original, other=second)
            self.assertEqual(set(book.links.values()), {original})
            change(book, 'undo')
            self.assertEqual(book.links[ids[-1]], second)
            change(book, 'switch', id=original)
            change(book, 'rename', id=original, name='Revised')
            self.assertEqual(book.current()['id'], original)
            change(book, 'finish', id=original)
            self.assertIsNone(book.current())
            change(book, 'delete', id=original)
            self.assertNotIn(ids[0], book.links)
            self.assertIsNone(book.undo)

    def test_resume_never_automatic(self):
        book = Activities()
        change(book, 'create', name='Urban forest canopy')
        prior = book.current()['id']
        change(book, 'create', name='Second goal')
        rows = items('Urban forest exploration', 'Urban canopy measurement')
        self.assertEqual(book.propose(rows, 0)['resume'], prior)
        self.assertNotEqual(book.current()['id'], prior)
        change(book, 'switch', id=prior)
        self.assertEqual(book.current()['id'], prior)

    def test_expiry_and_stale_consent(self):
        now = time.time()
        book = Activities(wall=lambda: now)
        stale = book.revision
        change(book, 'create', name='🧵 शिवण')
        key = book.current()['id']
        change(book, 'note', id=key, name='Next')
        with self.assertRaises(ValueError):
            book.change(dict(action='delete', id=key, revision=stale), [], 's')
        with self.assertRaises(ValueError):
            change(book, 'assign', id=key, items=[token()])
        now += 100
        change(book, 'rename', id=key, name='Edited')
        now += RETENTION-99
        book.prune()
        self.assertEqual(book.current()['note'], '')
        now += 101
        book.prune()
        self.assertIsNone(book.current())

    def test_durable_goals_and_cutoff(self):
        now = int(time.time())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            book = Activities(wall=lambda:now)
            change(book,'create',name='Local goal')
            with History(root,clock=lambda:now) as db:
                db.save_goals(goals=book.goals, links={})
            with History(root,clock=lambda:now) as db:
                self.assertEqual(db.load_goals()[0],book.goals)
                now += RETENTION
                self.assertFalse(db.load_goals()[0])


class Checkpoints(Session):
    def test_one_item_and_bounds(self):
        self.visit(sample())
        for _ in range(20):
            self.now += 30
            rows = recent(self.t.view(), [])
            self.assertEqual(len(rows),1)
            self.assertFalse(Activities().propose(rows,0))
        self.assertEqual(rows[0]['seconds'], 600)


if __name__ == '__main__':
    import statistics
    rows = items(*['topic group '+token() for _ in range(30)])
    book = Activities()
    samples = []
    for _ in range(1000):
        start = time.perf_counter()
        book.review(rows,0)
        samples.append((time.perf_counter()-start)*1000)
    print('Positive, negative, missed, false', replay())
    print('30 items, ms median / p95',statistics.median(samples),sorted(samples)[949])

class Presentation(unittest.TestCase):
    def test_deferred_budget(self):
        book = Activities()
        queue = []
        rows = items('Other idea','Other plan')
        self.assertTrue(book.review(rows,0,True,queue))
        self.assertFalse(book.asked or book.count)
        queue.pop()()
        self.assertEqual(book.count,1)
        self.assertFalse(book.review(rows,0,True,queue))
