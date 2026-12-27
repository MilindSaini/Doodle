"""Local filename recovery from masked window titles. No live data or network."""
from datetime import date
import unittest

from companion.adapters import filtered
from companion.hybrid import permitted
from tests.test_hybrid_service import HybridHarness


class DocumentAccess(unittest.TestCase):
    def select(self, text, *, category='TextEditor', mode='titles', level='titles',
               saved=True, save_titles=True, selected=False, registry=None):
        row = dict(id='1', app_id='pad.desktop', app='Pad', category=category,
                   title=text, tab_label=text if selected else None, start_s=1,
                   source='selected_label' if selected else 'window_title',
                   activity='foreground', segment='a')
        records = list(permitted([row], mode=mode, policy={'pad.desktop':level},
                                 rules=dict(levels={'pad.desktop':'titles'}, titles=save_titles),
                                 saved=saved, sharing=True, action='search', links={}, goals={},
                                 separated={}, query=set(), registry=registry))
        self.assertEqual(row['title'], text)
        return [r for _, r in records]

    def test_filename_only_and_no_grant_expansion(self):
        label = 'Édition 2.md [link] — Pad'
        for saved in (False, True):
            record, = self.select(label, saved=saved)
            self.assertEqual(record.label, 'Édition 2.md')
            self.assertFalse(record.cloud_allowed)
        for changes in (dict(mode='apps'), dict(level='apps'), dict(save_titles=False),
                        dict(category='WebBrowser'), dict(category='TerminalEmulator'),
                        dict(saved=False, registry=lambda *_:'apps')):
            record, = self.select(label, **changes)
            self.assertEqual(record.label, 'Pad')
            self.assertFalse(record.model)
        self.assertFalse(self.select(label, level='ignore'))
        self.assertFalse(self.select(label, selected=True, level='labels'))
        self.assertFalse(self.select(label, category='AudioVideo'))

    def test_reject_ambiguous_or_sensitive_titles(self):
        for title in ('[link]', 'Notes [link] - Pad', 'A.txt [link] - Another Pad',
                      'A.txt [link] text - Pad', 'A.txt [link] [link] - Pad',
                      'A.txt [link]', 'A.txt https://invalid.test - Pad',
                      'A.txt (/private/dir) - Pad', 'A.txt [link] - Pad [link]',
                      '[link] extra.txt [link] - Pad', 'private tab.txt [link] - Pad',
                      'secret.txt [link] - Pad', 'a@b.txt [link] - Pad',
                      'abc12345678.rtf [link] - Pad', 'www.invalid.txt [link] - Pad'):
            with self.subTest(title=title):
                self.assertFalse(self.select(title))

    def test_grouped_folder_with_spaces(self):
        self.assertEqual(filtered('River postcard.txt (~/Sample Folder) - Pad'),
                         'River postcard.txt [link] - Pad')
        self.assertIsNone(filtered('River postcard.txt (~/Private browsing) - Pad'))


class AskDocuments(HybridHarness, unittest.TestCase):
    def test_live_and_saved_recall(self):
        first = 'River postcard.txt [link] - Text Editor'
        self.visit(app='Text Editor', title=first)
        self.clock += 3
        self.pulse('boundary')
        self.visit(app='Writer', title='Summer postcard.rtf (read-only) — Writer', category='Office')
        self.clock += 6
        self.pulse('boundary')
        day = date.fromtimestamp(self.clock).isoformat()
        saved = dict(first=self.query['day'], last=day)
        for scope in ({}, saved):
            result = self.ask(question='What came before Summer postcard.rtf?', englishVersion=1, **scope)
            self.assertIn('River postcard', result['answer']['fact'])
        result = self.ask(question='How long did I spend on postcards?', englishVersion=1, **saved)
        self.assertEqual(result['measurement']['seconds'], 9)
        self.assertNotIn('[link]', str(result))
        self.assertIn(first, str(self.request('page', **self.query)['rows']))

    def test_local_only_even_with_individual_grant_and_sharing(self):
        self.options['hybrid-sharing'] = True
        self.visit(app='Pad', title='Lecture hidden.txt [link] - Pad')
        self.provider = 'nvidia'
        local = self.ask(question='Explain lecture', englishVersion=1)
        self.assertNotIn('ticket', local)
        self.assertFalse(self.jobs[-1]['projection'])
        self.visit(app='Pad', title='Lecture public')
        for self.provider in ('nvidia', 'openrouter', 'ollama'):
            with self.subTest(provider=self.provider):
                result = self.ask(question='Explain lecture', englishVersion=1)
                job = self.jobs[-1]
                self.assertIn('Lecture hidden.txt', str(job['rows']))
                self.assertNotIn('[link]', str(job))
                self.assertNotIn('hidden', str(job['projection']))
                # Clarify an ambiguous pair before offering any send.
                self.assertTrue(result['choices'])
                self.assertNotIn('ticket', result)
                selected = self.ask(question='"Lecture public"', englishVersion=1)
                self.assertIn('Lecture public', selected['preview'])
                self.assertNotIn('hidden', selected['preview'])
        self.keys.assert_not_called()
        self.http.assert_not_called()
