import unittest
from companion.adapters import hints, filtered


class Adapters(unittest.TestCase):
    def test_editor(self):
        self.assertEqual(hints('code.desktop', 'JWTAuthFilter.java — DemoStore — Visual Studio Code'),
                         ('editor', 'JWTAuthFilter.java', 'DemoStore'))
        self.assertEqual(hints('code_code.desktop', 'Welcome'), ('editor', None, None))

    def test_browsers(self):
        for app in ('google-chrome', 'chromium_chromium', 'org.mozilla.firefox'):
            self.assertEqual(hints(app + '.desktop', 'Docs')[0], 'browser')

    def test_filters(self):
        self.assertEqual(filtered('Notes https://test.invalid/?x=1'), 'Notes [link]')
        for forbidden in ['Private window', 'API_KEY=x', 'SELECT token FROM account', 'Password']:
            self.assertIsNone(filtered(forbidden))

    def test_generic(self):
        from companion.adapters import capability
        for name in ['Postman', 'DBeaver', 'chromium-addon'] + [f'New{i}' for i in range(100)]:
            result = capability(name + '.desktop', 'Development', 'Notes.java - Test', True)
            self.assertEqual(result, dict(adapter='generic', project=None, filename=None,
                                          selection='not supported'))
        self.assertEqual(capability('code.desktop', 'Other', 'Doc', False)['selection'], 'denied')
