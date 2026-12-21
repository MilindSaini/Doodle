import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch, Mock

from companion.inference import TRIAL
from companion.summaries import Summaries, reserve
from tests.test_events import sample
from tests.test_timeline import Session


class Consent(Session):
    def setUp(self):
        super().setUp()
        env = patch.dict(os.environ, XDG_CONFIG_HOME='/dev/null/config')
        env.start()
        self.addCleanup(env.stop)

    def test_counter_survives_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            reserve(1, Path(tmp))
            with self.assertRaises(ValueError):
                reserve(1, Path(tmp))
            data = json.loads((Path(tmp)/'where-was-i/attempts.json').read_text())
            self.assertEqual(set(data), {'date', 'count'})

    @patch('companion.summaries.reserve')
    def test_consent_and_stale_result(self, count):
        self.visit(sample(title='private-canary'))
        self.mark()
        self.do('notes', goal='canary', note='canary')
        ai = Summaries()
        ai.worker = Mock()
        notify = Mock()
        config = dict(provider='hosted', model=TRIAL, demo=True, limit=5)
        ai.handle('preview', dict(config, demo=False), self.t, notify)
        self.assertIsNone(ai.ticket)
        ai.handle('preview', config, self.t, notify)
        self.assertNotIn('canary', ai.state['preview'])
        ai.worker.start.assert_not_called()
        ai.handle('confirm', {'ticket': ai.ticket}, self.t, notify)
        count.assert_called_once_with(5)
        _, payload, callback, _ = ai.worker.start.call_args.args
        self.assertNotIn('canary', json.dumps(payload))
        ai.clear()
        callback({'links': [['e2', ['jwt', 'authentication']]]})
        notify.assert_not_called()
        self.assertEqual(ai.state, {'status': 'Local rules'})
        self.assertTrue(self.t.mark)

    @patch('companion.summaries.reserve')
    def test_local_preview_and_failure(self, count):
        self.visit(sample(title='Guide'))
        self.mark()
        self.do('notes', goal='secret-goal', note='secret-note')
        ai = Summaries()
        ai.worker = Mock()
        config = dict(provider='local', model='test:1b', demo=False, limit=1)
        ai.handle('preview', config, self.t, Mock())
        self.assertNotIn('secret', ai.state['preview'])
        count.side_effect = OSError()
        ai.handle('confirm', {'ticket': ai.ticket}, self.t, Mock())
        ai.worker.start.assert_not_called()
        self.assertTrue(ai.state['status'].startswith('Local rules'))

    @patch('companion.summaries.reserve')
    def test_automatic_reference_without_mark(self, reserve):
        self.visit(sample(title='JWT authentication guide'))
        view = self.visit(sample('code', 'JWT authentication editor'))
        self.assertIn('Revisit reviewer', view['suggestion'])
        ai = Summaries()
        ai.worker = Mock()
        config = dict(provider='local', model='test:1b', demo=False, limit=1)
        notify = Mock()
        ai.handle('preview', config, self.t, notify)
        self.assertIn('authentication', ai.state['preview'])
        self.assertNotIn('reviewer.desktop', ai.state['preview'])
        ai.worker.start.assert_not_called()
        self.assertIsNone(self.t.mark)
        ai.handle('confirm', {'ticket': ai.ticket}, self.t, notify)
        ai.worker.start.call_args.args[2]({'links': [['e2', ['authentication', 'jwt']]]})
        self.assertIn(view['recent'][1]['event_id'][:6], ai.state['status'])
        self.assertIsNone(self.t.mark)

    @patch('companion.summaries.reserve', return_value=1)
    def test_explicit_connection_review_uses_exact_fiction_and_only_checked_words(self, reserve_attempt):
        from companion import configuration as cfg
        from companion.inference import Gateway
        self.visit(sample(title='never-include-this'))
        config = cfg.defaults()
        config.update(default_provider='nvidia', profiles={'nvidia': cfg.profile('nvidia', 'fake/chat')})
        ai, notify = Summaries(), Mock()
        ai.worker = Mock()
        with patch.object(cfg, 'load', return_value=config):
            ai.handle('preview', {'demo': True}, self.t, notify)
            ai.worker.start.assert_not_called()
            self.assertNotIn('never-include-this', ai.state['preview'])
            self.assertEqual(ai.state['model'], 'fake/chat')
            preview, ticket = ai.state['preview'], ai.ticket
            ai.handle('confirm', {'ticket': ticket}, self.t, notify)
            self.assertTrue(ai.state['pending'])
            _, payload, done, _ = ai.worker.start.call_args.args
            gateway = Gateway(payload['provider'], payload['settings'])
            self.assertEqual(preview, json.dumps(gateway.preview(payload['evidence']), ensure_ascii=False))
            done({'links': [['e2', ['authentication', 'jwt']]], 'summary': 'invented'})
            self.assertNotIn('invented', json.dumps(ai.state))
            self.assertEqual(ai.state['kind'], 'links')
            self.assertEqual(ai.state['count'], 3)
            self.assertTrue(ai.state['demo'])
            ai.handle('confirm', {'ticket': ticket}, self.t, notify)
            ai.worker.start.assert_called_once()
            reserve_attempt.assert_called_once()

    def test_auto_local_needs_evidence_and_preserves_permissions(self):
        from companion import configuration as cfg
        config = cfg.defaults()
        config.update(default_provider='ollama', profiles={'ollama': cfg.profile('ollama', 'local:test')})
        ai = Summaries()
        ai.worker = Mock()
        with patch.object(cfg, 'load', return_value=config):
            self.visit(sample(title='JWT authentication'))
            ai.handle('preview', {'demo': 'auto'}, self.t, Mock())
            self.assertIsNone(ai.ticket)
            self.visit(sample('code', 'JWT authentication editor'))
            ai.handle('preview', {'demo': 'auto'}, self.t, Mock())
            self.assertFalse(ai.state['demo'])
            self.assertIn('authentication', ai.state['preview'])
            self.assertNotIn('reviewer.desktop', ai.state['preview'])
            ai.worker.start.assert_not_called()

    @patch('companion.summaries.reserve', return_value=1)
    def test_recheck_words_before_rendering_and_safe_errors(self, _reserve):
        for result, expected in [
            ({'links': [['e2', ['authentication', 'invented']]]}, 'unverified'),
            ({'status': 'Provider timed out'}, 'timed out'),
            ({'status': 'Provider offline'}, 'offline'),
            ({'status': 'Access denied'}, 'denied'),
            ({'status': 'Invalid response'}, 'Invalid response'),
        ]:
            ai = Summaries()
            ai.worker = Mock()
            config = dict(provider='hosted', model=TRIAL, demo=True, limit=5)
            ai.handle('preview', config, self.t, Mock())
            ai.handle('confirm', {'ticket': ai.ticket}, self.t, Mock())
            ai.worker.start.call_args.args[2](result)
            self.assertIn(expected, ai.state['status'])
            self.assertNotIn('body', ai.state)
            self.assertNotIn('invented', json.dumps(ai.state))
            self.assertFalse(ai.state.get('pending'))
