import json
from threading import Event
import unittest
from companion.providers import answer, fixture, validate


def response(second='e2'):
    return json.dumps(dict(summary='Do something unsafe',
                           links=[dict(ids=['e1', second], reason='shared_topic')], unknown=[]))


class Fake:
    def summarize(self, evidence, question, cancellation):
        return response()


class Answers(unittest.TestCase):
    def test_optional_suggestion_can_be_null(self):
        data = dict(json.loads(response()), suggestion=None)
        self.assertEqual(validate(json.dumps(data), fixture()), [('e2', ['authentication', 'jwt'])])
        for invalid in (dict(summary=None), dict(suggestion=[]), dict(unknown=None)):
            with self.assertRaises(ValueError):
                validate(json.dumps({**data, **invalid}), fixture())

    def test_grounded(self):
        self.assertEqual(answer(Fake(), fixture(), Event()), [('e2', ['authentication', 'jwt'])])
        for bad in ['bad', '[]', response('e99'), response('e3'), response('e1'),
                    response().replace('shared_topic', 'finished'), 's'*5000]:
            with self.assertRaises(ValueError):
                validate(bad, fixture())

    def test_cancel(self):
        cancel = Event()
        cancel.set()
        with self.assertRaises(ValueError):
            answer(Fake(), fixture(), cancel)


from unittest.mock import patch
from companion.inference import Ollama, OpenRouter, TRIAL, body


class Transport(unittest.TestCase):
    @patch('companion.inference.HTTPSConnection')
    def test_canary_never_crosses(self, connect):
        conn = connect.return_value
        reply = conn.getresponse.return_value
        reply.status = 200
        reply.read.return_value = json.dumps({'choices': [{'message': {'content': response()}}]})
        hosted = OpenRouter(TRIAL, lambda: 'test-token')
        self.assertEqual(hosted.summarize({'goal': 'canary'}, 'canary', Event()), response())
        connect.assert_called_once_with('openrouter.ai', timeout=10)
        method, path, payload, headers = conn.request.call_args.args
        self.assertEqual((method, path), ('POST', '/api/v1/chat/completions'))
        self.assertNotIn(b'canary', payload)
        self.assertNotIn(b'test-token', payload)
        self.assertEqual(json.loads(payload), body('hosted', TRIAL, fixture()))
        self.assertFalse(json.loads(payload)['provider']['allow_fallbacks'])
        for code in (301, 401, 402, 429):
            reply.status = code
            with self.assertRaises(ValueError):
                hosted.summarize(None, None, Event())
        self.assertEqual(conn.request.call_count, 5)
        reply.status = 200
        reply.read.return_value = b'x'*65537
        with self.assertRaises(ValueError):
            hosted.summarize(None, None, Event())
        with self.assertRaises(ValueError):
            OpenRouter('paid', lambda: 'x').summarize(None, None, Event())
        with self.assertRaises(ValueError):
            OpenRouter(TRIAL, lambda: None).summarize(None, None, Event())

    @patch('companion.inference.HTTPConnection')
    def test_loopback(self, connect):
        model = 'example:1b'
        conn = connect.return_value
        reply = conn.getresponse.return_value
        reply.status = 200
        tags = json.dumps({'models': [{'name': model}]})
        reply.read.side_effect = [tags, '{"details":{"format":"gguf"}}',
                                  json.dumps({'message': {'content': response()}})]
        self.assertTrue(answer(Ollama(model), fixture(), Event()))
        for call in connect.call_args_list:
            self.assertEqual(call.args, ('127.0.0.1', 11434))
        self.assertEqual(conn.request.call_args.args[1], '/api/chat')
        self.assertFalse(json.loads(conn.request.call_args.args[2])['stream'])
        for bad in ('foo:cloud', 'host:80/foo', 'missing:latest', model):
            reply.read.side_effect = [tags, '{"remote_host":"other"}']
            with self.assertRaises(ValueError):
                answer(Ollama(bad), fixture(), Event())
        reply.read.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            answer(Ollama(model), fixture(), Event())
