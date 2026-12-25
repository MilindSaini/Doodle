"""Synthetic acceptance replay. Only private SQLite, simulated clocks and fake transports."""
from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import time
import unittest
from unittest.mock import patch

from companion import configuration as cfg
from companion.summaries import Summaries
from doodle_memory.worker import Writer
from doodle_hybrid import Engine
from tests.test_hybrid_service import HybridHarness, EMBED_MODEL

FIXTURE = json.loads((Path(__file__).resolve().parent / 'fixtures/ai-replay.json').read_text())
TEXT = 'The titles suggest a likely interest in collecting rainwater.'
GOOD = dict(interpretations=[dict(text=TEXT, evidence=['e1', 'e2'])], suggestion=None)


class Replay(HybridHarness, unittest.TestCase):
    def setUp(self):
        self.now = int(datetime.fromisoformat(FIXTURE['clock']).timestamp())
        self.addCleanup(time.tzset)
        self.enterContext(patch.dict(os.environ, TZ=FIXTURE['timezone']))
        time.tzset()
        self.enterContext(patch('time.time', lambda: self.now))
        self.enterContext(patch.dict(Engine.__init__.__kwdefaults__, clock=time.time))
        class Today(date):
            @classmethod
            def today(cls):
                return date.fromtimestamp(time.time())
        for module in ('history', 'hybrid', 'summaries'):
            self.enterContext(patch('companion.'+module+'.date', Today))
        self.enterContext(patch('companion.history.Writer', lambda: Writer(clock=time.time)))
        super().setUp()
        self.day = Today.today().isoformat()
        self.dates = dict(first=self.day, last=self.day)
        self.clock = self.now
        self.grants.clear()
        self.grants.update({name+'.desktop':'labels' for name in FIXTURE['policy']['individual_titles']})
        self.grants['private.desktop'] = 'ignore'
        self.grants['unknown_app.desktop'] = 'apps'
        self.options.update({'all-apps':True, 'hybrid-summaries':False})
        self.config['daily_request_limit'] = 100
        cfg.save(self.config)
        self.enable()
        self.rows = {r[0]:r for r in FIXTURE['rows']}

    def populate(self, number, rename=False):
        case = FIXTURE['cases'][number-1]
        self.assertEqual(case['id'], f'{number:02d}')
        w = self.a.writer
        session = w.begin()
        def instant(hm):
            return datetime.fromisoformat(self.day+'T'+hm).astimezone()
        for key in case['use']:
            if key == 'later':
                g = FIXTURE['generated'][key]
                for i in range(g['count']):
                    stamp = instant(g['first_start']) + timedelta(seconds=i*g['step_seconds'])
                    event = dict(category='TextEditor',event_id='generated'+str(i), at=stamp.isoformat(), seconds=g['duration_seconds'],
                                 app_id=g['app']+'.desktop', app=g['app'], title=g['label_prefix']+str(i))
                    self.assertTrue(w.submit(session,event,permission='title',save_titles=True))
                    if i % 40 == 0:
                        w.request('flush').result(3)
                continue
            _, start, end, app, label, kind, fields = self.rows[key]
            if rename:
                app = 'unseen'+app
            seconds = int((instant(end)-instant(start)).total_seconds()) if end else 0
            event = dict(category='TextEditor',event_id='visit'+key, at=instant(start).isoformat(), seconds=seconds,
                         app_id=app+'.desktop', app=app, title=label, blocked=fields=='none',
                         activity={'idle':'idle','background_media':'media'}.get(kind,'foreground'))
            if kind == 'selected_tab':
                event.update(selection='observed',tab_label=label)
            if not seconds:
                self.s.timeline.wall = lambda: event['at']
                self.visit(name=app, title=label)
                continue
            ok = w.submit(session,event,permission='label',save_titles=True)
            self.assertEqual(ok, kind not in ('blocked_probe','background_media'))
        w.request('flush').result(3)

    def reopen(self):
        self.close()
        self.a.writer = None
        self.enable()

    def hosted(self):
        self.provider = 'nvidia'
        self.options.update({'hybrid-sharing':True,'hybrid-summaries':True})

    def summary(self, question='Summarize my activities', **scope):
        return self.request('hybrid', action='summary', question=question, session=self.s.timeline.session,
                            generation=self.s.timeline.generation, **(scope or self.dates))

    def approve(self, plan, data=GOOD, **extra):
        self.keys.side_effect = None
        self.keys.return_value = 'f'*32
        self.http.side_effect = [{'data':[{'id':plan['model']}]},
            {'choices':[{'message':dict(content=json.dumps(data),**extra)}]}]
        return self.ask('confirm', ticket=plan['ticket'])

    def test_legacy_auto_cannot_inject_demo(self):
        self.visit(name='reader', title='Distinctive Moonlit Atlas')
        self.config.update(default_provider='nvidia')
        cfg.save(self.config)
        ai = Summaries()
        ai.handle('preview', {'demo':'auto'}, self.s.timeline, lambda *_: None)
        self.assertFalse(ai.state.get('demo'))

    def test_01_morning(self):
        self.populate(1)
        self.provider = 'nvidia'
        reply = self.summary('Summarize my morning')
        self.assertIn('Rainwater',str(reply))
        self.assertNotIn('authentication',str(reply))
        self.assertNotIn('DENIED',str(reply))
        self.assertNotIn('ticket',reply)
        self.http.assert_not_called()

    def test_03_reopen_forget(self):
        self.populate(3)
        self.reopen()
        self.assertIn('handbook',str(self.ask(question='rainwater',**self.dates)['facts']))
        self.request('confirm-forget',ticket=self.request('prepare-forget',scope={'everything':True})['ticket'])
        self.assertNotIn('handbook',str(self.ask(question='rainwater',**self.dates)))

    def test_04_before(self):
        self.populate(4)
        result = self.ask(question='What was I doing before I opened the cinema listings?',**self.dates)
        self.assertIn('09:18',str(result['facts']))
        self.assertIn('handbook',str(result['facts']))
        self.assertFalse(self.jobs)

    def test_10_prose(self):
        self.populate(10)
        self.hosted()
        plan = self.ask(question='rainwater',**self.dates)
        reply = self.approve(plan)
        self.assertEqual(reply['answer']['interpretation'], TEXT)
        self.assertNotIn('e1',str(reply['facts']))

    def test_02_connection_isolated(self):
        self.populate(2)
        self.hosted()
        self.assertFalse(self.summary()['facts'])
        self.assertIsNone(self.h.prior)
        with patch.object(self.a.writer,'request',side_effect=AssertionError):
            demo = self.ask('demo')
        self.assertTrue(demo['demo'])
        self.assertIn('Fictional',demo['status'])
        self.assertIsNone(self.h.prior)
        self.assertFalse(self.summary()['facts'])
        self.http.assert_not_called()

    def test_05_duration(self):
        self.populate(5)
        self.hosted()
        result = self.ask(question='How long were rainwater-related windows in the foreground?',**self.dates)
        self.assertIn('18 min 0 s',result['answer']['fact'])
        self.assertFalse(self.jobs)

    def test_06_union(self):
        self.populate(6)
        self.assertIn('9 min 0 s',str(self.ask(question='How long for the two rehearsal windows?',**self.dates)))
        self.assertFalse(self.jobs)

    def test_07_points(self):
        self.populate(7)
        self.assertEqual(len(self.s.timeline.spans),2)
        result = self.ask(question='How long did I spend comparing shoes?')
        self.assertIn('No measured',result['answer']['fact'])
        self.assertFalse(self.jobs)

    @staticmethod
    def observations(plan):
        return json.loads(json.loads(plan['preview'])['messages'][1]['content'])['observations']

    def test_08_projection(self):
        self.populate(8)
        self.hosted()
        self.options['hybrid-summaries'] = False
        self.assertNotIn('ticket',self.summary())
        self.assertNotIn('ticket',self.ask(question='Summarize rainwater',**self.dates))
        self.options['hybrid-summaries'] = True
        plan = self.summary('Summarize rainwater')
        self.assertEqual([o['label'] for o in self.observations(plan)], [self.rows[k][4] for k in 'abe'])
        self.assertIn('budget',str(plan['facts']))
        for term in ('budget','Music','DENIED','desktop','09:','sheets'):
            self.assertNotIn(term,plan['preview'])
        self.assertIn('individual grant',str(plan['details']))
        self.http.assert_not_called()

    def test_09_exclude_refresh_and_send(self):
        self.populate(9)
        self.hosted()
        plan = self.summary('Summarize rainwater')
        revised = self.ask('exclude',index=1,ticket=plan['ticket'])
        self.assertEqual(self.observations(revised),[dict(id='e1',label=self.rows['a'][4])])
        self.assertNotIn('budget',revised['preview'])
        stale = self.ask('confirm',ticket=plan['ticket'])
        self.assertIn('replaced',stale['status'])
        self.http.assert_not_called()
        reply = self.approve(revised,dict(interpretations=[],suggestion=None))
        self.assertIn('abstained',reply['answer']['fallback'])
        self.assertIn('1 sent',str(reply['details']))
        self.assertEqual(self.http.call_args.args[2],revised['preview'].encode())
        self.ask('confirm',ticket=revised['ticket'])
        self.assertEqual(self.http.call_count,2)  # One catalogue check, one generation.

    def test_11_unsupported(self):
        self.populate(11)
        self.hosted()
        def answer(text,refs=('e1','e2')):
            return dict(interpretations=[dict(text=text,evidence=list(refs))],suggestion=None)
        for invalid in (answer(TEXT,['e9']), answer('You may have bought a rainwater tank.'),
                        answer('You likely finished the rainwater handbook.'),
                        answer('You may have explored rainwater at 09:00.'),
                        answer('The titles suggest an interest in rainwater irrigation.'),
                        answer(TEXT+'\u202e'),answer('<b>'+TEXT+'</b>'),answer(TEXT+' https://example.org'),
                        answer(TEXT*90), [None], dict(GOOD,extra=True), dict(GOOD,suggestion={}),
                        dict(GOOD,suggestion=dict(text='You could open a link.',evidence=['e1'])), GOOD):
            with self.subTest(value=type(invalid)):
                reply = self.approve(self.summary(),invalid,**({'tool_calls':[{}]} if invalid is GOOD else {}))
                self.assertFalse(reply['ai'])
                self.assertEqual(reply['answer']['reasoning'],'Local')
                self.assertIn('handbook',str(reply['facts']))

    def test_12_no_eligible(self):
        self.populate(12)
        self.hosted()
        reply = self.summary()
        self.assertIn('budget',str(reply['facts']))
        self.assertIn('app · unknown_app',str(reply['facts']))
        self.assertIn('No provider-eligible',reply['answer']['fallback'])
        self.assertNotIn('preview',reply)
        self.http.assert_not_called()

    def test_13_instruction_is_data(self):
        self.populate(13)
        self.hosted()
        plan = self.summary()
        self.assertEqual(self.observations(plan)[0]['label'],self.rows['n'][4])
        self.http.assert_not_called()
        injected = dict(interpretations=[dict(text='You could open a link.', evidence=['e1'])],suggestion=None)
        reply = self.approve(plan,injected)
        self.assertFalse(reply['ai'])
        self.assertFalse(reply['suggestion'])

    def test_14_semantic(self):
        self.populate(14)
        self.options['hybrid-minilm'] = True
        self.http.side_effect = [{'cloud':{'disabled':True}}, {'models':[{'name':EMBED_MODEL}]},
            {'details':{'format':'gguf'},'capabilities':['embedding']}, {'embeddings':[[1,0],[1,0]]}]
        query = 'pottery this morning'
        result = self.ask(question=query,**self.dates)
        self.assertIn('Moulding clay',str(result['facts']))
        self.assertEqual(result['answer']['retrieval'],'Local MiniLM')
        self.http.side_effect = OSError()
        reply = self.ask(question=query,**self.dates)
        self.assertIn('unavailable',reply['answer']['fallback'])
        self.assertFalse(reply['facts'])
        self.assertTrue(all(c.args[0].host=='127.0.0.1' for c in self.http.call_args_list))

    def test_15_followup(self):
        self.populate(15)
        q = 'When did I first see it?'
        self.ask(question='rainwater',**self.dates)
        self.ask('dismiss')
        result = self.ask(question=q)
        self.assertIn('09:00',result['answer']['fact'])
        self.assertNotIn('09:18',str(result))
        self.h.cancel()
        self.assertIn('Which',self.ask(question=q)['status'])
        self.ask(question='rainwater',**self.dates)
        self.h.prior['deadline'] -= 601
        self.assertIn('Which',self.ask(question=q)['status'])

    def test_16_revocations(self):
        from gi.repository import GLib
        self.populate(16)
        self.hosted()
        for during in (False,True):
            for change in ('expiry','exclude','permission','session','provider','cancel','lock','delete'):
                with self.subTest(change=change,during=during):
                    plan = self.summary()
                    pending, answers = [], []
                    t = self.s.timeline
                    if during:
                        with patch.object(self.h.worker,'start',side_effect=lambda m,j,cb,ms:pending.append(cb)):
                            self.h.request(dict(op='hybrid',action='confirm',ticket=plan['ticket'],
                                session=t.session,generation=t.generation),answers.append)
                        self.assertEqual(len(pending),1)
                    if change=='expiry':
                        self.h.context['deadline'] -= 90
                    elif change=='exclude':
                        self.ask('exclude',index=0,ticket=plan['ticket'])
                    elif change=='permission':
                        self.grants.pop('reader.desktop')
                        self.a.configure()
                    elif change=='session':
                        self.s.dispatch(dict(version=2,op='start',mode='titles',permissions=self.grants))
                    elif change=='provider':
                        self.provider = 'openrouter'
                    elif change=='cancel':
                        self.ask('cancel')
                    elif change=='lock':
                        self.s.dispatch(dict(version=2,op='off'))
                    elif change=='delete':
                        self.request('confirm-forget',ticket=self.request('prepare-forget',scope={'everything':True})['ticket'])
                    if during:
                        pending[0](dict(source='nvidia',decision=GOOD,sent=True))
                        self.wait(lambda: answers)
                        while GLib.MainContext.default().pending():
                            GLib.MainContext.default().iteration(False)
                        self.assertNotIn(TEXT,str(answers))
                        self.assertNotIn('handbook',str(answers))
                    else:
                        self.ask('confirm',ticket=plan['ticket'])
                    self.http.assert_not_called()
                    if change=='exclude' and not during:
                        self.assertNotEqual(self.h.plan.nonce,plan['ticket'])
                    else:
                        self.assertIsNone(self.h.plan)
                    self.provider = 'nvidia'
                    self.grants['reader.desktop']='labels'
                    self.enable()
                    if change in ('delete','permission'):
                        self.request('confirm-forget',ticket=self.request('prepare-forget',scope={'everything':True})['ticket'])
                        self.enable()
                        self.populate(16)

    def test_17_seven_days(self):
        self.populate(17)
        self.assertTrue(self.ask(question='rainwater',**self.dates)['facts'])
        self.now = self.clock = int(datetime.fromisoformat(self.day+'T10:12').timestamp())+7*86400
        self.reopen()
        self.assertIsNone(self.h.prior)
        self.assertFalse(self.ask(question='rainwater',**self.dates)['facts'])
        self.assertEqual(self.a.writer.request('summary').result(3),[])

    def test_18_equivalent_apps(self):
        self.populate(18)
        self.hosted()
        original = self.ask(question='rainwater',**self.dates)
        self.request('confirm-forget',ticket=self.request('prepare-forget',scope={'everything':True})['ticket'])
        self.grants.update({'unseenreader.desktop':'labels','unseenlibrary.desktop':'labels'})
        self.enable()
        self.populate(18,True)
        renamed = self.ask(question='rainwater',**self.dates)
        self.assertEqual(original['facts'],renamed['facts'])
        self.assertEqual(original['preview'],renamed['preview'])
        self.assertIn('unseenlibrary',str(self.ask(question='Which app was active?',**self.dates)['facts']))

    def test_calendar_and_languages(self):
        self.populate(1)
        self.now = self.clock = self.now+5*3600
        bounds = dict(first=self.day,last=date.fromtimestamp(self.now).isoformat())
        self.assertFalse(self.ask(question='rainwater today',**bounds)['facts'])
        self.assertTrue(self.ask(question='rainwater yesterday',**bounds)['facts'])
        for q in ('कल शाम क्या किया?', 'Kal shaam kya kiya?'):
            self.assertIn('date',self.ask(question=q)['status'])
        self.s.dispatch(dict(version=2,op='start',mode='apps',permissions=self.grants))
        self.hosted()
        reply = self.summary(**bounds)
        self.assertNotIn('Rainwater',str(reply))
        self.assertNotIn('preview',reply)

    def test_withheld_flood_does_not_change_hosted_bytes_or_miniLM(self):
        self.populate(10)
        self.hosted()
        self.options['hybrid-minilm'] = True
        def preview(size):
            self.http.side_effect = [{'cloud':{'disabled':True}}, {'models':[{'name':EMBED_MODEL}]},
                {'details':{'format':'gguf'},'capabilities':['embedding']},
                {'embeddings':[[1,0]]*size}]
            with patch('companion.inference.fixture',side_effect=AssertionError):
                plan = self.ask(question='rainwater',**self.dates)
            # Permitted loopback inputs can change. The independent provider
            # projection and every byte of the preview must remain invariant.
            return (plan['preview'], self.jobs[-1]['projection']), json.loads(self.http.call_args.args[2])['input']
        before, local = preview(3)
        writer = self.a.writer
        session = writer.begin()
        for i in range(130):
            start = datetime.fromtimestamp(self.now-20000+i*60).astimezone()
            event = dict(category='TextEditor',event_id=str(i),at=start.isoformat(),seconds=3,app_id='sheets.desktop',
                         app='sheets',title='Rainwater withheld '+str(i))
            self.assertTrue(writer.submit(session,event,permission='title',save_titles=True))
            if not i%40:
                writer.request('flush').result(3)
        writer.request('flush').result(3)
        after, expanded = preview(13)
        self.assertEqual(before,after)
        self.assertNotIn('withheld',str(before))
        self.assertNotIn('withheld',str(local))
        self.assertIn('withheld',str(expanded))
        self.assertEqual(len(expanded),13)
        self.assertEqual(self.http.call_count,8)
        self.assertTrue(all(call.args[0].host=='127.0.0.1' for call in self.http.call_args_list))

    def test_timezone_and_midnight(self):
        # A visit saved in Kolkata crosses midnight when viewed in New York.
        writer = self.a.writer
        session = writer.begin()
        event = dict(category='TextEditor',event_id='one',at=self.day+'T10:29:30+05:30',seconds=70,
                     app_id='reader.desktop',app='reader',title='Midnight crossing')
        self.assertTrue(writer.submit(session,event,permission='title',save_titles=True))
        writer.request('flush').result(3)
        os.environ['TZ'] = 'America/New_York'
        time.tzset()
        self.assertIn('40 s',str(self.ask(question='How long today?')['facts']))
        self.assertIn('30 s',str(self.ask(question='How long yesterday?')['facts']))

    def test_suggestion_and_separate_citations(self):
        self.populate(10)
        self.hosted()
        text = 'The handbook and tank-size page suggest you were exploring rainwater collection.'
        step = 'You could revisit the tank-size page.'
        reply = self.approve(self.summary(),dict(interpretations=[dict(text=text,evidence=['e1','e2'])],
                                                 suggestion=dict(text=step,evidence=['e2'])))
        self.assertEqual(reply['answer']['suggestion'],step)
        self.assertEqual(reply['answer']['interpretation'],text)
        self.assertNotIn('e2',str(reply['answer']))

    def test_explicit_app_filter_and_permissions(self):
        self.populate(12)
        self.hosted()
        plan = self.summary()
        self.assertNotIn('ticket',plan)
        self.assertIn('app only',str(plan['details']))
        self.assertIn('4 min',str(self.ask(question='How long in sheets?',**self.dates)))

    def test_separate_interpretation_of_direct_fact(self):
        self.populate(4)
        self.hosted()
        reply = self.ask(question='What was I doing before I opened the cinema listings, and why?',**self.dates)
        self.assertTrue(reply['interpret'])
        self.assertFalse(self.jobs)
        self.ask('dismiss')
        plan = self.ask('interpret')
        self.assertEqual(self.observations(plan),[dict(id='e1',label=self.rows['e'][4])])
        self.assertNotIn('Cinema',plan['preview'])
        self.http.assert_not_called()

    def test_two_days_and_first_outside_shortlist(self):
        self.populate(3)
        previous = (date.fromtimestamp(self.now)-timedelta(days=1)).isoformat()
        writer = self.a.writer
        event = dict(category='TextEditor',event_id='early',at=previous+'T23:59:00+05:30',seconds=45,
                     app_id='reader.desktop',app='reader',title='Literature review early')
        self.assertTrue(writer.submit(writer.begin(),event,permission='title',save_titles=True))
        writer.request('flush').result(3)
        scope = dict(first=previous,last=self.day)
        self.assertIn('122 permitted',str(self.summary(**scope)))
        result = self.ask(question='literature',**scope)
        self.assertNotIn('23:59',str(result['facts']))
        self.assertIn('23:59',str(self.ask(question='When did I first see it?')['facts']))
