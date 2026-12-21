import unittest
from unittest.mock import patch
from companion.hybrid_worker import embed
from companion.inference import RequestError
from doodle_hybrid.engine import EMBED_MODEL, EMBED, ModelError


class Readiness(unittest.TestCase):
    def test_blocked_before_payload(self):
        verified = {'cloud': {'disabled':True}}
        tags = {'models':[{'name':EMBED_MODEL}]}
        for replies, reason in [
            ([TimeoutError()], 'timed out'),
            ([ConnectionRefusedError()], 'unreachable'),
            ([RequestError('private sample')], 'status unsupported'),
            ([{'cloud':{'disabled':1}}], 'cannot confirm'),
            ([{'cloud':{'disabled':False}}], 'OLLAMA_NO_CLOUD'),
            ([verified,{'models':[]}], 'model missing'),
            ([verified,{'models':[{'name':EMBED_MODEL,'remote':True}]}], 'remote model'),
            ([verified,tags,{'details':{'format':'gguf'},'capabilities':['completion']}], 'capability')]:
            with self.subTest(reason=reason), patch('companion.inference.request',side_effect=replies) as http:
                with self.assertRaisesRegex(ModelError,reason):
                    embed(EMBED,b'never-submit')
                self.assertNotIn('never-submit',str(http.call_args_list))

    def test_offline_fallback_and_vector_validation(self):
        from companion.hybrid_worker import check_embeddings, LocalModeError
        verified = [{'cloud':{'disabled':True}},{'models':[{'name':EMBED_MODEL}]},
                    {'details':{'format':'gguf'},'capabilities':['embedding']}]
        for vectors in ([], [[0],[1],[1]], [[1],[float('nan')],[1]], [[1],[1,0],[1]]):
            with patch('companion.inference.request',side_effect=verified+[{'embeddings':vectors}]) as http:
                with self.assertRaisesRegex(LocalModeError,'invalid local model response'):
                    check_embeddings()
                self.assertEqual(http.call_count,4)
        with patch('companion.inference.request',side_effect=verified+[{'embeddings':[[1],[1],[1]]}]) as http:
            check_embeddings()
            self.assertEqual([c.args[1] for c in http.call_args_list],
                             ['/api/status','/api/tags','/api/show','/api/embed'])
            self.assertTrue(all((c.args[0].host,c.args[0].port)==('127.0.0.1',11434)
                                for c in http.call_args_list))
