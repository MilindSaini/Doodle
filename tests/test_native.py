"""Native provider and screenshot flows using fictional data in isolated profiles."""
import base64
import json
import unittest
from unittest.mock import patch

from companion import configuration as cfg, hybrid_worker, inference, native
from tests.test_phase6_complete import Phase6Harness
from tests.test_hybrid_service import HybridHarness


def response(provider, obj):
    text = json.dumps(obj)
    if provider == 'gemini':
        return dict(candidates=[dict(finishReason='STOP', content=dict(role='model', parts=[
            dict(text='hidden', thought=True), dict(text=text)]))])
    return dict(role='assistant', stop_reason='end_turn', content=[dict(type='text', text=text)])


class Protocol(unittest.TestCase):
    def test_catalogues_and_auth_headers(self):
        for provider in native.BASE:
            with self.subTest(provider=provider), patch('companion.credentials.lookup',return_value='k'*32), \
                    patch('companion.inference.HTTPSConnection') as conn:
                reply = conn.return_value.getresponse.return_value
                reply.status = 200
                obj = (dict(models=[dict(name='models/chat', supportedGenerationMethods=['generateContent']),
                                    dict(name='models/embed', supportedGenerationMethods=['embedContent'])])
                       if provider == 'gemini' else dict(data=[dict(id='chat')]))
                reply.read.return_value = json.dumps(obj).encode()
                self.assertEqual(inference.adapter(provider,'chat').test_connection().id,'chat')
                method,path,body,headers = conn.return_value.request.call_args.args
                self.assertEqual((method,body),('GET',None))
                self.assertNotIn('Authorization',headers)
                self.assertEqual(headers['x-goog-api-key' if provider=='gemini' else 'x-api-key'],'k'*32)
                self.assertNotIn('k'*32,path)
                if provider=='claude':
                    self.assertEqual(headers['anthropic-version'],'2023-06-01')

    def test_reject_incomplete_or_tool_responses_and_invalid_ids(self):
        for provider in native.BASE:
            for bad in ('../escape','model:generateContent','foo/bar','AIza'+'k'*32,'sk-ant-test'):
                with self.assertRaises(ValueError):
                    cfg.profile(provider,bad)
            raw = response(provider, dict(message='ok'))
            if provider == 'gemini':
                raw['candidates'][0]['finishReason']='MAX_TOKENS'
            else:
                raw['content'].append(dict(type='tool_use'))
            with self.assertRaises(ValueError):
                native.unwrap(provider,raw)

    def test_provider_keys_excluded_from_text_and_notes(self):
        from companion.adapters import filtered
        from doodle_hybrid.engine import clean
        for prefix in ('AIza','AQ.', 'sk-ant-'):
            sample = prefix + 'x'*32
            self.assertIsNone(filtered('Page ' + sample))
            self.assertFalse(clean('Test ' + sample))

    def test_screen_minilm_and_keyword_fallback(self):
        job = dict(backend='minilm', labels=['repair bicycle','buy sugar'], question='fix bike', warm=True)
        with patch('companion.hybrid_worker.embed',return_value=dict(embeddings=[[1,0],[1,0],[0,1]])) as local:
            self.assertEqual(hybrid_worker.screen_matches(job)['indices'],[0])
            self.assertEqual(json.loads(local.call_args.args[1])['keep_alive'],'5m')
        with patch('companion.hybrid_worker.embed',side_effect=OSError):
            result = hybrid_worker.screen_matches(dict(job,question='sugar'))
            self.assertTrue(result['fallback'])
            self.assertEqual(result['indices'],[1])


class NativeAsk(Phase6Harness, unittest.TestCase):
    def select(self, provider):
        config = cfg.defaults()
        config['profiles'][provider] = cfg.profile(provider,'model-v1')
        cfg.save(config)
        self.assertTrue(self.settings.set_string('hybrid-reasoning',provider))
        self.service.hybrid.worker.start = lambda m,job,cb,t: cb(hybrid_worker.generate(job))

    def test_general_grant_review_and_reply(self):
        for provider in native.BASE:
            self.select(provider)
            self.settings.set_boolean('general-cloud-text',False)
            q = dict(action='search',question='What is a mural?')
            self.assertNotIn('ticket',self.ask_hybrid(**q))
            self.settings.set_boolean('general-cloud-text',True)
            review = self.ask_hybrid(**q)
            msg = 'A mural is a painting on a wall.'
            with patch('companion.credentials.lookup',return_value='k'*32) as key, \
                    patch('companion.inference.request',return_value=response(provider,dict(message=msg))) as http:
                answer = self.ask_hybrid(action='confirm-gen',ticket=review['ticket'])
                self.assertEqual(answer['reply']['provenance']['actual_writer'],provider)
                self.assertEqual(answer['reply']['message'],msg)
                key.assert_called_once_with(provider)
                conn,path,data,_,_ = http.call_args.args
                self.assertEqual('https://'+conn.host+path,review['endpoint'])
                self.assertEqual(data,review['preview'].encode())
                self.assertNotIn('image',str(data))
                retry=self.ask_hybrid(action='retry',turnId=answer['turnId'],attemptId=answer['attemptId'])
                self.assertEqual(retry['preview'],review['preview'])
                http.assert_called_once()

    def test_image_approval_bound_to_bytes(self):
        image = base64.b64encode(b'\xff\xd8\xff'+b'x'*160000+b'\xff\xd9').decode()
        for provider in native.BASE:
            self.select(provider)
            q = dict(action='screen',question='What color is the square?',image=image)
            review = self.ask_hybrid(**q)
            self.assertEqual(review['imageHash'],native.image_hash(image))
            self.assertNotIn(image,str(review))
            self.service.hybrid.focus_changed()
            with patch('companion.credentials.lookup',return_value='k'*32), \
                    patch('companion.inference.request',return_value=response(provider,dict(message='A blue square.'))) as http:
                answer = self.ask_hybrid(action='confirm-gen',ticket=review['ticket'])
                self.assertEqual(answer['reply']['source'],'screen')
                self.assertEqual(answer['reply']['message'],'A blue square.')
                self.assertFalse(answer['reply']['retry_allowed'])
                self.assertNotIn(image,str(answer))
                self.assertIsNone(self.service.hybrid.gen_plan)
                followup = self.ask_hybrid(action='search',question='Explain that')
                self.assertIn('Paste the screenshot again', followup['status'])
                self.assertEqual(http.call_args.args[2].decode().replace(image,'[JPEG shown above]'),review['preview'])
                self.assertEqual(self.ask_hybrid(action='confirm-gen',ticket=review['ticket'])['outcome'],'expired')
                http.assert_called_once()

    def test_large_screen_request_through_private_worker_pipe(self):
        from gi.repository import Gio
        self.select('gemini')
        del self.service.hybrid.worker.start
        # Replace only key and transport inside the disposable worker. The
        # real pipe has to carry more than the normal system pipe capacity.
        stub = """
import json, runpy
from companion import credentials, inference
credentials.lookup = lambda *args: 'k'*32
def fake(connection, path, data, *args, **kwargs):
    assert connection.host == 'generativelanguage.googleapis.com'
    assert len(json.loads(data)['contents'][0]['parts'][1]['inlineData']['data']) > 200000
    return dict(candidates=[dict(finishReason='STOP', content=dict(
        role='model', parts=[dict(text=json.dumps(dict(message='Blue square.')))]))])
inference.request = fake
runpy.run_module('companion.hybrid_worker', run_name='__main__')
"""
        original = Gio.Subprocess.new
        def launch(args, flags):
            self.assertEqual(args[-1], 'companion.hybrid_worker')
            return original([args[0], '-Bs', '-c', stub], flags)
        image = base64.b64encode(b'\xff\xd8\xff'+b'x'*160000+b'\xff\xd9').decode()
        review = self.ask_hybrid(action='screen',question='What color?',image=image)
        with patch.object(Gio.Subprocess,'new',side_effect=launch):
            result = self.ask_hybrid(action='confirm-gen',ticket=review['ticket'])
        self.assertEqual(result['reply']['message'],'Blue square.')

    def test_image_revocation_and_invalid_attachments(self):
        self.select('claude')
        for image in ['', 'invalid', 'A'*221000, None]:
            self.assertNotIn('ticket',self.ask_hybrid(action='screen',question='Describe this',image=image))
        image = base64.b64encode(b'\xff\xd8\xffabc\xff\xd9').decode()
        plan = self.ask_hybrid(action='screen',question='Describe this',image=image)
        self.settings.set_string('hybrid-reasoning','off')
        self.assertNotIn('ai',self.ask_hybrid(action='confirm-gen',ticket=plan['ticket']))

    def test_search_saved_screen_excerpts(self):
        self.settings.set_boolean('history',True)
        self.settings.set_boolean('history-notes',True)
        self.service.archive.configure()
        self.wait(lambda: not self.service.archive.cleaning)
        for label,text in [('Screen excerpt','Bicycle repair manual'),('Other','Unrelated bike store')]:
            self.assertTrue(self.ask_hybrid(action='note-save-saved',label=label,text=text)['ok'])
        self.service.archive.loaded = False
        self.settings.set_string('hybrid-backend','bge')
        self.service.hybrid.worker.start = lambda m,job,cb,t: cb(hybrid_worker.screen_matches(job))
        with patch('companion.bge_worker.score',return_value=dict(query=[.91],pairs=[],truncated=0)) as score:
            result = self.ask_hybrid(action='search',question='Search my screens for fixing bikes')
            score.assert_called_once_with(['Bicycle repair manual'],'fixing bikes')
            self.assertIn('Bicycle',result['reply']['message'])
            self.assertIn('BGE',result['reply']['qualification'])
            self.settings.set_boolean('history-notes',False)
            self.service.archive.configure()
            self.assertNotIn('Bicycle',str(self.ask_hybrid(action='search',question='Show screen notes')))


class NativeActivity(HybridHarness, unittest.TestCase):
    def test_both_providers_activity(self):
        self.visit(title='Orchard inventory')
        self.keys.side_effect = self.http.side_effect = None
        self.keys.return_value = 'k'*32
        for provider in native.BASE:
            self.provider = provider
            self.config['profiles'][provider] = cfg.profile(provider, 'model-v1')
            cfg.save(self.config)
            self.options['hybrid-sharing'] = False
            self.assertNotIn('ticket',self.ask(question='Orchard'))
            self.options['hybrid-sharing'] = True
            review = self.ask(question='Orchard')
            text = 'The titles suggest interest in orchard inventory.'
            self.http.return_value = response(provider,dict(
                interpretations=[dict(text=text,evidence=['e1'])],suggestion=None))
            answer = self.ask('confirm',ticket=review['ticket'])
            self.assertIn(text,answer['reply']['message'])
            self.assertEqual(answer['reply']['provenance']['actual_writer'],provider)
            self.assertEqual(self.http.call_args.args[2],review['preview'].encode())
