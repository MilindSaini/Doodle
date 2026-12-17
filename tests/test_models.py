import json
import os
import tempfile
import unittest
from unittest.mock import Mock, patch
from threading import Event
from companion.inference import adapter, Gateway, RequestError, run
from tests.test_providers import response
from tests.test_timeline import Session
from tests.test_events import sample
from companion.summaries import Summaries
from companion import configuration as cfg
from companion.catalog import normalize


class Profiles(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, XDG_CONFIG_HOME=temp.name, XDG_STATE_HOME=temp.name)
        env.start()
        self.addCleanup(env.stop)

    def test_preferences(self):
        config = cfg.load()
        self.assertFalse(cfg.path().exists())
        config['profiles']['ollama'] = cfg.profile('ollama', 'sample:1b')
        config['profiles']['openrouter'] = cfg.profile('openrouter', cfg.TRIAL)
        config['default_provider'] = 'ollama'
        cfg.save(config)
        self.assertEqual(cfg.load(), config)
        self.assertEqual(cfg.path().stat().st_mode & 0o777, 0o600)
        for bad in [dict(api_key='fake'), dict(allow_cloud_activity=True),
                    dict(daily_request_limit=True), dict(default_provider='unknown')]:
            with self.assertRaises(ValueError):
                cfg.save({**config, **bad})
        with self.assertRaises(ValueError):
            cfg.profile('ollama', 'x:cloud')
        self.assertFalse(cfg.profile('openrouter', cfg.TRIAL, paid=True)['paid'])

    def test_endpoint(self):
        for bad in ['http://bad/v1', 'https://me@bad', 'https://bad/v1?key=x',
                    'https://bad/../v1', 'https://bad:99999/v1', 'https://bad/x#y']:
            with self.assertRaises(ValueError):
                cfg.endpoint(bad)
        self.assertEqual(cfg.endpoint('https://api.example.org:8443/v1').port, 8443)

    def test_filters(self):
        item = dict(id='vendor/name', name='Cool Model', context_length=64000,
                    pricing=dict(prompt='0.00', completion='0'), supported_parameters=[
                        'reasoning', 'structured_outputs'], architecture=dict(
                        output_modalities=['text'], input_modalities=['image']))
        free, paid = normalize('openrouter', dict(data=[item, dict(item, id='vendor/other',
            pricing=dict(prompt='0.2', completion='0')), {'id': 'openrouter/auto'}, None]))
        self.assertTrue(free.matches('COOL vendor', 'Free', ['Text', 'Reasoning', 'Structured', 'Vision'], 32000))
        self.assertFalse(paid.matches(cost='Free'))
        self.assertFalse(free.matches(minimum=80000))
        catalog = normalize('ollama', dict(models=[{'name': 'a:b'}, {'name': 'x:y', 'remote': True}]))
        self.assertEqual([m.id for m in catalog], ['a:b'])

    def test_invalid_or_replaced_file(self):
        cfg.save(cfg.defaults())
        cfg.path().chmod(0o644)
        with self.assertRaises(ValueError):
            cfg.load()
        cfg.path().chmod(0o600)
        cfg.path().write_text('{"secret":"x"}')
        with self.assertRaises(ValueError):
            cfg.load()

    def test_missing_and_changed_configuration(self):
        from companion.summaries import Summaries
        from companion.timeline import Timeline
        from unittest.mock import Mock
        ai, timeline = Summaries(), Timeline()
        ai.worker = Mock()
        ai.handle('preview', {'demo': True}, timeline, Mock())
        self.assertIsNone(ai.ticket)
        config = cfg.defaults()
        config.update(default_provider='openrouter', profiles={'openrouter': cfg.profile(
            'openrouter', cfg.TRIAL)})
        cfg.save(config)
        ai.handle('preview', {'demo': False}, timeline, Mock())
        self.assertIsNone(ai.ticket)
        ai.handle('preview', {'demo': True}, timeline, Mock())
        self.assertTrue(ai.ticket)
        cfg.save(cfg.defaults())
        ai.handle('confirm', {'ticket': ai.ticket}, timeline, Mock())
        ai.worker.start.assert_not_called()
        self.assertIsNone(ai.ticket)


class GatewayTests(unittest.TestCase):
    @patch('companion.credentials.lookup', return_value='a'*30)
    @patch('companion.inference.HTTPSConnection')
    def test_public_refresh_and_key_test(self, connect, key):
        conn = connect.return_value
        reply = conn.getresponse.return_value
        reply.status = 200
        data = json.dumps({'data': [{'id': 'sample/one'}]})
        reply.read.side_effect = [data, '{"data":{}}', data, data]
        client = adapter('openrouter', model='sample/one')
        self.assertEqual(client.list_models()[0].id, 'sample/one')
        key.assert_not_called()
        client.test_connection()
        key.assert_called_once_with('openrouter', '')
        calls = conn.request.call_args_list
        self.assertEqual([c.args[1] for c in calls], ['/api/v1/models', '/api/v1/key', '/api/v1/models'])
        self.assertEqual([c.args[0] for c in calls], ['GET']*3)
        self.assertNotIn('Authorization', calls[0].args[-1])
        self.assertIn('Authorization', calls[1].args[-1])
        with self.assertRaises(RequestError):
            client.get_capabilities('missing')

    @patch('companion.credentials.lookup', return_value='a'*30)
    @patch('companion.inference.HTTPSConnection')
    def test_endpoints_do_not_share_keys_or_session_data(self, connect, key):
        url = 'https://example.org:443/custom/v1'
        conn = connect.return_value
        reply = conn.getresponse.return_value
        reply.status = 200
        reply.read.return_value = json.dumps({'choices': [{'message': {'content': response()}}],
                                               'usage': {'total_tokens': 77}})
        for provider, model, base in [('custom', 'my-model', url), ('openrouter', 'org/name', '')]:
            gateway = Gateway(provider, cfg.profile(provider, model, 0.7, 512, base))
            result = gateway.generate('context_analysis', {'private-canary': True}, Event())
            self.assertEqual(result['tokens'], 77)
            sent = conn.request.call_args.args[2]
            self.assertNotIn(b'private-canary', sent)
            self.assertEqual(json.loads(sent), gateway.preview(None))
            key.assert_called_with(provider, base)
            if base:
                self.assertEqual(conn.request.call_args.args[1], '/custom/v1/chat/completions')
            else:
                self.assertIn('max_price', json.loads(sent)['provider'])
        self.assertNotIn('max_price', Gateway('openrouter',
            cfg.profile('openrouter', 'org/model', paid=True)).preview(None)['provider'])

    @patch('companion.credentials.lookup')
    @patch('companion.inference.HTTPSConnection')
    def test_keyless_custom_and_no_auto_fallback(self, connect, lookup):
        conn = connect.return_value
        conn.getresponse.return_value.status = 302
        with self.assertRaises(RequestError):
            adapter('custom', url='https://example.org/v1', auth=False).list_models()
        lookup.assert_not_called()
        conn.request.assert_called_once()
        self.assertNotIn('Authorization', conn.request.call_args.args[-1])


class ContextIntegration(Session):
    @patch('companion.inference.HTTPConnection')
    def test_profile_to_context_and_accounting(self, connect):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,
                XDG_CONFIG_HOME=tmp, XDG_STATE_HOME=tmp):
            self.visit(sample(title='JWT authentication docs'))
            self.mark()
            self.do('notes', note='canary', goal='secret-goal')
            self.visit(sample(title='JWT authentication tests'))
            config = cfg.defaults()
            config.update(default_provider='ollama', daily_request_limit=1, profiles={
                'ollama': cfg.profile('ollama', 'sample:1b', 0.5, 800)})
            cfg.save(config)
            ai = Summaries()
            ai.worker = Mock()
            ai.handle('preview', {'demo': False}, self.t, Mock())
            preview = json.loads(ai.state['preview'])
            self.assertNotIn('canary', ai.state['preview'])
            self.assertEqual(preview['options'], {'num_predict': 800, 'temperature': 0.5})
            ai.handle('confirm', {'ticket': ai.ticket}, self.t, Mock())
            _, payload, done, _ = ai.worker.start.call_args.args
            conn = connect.return_value
            reply = conn.getresponse.return_value
            reply.status = 200
            reply.read.side_effect = ['{"models":[{"name":"sample:1b"}]}',
                '{"details":{"format":"gguf"}}', json.dumps({'message': {'content': response()},
                                                              'prompt_eval_count': 22, 'eval_count': 30})]
            done(run(payload))
            self.assertEqual(json.loads(conn.request.call_args.args[2]), preview)
            self.assertIn('52 tokens', ai.state['status'])
            self.assertIn(self.t.current['event_id'][:6], ai.state['status'])
            self.assertIn('1/1 today', ai.state['status'])
            ai.handle('preview', {'demo': True}, self.t, Mock())
            ai.handle('confirm', {'ticket': ai.ticket}, self.t, Mock())
            ai.worker.start.assert_called_once()
            self.assertTrue(self.t.mark)


class NvidiaDirect(unittest.TestCase):
    def test_lightning_preview_reserves_output_for_json(self):
        model = 'nvidia/nemotron-3.5-lightning-30b-a3b'
        preview = Gateway('nvidia', cfg.profile('nvidia', model)).preview(None)
        self.assertEqual(preview['chat_template_kwargs'], {'enable_thinking': False})
        other = Gateway('nvidia', cfg.profile('nvidia', 'other/chat')).preview(None)
        self.assertNotIn('chat_template_kwargs', other)

    @patch('companion.credentials.lookup', return_value='nvapi-' + 'x'*30)
    @patch('companion.inference.HTTPSConnection')
    def test_direct_discovery_and_generation(self, connect, key):
        conn = connect.return_value
        reply = conn.getresponse.return_value
        reply.status = 200
        model = 'nvidia/fixture-chat'
        reply.read.side_effect = [json.dumps({'data': [{'id': model}]}),
            json.dumps({'choices': [{'message': {'content': response()}}]})]
        settings = cfg.profile('nvidia', model)
        self.assertEqual(adapter('nvidia', **settings).test_connection().id, model)
        result = run(dict(provider='nvidia', settings=settings, evidence={'canary': True}))
        self.assertTrue(result['links'])
        self.assertEqual([c.args[1] for c in conn.request.call_args_list],
                         ['/v1/models', '/v1/chat/completions'])
        self.assertEqual([c.kwargs['timeout'] for c in connect.call_args_list], [10, 60])
        for call in connect.call_args_list:
            self.assertEqual(call.args[0], 'integrate.api.nvidia.com')
        key.assert_called_with('nvidia', '')
        _, _, data, headers = conn.request.call_args.args
        self.assertEqual(headers['Authorization'], 'Bearer ' + key.return_value)
        self.assertNotIn(b'canary', data)
        self.assertNotIn('provider', json.loads(data))
        with self.assertRaises(ValueError):
            cfg.profile('nvidia', cfg.TRIAL)
