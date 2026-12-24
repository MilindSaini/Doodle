import unittest
from tempfile import TemporaryDirectory
import os
from unittest.mock import Mock, patch
from companion.core import Recall
from companion.service import Service
from tests.test_events import sample


class Dispatch(unittest.TestCase):
    def setUp(self):
        profile = TemporaryDirectory()
        self.addCleanup(profile.cleanup)
        env = patch.dict(os.environ, XDG_CONFIG_HOME=profile.name, XDG_DATA_HOME=profile.name)
        env.start()
        self.addCleanup(env.stop)
        self.s = Service.__new__(Service)
        self.s.core = Recall()
        self.s.bus = Mock()
        self.s.appeared(None, None, ':1.1')
        self.s.access = Mock()
        self.start = dict(version=2, op='start', mode='titles', permissions={'reviewer.desktop': 'labels'})
        self.s.dispatch(self.start)

    def step(self, op, **data):
        t = self.s.timeline
        return self.s.dispatch(dict(version=2, op=op, session=t.session,
                                    seq=t.seq+1, generation=t.generation+(op == 'invalidate'), **data))

    def test_revocation_and_focus(self):
        self.step('invalidate')
        event = self.step('focus', **sample(pid=9))['current']
        done = self.s.access.start.call_args.args[2]
        done(dict(label='Old', ref='a'*32))
        done(dict(label='New', ref='b'*32))
        self.s.bus.emit_signal.assert_called_once()
        self.assertIsNone(self.s.timeline.current['tab_label'])
        current = self.step('enrich', event_id=event['event_id'])['current']
        self.assertEqual(current['tab_label'], 'New')
        self.step('invalidate')
        self.step('focus', **sample(pid=10))
        done(dict(label='Late'))
        self.assertIsNone(self.s.pending)
        self.s.dispatch(dict(self.start, permissions={}))
        done(dict(label='Revoked'))
        self.assertIsNone(self.s.pending)
        self.assertFalse(self.s.timeline.spans)

    def test_no_optional_io_or_title_bypass(self):
        self.s.dispatch(dict(self.start, mode='apps'))
        self.step('invalidate')
        with self.assertRaises(ValueError):
            self.step('focus', **sample(pid=3))
        self.step('focus', **sample(title=''))
        self.s.access.start.assert_not_called()
        self.assertFalse(self.s.summaries.worker.proc)

    def test_optional_result_cannot_survive_correction(self):
        self.step('invalidate')
        first = self.step('focus', **sample(title='JWT authentication'))['current']
        self.step('mark', event_id=first['event_id'])
        self.step('invalidate')
        second = self.step('focus', **sample(title='JWT authentication reference'))['current']
        model = self.s.summaries
        model.worker = Mock()
        preview = self.step('preview', provider='local', model='fixture:1b', limit=2,
                            demo=False)['model']
        with patch('companion.summaries.reserve'):
            self.step('confirm', ticket=preview['ticket'])
        done = model.worker.start.call_args.args[2]
        self.step('correct', event_id=second['event_id'], choice='separate')
        done({'links': [['e2', ['authentication', 'jwt']]]})
        self.s.bus.emit_signal.assert_not_called()
        self.assertEqual(self.step('recall')['model']['status'], 'Local rules')

    @patch('companion.service.GLib.source_remove')
    @patch('companion.service.GLib.timeout_add', return_value=77)
    @patch('companion.service.configuration.path', side_effect=OSError)
    def test_review_invalidated_with_unavailable_file_monitor(self, path, schedule, remove):
        self.s.watch_preferences()
        schedule.assert_not_called()
        self.s.summaries.ticket = 'open'
        self.s.watch_preferences()
        schedule.assert_called_once_with(1000, self.s.poll_preferences)
        with patch.object(self.s.summaries, 'changed', return_value=True):
            self.assertFalse(self.s.poll_preferences())
        self.assertIsNone(self.s.summaries.ticket)
        remove.assert_called_once_with(77)
        self.s.bus.emit_signal.assert_called_once()

    def return_sequence(self, mode, quick=False, prefs=None, away_ms=600000):
        from companion.history import Archive
        self.s.registry = None
        settings = Mock()
        settings.props.settings_schema.has_key.side_effect = lambda key: key != 'reminder-preferences'
        settings.get_boolean.return_value = False
        settings.get_value.return_value.unpack.return_value = {}
        settings.get_string.side_effect = lambda key: mode if key == 'return-assistance' else ''
        if prefs is not None:
            settings = prefs
            settings.set_string('return-assistance', mode)
        with patch('companion.history.preferences',return_value=settings), patch(
                'companion.history.Writer',side_effect=AssertionError('Unexpected storage')):
            a = self.s.archive = Archive(self.s)
        self.ms = 0
        a.returns.clock = lambda: self.ms
        self.s.dispatch(dict(self.start,permissions={'reviewer.desktop':'labels','reference.desktop':'titles'}))
        self.s.access = Mock()
        if quick:
            self.assertTrue(self.control('quick-start')['quick'])
        poster = sample(pid=111,title='Community poster')
        def visit():
            self.step('invalidate')
            e = self.step('focus',**poster)['current']['event_id']
            self.s.access.start.call_args.args[2](dict(label='Community poster',ref='a'*32))
            return self.step('enrich',event_id=e)
        self.step('mark',event_id=visit()['current']['event_id'])
        self.step('notes',goal='',note='Check the date before exporting')
        self.step('invalidate')
        self.step('focus',**sample('reference','Meal plan'))
        if quick:
            self.ms += 14999
            snapshot = self.control('stats')
            self.assertEqual(snapshot['awayMs'],14999)
            self.assertTrue(snapshot['anchor'])
            self.assertEqual(snapshot['reason'],'away')
            self.ms += 1
        else:
            self.ms += away_ms
        v = visit()
        self.assertIsNone(a.writer)
        if mode == 'off':
            self.assertNotIn('reminder', v)
            return
        self.ms += 2999 if quick else 5000
        self.req = dict(op='reminder',session=v['session'],generation=v['generation'],
                        event=v['current']['event_id'],candidate=v['reminder']['candidate'])
        return a

    def reminder(self,action,**extra):
        response = []
        self.s.archive.request(dict(self.req,action=action,**extra),response.append)
        self.assertFalse(self.s.summaries.worker.proc)
        return response[0]

    def test_silent(self):
        self.return_sequence('off')
        a = self.return_sequence('evaluate')
        self.assertFalse(self.reminder('check'))
        self.assertFalse(self.reminder('check'))
        self.assertEqual(a.returns.stats['would_show'],1)
        self.assertEqual(a.returns.real.count,0)

    def test_cue(self):
        a = self.return_sequence('cue')
        with self.assertRaises(ValueError):
            self.reminder('check', extra=1)
        self.assertFalse(self.reminder('check',candidate='00000000-0000-0000-0000-000000000000'))
        self.assertFalse(self.reminder('review'))
        self.assertTrue(self.reminder('check')['offer'])
        self.assertTrue(self.reminder('shown')['ok'])
        self.assertFalse(self.reminder('shown'))
        self.assertEqual(self.reminder('review')['note'],'Check the date before exporting')
        self.assertEqual(a.returns.real.count,1)
        self.step('unmark')
        self.assertFalse(self.reminder('review'))

    def test_snooze(self):
        a = self.return_sequence('cue')
        self.reminder('check')
        self.reminder('shown')
        self.ms += 10000
        self.reminder('later')
        self.assertEqual(a.returns.snooze[1],self.ms+1800000)
        self.assertFalse(self.reminder('review'))

    def test_expired_and_lost_reply(self):
        for stage in ('waiting','reserved','shown'):
            with self.subTest(stage=stage):
                a = self.return_sequence('cue')
                if stage != 'waiting':
                    self.reminder('check')
                if stage == 'shown':
                    self.reminder('shown')
                self.ms += 60001
                self.assertFalse(self.reminder('review') or self.reminder('shown') or self.reminder('check'))
                self.assertIsNone(a.candidate)
                self.assertEqual(a.returns.stats['ignored'],int(stage=='shown'))

    def test_privacy_vetoes(self):
        for veto in ('pending','saving','cleaning','failed','mute','mode','gap','unmark','ticket','registry','policy'):
            for shown in (False,True):
                with self.subTest(veto=veto,shown=shown):
                    a = self.return_sequence('cue')
                    if shown:
                        self.reminder('check')
                        self.reminder('shown')
                    if veto == 'pending':
                        self.s.pending = (self.s.timeline.key(),{})
                    elif veto == 'registry':
                        self.s.registry = lambda *_:'ignore'
                    elif veto == 'policy':
                        self.s.timeline.policy.clear()
                    elif veto == 'ticket':
                        a.model.ticket = 'pending'
                    elif veto == 'mute':
                        a.settings.get_boolean.return_value = True
                    elif veto == 'mode':
                        a.return_mode()
                    elif veto == 'gap':
                        self.step('invalidate')
                        self.step('gap')
                        self.req['generation'] += 1
                    elif veto == 'unmark':
                        self.step('unmark')
                    else:
                        setattr(a,veto,True)
                    self.assertFalse(self.reminder('review' if shown else 'check'))
                    self.assertIsNone(a.candidate)
                    self.assertEqual(a.returns.real.count,int(shown))

    def test_goal_only(self):
        a = self.return_sequence('cue')
        self.step('unmark')
        t = self.s.timeline
        e = t.current['event_id']
        def activity(action,**args):
            a.request(dict(op='activities',action=action,session=t.session,generation=t.generation,
                           revision=a.book.revision,**args),lambda _:None)
        activity('list')
        activity('create',items=[e],name='Exhibit')
        self.assertEqual(a.returns.anchor,e)
        poster = sample(pid=111,title='Community poster',window_ref=t.current['window_ref'])
        self.step('invalidate')
        self.step('focus',**sample('reference','Elsewhere'))
        self.ms += 600000
        self.step('invalidate')
        e = self.step('focus',**poster)['current']['event_id']
        self.s.access.start.call_args.args[2](dict(label='Community poster',ref='a'*32))
        v = self.step('enrich',event_id=e)
        self.req.update(event=e,generation=t.generation,candidate=v['reminder']['candidate'])
        self.ms += 5000
        self.reminder('check')
        self.reminder('shown')
        self.assertFalse(self.reminder('review')['marked'])
        self.assertEqual(self.reminder('mute-work')['stats']['workMute'], 'goal')
        activity('finish',id=a.book.current()['id'])
        self.assertNotIn('workMute', self.control('stats'))
        self.assertFalse(self.reminder('review'))

    def test_timing_service_reuses_real_schema_and_preserves_state(self):
        from tests.test_reminder_settings import settings_for
        from companion import reminder_preferences as timing
        settings = settings_for(self)
        timing.apply_preferences(settings, timing.Preferences(15,45))
        a = self.return_sequence('cue', prefs=settings, away_ms=900000)
        session, mark = self.s.timeline.session, self.s.timeline.mark.copy()
        self.assertTrue(self.reminder('check')['offer'])
        self.assertTrue(self.reminder('shown')['ok'])
        self.assertEqual(self.reminder('open')['longer'], 20)
        self.assertEqual(self.reminder('review')['minutes'], 15)
        self.assertEqual(self.reminder('longer')['stats']['awayTarget'], 1200000)
        self.assertEqual(timing.read_preferences(settings), timing.Preferences(20,45))
        self.assertFalse(self.reminder('longer'))
        self.assertEqual(self.s.timeline.session, session)
        self.assertEqual(self.s.timeline.mark, mark)
        self.assertEqual(a.returns.real.count, 1)
        self.assertFalse(a.returns.real.available(self.ms+1799999))
        self.assertTrue(timing.reset_preferences(settings))
        self.assertEqual(a.returns.away_target, 600000)
        self.assertEqual(a.returns.real.count, 1)
        self.assertEqual(settings.get_string('return-assistance'), 'cue')

    def test_mark_mute_and_stale_undo(self):
        a = self.return_sequence('cue')
        self.assertFalse(self.reminder('mute-work'))
        self.reminder('check')
        self.assertFalse(self.reminder('mute-work'))
        self.reminder('shown')
        result = self.reminder('mute-work')['stats']
        self.assertEqual(result['workMute'], 'mark')
        self.assertNotIn('Community poster', str(result))
        self.assertNotIn(self.s.timeline.mark['event_id'], str(result))
        self.assertFalse(self.reminder('review'))
        self.assertIn('workMute', self.control('unmute-work',revision='00000000-0000-0000-0000-000000000000'))
        self.assertNotIn('workMute', self.control('unmute-work',revision=result['muteRevision']))
        self.assertEqual(a.returns.real.count, 1)
        self.assertTrue(self.s.timeline.mark)
        self.assertFalse(a.candidate)

    def test_quiet_at_reserved_or_visible_or_waiting(self):
        from datetime import datetime
        from tests.test_reminder_settings import settings_for
        from companion import reminder_preferences as timing
        from unittest.mock import patch
        for stage in ('waiting','reserved','visible'):
            with self.subTest(stage=stage):
                settings = settings_for(self)
                timing.apply_preferences(settings,timing.Preferences(quiet=True))
                with patch('companion.history.datetime') as local:
                    local.now.return_value = datetime(2026,12,24,21,59)
                    a = self.return_sequence('cue', prefs=settings)
                    if stage != 'waiting':
                        self.assertTrue(self.reminder('check')['offer'])
                    if stage == 'visible':
                        self.assertTrue(self.reminder('shown')['ok'])
                    local.now.return_value = datetime(2026,12,24,22,0)
                    for action in ('check','shown','review','mute-work','longer'):
                        self.assertFalse(self.reminder(action))
                    self.assertEqual(self.control('stats')['quiet'], 'quiet_hours')
                    self.assertEqual(a.returns.real.count, int(stage == 'visible'))
                    self.assertIsNone(a.returns.real.hold)
                    self.assertIsNone(a.candidate)
                    self.assertTrue(self.step('recall')['mark'])
                    local.now.return_value = datetime(2026,12,25,7,0)
                    self.assertFalse(self.reminder('check'))
                    live = self.control('stats')
                    self.assertNotIn('quiet', live)
                    self.assertEqual(live['reason'], 'quiet_ended')

    def test_schedule_suppresses_automatic_only(self):
        from datetime import datetime
        from tests.test_reminder_settings import settings_for
        from companion import reminder_preferences as timing
        settings = settings_for(self)
        a = self.return_sequence('cue',prefs=settings)
        settings.set_boolean('daily-check-in', True)
        a.local_time = lambda: datetime(2026,12,24,23,59)
        t = self.s.timeline
        def activity(**extra):
            results = []
            a.request(dict(op='activities',action='list',session=t.session,
                           generation=t.generation,**extra),results.append)
            return results[0]
        first = activity(automatic='login')['reservation']
        timing.apply_preferences(settings, timing.Preferences(quiet=True))
        self.assertFalse(activity(automatic='login'))
        self.assertTrue(activity()['revision'])
        self.control('commit-prompt', candidate=first)
        self.assertEqual(a.returns.real.count,0)
        self.assertIsNone(a.returns.real.hold)
        self.assertFalse(self.reminder('open'))
        timing.reset_preferences(settings)
        self.assertTrue(activity(automatic='login')['reservation'])

    def test_bad_timing_blocks_automatic_and_reset_recovers(self):
        from tests.test_reminder_settings import settings_for
        from companion import reminder_preferences as timing
        from gi.repository import GLib
        settings = settings_for(self)
        a = self.return_sequence('cue',prefs=settings)
        settings.set_value(timing.KEY,GLib.Variant(timing.VARIANT,(10,15,True,900,900)))
        self.assertEqual(self.control('stats')['quiet'],'invalid_timing')
        self.assertFalse(self.reminder('check'))
        self.assertTrue(self.step('recall')['mark'])
        timing.reset_preferences(settings)
        self.assertNotIn('quiet',self.control('stats'))
        self.assertEqual(a.returns.real.count,0)

    def test_dismissal_expiry_and_quick_test_never_save(self):
        from tests.test_reminder_settings import settings_for
        from companion import reminder_preferences as timing
        for action in ('ignore','dismiss','longer'):
            settings = settings_for(self)
            timing.apply_preferences(settings, timing.Preferences(30,60))
            a = self.return_sequence('cue',quick=True,prefs=settings)
            self.ms += 1
            self.reminder('check')
            self.reminder('shown')
            self.assertIsNone(self.reminder('open')['longer'])
            if action == 'ignore':
                self.ms += 15001
                self.assertFalse(self.reminder('longer'))
            else:
                self.reminder(action)
            self.control('quick-stop')
            self.assertEqual(a.returns.away_target,1800000)
            self.assertEqual(a.returns.checkin_target,3600000)
            self.assertEqual(timing.read_preferences(settings),timing.Preferences(30,60))
            self.assertIsNone(a.work_mute)

    def test_reminder_wire_validates_owner_revision_and_reply(self):
        import json
        from gi.repository import GLib
        from companion.service import PATH, V2
        self.return_sequence('cue')
        self.s.challenge = None
        self.reminder('check')
        self.reminder('shown')

        def send(sender, data):
            invocation = Mock()
            self.s.request(None, sender, PATH, V2, 'History',
                           GLib.Variant('(s)', (json.dumps(data),)), invocation)
            return invocation

        request = dict(self.req,action='mute-work')
        denied = send(':1.2', request)
        denied.return_dbus_error.assert_called_once()
        self.assertNotIn('workMute', self.control('stats'))
        receipt = send(self.s.owner, request)
        result = json.loads(receipt.return_value.call_args.args[0].unpack()[0])['stats']
        self.assertEqual(result['workMute'], 'mark')
        self.assertNotIn('Community poster',str(result))
        undo = dict(op='reminder',action='unmute-work',session=self.req['session'],
                    generation=self.req['generation'],revision=result['muteRevision'])
        for extra in ({'generation':-1},{'session':'stale'},{'revision':12},{'extra':1}):
            send(self.s.owner, dict(undo,**extra)).return_dbus_error.assert_called_once()
            self.assertIn('workMute',self.control('stats'))
        send(self.s.owner, undo).return_value.assert_called_once()
        self.assertNotIn('workMute',self.control('stats'))

    def test_new_timing_invalidates_old_choice_without_resetting_break_or_budget(self):
        from tests.test_reminder_settings import settings_for
        from companion import reminder_preferences as timing
        settings = settings_for(self)
        a = self.return_sequence('cue',prefs=settings)
        self.reminder('check')
        self.reminder('shown')
        self.assertEqual(self.reminder('open')['longer'],15)
        a.away.break_until = self.ms + 10000
        timing.apply_preferences(settings,timing.Preferences(30,15))
        self.assertFalse(self.reminder('longer'))
        self.assertTrue(a.away.breaking())
        self.assertEqual(timing.read_preferences(settings),timing.Preferences(30,15))
        self.assertEqual(a.returns.real.count,1)
        self.assertFalse(a.returns.real.available(self.ms))

    def test_shared_login_and_return_budget(self):
        a = self.return_sequence('cue')
        a.settings.get_boolean.side_effect = lambda k:k == 'daily-check-in'
        t = self.s.timeline
        scope = dict(session=t.session,generation=t.generation)
        def login():
            values = []
            a.request(dict(op='activities',action='list',automatic='login',**scope),values.append)
            return values[0]
        first = login()['reservation']
        self.assertFalse(login())
        a.request(dict(op='presentation',action='abort-prompt',candidate=first,**scope),lambda _:None)
        self.assertTrue(self.reminder('check')['offer'])
        self.assertFalse(login())
        self.reminder('shown')
        self.assertFalse(login())
        a.returns.mode('evaluate')
        self.assertFalse(login())
        self.ms += 1800000
        other = login()['reservation']
        for _ in range(2):
            a.request(dict(op='presentation',action='commit-prompt',candidate=other,**scope),lambda _:None)
        self.assertEqual(a.returns.real.count,2)

    def control(self, action, **extra):
        t = self.s.timeline
        scope = {} if action == 'stats' else dict(session=t.session,generation=t.generation)
        result = []
        self.s.archive.request(dict(op='reminder',action=action,**scope,**extra),result.append)
        return result[0]

    def test_quick_review_and_expiry(self):
        a = self.return_sequence('cue',quick=True)
        self.assertEqual(self.reminder('check'),{'delay':1})
        self.assertEqual(self.control('stats')['stableMs'],2999)
        self.ms += 1
        self.assertTrue(self.reminder('check')['offer'])
        self.assertTrue(self.reminder('shown')['ok'])
        self.assertTrue(self.reminder('review')['quick'])
        self.assertNotIn('Community',str(self.control('stats')))
        self.ms += 15000
        self.assertFalse(self.reminder('review'))
        self.assertFalse(self.control('quick-stop')['quick'])
        self.assertEqual(a.returns.real.count,1)
        self.assertEqual(self.control('stats')['awayTarget'],600000)

    def test_quick_silent_session_scope(self):
        self.return_sequence('evaluate',quick=True)
        self.ms += 1
        result = self.reminder('check')
        self.assertNotIn('offer', result)
        self.assertEqual(result['stats']['reason'],'would_show')
        self.step('invalidate')
        stats = self.control('stats')
        self.assertEqual(stats['reason'],'would_show')
        self.assertTrue(stats['anchor'])
        self.assertEqual(stats['would_show'],1)
        with self.assertRaises(ValueError):
            self.control('quick-start',seconds=1)
        self.s.dispatch(self.start)
        self.assertFalse(self.control('stats')['quick'])
        self.assertNotIn('would_show',self.control('stats'))

    def test_quick_same_title_selection_switch(self):
        a = self.return_sequence('cue',quick=True)
        self.control('quick-start')
        def select(label, ref):
            event = self.s.timeline.current['event_id']
            self.s.access.start.call_args.args[2](dict(label=label,ref=ref*32))
            return self.step('enrich',event_id=event)
        self.step('mark',event_id=self.s.timeline.current['event_id'])
        select('Elsewhere','b')
        self.assertEqual(self.control('stats')['reason'],'away')
        self.ms += 15000
        back = select('Community poster','a')
        self.assertEqual(back['reminder']['delay'],3000)
        self.assertEqual(self.control('stats')['awayMs'],15000)
        select('Changed','a')
        self.assertIsNone(a.candidate)
        self.assertFalse(self.control('stats')['anchor'])

    def test_quick_veto_reasons_and_rejected_controls(self):
        archive = self.return_sequence('cue',quick=True)
        with self.assertRaises(ValueError):
            self.reminder('abort',reason='arbitrary text')
        self.reminder('abort',reason='sharing')
        self.assertEqual(self.control('stats')['reason'],'sharing')
        self.assertFalse(archive.candidate)
        self.assertFalse(self.reminder('check'))
        self.step('invalidate')
        self.step('notes',goal='',note='Next step')
        self.assertTrue(self.control('stats')['anchor'])
        self.assertEqual(self.control('stats')['reason'],'note_saved')
        archive.return_mode()
        self.assertFalse(self.control('stats')['quick'])
        self.s.dispatch(dict(self.start,mode='apps',permissions={'reviewer.desktop':'apps'}))
        with self.assertRaises(ValueError):
            self.control('quick-start')
        self.assertEqual(self.control('stats')['reason'],'titles_required')

    def test_quick_snooze_and_decision_block(self):
        archive = self.return_sequence('cue',quick=True)
        self.ms += 1
        self.assertEqual(self.reminder('check')['lifetime'],15000)
        self.reminder('shown')
        self.reminder('later')
        self.assertEqual(archive.returns.snooze[1],self.ms+30000)
        archive = self.return_sequence('cue',quick=True)
        archive.saving = True
        self.ms += 1
        self.assertEqual(self.reminder('check')['stats']['reason'],'storage_busy')
        self.assertFalse(archive.candidate)

    def test_broad_window_return_and_reset(self):
        a = self.return_sequence('cue')
        self.s.dispatch(dict(self.start, all_apps=True, broad=True))
        self.control('quick-start')
        original = sample('newapp', 'Untitled')
        def visit(row):
            self.step('invalidate')
            return self.step('focus',**row)
        first = visit(original)
        self.assertEqual(first['returnStats']['identity'],'window_ready')
        self.step('mark',event_id=first['current']['event_id'])
        visit(sample('newapp','Untitled'))
        self.ms += 15000
        self.assertNotIn('reminder',visit(sample('newapp','Untitled')))
        v = visit(original)
        self.req = dict(op='reminder',session=v['session'],generation=v['generation'],
                        event=v['current']['event_id'],candidate=v['reminder']['candidate'])
        self.ms += 3000
        self.assertTrue(self.reminder('check')['offer'])
        self.assertTrue(self.reminder('shown')['ok'])
        self.assertTrue(self.reminder('review')['window'])
        self.s.dispatch(dict(version=2,op='off'))
        self.assertFalse(self.s.timeline.broad)
        self.assertFalse(a.returns.anchor)
        self.s.dispatch(dict(self.start,all_apps=True))
        v = visit(original)
        self.step('mark',event_id=v['current']['event_id'])
        self.assertFalse(a.returns.anchor)

    def test_broad_missing_accessibility_and_changed_title(self):
        a = self.return_sequence('cue')
        self.s.dispatch(dict(self.start,all_apps=True,broad=True))
        original = sample(pid=111)
        def visit(row):
            self.step('invalidate')
            e = self.step('focus',**row)['current']['event_id']
            self.s.access.start.call_args.args[2](dict(status='unknown'))
            return self.step('enrich',event_id=e)
        v = visit(original)
        self.step('mark',event_id=v['current']['event_id'])
        self.assertTrue(a.returns.window_match)
        self.step('invalidate')
        self.step('focus',**sample('other','',category='TerminalEmulator'))
        self.ms += 600000
        self.assertNotIn('reminder',visit(dict(original,title='Changed')))
        self.assertFalse(a.returns.anchor)
        for kwargs in (dict(broad=1,all_apps=True),dict(broad=True),dict(broad=True,all_apps=True,mode='apps')):
            with self.assertRaises(ValueError):
                self.s.dispatch(dict(self.start,**kwargs))

    def test_broad_live_only_titles_and_pause(self):
        self.s.registry = lambda *_: 'apps'
        for category in ('WebBrowser','TerminalEmulator'):
            self.s.dispatch(dict(self.start,all_apps=True,broad=True))
            self.step('invalidate')
            v = self.step('focus',**sample(title='Live fixture',category=category))
            self.assertEqual(v['current']['title'],'Live fixture')
            self.step('mark',event_id=v['current']['event_id'])
            self.assertNotIn('Live fixture',str(self.s.timeline.view(restricted=True)))
            self.step('invalidate')
            self.assertFalse(self.step('focus',**sample(pid=1,category=category))['active'])
            self.s.dispatch(dict(version=2,op='off'))
            self.assertFalse(self.s.timeline.spans)
            self.s.dispatch(dict(self.start,all_apps=True))
            self.step('invalidate')
            self.assertFalse(self.step('focus',**sample(category=category))['active'])

    def test_broad_browser_window_review(self):
        self.return_sequence('cue')
        self.s.registry = lambda *_: 'apps'
        self.s.dispatch(dict(self.start,all_apps=True,broad=True))
        self.control('quick-start')
        first = sample('viewer', 'Fictional heading',category='WebBrowser')
        def visit(row):
            self.step('invalidate')
            return self.step('focus',**row)
        original = visit(first)
        self.step('mark',event_id=original['current']['event_id'])
        visit(sample('another','Second',category='TerminalEmulator'))
        self.ms += 15000
        back = visit(first)
        self.req = dict(op='reminder',session=back['session'],generation=back['generation'],
                        event=back['current']['event_id'],candidate=back['reminder']['candidate'])
        self.ms += 3000
        self.assertTrue(self.reminder('check')['offer'])
        self.assertTrue(self.reminder('shown')['ok'])
        self.assertTrue(self.reminder('review')['window'])
        self.assertNotIn('Fictional heading',str(self.s.timeline.view(restricted=True)))
