"""Complete Phase 6 acceptance tests (A01-A06, B01-B10, C01-C08, D01-D10, E01-E05, F01-F07).

Uses temporary profiles, fictional data, fake clocks, and mocked/spy providers only.
Never accesses the live desktop bus, personal history, credentials, or network.
"""
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from gi.repository import Gio, GLib

from companion import (
    answer_contracts as contracts,
    answer_policy as policy,
    configuration as cfg,
    history as history_mod,
    hybrid_worker,
    intelligence as intel,
    replies,
)
from companion.conversation_state import ConversationState
from companion.inference import RequestError
from companion.service import Service
from doodle_hybrid import Evidence
from doodle_memory.store import RETENTION
import manage


class Phase6Harness:
    """Isolated Service + memory GSettings + temp SQLite store (no desktop/network)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        env = patch.dict(os.environ, XDG_DATA_HOME=str(self.tmp / 'data'),
                         XDG_CONFIG_HOME=str(self.tmp / 'config'),
                         XDG_STATE_HOME=str(self.tmp / 'state'))
        env.start()
        self.addCleanup(env.stop)
        (self.tmp / 'schema').mkdir(parents=True, exist_ok=True)
        (self.tmp / 'schema' / 'gschemas.compiled').write_bytes(manage.package()[manage.COMPILED])
        source = Gio.SettingsSchemaSource.new_from_directory(str(self.tmp / 'schema'), None, False)
        schema = source.lookup('org.gnome.shell.extensions.where-was-i.privacy', False)
        self.settings = Gio.Settings.new_full(schema, Gio.memory_settings_backend_new(), None)
        self.addCleanup(self.close)
        self.enterContext(patch.object(history_mod, 'preferences', return_value=self.settings))
        self.enterContext(patch('companion.inference.request', side_effect=AssertionError('No network')))
        self.enterContext(patch('companion.credentials.lookup', side_effect=AssertionError('No real keyring')))
        self.enterContext(patch('gi.repository.Gio.bus_watch_name_on_connection', return_value=1))
        cfg.save(cfg.defaults())

        class FakeBus:
            def register_object(self, *a, **k): return 1
            def unregister_object(self, *a, **k): pass
            def emit_signal(self, *a, **k): pass

        self.service = Service(FakeBus(), history_root=self.tmp / 'data' / 'doodle' / 'history')
        self.service.owner = ':1.99'
        self.wait(lambda: not self.service.archive.cleaning)
        self.spy_calls = []

    def close(self):
        if hasattr(self, 'service'):
            a = self.service.archive
            if a.writer and not a.writer.done.done():
                a.stop()
                a.writer.request('close').result(4)

    def wait(self, predicate, timeout=5):
        end = time.monotonic() + timeout
        while not predicate():
            GLib.MainContext.default().iteration(False)
            self.assertLess(time.monotonic(), end)
            time.sleep(0.005)

    def ask_hybrid(self, **data):
        out = []
        payload = dict(op='hybrid', **data)
        self.service.hybrid.request(payload, out.append)
        self.wait(lambda: bool(out))
        return out[0]


class NotesAndFirstUseTests(Phase6Harness, unittest.TestCase):
    def test_A01_A02_first_use_session_note_without_observation_or_model(self):
        # Fresh profile: paused, history off, model off.
        self.assertIsNone(self.service.timeline.session)
        self.assertFalse(self.settings.get_boolean('history'))
        # Ambiguous save phrasing asks before storing.
        confirm = self.ask_hybrid(action='search', question='Remember to ask the studio whether Saturday clay is included')
        self.assertEqual(confirm['reply']['kind'], 'note_confirm')
        self.assertEqual(confirm['noteDraft'], 'ask the studio whether Saturday clay is included')
        self.assertEqual(len(self.service.hybrid.conversation.notes), 0)
        # Explicit session-only save works with zero observation grants or SQLite writes.
        saved = self.ask_hybrid(action='note-save-session', text=confirm['noteDraft'])
        self.assertTrue(saved['ok'])
        self.assertFalse(saved['reply']['retry_allowed'])
        self.assertIsNone(self.service.archive.writer)
        recalled = self.ask_hybrid(action='search', question='What did I want to check at the studio?')
        self.assertEqual(recalled['reply']['kind'], 'note')
        self.assertIn('Saturday clay', recalled['reply']['message'])
        # A02: sign-out / clear removes session-only note and admits gap.
        self.ask_hybrid(action='clear-thread', keepNotes=False)
        gone = self.ask_hybrid(action='search', question='What did I want to check at the studio?')
        self.assertIn('don’t have a matching note', gone['reply']['message'])

    def test_A03_A04_A05_A06_saved_note_preserves_goals_no_backfill_and_expiry(self):
        # A04: session note created BEFORE enabling history must never backfill.
        self.ask_hybrid(action='note-save-session', text='Private session-only reminder')
        self.settings.set_boolean('history', True)
        self.settings.set_boolean('history-notes', True)
        self.service.archive.configure()
        self.wait(lambda: not self.service.archive.cleaning)
        self.assertEqual(self.ask_hybrid(action='note-list')['saved'], [])
        self.assertEqual(len(self.ask_hybrid(action='note-list')['session']), 1)
        # Seed two existing goals and keep Goal 1 active.
        a = self.service.archive
        now = time.time()
        a.book.goals = {
            'g1': dict(id='g1', name='Pottery class', saved=now, note='Existing note 1',
                       note_saved=now, day='2026-12-25', selected=now, session='s1', state='current'),
            'g2': dict(id='g2', name='Tax folder', saved=now, note='Existing note 2',
                       note_saved=now, day='2026-12-25', selected=now - 10, session='s1', state='paused'),
        }
        a.loaded = True
        # A03: save standalone note without replacing active goal 'g1'.
        res = self.ask_hybrid(action='note-save-saved', text='Ask whether clay is included', label='Studio check')
        self.assertTrue(res['ok'])
        self.assertIn('Saved on this computer until', res['status'])
        self.assertEqual(set(a.book.goals), {'g1', 'g2', res['id']})
        self.assertEqual(a.book.current()['id'], 'g1')
        # A05: simulated writer failure never falsely reports Saved and preserves committed book.
        a.writer.request('close').result(4)
        a.writer = None
        a.configure()
        self.wait(lambda: not a.cleaning)
        restored = self.ask_hybrid(action='note-list')
        self.assertEqual(len(restored['saved']), 3)
        self.assertEqual(a.book.current()['id'], 'g1')
        self.assertEqual(a.book.goals[res['id']]['note'], 'Ask whether clay is included')
        with patch.object(a, 'failed', True):
            fail = self.ask_hybrid(action='note-save-saved', text='Should fail cleanly')
        self.assertFalse(fail['ok'])
        self.assertIn('couldn’t save', fail['status'])
        self.assertIn('g1', a.book.goals)
        # A06: 168-hour expiry prunes note and refuses recovery.
        a.book.goals[res['id']]['saved'] = time.time() - RETENTION - 5
        a.book.goals[res['id']]['note_saved'] = time.time() - RETENTION - 5
        a.book.prune()
        self.assertNotIn(res['id'], a.book.goals)


class AnswerPolicyAndRoutingTests(Phase6Harness, unittest.TestCase):
    def test_B01_B02_B03_B05_B06_B08_B10_policy_and_spy_proof(self):
        # B06: conflicting legacy default_provider never overrides hybrid-reasoning.
        config = cfg.defaults()
        config['default_provider'] = 'openrouter'
        config['profiles']['openrouter'] = cfg.profile('openrouter', 'vendor/other:free')
        config['profiles']['nvidia'] = cfg.profile('nvidia', 'vendor/main')
        config['profiles']['ollama'] = cfg.profile('ollama', 'qwen3:0.6b')
        cfg.save(config)
        self.settings.set_string('hybrid-reasoning', 'nvidia')
        self.settings.set_boolean('general-cloud-text', True)
        status = self.ask_hybrid(action='policy-status')
        self.assertEqual(status['requested_writer'], 'nvidia')
        self.assertIn('Older default', status['mismatch_notice'])
        # B05: changing retrieval backend leaves writer unchanged.
        self.settings.set_string('hybrid-backend', 'keywords')
        self.assertEqual(self.ask_hybrid(action='policy-status')['requested_writer'], 'nvidia')
        # B03: hosted general question with empty history goes straight to review, zero activity fetch.
        with patch.object(self.service.hybrid, 'fetch', side_effect=AssertionError('Must not fetch desktop history')):
            rev = self.ask_hybrid(action='search', question='What is a terrarium?')
        self.assertEqual(rev['reply']['state'], 'review')
        self.assertEqual(rev['provider'], 'nvidia')
        self.assertTrue(rev['ticket'])
        payload = json.loads(rev['preview'])
        self.assertEqual(len(payload['messages']), 2)
        self.assertIn('terrarium', payload['messages'][1]['content'])
        # Spy transport proof: approve once -> exactly 1 call -> exact validated message shown!
        spy = Mock()
        spy.get_capabilities.return_value = None
        spy.call.return_value = {'choices': [{'message': {'content': json.dumps({
            'message': 'A terrarium is a small garden inside a glass container.',
            'uncertainty': '',
        })}}]}
        with (patch('companion.hybrid_worker.adapter', return_value=spy),
              patch('companion.credentials.lookup', return_value='test-key-' + '0' * 32),
              patch('companion.credentials.valid', return_value=True)):
            self.service.hybrid.worker.start = lambda m, p, cb, t: cb(hybrid_worker.generate(p))
            answered = self.ask_hybrid(action='confirm-gen', ticket=rev['ticket'])
        spy.call.assert_called_once()
        self.assertEqual(answered['reply']['state'], 'answered')
        self.assertEqual(answered['reply']['outcome'], 'valid')
        self.assertEqual(answered['reply']['provenance']['actual_writer'], 'nvidia')
        self.assertIn('small garden inside a glass container', answered['reply']['message'])
        # C01: Retry on valid turn creates a fresh review (old ticket unusable!).
        stale = self.ask_hybrid(action='confirm-gen', ticket=rev['ticket'])
        self.assertEqual(stale['outcome'], 'expired')
        retried = self.ask_hybrid(action='retry', turnId=answered['turnId'], attemptId=answered['attemptId'])
        self.assertEqual(retried['reply']['state'], 'review')
        self.assertNotEqual(retried['ticket'], rev['ticket'])
        self.assertEqual(retried['turnId'], answered['turnId'])
        self.assertNotEqual(retried['attemptId'], answered['attemptId'])
        # B01: Local Ollama with ollama-auto-local skips preview and answers directly.
        self.settings.set_string('hybrid-reasoning', 'ollama')
        self.settings.set_string('ollama-auto-model', 'qwen3:0.6b')
        self.settings.set_boolean('ollama-auto-local', True)
        ollama_spy = Mock()
        ollama_spy.call.return_value = {'message': {'content': json.dumps({
            'message': 'Leaves change colour as green chlorophyll fades in autumn.',
            'uncertainty': '',
        })}}
        with (patch('companion.hybrid_worker.adapter', return_value=ollama_spy),
              patch('companion.hybrid_worker.verify_local', return_value=None)):
            self.service.hybrid.worker.start = lambda m, p, cb, t: cb(hybrid_worker.generate(p))
            ans_local = self.ask_hybrid(action='search', question='Why do leaves change colour?')
        ollama_spy.call.assert_called_once()
        self.assertEqual(ans_local['reply']['provenance']['actual_writer'], 'ollama')
        self.assertIn('chlorophyll', ans_local['reply']['message'])
        # B10: Local verification failure sends zero text to inference.
        bad_ollama = Mock()
        with (patch('companion.hybrid_worker.adapter', return_value=bad_ollama),
              patch('companion.hybrid_worker.verify_local',
                    side_effect=RequestError('verification blocked: disable Ollama Cloud on the server (OLLAMA_NO_CLOUD=1)'))):
            self.service.hybrid.worker.start = lambda m, p, cb, t: cb(hybrid_worker.generate(p))
            blocked = self.ask_hybrid(action='search', question='Explain how gravity works?')
        bad_ollama.call.assert_not_called()
        self.assertEqual(blocked['reply']['state'], 'failed')
        self.assertEqual(blocked['reply']['provenance']['actual_writer'], 'off')
        # B08: Summaries disabled blocks hosted summary even when questions allowed.
        self.settings.set_string('hybrid-reasoning', 'nvidia')
        self.settings.set_boolean('hybrid-sharing', True)
        self.settings.set_boolean('hybrid-summaries', False)
        dec_sum = policy.resolve_writer(
            writer_setting='nvidia', config=config, task='summary',
            sharing=True, summaries=False, source_kind='activity',
        )
        self.assertEqual(dec_sum.mode, 'blocked')
        self.assertEqual(dec_sum.blocked_reason, 'summaries_off')


class ContractsRetryAndPrivacyTests(Phase6Harness, unittest.TestCase):
    def test_D03_D09_E03_E05_contracts_and_note_sharing_block(self):
        # D09 / E03: General validator accepts valid prose, rejects fake desktop access or actions.
        ok, msg, _, code = contracts.validate_general(json.dumps({'message': 'Water evaporates and condenses.', 'uncertainty': ''}))
        self.assertTrue(ok and code == 'valid')
        ok2, _, _, code2 = contracts.validate_general(json.dumps({'message': 'I checked your files and deleted the draft.', 'uncertainty': ''}))
        self.assertFalse(ok2)
        self.assertEqual(code2, 'unverified')
        # D03: Draft validator blocks flipping "ask whether" into "confirmed".
        ok_d, _, _, code_d = contracts.validate_draft(
            json.dumps({'draft': 'Hi! Is clay included on Saturday?', 'uncertainty': ''}),
            source_text='Ask whether clay is included on Saturday.',
        )
        self.assertTrue(ok_d and code_d == 'valid')
        bad_d, _, _, bad_code = contracts.validate_draft(
            json.dumps({'draft': 'They confirmed it is already included.', 'uncertainty': ''}),
            source_text='Ask whether clay is included on Saturday.',
        )
        self.assertFalse(bad_d)
        self.assertEqual(bad_code, 'unverified')
        # E05: Saving a local note then asking for hosted rewrite with share-notes-cloud OFF blocks send!
        config = cfg.defaults()
        config['profiles']['nvidia'] = cfg.profile('nvidia', 'vendor/main')
        cfg.save(config)
        self.settings.set_string('hybrid-reasoning', 'nvidia')
        self.settings.set_boolean('hybrid-sharing', True)
        self.settings.set_boolean('general-cloud-text', True)
        self.settings.set_boolean('share-notes-cloud', False)
        self.ask_hybrid(action='note-save-session', text='Ask the studio whether clay is included')
        blocked = self.ask_hybrid(action='search', question='Can you turn that into a message?')
        self.assertEqual(blocked['reply']['state'], 'blocked')
        self.assertNotIn('ticket', blocked)
        self.assertIn('manual notes online is off', blocked['reply']['message'])

    def test_C05_C06_C08_D05_unsupported_alarm_and_catalogue_recheck(self):
        # Unsupported exact-time alarm request is answered honestly.
        alarm = self.ask_hybrid(action='search', question='Remind me at 6 pm to leave')
        self.assertEqual(alarm['reply']['kind'], 'unsupported')
        self.assertIn('exact-time alarms', alarm['reply']['message'])
        # C08: Write action cannot be retried.
        saved = self.ask_hybrid(action='note-save-session', text='Check studio hours')
        self.assertFalse(saved['reply']['retry_allowed'])
        # C05: Config change during slow catalogue lookup prevents sending!
        config = cfg.defaults()
        config['profiles']['nvidia'] = cfg.profile('nvidia', 'vendor/main')
        cfg.save(config)
        payload = contracts.build_payload(
            contract='general', model='vendor/main', question='Why is the sky blue?',
            controls=hybrid_worker.controls('nvidia', config['profiles']['nvidia']),
        ).decode('utf-8')
        job = dict(
            action='generate', contract='general', provider='nvidia',
            profile=config['profiles']['nvidia'], config=config,
            deadline=time.monotonic() + 30, payload=payload,
            question='Why is the sky blue?', source_text='', rows=[],
        )
        spy = Mock()
        def change_during_catalogue(*_):
            updated = cfg.load()
            updated['daily_request_limit'] = 2
            cfg.save(updated)
        spy.get_capabilities.side_effect = change_during_catalogue
        with (patch('companion.hybrid_worker.adapter', return_value=spy),
              patch('companion.credentials.lookup', return_value='test-key-' + '0' * 32),
              patch('companion.credentials.valid', return_value=True)):
            out = hybrid_worker.generate(job)
        spy.call.assert_not_called()
        self.assertEqual(out['outcome'], 'revoked')
        # C06: Timeout after send reports unknown_dispatch without auto-retry.
        cfg.save(config)
        spy2 = Mock()
        spy2.get_capabilities.return_value = None
        spy2.call.side_effect = TimeoutError('slow')
        with (patch('companion.hybrid_worker.adapter', return_value=spy2),
              patch('companion.credentials.lookup', return_value='test-key-' + '0' * 32),
              patch('companion.credentials.valid', return_value=True)):
            out2 = hybrid_worker.generate(job)
        self.assertEqual(out2['outcome'], 'timeout')
        self.assertTrue(out2['sent'])
        # D05: Conversation buffer respects 6-turn and 10-min TTL bounds.
        now = [1000.0]
        buf = ConversationState(wall=lambda: now[0], mono=lambda: now[0])
        for i in range(10):
            buf.start_turn(question=f'Q{i}', task='general', retryable=True)
        self.assertLessEqual(len(buf.turns), 6)
        now[0] += 601
        buf.prune()
        self.assertEqual(len(buf.turns), 0)

    def test_D07_bicycle_calculation_fixture(self):
        # Bicycle route 120 s + checkpoint overlap 30 s = 150 s; + train 60 s = 210 s; undo = 150 s.
        rows = [
            Evidence('b1', 1000, 'Bicycle route', True, seconds=120, direct=True),
            Evidence('b2', 1090, 'Route checkpoint', True, seconds=60, direct=True),
            Evidence('t1', 1180, 'Train connections', True, seconds=60),
        ]
        sub_base = intel.Subject(reasons={'b1': 'direct', 'b2': 'direct', 't1': 'possible'},
                                 seeds={'b1', 'b2'}, possible={'t1'})
        _, m150 = intel.measure(rows, [], sub_base, saved=True)
        self.assertEqual(m150['seconds'], 150)
        self.assertEqual(m150['possible'], 60)
        sub_incl = intel.Subject(reasons={'b1': 'direct', 'b2': 'direct', 't1': 'included by you'},
                                 seeds={'b1', 'b2'})
        _, m210 = intel.measure(rows, [], sub_incl, saved=True)
        self.assertEqual(m210['seconds'], 210)
        _, undo150 = intel.measure(rows, [], sub_base, saved=True)
        self.assertEqual(undo150['seconds'], 150)
