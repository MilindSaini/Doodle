"""No external network, personal data, keyring or installed desktop."""
import json
import unittest
from unittest.mock import patch

from companion import configuration as cfg, hybrid_worker
from companion.inference import Ollama
from tests.test_hybrid_service import HybridHarness
from tests.test_phase6_complete import Phase6Harness

BASE = 'https://models.example.org/service/v1'


class Repairs(HybridHarness, unittest.TestCase):
    def test_history_recovery_with_same_writer(self):
        original = self.a.writer
        self.a.fail()
        for enabled in (False, True):
            self.options['history'] = enabled
            self.a.configure()
            self.wait(lambda: not self.a.cleaning)
        self.assertIs(self.a.writer, original)
        self.assertFalse(self.a.failed)
        self.s.dispatch(dict(version=2, op='start', mode='titles', permissions=self.grants))
        self.visit()
        self.assertEqual(self.a.status(), 'Recording history')

    def test_ollama_timeouts(self):
        with patch('companion.inference.HTTPConnection') as connect, patch('companion.inference.request'):
            for path, seconds in [('/api/chat',60),('/api/embed',25),('/api/tags',8)]:
                Ollama.call(path)
                self.assertEqual(connect.call_args.kwargs['timeout'], seconds)

    def test_local_keep_alive_and_minilm(self):
        self.provider = 'ollama'
        self.visit()
        self.assertEqual(json.loads(self.ask()['preview'])['keep_alive'], 0)
        self.options.update({'ollama-keep-warm': True, 'hybrid-minilm': True})
        self.http.side_effect = [{'cloud':{'disabled':True}}, {'models':[{'name':'all-minilm:22m'}]},
            {'details':{'format':'gguf'},'capabilities':['embedding']},
            {'embeddings':[[1.,0.],[1.,0.]]}]
        plan = self.ask()
        self.assertEqual(json.loads(plan['preview'])['keep_alive'], '5m')
        self.assertEqual(json.loads(self.http.call_args.args[2])['keep_alive'], '5m')
        self.assertFalse(self.keys.called)

    def test_failed_read_does_not_clear_fault(self):
        from concurrent.futures import Future
        original = self.a.writer.request
        self.a.fail()
        def request(action, **kwargs):
            if action == 'resume':
                failed = Future()
                failed.set_exception(OSError('Unavailable'))
                return failed
            return original(action, **kwargs)
        with patch.object(self.a.writer, 'request', side_effect=request):
            self.a.configure()
            self.wait(lambda: not self.a.cleaning)
            self.assertTrue(self.a.failed)
            self.assertIsNone(self.a.live)

    def test_custom_activity_preview_and_url_bound_key(self):
        self.provider = 'custom'
        self.config['profiles']['custom'] = cfg.profile('custom','new-model',url=BASE)
        cfg.save(self.config)
        self.visit(title='Orchard inventory')
        self.assertNotIn('ticket', self.ask(question='Orchard'))
        self.options['hybrid-sharing'] = True
        review = self.ask(question='Orchard')
        self.assertEqual(review['endpoint'], BASE + '/chat/completions')
        self.http.assert_not_called()
        self.keys.assert_not_called()
        self.keys.side_effect = None
        self.keys.return_value = 'k'*32
        text = 'The titles suggest interest in orchard inventory.'
        reply = dict(interpretations=[dict(text=text,evidence=['e1'])],suggestion=None)
        self.http.side_effect = None
        self.http.return_value = dict(choices=[dict(message=dict(content=json.dumps(reply)))])
        result = self.ask('confirm',ticket=review['ticket'])
        self.assertEqual(result['reply']['provenance']['actual_writer'],'custom')
        self.assertIn(text,result['reply']['message'])
        self.keys.assert_called_once_with('custom', BASE)
        self.http.assert_called_once()
        conn, path, data, key, _ = self.http.call_args.args
        self.assertEqual((conn.host,path,key), ('models.example.org','/service/v1/chat/completions','k'*32))
        self.assertEqual(data, review['preview'].encode())
        self.assertNotIn(key, str(review)+str(result))
        retry = self.ask('retry', turnId=result['turnId'], attemptId=result['attemptId'])
        self.assertEqual(retry['preview'], review['preview'])
        self.config['profiles']['custom']['url'] = 'https://elsewhere.example.org/v1'
        cfg.save(self.config)
        self.ask('confirm', ticket=retry['ticket'])
        self.http.assert_called_once()


class General(Phase6Harness, unittest.TestCase):
    def test_warm_local_general_frozen_until_approval(self):
        config = cfg.defaults()
        config['profiles']['ollama'] = cfg.profile('ollama', 'local:1b')
        cfg.save(config)
        self.settings.set_string('hybrid-reasoning', 'ollama')
        self.settings.set_boolean('ollama-keep-warm', True)
        q = dict(action='search',question='What is a mural?')
        plan = self.ask_hybrid(**q)
        self.assertEqual(json.loads(plan['preview'])['keep_alive'], '5m')
        self.settings.set_boolean('ollama-keep-warm', False)
        self.assertEqual(self.ask_hybrid(action='confirm-gen',ticket=plan['ticket'])['outcome'], 'expired')
        self.assertEqual(json.loads(self.ask_hybrid(**q)['preview'])['keep_alive'], 0)

    def test_missing_custom_key_does_not_send(self):
        config = cfg.defaults()
        config['profiles']['custom'] = cfg.profile('custom', 'a-model', url=BASE)
        cfg.save(config)
        self.settings.set_string('hybrid-reasoning','custom')
        self.settings.set_boolean('general-cloud-text',True)
        review = self.ask_hybrid(action='search',question='What is a mural?')
        self.service.hybrid.worker.start = lambda m, job, cb, t: cb(hybrid_worker.generate(job))
        with patch('companion.credentials.lookup',return_value=None), patch('companion.inference.request') as http:
            answer = self.ask_hybrid(action='confirm-gen',ticket=review['ticket'])
            self.assertEqual(answer['outcome'], 'auth_error')
            http.assert_not_called()

    def test_custom_general_independent_consent(self):
        config = cfg.defaults()
        config['profiles']['custom'] = cfg.profile('custom','vendor/chat',url=BASE)
        cfg.save(config)
        self.assertTrue(self.settings.set_string('hybrid-reasoning','custom'))
        q = dict(action='search',question='What is a mural?')
        self.assertNotIn('ticket', self.ask_hybrid(**q))
        self.settings.set_boolean('general-cloud-text',True)
        review = self.ask_hybrid(**q)
        self.assertEqual(review['endpoint'],BASE+'/chat/completions')
        self.assertNotIn('observations', review['preview'])
        def run(module, job, cb, timeout):
            cb(hybrid_worker.generate(job))
        self.service.hybrid.worker.start = run
        text = 'A mural is a painting on a wall.'
        response = dict(choices=[dict(message=dict(content=json.dumps(dict(message=text))))])
        with patch('companion.credentials.lookup',return_value='k'*32) as lookup, \
                patch('companion.inference.request',return_value=response) as request:
            result = self.ask_hybrid(action='confirm-gen',ticket=review['ticket'])
            self.assertEqual(result['reply']['message'],text)
            self.assertEqual(result['reply']['provenance']['actual_writer'],'custom')
            lookup.assert_called_once_with('custom',BASE)
            request.assert_called_once()
            self.assertEqual(request.call_args.args[2],review['preview'].encode())
