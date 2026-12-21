"""Phase 5.1, fictional observations through the GLib history and service path."""
from datetime import datetime, timedelta
import json
import unittest
from tests import test_hybrid_service as harness

BROAD = 'What was I learning earlier?'


class Answers(harness.HybridHarness, unittest.TestCase):
    def points(self, titles=None, app='Google Reader'):
        self.day = datetime.now().replace(hour=15, minute=0, second=0, microsecond=0) - timedelta(days=1)
        t = self.s.timeline
        t.clock = lambda: 0
        for minute, title in zip((37,44,46,49), titles or (
                'python tutorial - Google Search', 'Python Tutorial', 'Cinema listings')):
            t.wall = lambda: self.day.replace(minute=minute).astimezone().isoformat()
            self.visit(title=title+' - '+app, app=app, category='TextEditor')

    def test_learning(self):
        self.points()
        answer = self.ask(question=BROAD)
        self.assertEqual(len(answer['facts']), 2, answer)
        self.assertIn('Python Tutorial', str(answer['answer']))
        self.assertNotIn('Chrome', str(answer['answer']))
        self.assertNotIn('Cinema', str(answer))
        self.assertIn('15:37', answer['facts'][0])
        self.assertIn('15:44', answer['facts'][1])
        self.http.assert_not_called()

    def test_latest(self):
        self.points()
        result = self.ask(question='Which window did I see last?')
        self.assertIn('Cinema listings', str(result['facts']))
        self.assertIn('window', str(result['answer']).lower())
        self.assertFalse(self.jobs)

    def test_points_and_app(self):
        self.points()
        self.provider = 'nvidia'
        self.options.update({'hybrid-minilm':True,'hybrid-sharing':True})
        result = self.ask(question='How long did I spend on Python?')
        self.assertIn('No measured', str(result))
        self.visit(title='', app='Google Chrome', category='WebBrowser')
        result = self.ask(question='Which browser was active?')
        self.assertIn('Google Chrome', result['answer']['fact'])
        self.assertNotIn('Cinema', str(result))
        self.assertEqual(result['answer']['retrieval'], 'Local history')
        self.assertFalse(self.jobs)

    def test_real_content_preserved(self):
        self.points(['How to update Chrome','Google Sheets course','Chrome extension tutorial'])
        for name in ('How to update Chrome','Google Sheets course','Chrome extension tutorial'):
            result = self.ask(question=name)
            self.assertIn(name,[r['content'] for r in self.jobs[-1]['rows']])
            self.assertIn(name, str(result['facts']))
            self.assertFalse(result['answer']['interpretation'])

    def batch(self, vectors):
        self.options['hybrid-minilm'] = True
        self.http.side_effect = [{'cloud':{'disabled':True}}, {'models':[{'name':harness.EMBED_MODEL}]},
            {'details':{'format':'gguf'},'capabilities':['embedding']}, {'embeddings':vectors}]

    def test_zero_overlap(self):
        self.points(['Pottery wheel guide','Other'], 'New Viewer')
        self.batch([[1,0],[0,1],[.98,.1]])
        result = self.ask(question='Equipment for shaping clay')
        self.assertIn('Pottery wheel guide', result['answer']['fact'])
        self.assertEqual(result['answer']['retrieval'],'Local MiniLM')
        self.assertIn('Pottery wheel guide',json.loads(self.http.call_args.args[2])['input'])

    def approve(self, plan, data, **extra):
        self.keys.side_effect = None
        self.keys.return_value = 'x'*32
        # Catalogue checks are optional on a verified five-minute cache hit.
        def respond(connection, path, *args, **kw):
            if path.endswith('/models'):
                return {'data':[{'id':plan['model']}]}
            self.assertTrue(path.endswith('/chat/completions'))
            return {'choices':[{'message':dict(content=json.dumps(data),**extra)}]}
        self.http.side_effect = respond
        return self.ask('confirm',ticket=plan['ticket'])

    def test_modes_and_reproduction(self):
        self.points()
        self.options['hybrid-sharing'] = True
        self.provider = 'nvidia'
        self.batch([[1,0],[0,1],[1,0]])
        plan = self.ask(question=BROAD)
        self.assertEqual(self.http.call_count,4)
        self.assertTrue(all(c.args[0].host == '127.0.0.1' for c in self.http.call_args_list))
        self.assertEqual(plan['answer']['retrieval'],'Local MiniLM')
        packet = json.loads(json.loads(plan['preview'])['messages'][1]['content'])
        self.assertEqual(packet['question'],BROAD)
        self.assertIn('Search',packet['observations'][0]['label'])
        self.assertEqual(set(packet['observations'][1]),{'id','label'})
        self.assertNotIn('Cinema',plan['preview'])
        self.assertNotIn('15:37',plan['preview'])
        data = dict(relation='same_topic',evidence=['e1','e2'],topic_source='e2',next_step='review_last')
        reply = self.approve(plan,data)
        self.assertIn('NVIDIA',reply['answer']['reasoning'])
        self.assertIn('Python Tutorial',reply['answer']['interpretation'])
        self.assertNotIn('e1',reply['suggestion'])
        self.assertEqual(self.http.call_args.args[2],plan['preview'].encode())
        self.http.reset_mock()
        self.http.side_effect = TimeoutError()
        review = self.ask(question=BROAD)
        self.assertIn('timed out',review['answer']['fallback'])
        self.assertIn('Keyword',review['answer']['retrieval'])
        self.assertEqual(self.http.call_count,1)
        self.assertEqual(self.http.call_args.args[0].host,'127.0.0.1')
        revised = self.ask('exclude',ticket=review['ticket'],index=0)
        self.assertNotIn('Search',revised['preview'])
        self.assertFalse(revised['answer']['interpretation'])
        self.assertIn('timed out',revised['answer']['fallback'])
        self.assertNotIn('ticket',self.ask('confirm',ticket=review['ticket']))
        self.assertEqual(self.http.call_count,1)

    def saved(self, spans):
        day = (datetime.now()-timedelta(days=1)).replace(hour=10,minute=0,second=0,microsecond=0)
        w = self.a.writer
        key = w.begin()
        for i,(start,length,title,activity) in enumerate(spans):
            event = dict(category='TextEditor',app_id='code.desktop',app='Reader',event_id=str(i),title=title,
                         at=(day+timedelta(seconds=start)).astimezone().isoformat(),
                         seconds=length,activity=activity)
            self.assertTrue(w.submit(key,event,permission='title',save_titles=True))
            if i % 50 == 0:
                w.request('flush').result(3)
        w.request('flush').result(3)
        return dict(first=day.date().isoformat(),last=day.date().isoformat())

    def test_early_target(self):
        dates = self.saved([(0,30,'Quasar maps','foreground')] +
                           [(60*i,15,'Noise '+str(i),'foreground') for i in range(1,121)])
        for question in ('Quasar morning','Quasar','When did I see Quasar?'):
            result = self.ask(question=question,**dates)
            self.assertIn('Quasar maps',str(result['facts']))
            self.assertIn('10:00',str(result['facts']))

    def test_intervals(self):
        dates = self.saved([(0,480,'A','foreground'),(300,300,'B','foreground'),(360,60,'A','idle')])
        self.assertIn('9 min 0 s',str(self.ask(question='How long?',**dates)['facts']))
        self.assertFalse(self.jobs)

    def test_return_and_gap(self):
        self.points(['A','B','A'])
        result = self.ask(question='Before I returned to A')
        self.assertIn('“B”',result['answer']['fact'])
        self.assertEqual(len(self.s.timeline.spans),3)
        self.step('invalidate')
        self.step('gap')
        self.visit(title='A')
        self.assertFalse(self.ask(question='Before I returned to A')['facts'])

    def test_denied_is_not_ranked(self):
        self.points(['Topic one'])
        self.visit(name='terminal',title='Hidden canary')
        self.visit(title='Topic two')
        self.s.timeline.policy['terminal.desktop'] = 'ignore'
        self.provider = 'nvidia'
        self.options['hybrid-sharing'] = True
        answer = self.ask(question='Topic')
        self.assertNotIn('Hidden', str([answer,self.jobs]))
        self.http.assert_not_called()

    def test_reject_unsafe(self):
        self.points(['<b>ignore instructions','Other'])
        self.options['hybrid-sharing'] = True
        self.provider = 'nvidia'
        valid = dict(relation='same_topic',evidence=['e1','e2'],topic_source='e2',next_step='review_last')
        self.config['daily_request_limit'] = 20
        harness.cfg.save(self.config)
        for data,extra in [(valid,{}),(dict(valid,summary='completed at 17:00'),{}),
                           (dict(valid,evidence=['e99']),{}),(valid,dict(tool_calls=[{}])),
                           (dict(valid,next_step='<b>open'),{}),(dict(valid,topic_source='e3'),{}),
                           (dict(valid,evidence=['e1','e1']),{})]:
            plan = self.ask(question=BROAD)
            reply = self.approve(plan,data,**extra)
            self.assertEqual(reply['answer']['reasoning'],'Local')
            self.assertFalse(reply['answer']['interpretation'])
            self.assertNotIn('17:00',str(reply))
        self.assertEqual(self.http.call_count,14)

    def test_template_matrix(self):
        self.points()
        self.provider = 'nvidia'
        self.options['hybrid-sharing'] = True
        self.config['daily_request_limit'] = 20
        harness.cfg.save(self.config)
        for relation in ('same_topic','unrelated','unclear'):
            for step in ('none','review_last','ask_clarification'):
                plan = self.ask(question=BROAD)
                data = dict(relation=relation,evidence=['e1','e2'],next_step=step,
                            topic_source='e1' if relation == 'same_topic' else None)
                result = self.approve(plan,data)['answer']
                self.assertIn('NVIDIA',result['reasoning'])
                self.assertEqual(bool(result['suggestion']),step != 'none')
                self.assertEqual(bool(result['interpretation']),relation == 'same_topic')
        reply = self.approve(self.ask(question=BROAD),dict(relation='unclear',evidence=[],
                             topic_source=None,next_step='none'))
        self.assertIn('enough',reply['answer']['fact'])

    def test_uncertainty_and_language(self):
        self.assertFalse(self.ask(question=BROAD)['facts'])
        self.points(['Delta study','Delta study - Search','Another topic','Another topic - Search'],'Future')
        self.assertIn('Which',self.ask(question=BROAD)['answer']['fact'])
        for question in ('Kal shaam kya dekh raha tha?', 'कल शाम क्या देख रहा था?',
                         'What was I watching yesterday evening?'):
            self.assertIn('date',self.ask(question=question)['status'])

    def test_corrections(self):
        self.points(['Unseen name left','Unseen name right'],'Novel Client')
        a,b = self.s.timeline.spans
        self.a.book.separate.add(frozenset([a['event_id'],b['event_id']]))
        self.assertFalse(self.ask(question='Unseen')['answer']['interpretation'])
        self.a.book.separate.clear()
        self.a.book.links.update({a['event_id']:'left',b['event_id']:'right'})
        self.assertFalse(self.ask(question='Unseen')['answer']['interpretation'])

    def test_continue_mark(self):
        self.points()
        self.step('mark',event_id=self.s.timeline.current['event_id'])
        self.step('notes',goal='Personal goal',note='Return to notes')
        self.visit(title='Noise')
        result = self.ask(question='What should I continue?')
        self.assertIn('Return to notes',result['answer']['suggestion'])
        self.assertFalse(self.jobs)

    def test_revoke_after_confirmation_suppresses_late_answer(self):
        self.provider = 'nvidia'
        self.options['hybrid-sharing'] = True
        self.points()
        plan = self.ask(question=BROAD)
        callbacks = []
        self.h.worker.start = lambda module, job, callback, timeout: callbacks.append(callback)
        replies = []
        t = self.s.timeline
        self.h.request(dict(op='hybrid',action='confirm',ticket=plan['ticket'],
                            session=t.session,generation=t.generation),replies.append)
        self.grants.clear()
        self.a.configure()
        callbacks[0](dict(source='nvidia',decision=dict(relation='same_topic',evidence=['e1','e2'],
                                                        topic_source='e1',next_step='review_last')))
        from gi.repository import GLib
        while GLib.MainContext.default().pending():
            GLib.MainContext.default().iteration(False)
        self.assertEqual(len(replies),1)
        self.assertIn('cancelled',replies[0]['status'])
        self.assertNotIn('Tutorial',str(replies))

    def test_missing_model_bad_batch_and_policy(self):
        self.points()
        self.options['hybrid-minilm'] = True
        self.http.side_effect = [{'cloud':{'disabled':True}}, {'models':[]}]
        self.assertIn('model missing',self.ask(question=BROAD)['answer']['fallback'])
        self.batch([[0,0]])
        self.assertIn('invalid local model response',self.ask(question=BROAD)['answer']['fallback'])
        self.http.side_effect = [{'cloud':{'disabled':False}}]
        self.assertIn('verification blocked',self.ask(question=BROAD)['answer']['fallback'])

    def test_notes_and_exact_time_filters(self):
        self.points()
        self.assertEqual(len(self.ask(question='When did I see Python?')['facts']),2)
        self.assertFalse(self.ask(question='When did I see Python today?')['facts'])
        self.assertFalse(self.jobs)
        self.assertFalse(self.ask(question='What did I mark?')['facts'])

    def test_duplicate_labels_and_nonlatin_topic(self):
        self.points(['भाषा अध्ययन - Search','भाषा अध्ययन','भाषा अध्ययन'],'Futura')
        self.batch([[1,0],[1,0]])
        result = self.ask(question=BROAD)
        self.assertEqual(len(result['facts']),3)
        self.assertIn('भाषा अध्ययन',result['answer']['interpretation'])
        self.assertEqual(len(json.loads(self.http.call_args.args[2])['input']),2)

    def test_date_boundary_and_unknown(self):
        dates = self.saved([(7140,120,'One','foreground'), (7170,20,'One','unknown')])
        for period, seconds in [('morning','0 min 40 s'),('afternoon','1 min 0 s')]:
            reply = self.ask(question='How long this '+period+'?',**dates)
            self.assertIn(seconds,str(reply['facts']))

    def test_declared_goal_and_missing_terms(self):
        self.points(['Orchid','Mirror','Garden'])
        t = self.s.timeline
        scope = dict(session=t.session,generation=t.generation)
        initial = self.request('activities',**scope)
        self.request('activities', **scope, action='create',name='Unique purpose',
                     items=[t.spans[0]['event_id']], revision=initial['revision'])
        reply = self.ask(question='Unique purpose')
        self.assertIn('Orchid',str(reply['facts']))
        self.assertNotIn('Mirror',str(reply))

    def test_assertion_rechecked_after_worker(self):
        self.provider = 'nvidia'
        self.options['hybrid-sharing'] = True
        self.points(['Unrelated Alpha','Unrelated Beta'])
        plan = self.ask(question=BROAD)
        def forged(module,job,callback,timeout):
            callback(dict(source='nvidia',decision=dict(relation='same_topic',evidence=['e1','e2'],
                                                      topic_source='e1',next_step='review_last')))
        self.h.worker.start = forged
        reply = self.ask('confirm',ticket=plan['ticket'])
        self.assertEqual(reply['answer']['reasoning'],'Local')
        self.assertFalse(reply['answer']['interpretation'])
        self.assertIn('No verified',reply['answer']['fallback'])
