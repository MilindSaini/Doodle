"""Replay the reported NVIDIA wording with invented desktop visits and mock transports."""
from datetime import datetime
import json
import time
import unittest
from tests.test_hybrid_service import HybridHarness
from doodle_hybrid.topics import validate
from doodle_hybrid.engine import Evidence, DEFAULT_NV
from companion import configuration as cfg

FIRST = 'Solar energy basics'
SECOND = 'Solar panel installation cost'
TEXT = 'The titles suggest an interest in solar energy topics.'
STEP = 'You could revisit solar energy basics and installation costs.'


def narrative(text=TEXT, step=STEP):
    refs = ['e1', 'e2']
    return dict(interpretations=[dict(text=text, evidence=refs)],
                suggestion=dict(text=step, evidence=refs) if step else None)


class Solar(HybridHarness, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.config['profiles']['nvidia'] = cfg.profile('nvidia', DEFAULT_NV)
        cfg.save(self.config)
        self.t0 = int(time.time()) - 600
        self.clock = self.t0
        self.s.timeline.wall = lambda: datetime.fromtimestamp(self.clock).astimezone().isoformat()
        self.s.timeline.clock = lambda: self.clock
        self.first = datetime.fromtimestamp(self.t0).strftime('%b %d %H:%M')

    def add(self, title, seconds):
        self.visit(title=title)
        self.clock += seconds
        self.pulse('boundary')

    def solar(self):
        self.add(FIRST,12)
        self.add(SECOND,20)
        self.add('Cinema listings',5)

    def hosted(self):
        self.options['hybrid-sharing']=True
        self.provider='nvidia'
        self.keys.side_effect=None
        self.keys.return_value='nvapi-'+'x'*30

    def transport(self, conn, path, *args, **kwargs):
        if path.endswith('/models'):
            return {'data':[{'id': DEFAULT_NV}]}
        assert path.endswith('/chat/completions')
        return {'choices':[{'message':{'content':json.dumps(narrative())}}]}

    def test_provider_prose_in_bubble_payload(self):
        self.solar()
        self.hosted()
        plan=self.ask(question='What was I learning about solar energy?')
        self.http.side_effect=self.transport
        reply=self.ask('confirm',ticket=plan['ticket'])
        self.assertEqual(reply['answer']['interpretation'],TEXT)
        self.assertEqual(reply['answer']['suggestion'],STEP)
        self.assertTrue(reply['ai'])

    def test_local_followup_after_settings_focus_and_review_dismissal(self):
        self.solar()
        self.hosted()
        self.assertIn('ticket', self.ask(question='What was I learning about solar energy?'))
        self.ask('dismiss')
        self.step('invalidate')   # focusing Doodle Settings advances GNOME generation
        reply=self.ask(question='When did I first see it?')
        self.assertIn(self.first,reply.get('answer',{}).get('fact',''))
        self.keys.assert_not_called()
        self.http.assert_not_called()

    def test_first_partial_subject_never_claims_exact_match(self):
        self.add(SECOND,20)
        r=self.ask(question='When did I first see solar energy?')
        self.assertIn(SECOND, str(r['facts']))
        self.assertIn('partial',r['answer']['fact'].lower())

    def test_first_exact(self):
        self.solar()
        self.assertIn(self.first,self.ask(question='When did I first see solar energy?')['answer']['fact'])

    def test_duration_subject_survives_chain(self):
        self.solar()
        self.ask(question='What was I learning about solar energy?')
        self.ask(question='When did I first see it?')
        self.assertIn('32 s',self.ask(question='How long did I spend on it?')['answer']['fact'])

    def test_scope_reset(self):
        self.solar()
        self.ask(question='solar')
        self.step('invalidate')
        self.step('gap')
        self.assertIn('Which',self.ask(question='When did I first see it?')['status'])
        self.ask(question='solar')
        self.s.dispatch(dict(version=2, op='off'))
        self.assertIsNone(self.h.prior)

    def test_catalogue_cache_never_reuses_key_or_approval(self):
        self.solar()
        self.hosted()
        self.http.side_effect=self.transport
        def count(path):
            return sum(c.args[1].endswith(path) for c in self.http.call_args_list)
        def submit():
            plan=self.ask(question='solar energy')
            answer=self.ask('confirm',ticket=plan['ticket'])
            self.assertTrue(answer['ai'])
            self.assertNotIn('nvapi-', str([answer, self.jobs]))
            self.assertEqual(self.http.call_args.args[2],plan['preview'].encode())
            return answer
        self.assertIn('checked',str(submit()['details']))
        self.assertIn('cached',str(submit()['details']))
        self.assertEqual((count('/models'),count('/completions')),(1,2))
        self.assertEqual(self.keys.call_count,2)
        self.keys.return_value='nvapi-'+'y'*32
        self.assertIn('checked',str(submit()['details']))
        self.h.catalogue['expires'] = time.monotonic()-1
        self.assertIn('checked',str(submit()['details']))
        self.assertEqual((count('/models'),count('/completions')),(3,4))

    def test_revoked_or_changed_profile_invalidates_cache(self):
        self.solar()
        self.hosted()
        self.http.side_effect=self.transport
        self.ask('confirm',ticket=self.ask(question='solar')['ticket'])
        self.assertTrue(self.h.catalogue)
        self.config['profiles']['nvidia']=cfg.profile('nvidia','another/id')
        cfg.save(self.config)
        answer=self.ask('confirm',ticket=self.ask(question='solar')['ticket'])
        self.assertIn('missing from catalogue',str(answer))
        self.assertIsNone(self.h.catalogue)
        self.assertEqual(len(self.http.call_args_list),3)

    def test_ollama_cloud_status_required(self):
        self.options['hybrid-minilm']=True
        self.solar()
        for response, reason in (({'cloud':{'disabled':False,'source':'none'}},'OLLAMA_NO_CLOUD'),
                                 ({},'cannot confirm'),({'cloud':{'disabled':1}},'cannot confirm')):
            self.http.reset_mock()
            self.http.side_effect=[response]
            result=self.ask(question='solar energy')
            self.assertIn(reason, result['answer']['fallback'])
            self.assertEqual(result['answer']['retrieval'],'Keyword search')
            self.assertEqual(self.http.call_count,1)
            self.assertEqual(self.http.call_args.args[1],'/api/status')

    def test_devanagari_and_hinglish(self):
        self.solar()
        for q in ('Maine solar energy pehli baar kab dekha?', 'मैंने solar energy पहली बार कब देखा?'):
            self.assertIn(self.first,self.ask(question=q)['answer']['fact'])
        self.assertIn('32 s',self.ask(question='solar par kitna time bitaya?')['answer']['fact'])
        self.assertFalse(self.jobs)

    def test_exact_beats_earlier_partial(self):
        self.add('Wind energy',10)
        self.add(FIRST,7)
        r=self.ask(question='When did I first see solar energy?')
        self.assertIn(FIRST,r['answer']['fact'])
        self.assertNotIn('Wind',str(r))

    def test_cancel_previous_review_on_focus_change(self):
        self.solar()
        self.hosted()
        plan=self.ask(question='solar')
        self.assertIsNotNone(self.h.prior)
        self.step('invalidate')
        self.assertIsNone(self.h.plan)
        self.ask('confirm',ticket=plan['ticket'])
        self.http.assert_not_called()

    def test_provider_failure_preserves_local_subject(self):
        self.solar()
        self.hosted()
        plan=self.ask(question='solar')
        self.http.side_effect=[{'data':[{'id':DEFAULT_NV}]},{'choices':[{'message':{
            'content':json.dumps(narrative('You might have installed the solar panels.'))}}]}]
        reply=self.ask('confirm',ticket=plan['ticket'])
        self.assertFalse(reply['ai'])
        self.assertNotIn('installed',str(reply))
        self.assertIn(self.first,self.ask(question='When did I first see it?')['answer']['fact'])

    def test_group_support_and_invalid_prose(self):
        aliases={f'e{i}':Evidence(str(i),0,label) for i,label in enumerate((FIRST,SECOND),1)}
        for tail in ('topics', 'topic', 'themes', 'subjects'):
            text='The titles suggest an interest in solar energy '+tail+'.'
            self.assertEqual(validate(narrative(text),aliases).interpretations[0]['text'],text)
        for claim in ('You may have completed the solar installation.',
                      'The titles suggest a solar energy investment.',
                      'The titles suggest an interest in topics.',
                      'The titles suggest a cost of 5000.',
                      'You could run solar.', 'You might open a solar page.'):
            with self.assertRaises(ValueError):
                validate(narrative(claim),aliases)

    def test_exact_reported_question_with_only_two_labels(self):
        self.add(FIRST,12)
        self.add(SECOND,20)
        self.hosted()
        self.http.side_effect=self.transport
        review=self.ask(question='What connects these activities?')
        self.assertEqual(len(review['review']),2)
        reply=self.ask('confirm',ticket=review['ticket'])
        self.assertEqual(reply['answer']['interpretation'],TEXT)
        self.assertEqual(reply['answer']['suggestion'],STEP)
        self.assertIn(self.first,self.ask(question='When did I first see it?')['answer']['fact'])

    def test_earlier_partial_may_not_backdate_a_first_seen_followup(self):
        self.add('Solar thermal',80)
        self.add(FIRST,12)
        self.add(SECOND,20)
        self.ask(question='What was I learning about solar energy?')
        first=self.ask(question='When did I first see it?')
        self.assertIn(FIRST,first['answer']['fact'])

    def test_cached_catalogue_does_not_retry_after_rate_limit(self):
        from companion.inference import RequestError
        self.solar()
        self.hosted()
        self.http.side_effect=self.transport
        self.ask('confirm',ticket=self.ask(question='solar')['ticket'])
        self.http.reset_mock()
        self.http.side_effect=RequestError('Rate limited')
        reply=self.ask('confirm',ticket=self.ask(question='solar')['ticket'])
        self.assertIn('Rate limited',reply['answer']['fallback'])
        self.assertTrue(reply['facts'])
        self.assertIsNone(self.h.catalogue)
        self.assertEqual(self.http.call_count,1)

    def test_summary_keeps_distinct_subjects_and_local_visit_count(self):
        self.add(FIRST,12)
        self.add('Ceramics workshop',20)
        self.hosted()
        self.options['hybrid-summaries'] = True
        plan=self.ask('summary')
        lines=[dict(text='The titles suggest an interest in solar energy.',evidence=['e1']),
               dict(text='You might have been exploring ceramics.',evidence=['e2'])]
        payload=dict(interpretations=lines,suggestion=None)
        self.http.side_effect=[{'data':[{'id':DEFAULT_NV}]},
            {'choices':[{'message':{'content':json.dumps(payload)}}]}]
        reply=self.ask('confirm',ticket=plan['ticket'])
        self.assertIn('2 permitted foreground visits',reply['answer']['fact'])
        self.assertEqual(reply['answer']['interpretation'],'\n'.join(i['text'] for i in lines))
        self.assertIn('Which',self.ask(question='How long on that?')['status'])
