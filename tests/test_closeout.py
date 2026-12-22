"""No desktop, network, wall clock changes or credentials."""
import unittest
from unittest.mock import Mock, patch
from gi.repository import GLib
from tests import test_recovery as recovery
from companion.sources import Playback, Sources, PREFIX


class Privacy(unittest.TestCase):
    def test_late_playback_after_focus_invalidation(self):
        sources = Sources(None, Mock())
        with patch('companion.sources.Gio.bus_watch_name_on_connection',return_value=1):
            player = Playback(sources, PREFIX+'fixture', {}, True)
        player.details = True
        from companion.service import Service
        service = Service.__new__(Service)
        service.sources = sources
        service.bus = Mock()
        service.core = Mock()
        service.appeared(None,None,':1.2')
        service.dispatch(dict(op='start',version=2,mode='titles',permissions={}))
        sources.players.append(player)
        sources.active = True
        player.owner = ':1.88'
        player.status(GLib.Variant('s','Playing'))
        callback = sources.bus.call.call_args.args[-1]
        t = service.timeline
        service.dispatch(dict(op='invalidate',version=2,seq=1,generation=1,session=t.session))
        meta = GLib.Variant('a{sv}',{'xesam:title':GLib.Variant('s','Delayed Canary')})
        sources.bus.call_finish.return_value.get_child_value.return_value.get_variant.return_value=meta
        callback(sources.bus,None)
        self.assertNotIn('Delayed Canary',str(sources.events))


class Timing(unittest.TestCase):
    setUp = recovery.RecoveryTests.setUp
    boot = recovery.RecoveryTests.boot
    start = recovery.RecoveryTests.start
    read = recovery.RecoveryTests.read
    advance = recovery.RecoveryTests.advance

    def test_conflicting_checkpoint_cannot_extend_either_clock(self):
        from datetime import datetime
        from doodle_memory import History
        from tests.test_recovery import EDITOR, POLICY, T, UTC
        with History(self.root,clock=lambda:T+20) as db:
            event=dict(EDITOR,event_id='one',at=datetime.fromtimestamp(T,UTC).isoformat(),
                       seconds=5,confirmed_ms=4100,offset_ms=450)
            self.assertTrue(db.record(event,session='fixture',**POLICY))
            for change in [dict(title='another'),dict(offset_ms=451),dict(segment=2)]:
                other=dict(event,seconds=6,confirmed_ms=5550,**change)
                self.assertFalse(db.record(other,session='fixture',**POLICY))
            self.assertEqual(db.recent()[0]['seconds'],4.1)
            self.assertEqual(db.db.execute('SELECT end_s-start_s FROM spans').fetchone()[0],4)

    def test_daily_rollup_excludes_overlaps_and_uncertain_time(self):
        from datetime import datetime
        from doodle_memory import History
        from tests.test_recovery import EDITOR, POLICY, T, UTC
        with History(self.root,clock=lambda:T+30) as db:
            for i,(start,length,kind) in enumerate([(0,5,'foreground'),(2,5,'foreground'),
                                                    (3,2,'idle'),(4,2,'unknown')]):
                event=dict(EDITOR,event_id=str(i),at=datetime.fromtimestamp(T+start,UTC).isoformat(),
                           seconds=length,activity=kind)
                self.assertTrue(db.record(event,session='fixture',**POLICY))
            day=db.summary()[0]
            for rollup in (day,db.breakdown(day=day['day'])[0]):
                self.assertEqual(rollup['screen_seconds'],7)
                self.assertEqual(rollup['focus_seconds'],4)
                self.assertEqual(rollup['idle_seconds']+rollup['unknown_seconds'],3)

    def test_repeated_short(self):
        for _ in range(20):
            self.advance(.45)
            self.start()
            self.advance(4.55)
            self.tracker.finish().result(3)
        rows=self.read()
        self.assertEqual(len(rows),20)
        self.assertAlmostEqual(sum(r['seconds'] for r in rows),91,places=3)
        self.assertEqual(self.read('summary')[0]['focus_seconds'],91)

    def test_one_second_and_checkpoint(self):
        for n in (1,2,5,10,30,60):
            self.advance(.45)
            self.start()
            if n>30:
                self.advance(30)
                for _ in range(2):
                    self.tracker.checkpoint('editor','foreground').result(3)
            self.advance(n-.45-(30 if n>30 else 0))
            self.tracker.finish().result(3)
            self.assertAlmostEqual(self.read()[0]['seconds'],n-.45,places=3)
        self.assertEqual(len(self.read()),6)

    def test_mixed_restart_midnight_discard_and_cascade(self):
        from datetime import datetime
        from doodle_memory import History, RETENTION
        from tests.test_recovery import T, UTC, EDITOR, POLICY
        sid=self.w.begin()
        legacy=dict(EDITOR,event_id='legacy',seconds=3,at=datetime.fromtimestamp(T-10,UTC).isoformat())
        self.assertTrue(self.w.submit(sid,legacy,**POLICY))
        self.advance(43200-.75)
        self.start()
        self.advance(1.25)
        self.tracker.shutdown(confirmed=True).result(3)
        with History(self.root,clock=lambda:self.wall) as db:
            self.assertEqual([r['seconds'] for r in db.recent()],[.5,.75,3])
            self.assertEqual(db.db.execute('PRAGMA user_version').fetchone()[0],3)
            self.assertFalse(db.db.execute('PRAGMA foreign_key_check').fetchall())
            # Schema 3 positional writes still work and have no invented precision.
            self.assertEqual(db.db.execute('SELECT count(*) FROM span_clock').fetchone()[0],2)
            db.forget(session=self.token)
            self.assertEqual(db.db.execute('SELECT count(*) FROM span_clock').fetchone()[0],0)
            self.assertEqual(db.recent()[0]['seconds'],3)
        self.boot()
        self.start()
        self.advance(4.25)
        self.tracker.finish().result(3)
        self.advance(RETENTION+1)
        self.assertEqual(self.read(),[])
        self.w.request('close').result(3)
        with History(self.root,clock=lambda:self.wall) as db:
            self.assertEqual(db.db.execute('SELECT count(*) FROM span_clock').fetchone()[0],0)

    def test_checkpoint_extension_within_second_and_transport(self):
        self.start()
        self.advance(4.1)
        self.tracker.checkpoint('editor','foreground').result(3)
        self.advance(.49)
        self.tracker.finish(transport_ms=40).result(3)
        self.assertEqual([r['seconds'] for r in self.read()],[4.55])
        self.start()
        self.advance(.3)
        self.tracker.discard()
        self.assertEqual(len(self.read()),1)


from tests import test_hybrid_service, test_english58


class Interaction(test_hybrid_service.HybridHarness, unittest.TestCase):
    def test_permission_change_before_shell_pause(self):
        self.visit()
        self.s.access=Mock()
        self.s.timeline.lookup={'pid':42}
        self.s.observe()
        callback=self.s.access.start.call_args.args[2]
        self.grants['code.desktop']='ignore'
        self.a.configure(self.preferences,'permissions')
        callback({'label':'Delayed Canary'})
        self.assertIsNone(self.s.pending)
        self.assertIsNone(self.s.timeline.lookup)

    def test_gap_is_persistent_and_cannot_link_returns(self):
        from datetime import date
        for i in range(2):
            self.visit(title='Repeated topic')
            self.clock+=4.55
            self.pulse('boundary')
            if i==0:
                self.step('invalidate')
                self.step('gap')
                self.clock+=8
        day=date.fromtimestamp(self.clock).isoformat()
        rows=self.a.writer.request('hybrid_rows',first=day,last=day,select=list,duration=True).result(3)
        self.assertEqual(len(rows),2)
        self.assertNotEqual(rows[0]['segment'],rows[1]['segment'])
        self.assertAlmostEqual(sum(r['end_s']-r['start_s'] for r in rows),9.1,places=3)

    def test_confirmed_live_and_saved_totals(self):
        from datetime import date
        self.clock-=120
        self.s.timeline.clock=lambda:self.clock
        for i in range(20):
            self.clock+=.45
            self.visit(title=f'Notebook {i}')
            self.clock+=4.55
            self.pulse('boundary')
            self.step('invalidate')
        day=date.fromtimestamp(self.clock).isoformat()
        for scope in ({},dict(first=day,last=day)):
            result=self.ask(question='How long on "notebook"?',englishVersion=1,**scope)
            self.assertEqual(result['measurement']['seconds'],91)


class Clarification(unittest.TestCase):
    setUp=test_english58.Integration.setUp
    ask=test_english58.Integration.ask
    use_bge=test_english58.Integration.use_bge

    def test_identical_budget_titles_have_distinct_confirmed_links(self):
        from companion import intelligence
        from doodle_hybrid import Evidence
        from doodle_hybrid.discovery import returns
        rows = [Evidence('a',10,'Budget',group='repairs',goal_match=True,seconds=5),
                Evidence('b',20,'Budget',group='event',seconds=9)]
        self.assertEqual(returns(rows,[0],[0,1]),[0])
        subject = intelligence.resolve(rows,{},decision=dict(accepted=[0,1],possible=[]))
        self.assertEqual(subject.accepted,{'a'})
        self.assertEqual(intelligence.measure(rows,[],subject,True)[1]['seconds'],5)

    def test_bare_terms_without_context(self):
        from tests.test_phase57 import Queries
        self.use_bge()
        Queries.load(self,['Tickets','Notes','Quotes','List'],[5]*4)
        with patch('companion.bge_worker.score',return_value=dict(query=[],pairs=[.88]*6,truncated=0)):
            for hidden in ('a','b'):
                self.c.ask('cancel')
                answer=self.ask('Which activities might be related?')
                self.assertNotIn('measurement',answer)
                self.assertIn('Which titles',answer['answer']['fact'])

    def test_keep_separate_and_revision(self):
        from tests.test_phase57 import Queries
        from itertools import combinations
        self.use_bge()
        Queries.load(self,['Invitation drafts','Guest list','Quotes','Sports news'],[5]*4)
        def scores(labels,topic):
            self.assertFalse(topic)
            def edge(a,b):
                if 'Sports news' in (a,b):
                    return .45
                if 'Quotes' in (a,b):
                    return .59 if 'Guest list' in (a,b) else .48
                return .78
            return dict(query=[],pairs=[edge(a,b) for a,b in combinations(labels,2)],truncated=0)
        with patch('companion.bge_worker.score',side_effect=scores):
            r=self.ask('Which activities might be related?')
            self.assertEqual(r['measurement']['seconds'],10)
            self.assertEqual(r['measurement']['possible'],5)
            self.assertIn('Does “Quotes”',r['answer']['fact'])
            i=next(i for i,m in enumerate(r['members']) if m['label']=='Quotes')
            keep=self.c.ask('adjust',revision=r['revision'],index=i,keepSeparate=True)
            self.assertEqual(keep['measurement']['possible'],0)
            self.assertNotIn('answer',self.c.ask('adjust',revision=r['revision'],index=i))
            edit=self.c.ask('adjust',revision=keep['revision'],index=0)
            undo=self.c.ask('undo-adjust',revision=edit['revision'])
            self.assertEqual(undo['measurement']['possible'],0)
            self.assertEqual(self.ask('How long on it?')['measurement']['seconds'],10)
