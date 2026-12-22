"""Opt-in real BGE regression checks with fictional evidence and private SQLite."""
from datetime import datetime, timedelta
import json
from pathlib import Path
import unittest

from companion import bge_worker
from tests import test_ai_replay

REPORT = json.loads((Path(__file__).resolve().parents[1] /
                     'tests/fixtures/desktop-2026-12-21.json').read_text())


class EnglishAcceptance(unittest.TestCase):
    editor_frame = False

    @classmethod
    def setUpClass(cls):
        bge_worker.check()

    def setUp(self):
        self.c = test_ai_replay.Replay()
        self.addCleanup(self.c.doCleanups)
        self.c.setUp()
        self.addCleanup(self.c.http.assert_not_called)
        self.addCleanup(self.c.keys.assert_not_called)
        self.c.preferences.get_string.side_effect = lambda k: 'bge' if k == 'hybrid-backend' else ''

    def load(self, group):
        self.names = list(dict.fromkeys(row['name'] for row in REPORT['windows'] if row['group'] == group))
        self.assertEqual(len(self.names), 6)
        writer = self.c.a.writer
        session = writer.begin()
        start = datetime.fromisoformat(self.c.day+'T09:00')
        for i, title in enumerate(self.names):
            app = 'Editor' if title.endswith('.txt') else 'Writer'
            if self.editor_frame and title.endswith('.txt'):
                app = 'Text Editor'
                title += ' [link] - Text Editor'
            event = dict(app=app, app_id=app.replace(' ', '')+'.desktop', title=title, category='Office',
                         event_id=str(i), seconds=5,
                         at=(start + timedelta(seconds=5*i)).astimezone().isoformat())
            self.assertTrue(writer.submit(session, event, permission='title', save_titles=True))
        writer.request('flush').result(3)

    def ask(self, key):
        q = REPORT['cases'][key]['question']
        return self.c.ask(question=q, englishVersion=1, **self.c.dates)

    def check_group(self, reply, positions):
        self.assertEqual(reply['answer']['retrieval'], 'Local BGE Small English')
        self.assertEqual({m['label'] for m in reply['members'] if m['included']},
                         {self.names[i-1] for i in positions})
        self.assertEqual(reply['measurement']['seconds'], 5*len(positions))

    def test_photography(self):
        self.load('A')
        self.assertIn(self.names[4], str(self.ask('A2')['facts']))
        self.check_group(self.ask('A3'), [1,2,4,5])
        self.assertIn(self.names[0], self.ask('A4')['answer']['fact'])
        self.assertEqual(self.ask('A5')['measurement']['seconds'], 20)
        apps = self.ask('A6')['answer']['fact']
        for app in ('Editor', 'Writer'):
            self.assertIn(app, apps)
        detour = self.ask('A7')['answer']['fact']
        self.assertIn(self.names[2], detour)
        self.assertNotIn(self.names[3], detour)
        self.assertNotIn(self.names[5], detour)
        self.assertIn(self.names[1], self.ask('A8')['answer']['fact'])
        r = self.ask('A9')
        self.check_group(r, [1,2,4,5])
        index = next(i for i,m in enumerate(r['members']) if m['label']==self.names[3])
        self.c.ask('adjust',revision=r['revision'],index=index)
        r = self.ask('A5')
        self.assertEqual(r['measurement']['seconds'],15)
        self.c.ask('undo-adjust',revision=r['revision'])
        self.assertEqual(self.ask('A5')['measurement']['seconds'],20)

    def test_baking(self):
        self.load('B')
        self.check_group(self.ask('B1'), [1,2,3,4])
        self.assertEqual(self.ask('B2')['measurement']['seconds'],20)
        self.assertIn(self.names[4], str(self.ask('B3')['facts']))
        self.assertEqual(self.ask('B4')['measurement']['seconds'],0)

    def test_comparison(self):
        self.load('C')
        self.check_group(self.ask('C1'), [1,3,5])
        detours = self.ask('C2')['answer']['fact']
        self.assertIn(self.names[1], detours)
        self.assertIn(self.names[3], detours)
        self.assertNotIn(self.names[5], detours)
        self.assertEqual(self.ask('C3')['measurement']['seconds'],15)
        self.assertEqual(len(self.c.jobs),1)


class RedactedEditorAcceptance(EnglishAcceptance):
    """Repeat the same questions with the title shape saved by GNOME."""
    editor_frame = True

    def test_postcard_timing(self):
        writer = self.c.a.writer
        session = writer.begin()
        start = datetime.fromisoformat(self.c.day+'T09:00')
        for offset, seconds, app, category, title in [
                (0, 3, 'Text Editor', 'TextEditor', 'River postcard.txt [link] - Text Editor'),
                (3, 6, 'LibreOffice 26.2 Writer', 'Office', 'Summer postcard.rtf (read-only) — LibreOffice Writer')]:
            event = dict(app=app, app_id=app.replace(' ', '')+'.desktop', category=category,
                         title=title, event_id=str(offset), seconds=seconds,
                         at=(start + timedelta(seconds=offset)).astimezone().isoformat())
            self.assertTrue(writer.submit(session, event, permission='title', save_titles=True))
        writer.request('flush').result(3)
        for target, expected in [('postcards', 9), ('River postcard.txt', 3), ('Summer postcard.rtf', 6)]:
            result = self.c.ask(question=f'How long did I spend on {target}?', englishVersion=1,
                                **self.c.dates)
            self.assertEqual(result['answer']['retrieval'], 'Local BGE Small English')
            self.assertEqual(result['measurement']['seconds'], expected)
            self.assertNotIn('[link]', str(result))


if __name__ == '__main__':
    unittest.main()
