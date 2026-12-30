"""Live, cross-application context on fictional windows. No desktop access."""
import json
import unittest

from companion import configuration as cfg
from tests.test_events import sample
from tests.test_hybrid_service import HybridHarness


class CrossApp(HybridHarness, unittest.TestCase):
    def start_context(self, **grants):
        self.s.dispatch(dict(version=2, op='start', mode='titles', all_apps=True,
                             broad=True, context_all=True, permissions=grants))

    def focus(self, app, category, title):
        self.step('invalidate')
        self.step('focus', **sample(app, title, category=category))

    def test_unknown_browser_and_terminal_are_searchable_without_grants(self):
        self.start_context()
        for app,category,title in [('newviewer','Other','Orchard inventory'),
                                    ('unseen','WebBrowser','Harvest methods'),
                                    ('newterm','TerminalEmulator','Bucket sorting')]:
            self.focus(app, category, title)
            self.assertEqual(self.s.timeline.current['title'], title)
            self.assertNotIn(title,str(self.s.timeline.view(restricted=True)))
            answer = self.ask(question=title.split()[0])
            self.assertIn(title, str(answer['reply']))
        self.s.dispatch(dict(version=2, op='off'))
        self.assertFalse(self.s.timeline.context_all)
        self.assertFalse(self.s.timeline.spans)

    def test_natural_context_with_real_composer_flags(self):
        self.start_context()
        for app, category, title in [('viewer','Other','Orchard inventory'),
                                     ('web','WebBrowser','Harvest methods'),
                                     ('term','TerminalEmulator','Bucket sorting')]:
            self.focus(app, category, title)
        for question in ('What am I doing right now?', 'What is my current context?'):
            result = self.ask(question=question,englishVersion=1)
            self.assertIn('Bucket sorting', result['reply']['message'])
        for question in ('Summarize this session','What was I doing earlier?', 'Which activities might be related?'):
            result = self.ask(question=question,englishVersion=1)
            self.assertIn('Harvest methods',str(result['reply']), question)
        today = self.ask(question='Summarize my activities today',englishVersion=1)
        self.assertIn('Harvest methods',str(today['reply']))
        self.assertEqual(today['reply']['source'],'activity')
        self.assertIn('session',today['reply']['qualification'].lower())

    def test_review_recheck_and_no_automatic_send(self):
        self.start_context()
        self.provider = 'gemini'
        self.config['profiles']['gemini'] = cfg.profile('gemini','fixture')
        cfg.save(self.config)
        self.focus('newviewer','Other','Orchard inventory')
        local = self.ask(question='Orchard', englishVersion=1)
        self.assertNotIn('ticket', local)
        self.assertIn('Orchard inventory',local['reply']['message'])
        self.assertEqual(local['reply']['provenance']['actual_writer'],'off')
        self.options['hybrid-sharing'] = True
        review = self.ask(question='Orchard')
        self.assertIn('Orchard inventory',review['preview'])
        self.keys.assert_not_called()
        self.http.assert_not_called()
        self.s.context_registry = lambda *_: 'ignore'
        self.assertNotIn('ai',self.ask('confirm',ticket=review['ticket']))
        self.http.assert_not_called()

    def test_reviewed_browser_answer(self):
        self.start_context()
        self.provider='claude'
        self.config['profiles']['claude']=cfg.profile('claude','fixture')
        cfg.save(self.config)
        self.options['hybrid-sharing']=True
        self.focus('webclient','WebBrowser','Orchard inventory')
        plan=self.ask(question='Orchard')
        self.keys.side_effect=self.http.side_effect=None
        self.keys.return_value='k'*32
        explanation='The titles suggest interest in orchard inventory.'
        text=json.dumps(dict(interpretations=[dict(text=explanation,evidence=['e1'])], suggestion=None))
        self.http.return_value=dict(role='assistant', stop_reason='end_turn', content=[dict(type='text',text=text)])
        result=self.ask('confirm',ticket=plan['ticket'])
        self.assertIn(explanation,result['reply']['message'])
        self.assertEqual(self.http.call_args.args[2],plan['preview'].encode())

    def test_no_widening_normal_or_broader_scope(self):
        self.s.dispatch(dict(version=2, op='start', mode='titles', all_apps=True,
                             broad=True, permissions={}))
        self.focus('unseen','WebBrowser','Harvest methods')
        self.assertNotIn('Harvest methods',str(self.ask(question='Harvest')))
        with self.assertRaises(ValueError):
            self.s.dispatch(dict(version=2,op='start',mode='titles',all_apps=True,
                                 context_all=True,permissions={}))
        self.start_context(**{'newviewer.desktop':'apps'})
        self.focus('newviewer','Other','')
        with self.assertRaises(ValueError):
            self.focus('newviewer','Other','Blocked title')
        with self.assertRaises(ValueError):
            self.focus('keyring','Other','Blocked title')

    def test_unknown_apps_do_not_break_existing_disk_history(self):
        self.options['all-apps']=True
        self.a.configure()
        self.wait(lambda: not self.a.cleaning)
        self.start_context()
        self.focus('newviewer','Other','Orchard inventory')
        self.pulse('foreground')
        self.assertIsNone(self.a.tracker)
        self.assertFalse(self.a.failed)
        self.visit(title='Ordinary saved title')
        self.assertFalse(self.a.failed)
