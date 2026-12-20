"""Fictional Phase 5 acceptance tests. No live desktop or model requests."""
from contextlib import redirect_stdout
from datetime import datetime
from io import StringIO
import json
import time
import unittest

from companion.activities import Activities
from doodle_hybrid.engine import EMBED_MODEL
from tests import test_answers, test_activities
from tests.test_hybrid_service import HybridHarness
from tools import check_minilm


class PhaseFive(HybridHarness, unittest.TestCase):
    saved = test_answers.Answers.saved

    def setUp(self):
        super().setUp()
        self.clock = int(time.time()) - 3600
        self.s.timeline.wall = lambda: datetime.fromtimestamp(self.clock).astimezone().isoformat()
        self.s.timeline.clock = lambda: self.clock

    def add(self, title, minutes):
        self.visit(title=title)
        self.clock += minutes * 60
        self.pulse('boundary')
        return self.s.timeline.current['event_id']

    def activity(self, **kwargs):
        t = self.s.timeline
        return self.request('activities', session=t.session, generation=t.generation, **kwargs)

    def test_19_exact_chronology_keeps_full_topic_in_both_directions(self):
        self.add('Garden poster draft', 7)
        self.add('Garden poster layout', 9)
        self.add('Ticket prices', 4)
        for start in ('When did I first see garden poster?', 'How long on garden poster?'):
            self.ask(question=start)
            first = self.ask(question='When did I first see it?')
            self.assertIn('draft', first['answer']['fact'])
            self.assertIn('16 min 0 s', self.ask(question='How long?')['answer']['fact'])
        self.assertFalse(self.jobs)
        self.assertNotIn('Garden', str(self.h.prior))

    def test_20_ambiguity_and_explicit_selection(self):
        self.add('Garden poster', 20)
        self.add('Concert poster', 6)
        self.assertEqual(len(self.ask(question='Show both posters')['facts']), 2)
        self.assertIn('Which', self.ask(question='How long on that?')['status'])
        for name, total in [('garden',20), ('concert',6)]:
            self.assertIn(f'{total} min 0 s', self.ask(question=f'How long on {name}?')['answer']['fact'])

    def test_21_change_of_day_never_substitutes_generic_results(self):
        self.saved([(0,12,'Kitchen cabinet','foreground')])
        self.add('Seed catalog', 2)
        self.ask(question='Seed catalog')
        self.assertIn('Which topic',self.ask(question='What about yesterday?')['status'])
        self.assertIn('date',self.ask(question='Aur kal?')['status'])
        self.http.assert_not_called()

    def test_22_before_that_uses_visible_anchor_and_full_cancel_clears(self):
        self.add('Budget notes', 2)
        self.add('Timetable', 1)
        self.add('Meal planning', 1)
        self.add('Painting', 1)
        self.ask(question='When did I first see timetable?')
        self.assertIn('Budget notes',self.ask(question='What was I doing before that?')['answer']['fact'])
        self.ask('cancel')
        self.assertIn('Which', self.ask(question='When did I first see it?')['status'])

    def test_24_split_and_undo_recompute_all_live_goal_intervals(self):
        a = self.add('Garden poster draft', 7)
        b = self.add('Garden poster layout', 9)
        state = self.activity()
        state = self.activity(action='create', revision=state['revision'], name='Poster', items=[a,b])
        key = state['goals'][0]['id']
        c = self.add('Venue spreadsheet', 7)
        state = self.activity()
        state = self.activity(action='assign', revision=state['revision'], id=key, items=[c])
        def duration():
            return self.ask('duration',goal=key)['answer']['fact']
        self.assertIn('23 min 0 s',duration())
        state = self.activity(action='split', revision=state['revision'], id=key, items=[c],name='Venue')
        self.assertIn('16 min 0 s',duration())
        self.activity(action='undo', revision=state['revision'])
        self.assertIn('23 min 0 s',duration())
        self.http.assert_not_called()

    def test_25_corrections_survive_high_similarity(self):
        a = self.add('Woven textile patterns', 2)
        b = self.add('Woven textile prices', 2)
        initial = self.activity()
        self.activity(action='separate', revision=initial['revision'], items=[a,b])
        self.options['hybrid-minilm'] = True
        self.http.side_effect = [{'cloud':{'disabled':True}}, {'models':[{'name':EMBED_MODEL}]},
             {'details':{'format':'gguf'},'capabilities':['embedding']},
             {'embeddings':[[1,0],[1,0],[1,0]]}]
        reply = self.ask(question='Woven textile')
        self.assertEqual(reply['answer']['retrieval'],'Local MiniLM')
        self.assertFalse(reply['answer']['interpretation'])
        self.assertIn('Which',self.ask(question='How long did I spend on that?')['status'])

    def test_26_stale_undo_expiry_and_own_separation(self):
        clock = [1]
        book = Activities(clock=lambda:clock[0])
        rows = test_activities.items('Astronomy research','Astronomy club')
        ids = [r['event_id'] for r in rows]
        stale = book.revision
        test_activities.change(book,'separate',rows,items=ids)
        with self.assertRaises(ValueError):
            book.change(dict(action='undo',revision=stale),rows,'fixture')
        with self.assertRaises(ValueError):
            test_activities.change(book,'create',rows,items=ids,name='Combined')
        clock[0] += 600
        with self.assertRaises(ValueError):
            test_activities.change(book,'undo')
        self.assertFalse(book.links)
        self.assertEqual(len(book.separate),1)

    def test_29_early_match_with_1120_later_visits(self):
        dates = self.saved([(0,30,'Orchid care','foreground')] +
                           [(20*i,12,f'Other label {i}','foreground') for i in range(1,1121)])
        answer = self.ask(question='Orchid',**dates)
        self.assertIn('Orchid care',str(answer['facts']))
        self.assertIn('Sampled',answer['answer']['fallback'])
        self.assertIn('10:00',self.ask(question='When did I first see it?')['answer']['fact'])

    def test_31_production_local_probe_checks_privacy_before_embedding(self):
        for disabled in [False, True]:
            with self.subTest(disabled=disabled), redirect_stdout(StringIO()) as output:
                self.http.reset_mock()
                self.http.side_effect = [{'cloud':{'disabled':disabled}}, {'models':[{'name':EMBED_MODEL}]},
                    {'details':{'format':'gguf'},'capabilities':['embedding']},
                    {'embeddings':[[1,0],[1,0],[0,1]]}]
                self.assertEqual(check_minilm.main(),0 if disabled else 1)
                self.assertEqual(self.http.call_count,4 if disabled else 1)
                if disabled:
                    self.assertEqual(self.http.call_args.args[1],'/api/embed')
                    self.assertEqual(json.loads(self.http.call_args.args[2])['keep_alive'],0)
                else:
                    self.assertIn('OLLAMA_NO_CLOUD',output.getvalue())
                self.keys.assert_not_called()

    def test_repeat_separation_does_not_consume_undo(self):
        book = Activities()
        rows = test_activities.items('Bus routes', 'Bus design')
        ids = [row['event_id'] for row in rows]
        for _ in range(2):
            test_activities.change(book, 'separate', rows, items=ids)
        test_activities.change(book, 'undo')
        self.assertFalse(book.separate)

    def test_32_stable_replay_and_deliberate_wrong_answer(self):
        from tools.replay_phase5 import check, replay
        first = replay()
        check(first)
        self.assertEqual(first,replay())
        with self.assertRaisesRegex(AssertionError, r'solar\.duration'):
            check({**first,'solar.duration':'0 min 12 s of recorded foreground time.'})
