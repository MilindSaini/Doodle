import unittest

from companion.core import Recall


class RecallTests(unittest.TestCase):
    def setUp(self):
        self.c = Recall(lambda: '2026-12-16T10:30:00+05:30')

    def test_starts_paused(self):
        view = self.c.step('focus', 'VS Code', 'private.txt', 1, 1)
        self.assertIsNone(view['current'])
        self.assertIsNone(self.c.step('mark')['mark'])

    def test_app_only_ignores_titles(self):
        self.c.step('apps')
        self.c.step('focus', 'Chrome', 'first')
        view = self.c.step('focus', 'Chrome', 'second')
        self.assertEqual(view['current']['title'], '')
        self.assertIsNone(view['previous'])

    def test_title_change_and_pinned_context(self):
        self.c.step('titles')
        self.c.step('focus', 'VS Code', 'part.py', 1, 2)
        self.c.step('mark')
        self.c.step('focus', 'Firefox', 'Documentation', 2, 1)
        view = self.c.step('focus', 'Firefox', 'Cricket', 2, 1)
        self.assertEqual(view['previous']['title'], 'Documentation')
        self.assertEqual(view['mark']['title'], 'part.py')
        self.assertEqual(view, self.c.step('recall'))
        self.assertIsNone(self.c.step('unmark')['mark'])

    def test_login_docs_youtube_and_remove(self):
        self.c.step('titles')
        self.c.step('focus', 'VS Code', 'Login.java', 1, 2)
        self.c.step('mark')
        self.c.step('focus', 'Chrome', 'Documentation', 2, 1)
        view = self.c.step('focus', 'Chrome', 'YouTube', 2, 1)
        self.assertEqual([view[key]['title'] for key in ('current', 'previous', 'mark')],
                         ['YouTube', 'Documentation', 'Login.java'])
        self.assertEqual(self.c.step('unmark'), {**view, 'mark': None})
        self.assertEqual(self.c.step('focus', 'Chrome', 'YouTube', 2, 1), {**view, 'mark': None})

    def test_window_move_updates_location(self):
        self.c.step('apps')
        self.c.step('focus', 'Files', '', 1, 1)
        view = self.c.step('focus', 'Files', '', 2, 2)
        self.assertIsNone(view['previous'])
        self.assertEqual(view['current']['monitor'], 2)

    def test_unknown_app_is_never_saved(self):
        self.c.step('titles')
        self.c.step('focus', 'VS Code', 'safe')
        view = self.c.step('focus', 'Other', 'secret')
        self.assertNotIn('secret', str(view))
        self.assertIsNone(view['current'])
        self.assertEqual(view['previous']['app'], 'VS Code')

    def test_visible_private_marker(self):
        self.c.step('titles')
        view = self.c.step('focus', 'Chrome', 'Sensitive - Incognito')
        self.assertIsNone(view['current'])

    def test_normalize_titles(self):
        self.c.step('titles')
        view = self.c.step('focus', 'Firefox', 'Report  https://example.org/?token=ABC\n ' + 'z'*150)
        self.assertNotIn('ABC', str(view))
        self.assertEqual(len(view['current']['title']), 120)

    def test_purge(self):
        for mode in ('off', 'apps', 'titles'):
            self.c.step('titles')
            self.c.step('focus', 'Firefox', 'A')
            self.c.step('mark')
            self.c.step('focus', 'Chrome', 'B')
            result = self.c.step(mode)
            self.assertEqual(result, dict(mode=mode, current=None, previous=None, mark=None))

    def test_unknown_actions_rejected(self):
        with self.assertRaises(ValueError):
            self.c.step('open_window')

    def test_duplicate_and_move_preserve_original_mark_and_times(self):
        times = iter(('10:00', '10:04', '10:08'))
        recall = Recall(lambda: next(times))
        recall.step('titles')
        recall.step('focus', 'VS Code', 'Login.java', 1, 2)
        recall.step('focus', 'Firefox', 'Docs', 1, 1)
        pinned = recall.step('mark')
        self.assertEqual(recall.step('focus', 'Firefox', 'Docs', 1, 1), pinned)
        moved = recall.step('focus', 'Firefox', 'Docs', 2, 3)
        self.assertEqual(moved['previous'], pinned['previous'])
        self.assertEqual(moved['mark'], pinned['mark'])
        self.assertEqual(moved['mark']['at'], '10:04')
        self.assertEqual(moved['current']['at'], '10:08')
        self.assertEqual(recall.step('unmark')['mode'], 'titles')
        self.assertEqual(recall.step('mark')['mark'], moved['current'])

    def test_private_gap_and_same_title_return(self):
        self.c.step('titles')
        self.c.step('focus', 'Firefox', 'Docs')
        mark = self.c.step('mark')['mark']
        for title in ('secret Private\t Window', 'x' * 150 + ' Private Browsing'):
            view = self.c.step('focus', 'Firefox', title, 1, 1)
            self.assertIsNone(view['current'])
            self.assertEqual(view['previous'], mark)
            self.assertEqual(self.c.step('mark')['mark'], mark)
        resumed = self.c.step('focus', 'Firefox', 'Docs')
        self.assertIsNone(resumed['previous'])
        self.assertEqual(resumed['mark'], mark)

    def test_plain_text_and_unknown_location(self):
        self.c.step('titles')
        title = '<b>Do nothing</b>\nनमस्ते file:///example HTTPS://example.test/secret'
        current = self.c.step('focus', 'Firefox', title, -1, -1)['current']
        self.assertEqual(current['title'], '<b>Do nothing</b> नमस्ते [link] [link]')
        self.assertEqual((current['monitor'], current['workspace']), (0, 0))


if __name__ == '__main__':
    unittest.main()
