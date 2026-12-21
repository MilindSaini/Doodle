import unittest
from companion.events import begin, envelope, normalize, token


def sample(name='reviewer', title='Guide', **kw):
    return dict(dict(app_id=name + '.desktop', app=name, title=title,
                     window_ref=token(), category='TextEditor', monitor=1, workspace=2), **kw)


class Events(unittest.TestCase):
    def test_minimum_access(self):
        for mode, level in [('apps', 'labels'), ('titles', 'apps'), ('titles', 'titles'),
                            ('titles', None)]:
            with self.assertRaises(ValueError):
                normalize(sample(pid=1), {'reviewer.desktop': level}, mode, 'now')
        for args in [dict(title='Private browsing'), dict(title='https://hidden'),
                     dict(title='x'*121), dict(monitor=True), dict(window_ref='1'),
                     dict(extra=True), dict(category='TerminalEmulator')]:
            with self.assertRaises(ValueError):
                normalize(sample(**args), {'reviewer.desktop': 'labels'}, 'titles', 'now')
        event, lookup = normalize(sample(pid=111), {'reviewer.desktop': 'labels'}, 'titles', 'now')
        self.assertNotIn('pid', event)
        self.assertEqual(lookup['pid'], 111)
        self.assertEqual(event['source'], 'window title')

    def test_envelope(self):
        req = dict(version=2, session=token(), op='focus', seq=2, generation=3)
        for seq, gen in [(0, 3), (1, 4), (2, 3)]:
            with self.assertRaises(ValueError):
                envelope(req, req['session'], seq, gen)
        self.assertFalse(envelope(req, req['session'], 1, 3))
        with self.assertRaises(ValueError):
            begin(dict(version=2, op='start', mode='apps', permissions={'*.desktop': 'titles'}))

    def test_all_verified_apps_with_overrides(self):
        request = dict(version=2, op='start', mode='titles', all_apps=True,
                       permissions={'hidden.desktop': 'ignore', 'limited.desktop': 'apps'})
        mode, policy = begin(request)
        row, lookup = normalize(sample('future'), policy, mode, 'now')
        self.assertEqual(row['title'], 'Guide')
        self.assertIsNone(lookup)
        for event in [sample('hidden', ''), sample('limited'), sample('future', pid=87),
                      sample('future', app_id='*'), sample('future', category='TerminalEmulator')]:
            with self.assertRaises(ValueError):
                normalize(event, policy, mode, 'now')
        with self.assertRaises(ValueError):
            begin(dict(request, all_apps='true'))

    def test_exact_tab_title(self):
        data = sample()
        grant = {key: data[key] for key in ('app_id', 'window_ref', 'title')}
        request = dict(version=2, op='start', mode='titles', permissions={}, matches=[grant])
        mode, policy = begin(request)
        self.assertEqual(normalize(data, policy, mode, 'now')[0]['title'], 'Guide')
        for changed in [sample(), dict(data, title='Different'), dict(data, pid=3),
                        dict(data, app_id='other.desktop')]:
            with self.assertRaises(ValueError):
                normalize(changed, policy, mode, 'now')
        for changed in [dict(request, all_apps=True), dict(request, mode='apps'),
                        dict(request, permissions={'reviewer.desktop': 'ignore'}),
                        dict(request, matches=[dict(grant, title='Private browsing')])]:
            with self.assertRaises(ValueError):
                begin(changed)

    def test_new_app_capability_and_projection(self):
        from companion.timeline import Timeline
        from companion.events import evidence
        app = 'app' + token()
        t = Timeline()
        t.policy, t.mode = {app + '.desktop': 'labels'}, 'titles'
        t.focus(sample(app, '文書', pid=7))
        self.assertTrue(t.lookup)
        t.enrich(t.key(), dict(label='資料', page=7, kind='document'))
        t.close()
        item = evidence(t.current)
        self.assertEqual(item['object_kind'], 'document')
        self.assertEqual(item['approved_label'], '資料')
        self.assertTrue(item['end_at'])
        self.assertNotIn('pid', item)
