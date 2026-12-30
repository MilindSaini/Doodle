"""Deterministic regression suite for Doodle 6.6.1 repairs (S01-S05, D01-D04, C01-C09, U01-U04)."""
from datetime import date, datetime, timedelta
import json
import time
import unittest
from unittest.mock import patch

from companion import configuration as cfg, replies
from tests import test_hybrid_service as harness


class DayHarness(harness.HybridHarness):
    """The last synthetic morning visit ends at 09:10, even on an early CI run."""
    def setUp(self):
        from functools import partial
        from doodle_memory.worker import Writer
        noon = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0).timestamp()
        for target in ('companion.hybrid.time', 'companion.history.time'):
            self.enterContext(patch(target, wraps=time)).time.return_value = noon
        self.enterContext(patch('companion.history.Writer', partial(Writer, clock=lambda: noon)))
        super().setUp()


class DeletionSafety(DayHarness, unittest.TestCase):
    def seed_two_days(self):
        today = date.today()
        yesterday = today - timedelta(days=1)
        self.grants['reviewer.desktop'] = 'titles'
        self.a.configure()
        self.wait(lambda: not self.a.cleaning)
        w = self.a.writer
        s1 = w.begin()
        for idx, (d, app, title, secs) in enumerate([
            (today, 'code', 'Today alpha', 60),
            (today, 'code', 'Today beta', 90),
            (yesterday, 'reviewer', 'Yesterday item', 40),
        ]):
            at = datetime.combine(d, datetime.min.time()).replace(hour=9, minute=idx * 5).astimezone().isoformat()
            self.assertTrue(w.submit(s1, dict(
                category='TextEditor', app_id=app + '.desktop', app=app,
                event_id=f'del-{idx}', title=title, at=at, seconds=secs, activity='foreground'),
                permission='title', save_titles=True))
        w.request('flush').result(3)
        return today.isoformat(), yesterday.isoformat()

    def _rows(self, day):
        return self.request('page', day=day, query='', marked=False)['rows']

    def test_S01_S02_S03_bare_forget_cancel_replay_and_forged(self):
        today, yesterday = self.seed_two_days()
        # Bare confirm:true or confirm:false must never delete anything.
        res = self.request('forget', scope={'everything': True}, confirm=True)
        self.assertIn('Open Settings', res['status'])
        self.assertEqual(len(self._rows(today)), 2)
        self.assertEqual(len(self._rows(yesterday)), 1)
        # Prepare -> cancel must leave everything intact and invalidate the ticket.
        prep = self.request('prepare-forget', scope={'day': today})
        self.assertTrue(prep['ticket'])
        self.request('cancel-forget')
        self.assertEqual(len(self._rows(today)), 2)
        denied = self.request('confirm-forget', ticket=prep['ticket'])
        self.assertIn('required', denied['status'].casefold())
        self.assertEqual(len(self._rows(today)), 2)
        # Malformed token fails validation; unknown valid-format token denied.
        with self.assertRaises(ValueError):
            self.request('confirm-forget', ticket='not-a-valid-token')
        self.assertIn('required', self.request('confirm-forget', ticket='00000000-0000-0000-0000-000000000001')['status'].casefold())
        # Confirmed scoped deletion removes ONLY the requested day once; replay fails closed.
        prep2 = self.request('prepare-forget', scope={'day': today})
        done = self.request('confirm-forget', ticket=prep2['ticket'])
        self.assertTrue(done['status'].startswith('Deletion confirmed'))
        self.wait(lambda: not self.a.cleaning)
        self.assertEqual(len(self._rows(today)), 0)
        self.assertEqual(len(self._rows(yesterday)), 1)
        replay = self.request('confirm-forget', ticket=prep2['ticket'])
        self.assertIn('required', replay['status'].casefold())

    def test_S05_legacy_pending_erase_is_quarantined_not_executed(self):
        today, yesterday = self.seed_two_days()
        # Simulate a legacy ambiguous pending-erase="{\"everything\": true}" on startup.
        pending = {'pending-erase': json.dumps({'everything': True})}
        def get_str(key):
            if key == 'pending-erase':
                return pending['pending-erase']
            return self.provider if key == 'hybrid-reasoning' else ''
        def set_str(key, value):
            if key == 'pending-erase':
                pending['pending-erase'] = value
            return True
        self.preferences.get_string.side_effect = get_str
        self.preferences.set_string.side_effect = set_str
        self.a.configure()
        self.wait(lambda: not self.a.cleaning)
        self.assertTrue(self.a.quarantined_erase)
        self.assertIn('needs review', self.a.status().casefold())
        # Quarantined pending marker blocks history browsing until reviewed,
        # and does NOT wipe rows on disk.
        blocked = self.request('page', day=today, query='', marked=False)
        self.assertNotIn('rows', blocked)
        self.assertIn('needs review', blocked['status'].casefold())
        today_db = self.a.writer.request('recent', day=today, query='', marked_only=False, before=None, limit=10).result(3)
        yest_db = self.a.writer.request('recent', day=yesterday, query='', marked_only=False, before=None, limit=10).result(3)
        self.assertEqual(len(today_db), 2)
        self.assertEqual(len(yest_db), 1)
        # Explicit clear-quarantine clears the stale marker without deleting data.
        cleared = self.request('clear-quarantine')
        self.assertTrue(cleared['cleared'])
        self.assertEqual(pending['pending-erase'], '')
        self.assertIsNone(self.a.quarantined_erase)
        self.assertEqual(len(self._rows(today)), 2)
        self.assertEqual(len(self._rows(yesterday)), 1)


class UnifiedTodaySummary(DayHarness, unittest.TestCase):
    def test_D01_button_and_typed_today_agree_with_empty_live_session(self):
        today = date.today()
        yesterday = today - timedelta(days=1)
        w = self.a.writer
        s1 = w.begin()
        for idx, (d, title, secs) in enumerate([
            (today, 'Morning notes', 60),
            (today, 'Afternoon notes', 90),
            (yesterday, 'Yesterday notes', 40),
        ]):
            at = datetime.combine(d, datetime.min.time()).replace(hour=9, minute=idx * 5).astimezone().isoformat()
            self.assertTrue(w.submit(s1, dict(
                category='TextEditor', app_id='code.desktop', app='code',
                event_id=f'd01-{idx}', title=title, at=at, seconds=secs, activity='foreground'),
                permission='title', save_titles=True))
        w.request('flush').result(3)
        # Live session deliberately empty (zero visits).
        self.s.dispatch(dict(version=2, op='start', mode='titles', permissions=self.grants))
        for q in ('Summarize my day', 'Summarize today'):
            out = self.ask(question=q, englishVersion=1)
            self.assertEqual(out['overview']['visits'], 2, q)
            self.assertEqual(out['overview']['seconds'], 150, q)
            self.assertIn('2 visits', out['reply']['message'])
            self.assertIn('2 min 30 s', out['reply']['message'])
        yest = self.ask(question='Summarize yesterday', englishVersion=1)
        self.assertEqual(yest['overview']['visits'], 1)
        self.assertEqual(yest['overview']['seconds'], 40)
        sess = self.ask(question='Summarize my current session', englishVersion=1)
        self.assertFalse(sess.get('overview', {}).get('visits', 0))

    def test_D04_disabled_history_does_not_fabricate_zero_day(self):
        self.options['history'] = False
        self.a.configure()
        self.wait(lambda: not self.a.cleaning)
        out = self.ask(question='Summarize today', englishVersion=1)
        self.assertIn('saved history is off', (out['reply']['message'] + ' ' + out['reply']['qualification']).casefold())


class BudgetsAndAnchors(harness.HybridHarness, unittest.TestCase):
    def _seed_budgets(self, items):
        day = (datetime.now() - timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
        w = self.a.writer
        s1 = w.begin()
        offset = 0
        for idx, (title, secs) in enumerate(items):
            self.assertTrue(w.submit(s1, dict(
                category='Office', app_id='code.desktop', app='Sheet',
                event_id=f'bud-{idx}', title=title,
                at=(day + timedelta(seconds=offset)).astimezone().isoformat(),
                seconds=secs, activity='foreground'),
                permission='title', save_titles=True))
            offset += secs
        w.request('flush').result(3)
        return dict(first=day.date().isoformat(), last=day.date().isoformat())

    def test_C03_two_unmarked_budgets_never_silently_combine(self):
        dates = self._seed_budgets([('Grocery budget', 300), ('Dinner budget', 600)])
        ask_b = self.ask(question='How long did I spend on budget?', englishVersion=1, **dates)
        self.assertTrue(ask_b['ambiguous'])
        self.assertNotIn('measurement', ask_b)
        self.assertEqual(len(ask_b['choices']), 2)
        # Choosing Dinner gives 600 s and carries forward.
        dinner = self.ask(question='Dinner', englishVersion=1, **dates)
        self.assertEqual(dinner['measurement']['seconds'], 600)
        self.assertIn('10 min', dinner['reply']['message'])
        # Fresh conversation: "Both" gives 900 s without merging book corrections.
        self.ask('cancel')
        ask_b2 = self.ask(question='How long did I spend on budget?', englishVersion=1, **dates)
        self.assertTrue(ask_b2['ambiguous'])
        both = self.ask(question='Both', englishVersion=1, **dates)
        self.assertEqual(both['measurement']['seconds'], 900)
        self.assertIn('15 min', both['reply']['message'])
        self.assertFalse(self.a.book.links)

    def test_C04_three_budgets_selection_and_ambiguous_other(self):
        dates = self._seed_budgets([
            ('Household budget', 180), ('Wedding budget', 240),
            ('Travel budget', 300), ('Electricity bill', 60)])
        ask_b = self.ask(question='How long did I spend on budget?', englishVersion=1, **dates)
        self.assertTrue(ask_b['ambiguous'])
        self.assertEqual(len(ask_b['choices']), 3)
        wedding = self.ask(question='I mean the wedding one', englishVersion=1, **dates)
        self.assertEqual(wedding['measurement']['seconds'], 240)
        # Fresh clarification: "the other one" with 3 options asks again.
        self.ask('cancel')
        self.ask(question='How long did I spend on budget?', englishVersion=1, **dates)
        other = self.ask(question='the other one', englishVersion=1, **dates)
        self.assertTrue(other['ambiguous'])
        all_three = self.ask(question='all three', englishVersion=1, **dates)
        self.assertEqual(all_three['measurement']['seconds'], 720)

    def test_C01_C02_ui_recall_anchor_supports_right_before_this(self):
        self.visit(title='Rainwater design handbook', app='Document Viewer', category='Office')
        self.visit(title='Rainwater collection tank sizes', app='Document Viewer', category='Office')
        displayed_event = self.s.timeline.current['event_id']
        res = self.ask(question='What was I doing right before this?',
                       englishVersion=1, anchorEvent=displayed_event)
        self.assertEqual(res['reply']['kind'], 'previous')
        self.assertIn('Rainwater design handbook', res['reply']['message'])

    def test_U01_U03_grammar_and_typed_provider_outcomes(self):
        # Grammar: no "I first saw it is ..."
        msg = replies.friendly_fallback('anything', hosted=True, outcome='timeout')
        self.assertIn('online service in time', msg)
        self.assertEqual(replies.friendly_fallback('', hosted=True, outcome='malformed'),
                         'I couldn’t read the online response. Here’s the local result.')
        self.assertEqual(replies.friendly_fallback('', hosted=True, outcome='abstained'),
                         'The online answer didn’t add anything I could confirm.')
        self.assertEqual(replies.friendly_fallback('', hosted=True, outcome='unverified'),
                         'I couldn’t verify the online answer. Here’s what your recorded activity shows.')
        self.assertEqual(replies.friendly_fallback('', hosted=True, outcome='cancelled'),
                         'Cancelled before anything new was sent.')
        # Contents question for "What is this document about?"
        self.visit(title='Apartment rental agreement', app='Document Viewer', category='Office')
        out = self.ask(question='What is this document about?', englishVersion=1)
        self.assertEqual(out['reply']['kind'], 'contents_unavailable')
        self.assertFalse(out['facts'])


class ExtendedMatrix661(DayHarness, unittest.TestCase):
    def _seed_entries(self, entries):
        w = self.a.writer
        sessions = {}
        for idx, (skey, d, hour, minute, second, app_id, app, title, secs, activity) in enumerate(entries):
            if skey not in sessions:
                sessions[skey] = w.begin()
            at = datetime(d.year, d.month, d.day, hour, minute, second).astimezone().isoformat()
            ok = w.submit(sessions[skey], dict(
                category='TextEditor', app_id=app_id, app=app, event_id=f'ext-{idx}',
                title=title, at=at, seconds=secs, activity=activity),
                permission='title', save_titles=True)
            self.assertTrue(ok)
        w.request('flush').result(3)
        return sessions

    def _rows(self, day):
        return self.request('page', day=day, query='', marked=False)['rows']

    def test_S04_scoped_deletions_and_active_mode_epoch(self):
        today = date.today()
        yesterday = today - timedelta(days=1)
        self.grants['reviewer.desktop'] = 'titles'
        self.a.configure()
        self.wait(lambda: not self.a.cleaning)
        self._seed_entries([
            ('s1', today, 9, 0, 0, 'code.desktop', 'Code', 'Keep alpha', 60, 'foreground'),
            ('s1', today, 9, 2, 0, 'reviewer.desktop', 'Reviewer', 'App beta', 60, 'foreground'),
            ('s2', yesterday, 10, 0, 0, 'code.desktop', 'Code', 'Yest gamma', 60, 'foreground'),
        ])
        # Delete only yesterday.
        prep = self.request('prepare-forget', scope={'day': yesterday.isoformat()})
        self.assertTrue(self.request('confirm-forget', ticket=prep['ticket'])['status'].startswith('Deletion confirmed'))
        self.wait(lambda: not self.a.cleaning)
        self.assertEqual(len(self._rows(yesterday.isoformat())), 0)
        self.assertEqual(len(self._rows(today.isoformat())), 2)
        # Delete only reviewer.desktop across all dates.
        prep_app = self.request('prepare-forget', scope={'app_id': 'reviewer.desktop'})
        self.assertTrue(self.request('confirm-forget', ticket=prep_app['ticket'])['status'].startswith('Deletion confirmed'))
        self.wait(lambda: not self.a.cleaning)
        self.assertEqual([r['title'] for r in self._rows(today.isoformat())], ['Keep alpha'])
        # Manual service.reset() BEFORE confirm-forget still invalidates the ticket.
        prep_stale = self.request('prepare-forget', scope={'everything': True})
        self.s.reset()
        stale_status = self.request('confirm-forget', ticket=prep_stale['ticket'])['status'].casefold()
        self.assertTrue('required' in stale_status or 'expired' in stale_status, stale_status)
        self.assertEqual(len(self._rows(today.isoformat())), 1)

    def test_S05_confirmed_v2_reconcile_only_frozen_scope(self):
        today = date.today()
        yesterday = today - timedelta(days=1)
        self._seed_entries([
            ('s1', today, 9, 0, 0, 'code.desktop', 'Code', 'Today keep', 60, 'foreground'),
            ('s2', yesterday, 10, 0, 0, 'code.desktop', 'Code', 'Yest drop', 60, 'foreground'),
        ])
        pending = {'pending-erase': json.dumps({
            'v': 2, 'id': '00000000-0000-4000-8000-000000000002',
            'scope': {'day': yesterday.isoformat()},
        })}
        self.preferences.get_string.side_effect = lambda k: pending['pending-erase'] if k == 'pending-erase' else (self.provider if k == 'hybrid-reasoning' else '')
        self.preferences.set_string.side_effect = lambda k, v: (pending.__setitem__('pending-erase', v) if k == 'pending-erase' else None) or True
        self.a.configure()
        self.wait(lambda: not self.a.cleaning)
        self.assertIsNone(self.a.quarantined_erase)
        self.assertEqual(pending['pending-erase'], '')
        self.assertEqual(len(self._rows(yesterday.isoformat())), 0)
        self.assertEqual(len(self._rows(today.isoformat())), 1)

    def test_S04_live_session_scope_and_unknown_detail(self):
        today = date.today()
        self.visit(title='Current session visit', app='Code', category='TextEditor')
        self.clock += 60
        self.pulse('foreground')
        self.assertTrue(self.a.timer._tick())
        prep = self.request('prepare-forget', scope={'session': True})
        self.assertIn('session_hash', prep['scope'])
        res = self.request('confirm-forget', ticket=prep['ticket'])
        self.assertTrue(res['status'].startswith('Deletion confirmed'))
        self.wait(lambda: not self.a.cleaning)
        self.assertEqual(len(self._rows(today.isoformat())), 0)
        # Failed commit must expose reconnect detail alongside Deletion unconfirmed.
        self.a.writer = None
        self.a.failed = True
        msgs = []
        self.a.erase({'everything': True}, msgs.append)
        self.assertEqual(msgs[0]['status'], 'Deletion unconfirmed')
        self.assertIn('reconnects', msgs[0]['detail'])

    def test_D02_D03_midnight_dst_and_interval_math(self):
        from zoneinfo import ZoneInfo
        from companion import intelligence as intel
        from doodle_hybrid import Evidence
        # DST spring-forward (23 h) and fall-back (25 h) in Europe/London.
        tz = ZoneInfo('Europe/London')
        spring = datetime(2026, 3, 29, 0, 0, tzinfo=tz)
        spring_next = datetime(2026, 3, 30, 0, 0, tzinfo=tz)
        fall = datetime(2026, 10, 25, 0, 0, tzinfo=tz)
        fall_next = datetime(2026, 10, 26, 0, 0, tzinfo=tz)
        self.assertEqual(int(spring_next.timestamp() - spring.timestamp()), 23 * 3600)
        self.assertEqual(int(fall_next.timestamp() - fall.timestamp()), 25 * 3600)
        # D03: [0,120) U [90,180) minus [50,70) U [60,80) = 150 s.
        rows = [
            Evidence('a', 1000, 'Alpha', True, seconds=120, direct=True),
            Evidence('b', 1090, 'Alpha', True, seconds=90, direct=True),
        ]
        sub = intel.Subject(reasons={'a': 'direct', 'b': 'direct'}, seeds={'a', 'b'})
        blocked = [(1050, 1070), (1060, 1080)]
        # Normalize blocked union before calling measure().
        merged = []
        for s, e in sorted(blocked):
            if merged and s <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], e))
            else:
                merged.append((s, e))
        _, stats = intel.measure(rows, merged, sub, saved=True)
        self.assertEqual(stats['seconds'], 150)

    def test_D05_420_visits_aggregate_once_per_interval(self):
        today = date.today()
        w = self.a.writer
        s1 = w.begin()
        base = datetime(today.year, today.month, today.day, 8, 0).astimezone()
        for i in range(420):
            title = f'Garden note {i % 3}' if i < 20 else f'Item {i}'
            ok = w.submit(s1, dict(
                category='TextEditor', app_id='code.desktop', app='Code',
                event_id=f'd05-{i}', title=title,
                at=(base + timedelta(seconds=i * 10)).isoformat(),
                seconds=10, activity='foreground'), permission='title', save_titles=True)
            self.assertTrue(ok)
            if (i + 1) % 50 == 0:
                w.request('flush').result(5)
        w.request('flush').result(5)
        day = today.isoformat()
        res = self.ask(question='Summarize today', englishVersion=1, first=day, last=day)
        ov = res['overview']
        self.assertEqual(ov['visits'], 420)
        self.assertEqual(ov['seconds'], 4200)
        self.assertEqual(sum(g['seconds'] for g in ov['groups']) + ov['other'], 4200)

    def test_R02_R03_R04_R05_R06_R07(self):
        from companion import intelligence as intel
        from doodle_hybrid import Evidence
        from doodle_hybrid import topics
        # R02 + R03 on E05 / E08 timelines using direct membership & interruptions.
        rows_e05 = [
            Evidence('p1', 1000, 'Piano fingering exercises', True, seconds=120, direct=True, segment='s1'),
            Evidence('p2', 1120, 'Flight prices', True, seconds=30, segment='s1'),
            Evidence('p3', 1150, 'Chord inversions', True, seconds=120, direct=True, segment='s1'),
            Evidence('p4', 1270, 'Bank opening times', True, seconds=30, segment='s1'),
            Evidence('p5', 1300, 'Scale practice', True, seconds=120, direct=True, segment='s1'),
        ]
        sub = intel.Subject(reasons={'p1': 'direct', 'p3': 'direct', 'p5': 'direct'}, seeds={'p1', 'p3', 'p5'})
        _, m360 = intel.measure(rows_e05, [], sub, saved=True)
        self.assertEqual(m360['seconds'], 360)
        detours, uncertain = intel.interruptions(rows_e05, [rows_e05[0], rows_e05[2], rows_e05[4]], set())
        self.assertFalse(uncertain)
        self.assertEqual([d.label for d in detours], ['Flight prices', 'Bank opening times'])
        sub_excl = intel.Subject(reasons={'p1': 'direct', 'p3': 'excluded', 'p5': 'direct'},
                                 seeds={'p1', 'p5'}, excluded={'p3'})
        _, m240 = intel.measure(rows_e05, [], sub_excl, saved=True)
        self.assertEqual(m240['seconds'], 240)
        # R05: explicit separation blocks clustering even for identical topic terms.
        a = Evidence('x1', 1000, 'Piano practice notes', True, seconds=60, separate=('x2',))
        b = Evidence('x2', 1060, 'Piano practice notes', True, seconds=60, separate=('x1',))
        self.assertFalse(topics.compatible([a, b]))
        # R07: six related visits all counted even though UI preview displays at most four.
        six = [Evidence(f'k{i}', 1000 + i * 60, f'Topic doc {i}', True, seconds=60, direct=True) for i in range(6)]
        sub6 = intel.Subject(reasons={r.ref: 'direct' for r in six}, seeds={r.ref for r in six})
        _, m6 = intel.measure(six, [], sub6, saved=True)
        self.assertEqual(m6['seconds'], 360)
        # R06: missing BGE falls back honestly without claiming BGE.
        with patch('companion.bge_worker.check', side_effect=OSError('missing')):
            self.preferences.get_string.side_effect = lambda k: 'bge' if k == 'hybrid-backend' else ''
            self.visit(title='Fallback note', app='Code', category='TextEditor')
            res = self.ask(question='Fallback note', englishVersion=1)
            self.assertNotEqual((res.get('answer') or {}).get('retrieval'), 'Local BGE Small English')

    def test_C05_C06_C08_C09(self):
        # C08: distinct recent, current, and saved-mark contexts.
        self.visit(title='Saved marked guide', app='Code', category='TextEditor')
        self.step('mark', event_id=self.s.timeline.current['event_id'])
        self.step('notes', goal='Saved marked guide', note='Check appendix')
        self.visit(title='Middle reading note', app='Code', category='TextEditor')
        self.visit(title='Current active sheet', app='Code', category='TextEditor')
        now_r = self.ask(question='What am I looking at now?', englishVersion=1)
        self.assertEqual(now_r['reply']['kind'], 'current')
        self.assertIn('Current active sheet', now_r['reply']['message'])
        left_r = self.ask(question='Where did I leave off?', englishVersion=1)
        self.assertIn('Saved marked guide', left_r['reply']['message'])
        doing_r = self.ask(question='What have I been doing?', englishVersion=1)
        self.assertTrue(doing_r['reply']['message'])
        # C09: next step / continue reports saved note, never invents completion.
        cont_r = self.ask(question='What should I continue tomorrow?', englishVersion=1)
        self.assertIn('Check appendix', cont_r['reply']['message'] + ' ' + cont_r['reply'].get('next_step', ''))
        # C06: explicit expiry / reset clears stale anchor.
        self.h.forget_prior()
        self.assertIsNone(self.h.prior)

    def test_U03_U04_typed_worker_outcomes_and_payload_contract(self):
        from companion import hybrid_worker
        from companion.inference import RequestError
        from doodle_hybrid import Evidence
        from doodle_hybrid.engine import Engine, Result
        row = Evidence('e1', int(time.time()), 'Sample note', True, cloud_allowed=True, seconds=60)
        profile = cfg.profile('nvidia', 'vendor/local')
        config = cfg.defaults()
        config['profiles']['nvidia'] = profile
        cfg.save(config)
        eng = Engine(transport=lambda *_: None)
        plan = eng.prepare('Explain', Result((row,), 'direct'), provider='nvidia',
                           model='vendor/local', cloud_enabled=True,
                           controls=hybrid_worker.controls('nvidia', profile))
        base_job = dict(
            action='confirm', provider='nvidia', profile=profile, config=config,
            cloud=True, deadline=time.monotonic() + 30, payload=plan.payload.decode(),
            question='Explain', retrieval='direct',
            rows=[dict(ref=row.ref, at=row.at, label=row.label, allowed=True, model=True, cloud_allowed=True, seconds=60)],
        )
        cases = [
            (TimeoutError('slow'), 'timeout'),
            (RequestError('Rate limited'), 'rate_limited'),
            (RequestError('Key rejected'), 'auth_error'),
            (RequestError('Credits required'), 'quota_error'),
            (RequestError('Model missing from catalogue'), 'model_missing'),
            (RequestError('Endpoint or model unavailable'), 'transport_error'),
        ]
        for exc, expected_outcome in cases:
            fake_client = unittest.mock.Mock()
            fake_client.get_capabilities.return_value = None
            fake_client.call.side_effect = exc
            with (patch('companion.hybrid_worker.adapter', return_value=fake_client),
                  patch('companion.credentials.lookup', return_value='test-key-' + '0' * 32),
                  patch('companion.credentials.valid', return_value=True)):
                out = hybrid_worker.confirm(base_job)
            self.assertEqual(out['outcome'], expected_outcome, f'{exc!r} -> {out}')
            self.assertTrue(out['sent'])
        # Valid grounded vs malformed vs abstained responses via fake transport.
        good_payload = {'choices': [{'message': {'content': json.dumps({
            'interpretations': [{'text': 'This may relate to Sample note.', 'evidence': ['e1']}],
            'suggestion': None,
        })}}]}
        bad_payload = {'choices': [{'message': {'content': 'not-json'}}]}
        abstain_payload = {'choices': [{'message': {'content': json.dumps({
            'interpretations': [], 'suggestion': None,
        })}}]}
        for body, expected_outcome in [
            (good_payload, 'valid'),
            (bad_payload, 'malformed'),
            (abstain_payload, 'abstained'),
        ]:
            fake_client = unittest.mock.Mock()
            fake_client.get_capabilities.return_value = None
            fake_client.call.return_value = body
            with (patch('companion.hybrid_worker.adapter', return_value=fake_client),
                  patch('companion.credentials.lookup', return_value='test-key-' + '0' * 32),
                  patch('companion.credentials.valid', return_value=True)):
                out = hybrid_worker.confirm(base_job)
            self.assertEqual(out['outcome'], expected_outcome, f'{body} -> {out}')
            fake_client.call.assert_called_once()
            self.assertEqual(fake_client.call.call_args.args[1].decode(), base_job['payload'])
