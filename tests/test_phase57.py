"""Deterministic service exercises with invented observations. No model or desktop."""
from datetime import datetime, timedelta
from pathlib import Path
import json
import time
from unittest.mock import patch
import unittest
from uuid import uuid4

from tests import test_subjects as fixtures
from tests import test_phase5_quality as live

MATRIX = json.loads((Path(__file__).parent / 'fixtures/phase-5-7.json').read_text())
A = ['Kneading dough by hand','Bread baking for beginners','How to activate dry yeast',
     'Bread baking ingredient list.ods','Football highlights']
B = ['Laptop processors','Cricket highlights','Gaming laptop comparisons','Restaurant menus','Laptop price sheet']


def question(i):
    return MATRIX[i-1][1]


class Queries(unittest.TestCase):
    setUp = fixtures.Subjects.setUp
    ask = fixtures.Subjects.ask

    def load(self, labels=A, durations=(60,90,75,45,60), related=(0,1,2,3)):
        self.scores = {s:(.96 if i in related else .03) for i,s in enumerate(labels)}
        w = self.c.a.writer
        sid = w.begin()
        now = datetime.fromisoformat(self.c.day+'T09:00')
        self.apps = []
        for i,(label,seconds) in enumerate(zip(labels,durations,strict=True)):
            name = 'Surface'+uuid4().hex[:8]
            self.apps.append(name)
            if i in (0,1):
                self.c.grants[name+'.desktop']='titles'
                self.c.a.rules["levels"][name+".desktop"]="titles"
            event = dict(app=name,app_id=name+'.desktop',category='Office',event_id=str(i),
                         at=now.astimezone().isoformat(),seconds=seconds,title=label)
            self.assertTrue(w.submit(sid,event,permission='title',save_titles=True))
            now += timedelta(seconds=seconds)
        w.request('flush').result(3)

    def test_facts(self):
        self.load()
        for i,expected in [(5,A[3]),(6,A[4]),(9,A[3]),(10,'verify'),(63,'verify'),(64,'contents')]:
            with self.subTest(case=i):
                self.assertIn(expected,self.ask(question(i))['answer']['fact'])
        self.assertIn('5 min 30 s',self.ask(question(8))['answer']['fact'])
        self.assertFalse(self.batches)

    def test_subject(self):
        self.load()
        named = self.ask(question(2))
        self.assertEqual([m['label'] for m in named['members'] if m['included']],A[:4])
        self.assertIn('09:00',self.ask('When did I first see it?')['answer']['fact'])
        self.assertEqual(self.ask(question(13))['measurement']['seconds'],270)
        self.assertIn(A[-1],self.ask(question(14))['answer']['fact'])
        apps = self.ask(question(15))['answer']['fact']
        for name in self.apps[:4]:
            self.assertIn(name,apps)
        self.assertIn(A[3],self.ask(question(16))['answer']['fact'])
        self.assertEqual(self.ask('How long?')['measurement']['seconds'],270)
        self.assertEqual(len(self.batches),1)
        self.assertIn('09:01',self.ask('When did I first see "bread baking"?')['answer']['fact'])
        self.assertEqual(self.ask('How long on "bread baking"?')['measurement']['seconds'],135)

    def test_broad(self):
        self.load()
        for i in [1,3,4,60,62,65]:
            with self.subTest(case=i):
                result = self.ask(question(i))
                self.assertEqual([m['label'] for m in result['members'] if m['included']],A[:4])
                if i==1:
                    self.assertIn(A[4],result['answer']['fact'])

    def test_generalize(self):
        for i in range(20,29):
            with self.subTest(case=i):
                labels = question(i).split(', ')
                self.load(labels+['Transit timetable','Text size preferences'],related=(0,1,2))
                for q in ('What was I exploring?', 'What was I working on?'):
                    result = self.ask(q)
                    self.assertEqual({m['label'] for m in result['members'] if m['included']},set(labels))
                prep = self.c.request('prepare-forget', scope={'everything':True})
                self.c.request('confirm-forget', ticket=prep['ticket'])
                self.c.wait(lambda: not self.c.a.cleaning)
                self.c.enable()

    def test_time_and_edits(self):
        self.load()
        for i in [7,52,57]:
            r = self.ask(question(i))
            self.assertEqual(r['measurement']['seconds'],270)
            self.assertIn('4 min 30 s',r['answer']['fact'])
            self.assertNotIn('ticket',r)
        for seconds in [195,270]:
            r = self.c.ask('adjust',revision=r['revision'],index=2)
            self.assertEqual(r['measurement']['seconds'],seconds)
        self.assertIn('09:00', self.ask(question(53))['answer']['fact'])
        self.assertIn('Which', str(self.ask(question(54))))
        self.assertIn('date', str(self.ask(question(58))))
        self.assertEqual(self.ask(question(56))['measurement']['seconds'],270)

    def test_expire_clear(self):
        self.load()
        self.ask(question(2))
        with patch('time.monotonic',return_value=time.monotonic()+601):
            self.assertIn('Which',str(self.ask('When did I first see it?')))
        self.ask(question(2))
        self.c.ask('cancel')
        self.assertIn('Which',str(self.ask('When did I first see it?')))
        self.assertIn(A[-1],str(self.ask(question(6))))

    def test_return(self):
        self.load(B,(120,60,120,60,120),(0,2,4))
        self.c.options['hybrid-minilm']=False
        for i in [37,38,39,40,41,59]:
            with self.subTest(case=i):
                r=self.ask(question(i))
                if i in (38,40):
                    self.assertIn('Possible',r['answer']['fact'])
                    self.assertIn(B[1],str(r['facts']))
                    self.assertIn(B[3],str(r['facts']))
                elif i in (39,59):
                    self.assertEqual(r['measurement']['seconds'],360)
                else:
                    self.assertIn(B[-1],r['answer']['fact'])
        self.assertIn('8 min 0 s',str(self.ask(question(8))))

    def test_changed_registration_invalidates_send(self):
        self.load()
        self.c.hosted()
        plan = self.ask(question(2))
        self.assertEqual(len(plan['review']),1)  # one direct eligible title
        self.c.s.registry = lambda app,name: 'apps'
        result=self.c.ask('confirm',ticket=plan['ticket'])
        self.assertNotIn('ticket',result)
        self.assertIsNone(self.c.h.plan)
        self.c.http.assert_not_called()
        self.c.keys.assert_not_called()

    def test_keyword_switch_and_scope(self):
        self.load()
        self.c.options['hybrid-minilm'] = False
        result = self.ask(question(1))
        self.assertIn(A[-1],result['answer']['fact'])
        self.assertIn('bread baking',result['answer']['interpretation'].casefold())
        self.assertEqual(self.ask(question(7))['measurement']['seconds'],135)
        self.assertFalse(self.batches)

    def test_spread_across_interval(self):
        labelled = [f'Anchor topic {i}' if i%2==0 and i<12 else f'Observation {i}' for i in range(40)]
        self.load(labelled,[15]*40,())
        self.ask('Find anchor topic')
        batch = self.batches[0]
        self.assertEqual(len(batch),12)
        for i in range(0,40,10):
            self.assertTrue(set(batch).intersection(labelled[i:i+10]),i)

    def test_abort_preserves_local_answer(self):
        self.load()
        self.c.hosted()
        review = self.ask(question(2))
        callbacks, received = [], []
        self.c.h.worker.start = lambda _,job,callback,timeout: callbacks.append(callback)
        t = self.c.s.timeline
        self.c.h.request(dict(op='hybrid',action='confirm',ticket=review['ticket'],session=t.session,
                              generation=t.generation),received.append)
        self.assertEqual(len(callbacks),1)
        self.c.ask('abort')
        self.assertIn('Cancelled',received[0]['answer']['fallback'])
        self.assertNotIn('ticket',received[0])
        self.assertEqual(received[0]['measurement']['seconds'],270)
        callbacks[0](dict(status='late'))
        self.assertEqual(self.ask('How long?')['measurement']['seconds'],270)
        self.assertEqual(len(received),1)
        self.assertEqual(len(callbacks),1)
        self.c.http.assert_not_called()

    def test_restart_purge_and_pending_deletion(self):
        self.load()
        self.c.hosted()
        review = self.ask(question(2))
        self.assertTrue(self.c.h.prior and self.c.h.plan)
        self.c.reopen()
        self.assertIsNone(self.c.h.prior)
        self.assertIsNone(self.c.h.plan)
        self.c.ask('confirm',ticket=review['ticket'])
        self.c.http.assert_not_called()
        self.assertEqual(self.ask(question(7))['measurement']['seconds'],270)
        callbacks, pending = [], []
        self.c.h.worker.start = lambda _,job,callback,timeout: callbacks.append(callback)
        t = self.c.s.timeline
        self.c.h.request(dict(action='search',question=question(2),session=t.session,
                              generation=t.generation,**self.c.dates),pending.append)
        self.c.wait(lambda:callbacks)
        prep = self.c.request('prepare-forget',scope={'day':self.c.day})
        self.c.request('confirm-forget',ticket=prep['ticket'])
        self.c.wait(lambda:not self.c.a.cleaning)
        callbacks[0](dict(refs=[],retrieval='lexical',warning=''))
        self.c.enable()
        self.assertEqual(len(pending),1)
        self.assertNotIn(A[1],str(pending))
        self.assertFalse(self.c.h.prior or self.c.h.plan)
        self.assertNotIn(A[1],str(self.ask(question(6))))

    def test_interrupted_subject(self):
        self.load(['Distant field notes','Red ink','Distant field map',
                   'Other common topic','Other common topic draft'],(60,30,60,300,400),(0,2))
        self.ask('What was I researching about distant field?')
        for q in ('What interrupted my research?', 'What interrupted distant field?'):
            r=self.ask(q)
            self.assertIn('Red ink',r['answer']['fact'])
            self.assertNotIn('Other common topic',r['answer']['fact'])

    def test_undo(self):
        self.load()
        r = self.ask(question(7))
        changed = self.c.ask('adjust',revision=r['revision'],index=2)
        self.assertTrue(changed['canUndo'])
        undo = self.c.ask('undo-adjust', revision=changed['revision'])
        self.assertEqual(undo['measurement']['seconds'],270)
        self.assertFalse(undo['canUndo'])
        self.assertNotEqual(changed['revision'],undo['revision'])
        self.assertIn('replaced', self.c.ask('undo-adjust', revision=changed['revision'])['status'])

    def test_day_comparison(self):
        self.load()
        yesterday = (datetime.fromisoformat(self.c.day)-timedelta(days=1)).date().isoformat()
        w=self.c.a.writer
        self.assertTrue(w.submit(w.begin(),dict(app_id='unseen.desktop',app='Unseen',category='Office',
            event_id='one',title='Invented visit',seconds=23,
            at=datetime.fromisoformat(yesterday+'T09:00').astimezone().isoformat()),
            permission='title',save_titles=True))
        w.request('flush').result(3)
        self.c.hosted()
        self.c.reopen()
        self.assertIsNone(self.c.h.prior)
        previous = self.c.ask(question=question(82))
        self.assertEqual(previous['overview']['seconds'],23)
        result=self.c.ask(question='Compare today and yesterday')
        self.assertEqual(result['overview']['days'],{yesterday:23,self.c.day:330})
        for day in [yesterday,self.c.day]:
            self.assertIn(day,result['answer']['fact'])
        self.assertIn('ticket',result)
        self.assertNotIn('330',result['preview'])
        self.assertNotIn('Invented visit',result['preview'])

    def test_daily(self):
        self.load()
        for i in [51,55,79,80,81]:
            with self.subTest(case=i):
                r = self.ask(question(i))
                self.assertEqual(r['overview']['seconds'],330)
                self.assertEqual(r['overview']['groups'][0]['seconds'],90)
        self.assertNotIn(A[0],str(self.c.ask(question=question(82))))

    def test_review_scope(self):
        self.load()
        self.c.hosted()
        self.c.options['hybrid-summaries']=True
        for i in [60,61,62,65]:
            with self.subTest(case=i):
                r = self.ask(question(i))
                self.assertIn('ticket',r)
                self.assertEqual(r['question'],question(i))
                for title in A[2:]:
                    self.assertNotIn(title,r['preview'])
                self.c.h.catalogue = None
                text = 'The titles suggest a possible interest in kneading dough and bread baking.'
                step = 'You could compare kneading dough and bread baking.'
                reply = self.c.approve(r,dict(interpretations=[dict(text=text,evidence=['e1','e2'])],
                    suggestion=dict(text=step,evidence=['e1','e2'])))
                self.assertEqual(self.c.http.call_args.args[2],r['preview'].encode())
                self.assertTrue(reply['ai'],reply['answer']['fallback'])
                self.assertEqual(reply['answer']['interpretation'],text)
                self.assertEqual(reply['answer']['suggestion'],step)
                if 'measurement' in r:
                    self.assertEqual(reply['measurement']['seconds'],270)
                    self.assertIn('4 min 30 s',reply['answer']['fact'])



class Pairs(live.HybridHarness,unittest.TestCase):
    add = live.PhaseFive.add

    def test_live_boundaries(self):
        self.clock = int(time.time())-3600
        self.s.timeline.wall = lambda: datetime.fromtimestamp(self.clock).astimezone().isoformat()
        self.s.timeline.clock = lambda: self.clock
        self.visit(title='Plant layout')
        self.clock += 300
        self.step('invalidate')
        self.step('gap')
        self.clock += 180
        self.visit(title='Plant layout revised')
        self.clock += 15
        self.visit(title='Other')
        self.assertIn('5 min 15 s',self.ask(question='How long on plant layout?')['answer']['fact'])
        self.assertFalse(self.h.plan)
        self.s.dispatch(dict(version=2,op='off'))
        self.clock += 300
        self.assertFalse(self.h.prior or self.h.plan or self.s.timeline.spans)

    def test_confirmed_research_and_goal_boundaries(self):
        self.clock = int(time.time())-3600
        self.s.timeline.wall = lambda: datetime.fromtimestamp(self.clock).astimezone().isoformat()
        self.s.timeline.clock = lambda: self.clock
        def activity(**args):
            return live.PhaseFive.activity(self, **args)
        ids = [self.add(title,duration) for title,duration in zip(B,[2,1,2,1,2])]
        first = activity()
        goal = activity(action='create',revision=first['revision'],name='Laptop research',
                        items=ids[::2])['goals'][0]['id']
        self.assertIn('6 min 0 s',self.ask('duration',goal=goal)['answer']['fact'])
        self.assertEqual(self.ask(question=question(39))['measurement']['seconds'],360)
        self.assertIn('8 min 0 s',self.ask('duration')['answer']['fact'])

    def test_network_loss_without_retry_or_substitution(self):
        from doodle_hybrid.engine import EMBED_MODEL
        self.visit(title='Transit atlas')
        self.provider='nvidia'
        self.options['hybrid-sharing']=True
        plan = self.ask(question='Transit')
        self.keys.side_effect = None
        self.keys.return_value = 'x'*32
        self.http.side_effect = ConnectionError()
        result=self.ask('confirm',ticket=plan['ticket'])
        self.assertEqual(self.http.call_count,1)
        self.assertIn('Transit',str(result['facts']))
        self.assertIn('Transit',str(self.ask('last')['facts']))
        self.assertEqual(self.http.call_count,1)
        self.options.update({'hybrid-minilm':True,'hybrid-sharing':False})
        self.http.side_effect = [{'cloud':{'disabled':True}}, {'models':[{'name':EMBED_MODEL}]},
            {'details':{'format':'gguf'},'capabilities':['embedding']},
            {'embeddings':[[1, 0], [1, 0]]}]
        local=self.ask(question='Transit')
        self.assertEqual(local['answer']['retrieval'],'Local MiniLM')
        self.assertNotIn('ticket',local)
        self.assertTrue(all(c.args[0].host=='127.0.0.1' for c in self.http.call_args_list[1:]))
        self.assertEqual(self.http.call_count,5)

    def test_undo_separation(self):
        self.clock = int(time.time())-3600
        self.s.timeline.wall = lambda: datetime.fromtimestamp(self.clock).astimezone().isoformat()
        self.s.timeline.clock = lambda: self.clock
        def activity(**args):
            return live.PhaseFive.activity(self, **args)
        ids = [self.add(label,1) for label in ('Paper patterns guide','Paper patterns draft')]
        def paired():
            return self.ask(question='Are these activities related?',pair=ids)['related']
        self.assertTrue(paired())
        activity(action='separate',items=ids,revision=activity()['revision'])
        self.assertFalse(paired())
        activity(action='undo',revision=activity()['revision'])
        self.assertTrue(paired())

    def test_selected_pair(self):
        self.clock = int(time.time())-3600
        self.s.timeline.wall = lambda: datetime.fromtimestamp(self.clock).astimezone().isoformat()
        self.s.timeline.clock = lambda: self.clock
        for i in range(29,37):
            with self.subTest(case=i):
                labels = question(i).split(' / ')
                pair = [self.add(s,1) for s in labels]
                self.options['hybrid-minilm'] = True
                # Controlled angular separation. Never infer a link from one homonym alone.
                score = .94 if i in (34,35) else .05
                import math
                self.enterContext(patch('companion.hybrid_worker.embed', return_value={
                    'embeddings':[[1,0],[1,0],[score,math.sqrt(1-score**2)]]}))
                for noise in (False, True):
                    if noise:
                        self.add('Unrelated third window',1)
                    r = self.ask(question='Are these activities related?',pair=pair)
                    self.assertEqual(len(r['facts']),2)
                    self.assertNotIn('third window',str(r))
                    self.assertEqual(r['related'],i in (34,35))
