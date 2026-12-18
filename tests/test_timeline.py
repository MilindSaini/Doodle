import unittest
from companion.timeline import Timeline
from tests.test_events import sample


class Session(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.t = Timeline(3, lambda: self.now, lambda: '2026-12-17T12:00:00+05:30')
        self.start()

    def start(self):
        return self.t.dispatch(dict(version=2, op='start', mode='titles', permissions={
            'firefox.desktop': 'labels', 'code.desktop': 'titles', 'google-chrome.desktop': 'titles'}))

    def do(self, op, **data):
        return self.t.dispatch(dict(version=2, op=op, session=self.t.session,
                                    seq=self.t.seq+1, generation=self.t.generation+(op == 'invalidate'),
                                    **data))

    def visit(self, data):
        self.do('invalidate')
        return self.do('focus', **data)

    def mark(self):
        return self.do('mark', event_id=self.t.current['event_id'])['mark']


class Memory(Session):
    def test_unmark_requires_the_displayed_marker_and_keeps_spans(self):
        self.visit(sample())
        old = self.mark()['event_id']
        self.visit(sample('code', 'Different'))
        current = self.mark()['event_id']
        with self.assertRaises(ValueError):
            self.do('unmark', event_id=old)
        self.assertEqual(self.t.mark['event_id'], current)
        self.do('unmark', event_id=current)
        self.assertIsNone(self.t.mark)
        self.assertEqual(len(self.t.spans), 2)

    def test_duration_move_gaps_capacity_and_purge(self):
        a = sample()
        self.visit(a)
        self.now = 5
        self.visit(dict(a, monitor=3))
        self.now = 7
        self.do('invalidate')
        self.now = 100
        self.assertEqual(self.mark()['seconds'], 7)
        self.do('gap')
        self.assertIsNone(self.t.current)
        self.visit(a)
        self.assertEqual(len(self.t.spans), 2)
        self.assertEqual(self.t.current['seconds'], 0)
        self.assertNotEqual(self.t.current['event_id'], self.t.mark['event_id'])
        for _ in range(6):
            self.visit(sample())
        self.assertEqual(len(self.t.spans), 3)
        self.assertEqual(self.t.mark['window_ref'], a['window_ref'])
        self.assertEqual(self.t.mark['monitor'], 3)
        old = self.t.session
        self.start()
        self.assertNotEqual(self.t.session, old)
        self.assertFalse(self.t.mark or self.t.spans)
        with self.assertRaises(ValueError):
            self.t.dispatch(dict(version=2, session=old, generation=1, seq=1, op='invalidate'))

    def test_tab_dedup_and_stale(self):
        a = sample(pid=12)
        self.visit(a)
        key = self.t.key()
        selected = dict(ref='a'*32, label='Guide')
        self.assertTrue(self.t.enrich(key, selected))
        self.visit(dict(a, title='(1) Guide'))
        self.assertFalse(self.t.enrich(key, selected))
        self.t.enrich(self.t.key(), dict(selected, label='(1) Guide'))
        self.assertEqual(len(self.t.spans), 1)
        self.t.enrich(self.t.key(), dict(selected, ref='b'*32))
        self.assertEqual(len(self.t.spans), 2)
        key = self.t.key()
        self.do('invalidate')
        self.assertFalse(self.t.enrich(key, selected))
        self.t.reset()
        self.assertFalse(self.t.enrich(key, selected))

    def test_strict_sequence(self):
        with self.assertRaises(ValueError):
            self.do('focus', **sample())
        self.visit(sample())
        with self.assertRaises(ValueError):
            self.do('mark', event_id='stale')

    def test_observed_time_and_mark_time(self):
        self.t.wall = lambda: '2026-12-17T23:00:00+05:30'
        event = self.visit(sample())['current']
        self.now = 9
        self.t.wall = lambda: '2026-12-17T15:00:00-03:00'
        mark = self.mark()
        self.assertEqual(mark['at'], event['at'])
        self.assertNotEqual(mark['at'], mark['marked_at'])
        self.assertEqual(mark['seconds'], 9)
        self.do('invalidate')
        self.now = 1000
        self.assertFalse(self.t.view()['active'])
        self.assertEqual(self.t.view()['current']['seconds'], 9)

    def test_lookup_loss_preserves_title_only(self):
        window = sample(pid=22)
        self.visit(window)
        self.t.enrich(self.t.key(), dict(label='Tab', ref='a'*32))
        row = self.visit(dict(window, pid=0))['current']
        self.assertEqual(row['source'], 'window title')
        self.assertIsNone(row['tab_label'])
