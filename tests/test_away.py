"""Synthetic Phase 6.4 decisions. No desktop or user store."""
from tests.test_timeline import Session
from tests.test_events import sample
from companion.proactive import Returns, Away
from companion.activities import Activities


class Cases(Session):
    def setUp(self):
        super().setUp()
        self.ms = 0
        self.r = Returns(lambda:self.ms)
        self.r.mode('cue')
        self.r.set_quick(True)
        self.a = Away(self.r)
        self.a.mode('cue')
        self.b = Activities()
        self.home = sample(pid=1)
        self.other = sample(pid=2)
        self.goto(self.home)
        self.mark()
        self.accept('mark')
        self.goto(self.other)

    def accept(self,op):
        self.r.accept(self.t,op,self.b)
        self.a.accept(self.t,op,self.b)

    def goto(self,row):
        self.do('invalidate')
        self.accept('invalidate')
        self.do('focus',**row)
        self.accept('focus')
        self.t.enrich(self.t.key(),dict(label='Fixture',ref=('a' if row==self.home else 'b')*32))
        self.accept('enrich')

    def choose(self,action='separate'):
        self.a.choose(self.t,self.b,action)

    def test_A06(self):
        self.choose()
        self.ms=14999
        self.assertFalse(self.a.check())
        self.ms+=1
        self.assertTrue(self.a.check())
        self.assertFalse(self.a.check())

    def test_A01(self):
        self.a.mode('off')
        self.goto(self.home)
        self.assertIsNone(self.a.deadline)
        self.assertEqual(self.r.setting,'cue')

    def test_A02(self):
        self.b.links.update({self.a.anchor:'g',self.t.current['event_id']:'g'})
        self.accept('enrich')
        self.ms=1200000
        self.assertEqual(self.a.reason,'linked_work')
        self.assertFalse(self.a.check())
        with self.assertRaises(ValueError):
            self.choose()

    def test_A03(self):
        self.ms=1200000
        self.assertEqual(self.a.relationship(),'unknown')
        self.assertFalse(self.a.check())
        self.assertFalse(self.a.decisions)

    def test_A04(self):
        self.r.away_target=600000
        self.ms=480000
        self.choose()
        self.ms+=120000
        self.assertEqual(self.a.duration(),120000)
        self.assertFalse(self.a.check())

    def test_A05(self):
        self.r.set_quick(False)
        self.choose()
        self.ms=599999
        self.assertFalse(self.a.check())
        self.ms+=1
        self.assertTrue(self.a.check())
        self.assertFalse(self.a.check())

    def test_A08(self):
        self.choose()
        self.ms=19000
        self.assertTrue(self.a.check())
        self.choose()
        self.ms+=30000
        self.assertFalse(self.a.check())
        self.assertEqual(self.a.reason,'expired')

    def test_A09(self):
        self.b.links.update({self.a.anchor:'g',self.t.current['event_id']:'h'})
        self.accept('enrich')
        self.choose()
        self.ms=8000
        self.do('invalidate')
        self.accept('invalidate')
        self.ms=10000
        self.do('focus',**sample('reference','New member'))
        self.b.links[self.t.current['event_id']]='h'
        self.accept('focus')
        self.ms=16999
        self.assertFalse(self.a.check())
        self.ms+=1
        self.assertTrue(self.a.check())
        self.assertEqual(self.a.duration(),15000)

    def test_A10(self):
        self.choose()
        self.ms=14000
        self.goto(sample(pid=1))
        self.assertFalse(self.a.deadline)
        self.choose()
        self.ms+=1000
        self.assertFalse(self.a.check())

    def test_A11(self):
        self.a.mode('evaluate')
        self.goto(self.home)
        self.mark()
        self.accept('mark')
        self.goto(self.other)
        self.choose()
        self.ms=15000
        self.assertFalse(self.a.check())
        self.assertEqual(self.a.counts['would_show'],1)
        self.assertEqual(self.r.real.count,0)
        self.goto(self.home)
        self.assertEqual(self.a.snapshot()['lastAttempt'], 'would_show')
        self.ms+=3000
        self.assertTrue(self.r.check())

    def test_A12(self):
        self.choose()
        self.ms=15000
        self.goto(self.home)
        self.assertFalse(self.a.check())
        self.ms+=3000
        self.assertTrue(self.r.check())

    def test_A19(self):
        self.goto(sample(pid=1))
        self.assertEqual(self.a.relationship(),'unknown')
        self.choose()
        self.t.enrich(self.t.key(),dict(label='New',ref='c'*32))
        self.accept('enrich')
        self.assertFalse(self.a.deadline)
        self.assertEqual(self.a.relationship(),'unknown')
        self.start()
        self.accept('start')
        self.assertFalse(self.a.decisions)


class Transport(Session):
    def setUp(self):
        from tests.test_archive import HistoryIntegration
        self.h=HistoryIntegration()
        self.h.setUp()
        self.addCleanup(self.h.doCleanups)
        self.s=self.h.s
        from unittest.mock import Mock
        self.s.access=Mock()
        self.store=self.h.a
        self.r=self.store.returns
        self.ms=0
        self.r.clock=lambda:self.ms
        self.r.mode('cue')
        self.a=self.store.away
        self.a.mode('cue')
        self.h.grants['reference.desktop']='titles'
        self.h.grants['reviewer.desktop']='labels'
        self.home=sample(pid=1)
        self.other=sample('reference','Separate item')
        self.begin()

    def begin(self):
        self.s.dispatch(dict(version=2,op='start',mode='titles',permissions=self.h.grants))
        self.t=self.s.timeline
        self.control('quick-start')
        self.goto(self.home)
        self.h.step('mark',event_id=self.t.key()[-1])
        self.h.step('notes',goal='',note='Saved step')
        self.goto(self.other)
        self.scope=dict(kind='away',event=self.t.key()[-1],candidate=self.store.choice)
        hint=self.control('separate',**self.scope)['reminder']
        self.offer=dict(self.scope,candidate=hint['candidate'])
        self.ms+=15000

    def control(self,action,**data):
        return self.h.request('reminder',session=self.t.session,generation=self.t.generation,
                              action=action,**data)

    def goto(self,row):
        self.h.step('invalidate')
        self.h.step('focus',**row)
        if row==self.home:
            self.s.access.start.call_args.args[2](dict(label='Anchor',ref='a'*32))
            self.h.step('enrich',event_id=self.t.key()[-1])

    def act(self,action):
        return self.control(action,**self.offer)

    def show(self):
        self.assertTrue(self.act('check')['offer'])
        self.assertTrue(self.act('shown')['ok'])
        self.assertFalse(self.act('shown'))

    def test_A13(self):
        self.show()
        self.act('dismiss')
        self.ms+=60000
        self.goto(self.home)
        self.assertFalse(self.r.pending)
        self.assertEqual(self.r.real.count,1)

    def test_A14(self):
        self.show()
        self.act('working')
        self.assertEqual(self.a.relationship(),'related')
        scope=dict(self.scope,candidate=self.store.choice)
        self.control('undo',**scope)
        self.assertFalse(self.a.deadline)
        self.goto(sample('reference','Different'))
        self.assertFalse(self.control('related',**scope))
        self.assertFalse(self.act('review'))

    def test_A15(self):
        self.show()
        self.act('break')
        self.assertTrue(self.a.breaking())
        self.goto(self.home)
        self.assertFalse(self.r.pending)
        self.assertIsNotNone(self.t.view()['mark'])
        self.control('end-break',kind='away')
        self.assertFalse(self.a.breaking())
        self.assertFalse(self.a.deadline)
        self.begin()
        self.ms+=30000
        self.a.break_until=self.ms+30000
        self.goto(self.home)
        self.ms+=30001
        self.assertFalse(self.a.check())
        self.assertFalse(self.r.pending)

    def test_A16(self):
        self.assertTrue(self.act('check')['offer'])
        self.assertFalse(self.r.real.reserve(self.ms,'login'))
        self.act('abort')
        self.assertEqual(self.r.real.count,0)
        self.assertFalse(self.act('shown'))
        self.assertTrue(self.r.real.reserve(self.ms,'group'))

    def test_A17(self):
        self.show()
        self.a.mode('off')
        self.a.mode('cue')
        self.assertFalse(self.r.real.available(self.ms,True))
        self.r.real.count=3
        self.assertFalse(self.r.real.available(self.ms+1800000))

    def test_A18(self):
        for action in ('gap','unmark','revoke','erase','finish','owner'):
            self.begin()
            self.assertTrue(self.act('check')['offer'])
            if action=='gap':
                self.h.step('invalidate')
                self.h.step('gap')
            elif action=='unmark':
                self.h.step('unmark')
            elif action=='revoke':
                self.t.policy.clear()
            elif action=='erase':
                self.store.cleaning=True
            elif action=='finish':
                self.store.book.revision='changed'
            else:
                self.store.reset_returns()
            self.assertFalse(self.act('shown').get('ok'))
            self.assertFalse(self.act('review').get('note'))
            self.assertFalse(self.store.candidate)
            self.store.cleaning=False

    def test_A20(self):
        for reason in ('dnd','idle_unknown','fullscreen','hidden','sharing','busy','overview'):
            self.begin()
            self.control('abort',**self.offer,reason=reason)
            self.assertFalse(self.act('check'))
            self.assertEqual(self.a.reason,reason)
            self.assertFalse(self.r.real.count)

    def test_A21(self):
        from unittest.mock import patch
        from contextlib import ExitStack
        for saved in (False,True):
            if saved:
                self.h.options['history-titles']=False
                self.h.enable()
            self.ms+=1800000
            self.begin()
            with ExitStack() as stack:
                calls=[stack.enter_context(patch(name,side_effect=AssertionError(name))) for name in
                       ('companion.worker.Worker.start','companion.credentials.store',
                        'companion.inference.request','socket.socket.connect','doodle_memory.Writer.request')]
                self.show()
                self.assertTrue(all(not c.called for c in calls))

    def test_A22(self):
        self.show()
        self.assertEqual(self.act('open'),{'ok':True,'away':True,'quick':True})
        review=self.act('review')
        self.assertEqual(review['note'],'Saved step')
        self.assertEqual(review['seconds'],15)
        self.assertNotIn('Separate item',str(review))
        self.act('abort')
        self.assertFalse(self.act('review'))

    def test_A23(self):
        self.control('quick-stop')
        self.assertFalse(self.act('check'))
        self.assertFalse(self.a.deadline)
        self.assertEqual(self.r.away_target,600000)

    def test_A24(self):
        for _ in range(1000):
            self.begin()
            self.act('abort')
            self.assertFalse(self.store.candidate or self.r.real.hold)
            self.a.mode('off')
            self.a.mode('cue')

    def test_kind_mismatch(self):
        self.assertFalse(self.control('check',event=self.offer['event'],candidate=self.offer['candidate']))
        with self.assertRaises(ValueError):
            self.control('check',**self.offer,elapsed=1200000)
