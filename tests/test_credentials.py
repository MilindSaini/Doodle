import unittest
from unittest.mock import patch, Mock
from companion import credentials


class Credentials(unittest.TestCase):
    @patch('companion.credentials.store')
    @patch('companion.credentials.sys.stdin')
    @patch('companion.credentials.getpass.getpass')
    def test_protected_only(self, prompt, terminal, store):
        api = Mock()
        store.return_value = api, 'schema', {}
        terminal.isatty.return_value = False
        self.assertFalse(credentials.configure('set'))
        prompt.assert_not_called()
        terminal.isatty.return_value = True
        prompt.return_value = 'invalid\n'
        self.assertFalse(credentials.configure('set'))
        api.password_store_sync.assert_not_called()
        prompt.return_value = 'f'*40
        self.assertTrue(credentials.configure('set'))
        api.password_store_sync.assert_called_once()
        api.password_lookup_sync.return_value = 'f'*40
        self.assertEqual(credentials.lookup(), 'f'*40)
        credentials.configure('remove')
        api.password_clear_sync.assert_called_once()
        store.side_effect = ImportError
        with self.assertRaises(ImportError):
            credentials.configure('set')

    @patch('companion.credentials.store')
    def test_nvidia_lookup_fallback_keeps_provider_scope(self, store):
        api = Mock()
        attrs = {'provider': 'nvidia'}
        store.return_value = api, 'schema', attrs
        api.password_lookup_sync.return_value = None
        lookup = api.Service.get_sync.return_value.lookup_sync
        key = 'nvapi-' + 'x'*32
        lookup.return_value.get_text.return_value = key
        self.assertEqual(credentials.lookup('nvidia'), key)
        lookup.assert_called_once_with('schema', attrs, None)
        lookup.return_value.get_text.return_value = 'invalid'
        self.assertIsNone(credentials.lookup('nvidia'))
        lookup.return_value = None
        self.assertIsNone(credentials.lookup('nvidia'))
