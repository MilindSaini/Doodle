import unittest
from tools.replay import Replay, example

class Tests(unittest.TestCase):
    def run_events(self, events, limit=100):
        r = Replay(limit)
        for i,e in enumerate(events):
            r.push(i,e)
        return r

    def test_distinct_places(self):
        r = self.run_events(example())
        self.assertEqual((r.now['ref'],r.before['ref'],r.mark['ref']), (5,4,0))
        self.assertEqual(r.history[1]['source'],'selected tab')
        self.assertEqual(len(r.history),4)

    def test_late_selection(self):
        self.assertNotIn('Stale result',self.run_events(example()).answer())

    def test_task_links(self):
        r = self.run_events(example())
        self.assertEqual([i for i,_,_ in r.related()],[2,4])
        self.assertNotIn('distracted', r.answer().lower())

    def test_same_title_windows(self):
        a = example()[2]
        r = self.run_events([a,dict(a,s=40,window='web2')])
        self.assertEqual(r.before['window'],'web1')
        self.assertEqual(r.now['window'],'web2')

    def test_same_title_tabs(self):
        a,b = example()[2:4]
        r = self.run_events([a,dict(b,**{'for':0}),dict(b,s=35,tab='z',**{'for':0})])
        self.assertEqual((r.before['tab'],r.now['tab']),('a','z'))

    def test_no_tab_evidence(self):
        a = example()[2]
        r = self.run_events([a,dict(a,s=33)])
        self.assertIsNone(r.before)
        self.assertEqual(len(r.history),1)

    def test_gap(self):
        r = self.run_events(example()[:2]+[dict(s=5,op='gap')])
        self.assertIsNone(r.now)
        self.assertEqual(r.before['end'],5)
        self.assertIsNotNone(r.mark)

    def test_capacity(self):
        r = self.run_events(example(),2)
        self.assertEqual(len(r.history),2)
        self.assertEqual(r.mark['ref'],0)

    def test_clear(self):
        r = self.run_events(example()+[dict(s=71,op='clear'),dict(example()[0],s=72)])
        self.assertFalse(r.history)
        self.assertFalse(r.note or r.mark or r.goal or r.now or r.before)
        self.assertEqual(r.answer(),'Paused. Session cleared.')

if __name__ == '__main__':
    unittest.main()
