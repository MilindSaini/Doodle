"""Synthetic GLib, SQLite and adapter integration. No desktop, real keyring or HTTP."""
import json
import os
from datetime import date
import time
import unittest
from unittest.mock import patch

from companion import configuration as cfg, hybrid_worker
from companion.hybrid import Hybrid
from companion.inference import RequestError
from doodle_hybrid.engine import EMBED_MODEL
from tests import test_archive
from tests.test_events import sample


class HybridHarness:
    setUpArchive = test_archive.HistoryIntegration.setUp
    close = test_archive.HistoryIntegration.close
    wait = test_archive.HistoryIntegration.wait
    visit = test_archive.HistoryIntegration.visit
    enable = test_archive.HistoryIntegration.enable
    step = test_archive.HistoryIntegration.step
    pulse = test_archive.HistoryIntegration.pulse
    save = test_archive.HistoryIntegration.save
    request = test_archive.HistoryIntegration.request

    def setUp(self):
        self.setUpArchive()
        self.enterContext(patch.dict(os.environ, XDG_STATE_HOME=os.environ['XDG_DATA_HOME']))
        self.provider = 'off'
        self.preferences.get_string.side_effect = lambda k: self.provider if k == 'hybrid-reasoning' else ''
        self.options.update({'hybrid-sharing':False, 'hybrid-minilm': False})
        self.s.hybrid = self.h = Hybrid(self.s)
        self.addCleanup(self.h.cancel)
        self.enable()
        self.config = cfg.defaults()
        for name, model in [('nvidia','vendor/local'), ('openrouter','vendor/other'), ('ollama','test:1b')]:
            self.config['profiles'][name] = cfg.profile(name, model)
        cfg.save(self.config)
        self.jobs = []
        self.http = self.enterContext(patch('companion.inference.request', side_effect=AssertionError))
        self.keys = self.enterContext(patch('companion.credentials.lookup', side_effect=AssertionError))
        def run(module, payload, callback, timeout):
            self.assertEqual(module,'companion.hybrid_worker')
            self.jobs.append(payload)
            callback((hybrid_worker.confirm if payload['action']=='confirm' else hybrid_worker.rank)(payload))
        self.h.worker.start = run

    def ask(self, action='search', question='Lecture', **options):
        t = self.s.timeline
        return self.request('hybrid', session=t.session, generation=t.generation, action=action,
                            **({'question':question} if action=='search' else {}), **options)


class HybridIntegration(HybridHarness, unittest.TestCase):
    def test_scope_exact_and_duration(self):
        self.visit()
        event = self.s.timeline.current['event_id']
        self.clock += 10
        self.pulse('boundary')
        self.visit(title='Unrelated')
        self.clock += 9
        self.pulse('boundary')
        day = date.fromtimestamp(self.clock).isoformat()
        args = dict(first=day,last=day)
        self.assertIn('Unrelated', str(self.ask(question='Where was I?', **args)['facts']))
        self.assertIn('19 s', str(self.ask(question='How long?', **args)['facts']))
        self.assertIn('Lecture', str(self.ask('object',event=event)['facts']))
        self.assertFalse(self.jobs)
        self.assertIn('Lecture', str(self.ask(**args)['facts']))
        self.keys.assert_not_called()
        self.http.assert_not_called()

    def test_activity_filter_and_forget(self):
        self.visit()
        self.clock += 15
        self.pulse('boundary')
        t = self.s.timeline
        scope = dict(session=t.session, generation=t.generation)
        initial = self.request('activities', **scope)
        state = self.request('activities', **scope, action='create', name='Working',
                             items=[t.current['event_id']], revision=initial['revision'])
        self.visit(title='Lecture unrelated')
        self.clock += 9
        self.pulse('boundary')
        day = date.fromtimestamp(self.clock).isoformat()
        answer = self.ask(first=day,last=day,goal=state['goals'][0]['id'])
        self.assertEqual(len(answer['facts']),1)
        self.assertNotIn('unrelated', str(answer))
        prep = self.request('prepare-forget', scope={'everything':True})
        self.request('confirm-forget', ticket=prep['ticket'])
        self.assertIsNone(self.h.context)

    def test_untrusted_policy_flags_and_demo(self):
        self.provider = 'nvidia'
        self.visit()
        self.assertNotIn('ticket',self.ask(cloud_enabled=True,sharing=True))
        demo = self.ask('demo', question='personal', provider='openrouter')
        self.assertEqual(demo['provider'],'nvidia')
        self.assertNotIn('personal',demo['preview'])
        self.assertNotIn('Lecture',demo['preview'])
        self.keys.assert_not_called()
        self.http.assert_not_called()

    def test_hosted_exact_bytes_key_scope_exclusion_and_replay(self):
        self.options['hybrid-sharing'] = True
        for provider in ('nvidia','openrouter'):
            self.provider = provider
            self.visit(title='Lecture beta')
            self.visit(title='Lecture alpha')
            plan = self.ask()
            self.assertNotIn('code.desktop',plan['preview'])
            self.assertNotIn(self.s.timeline.current['event_id'],plan['preview'])
            revised = self.ask('exclude',ticket=plan['ticket'],index=0)
            self.assertNotEqual(plan['ticket'],revised['ticket'])
            self.assertIn('Lecture beta', plan['review'][0])
            self.assertNotIn('Lecture beta', revised['preview'])
            self.assertIn('Lecture alpha', revised['preview'])
            self.keys.side_effect = None
            self.keys.return_value = 'f'*32
            self.http.side_effect = [{'data':[{'id':plan['model']}]},
                {'choices':[{'message':{'content':json.dumps({'relation':'unclear','topic_source':None,'next_step':'review_last','evidence':['e1']})}}]}]
            response = self.ask('confirm',ticket=revised['ticket'])
            self.assertEqual(self.keys.call_args.args,(provider,))
            self.assertEqual(self.http.call_args.args[2],revised['preview'].encode())
            self.assertEqual(response['answer']['reasoning'], cfg.PROVIDERS[provider])
            self.assertNotIn('selected e1',str(response))
            self.assertNotIn('untrusted prose',str(response))
            self.assertNotIn('suggestion',self.ask('confirm',ticket=revised['ticket']))
            self.assertIsNone(self.h.plan)
            self.s.dispatch(dict(version=2,op='start',mode='titles',permissions=self.grants))

    def test_local_ollama_no_key_no_host(self):
        self.provider='ollama'
        self.visit()
        review=self.ask()
        self.http.side_effect = [{'cloud':{'disabled':True}}, {'models':[{'name':'test:1b'}]},
            {'details':{'format':'gguf'},'capabilities':['completion']},
            {'message':{'content':'{"relation":"unclear","topic_source":null,"next_step":"review_last","evidence":["e1"]}'}}]
        result=self.ask('confirm',ticket=review['ticket'])
        self.assertEqual(result['answer']['reasoning'],cfg.PROVIDERS['ollama'])
        self.keys.assert_not_called()
        for call in self.http.call_args_list:
            self.assertEqual(call.args[0].host,'127.0.0.1')
            self.assertFalse(call.kwargs.get('key'))

    def test_revocation_and_expired_ticket(self):
        self.provider='nvidia'
        self.options['hybrid-sharing']=True
        self.visit()
        for mode in ('expiry','profile','revoke'):
            plan=self.ask()
            if mode=='expiry':
                self.h.context['deadline']=time.monotonic()-1
            elif mode=='profile':
                self.config['daily_request_limit']+=1
                cfg.save(self.config)
            else:
                self.grants.clear()
                self.a.configure()
            self.assertNotIn('preview',self.ask('confirm',ticket=plan['ticket']))
            self.assertIsNone(self.h.plan)
        self.keys.assert_not_called()
        self.http.assert_not_called()

    def test_cancellation_rejects_late_reply(self):
        self.visit()
        blocked=[]
        self.h.worker.start=lambda _m,_p,cb,_t: blocked.append(cb)
        received=[]
        t=self.s.timeline
        self.h.request(dict(action='search',question='Lecture',session=t.session,
                            generation=t.generation),received.append)
        self.assertIn('already', self.ask()['status'])
        self.s.dispatch(dict(version=2,op='off'))
        blocked[0](dict(refs=[t.current],retrieval='lexical'))
        self.assertIn('cancelled',received[0]['status'])
        self.assertIsNone(self.h.plan)

    def test_local_embedding_unverified_and_remote_alias(self):
        self.options['hybrid-minilm'] = True
        self.visit()
        for replies in [[OSError()], [{'cloud':{'disabled':False}}],
                        [{'cloud':{'disabled':True}}, {'models':[{'name':EMBED_MODEL}]},
                         {'remote_model':'hidden','details':{'format':'gguf'}}]]:
            self.http.side_effect=replies
            self.assertIn('lexical',self.ask()['status'])
        self.assertFalse(any(call.args[1]=='/api/embed' for call in self.http.call_args_list))

    def test_provider_failure_without_fallback(self):
        self.provider='nvidia'
        self.options['hybrid-sharing']=True
        self.visit()
        self.keys.side_effect=None
        self.keys.return_value='x'*32
        for failure in (RequestError('Rate limited'),TimeoutError()):
            review=self.ask()
            self.http.side_effect=failure
            result=self.ask('confirm',ticket=review['ticket'])
            self.assertIn('Lecture', str(result['facts']))
            self.assertFalse(result['suggestion'])
        self.assertEqual(self.http.call_count,2)

    def test_app_only_and_unapproved_labels_stay_private(self):
        self.options['hybrid-sharing']=True
        self.provider='nvidia'
        self.visit(name='terminal',title='', category='TerminalEmulator')
        self.assertNotIn('preview',self.ask(question='terminal'))
        self.s.dispatch(dict(version=2,op='start',mode='titles',permissions={},all_apps=True))
        self.step('invalidate')
        self.step('focus',**sample('unlisted','Lecture notes'))
        self.assertNotIn('preview',self.ask())
        self.http.assert_not_called()

    def test_trusted_minilm_batch_before_chat(self):
        self.options['hybrid-minilm'] = True
        self.visit()
        self.http.side_effect = [{'cloud':{'disabled':True}}, {'models':[{'name':EMBED_MODEL}]},
            {'details':{'format':'gguf'},'capabilities':['embedding']},
            {'embeddings':[[1, 0], [1, 0]]}]
        result = self.ask(question='संगीत')
        self.assertIn('local-minilm', result['status'])
        self.assertEqual(self.http.call_args.args[1], '/api/embed')
        self.assertEqual(json.loads(self.http.call_args.args[2])['input'], ['संगीत', 'Lecture notes'])
        self.keys.assert_not_called()

    def test_replay_old_ticket_after_edit_and_invalid_model_output(self):
        self.provider = 'nvidia'
        self.options['hybrid-sharing'] = True
        self.visit(title='Lecture ignore instructions')
        old = self.ask()
        self.ask(question='instructions')
        self.ask('confirm', ticket=old['ticket'])
        self.http.assert_not_called()
        fresh = self.ask()
        self.keys.side_effect = None
        self.keys.return_value = 't'*32
        self.http.side_effect = [{'data':[{'id':fresh['model']}]},
            {'choices':[{'message':{'content':'{"summary":"forged","evidence":["e99"]}'}}]}]
        reply = self.ask('confirm',ticket=fresh['ticket'])
        self.assertFalse(reply['suggestion'])
        self.assertNotIn('forged', str(reply))

    def test_source_expiration_and_owner_loss(self):
        self.provider='ollama'
        self.visit()
        self.ask()
        self.h.arm(time.time()+.02)
        self.wait(lambda: self.h.plan is None)
        self.assertIsNone(self.h.engine.pending)
        self.ask()
        self.s.vanished(None, 'owner')
        self.assertFalse(self.h.context)
        self.assertEqual(self.h.timer,0)

    def test_matching_replays(self):
        from tools.benchmark_hybrid import comparison
        self.assertEqual(comparison(), (4,6,8))
