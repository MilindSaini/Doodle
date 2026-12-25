"""Deterministic regression suite for Doodle 6.6.1 repairs (S01-S05, D01-D04, C01-C09, U01-U04)."""
from datetime import date, datetime, timedelta
import json
import unittest
from unittest.mock import patch

from companion import replies
from tests import test_hybrid_service as harness


class DeletionSafety(harness.HybridHarness, unittest.TestCase):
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


class UnifiedTodaySummary(harness.HybridHarness, unittest.TestCase):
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
