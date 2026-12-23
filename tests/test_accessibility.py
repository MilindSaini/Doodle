import unittest
from types import SimpleNamespace
from companion.accessibility import lookup, subscribe


class Node:
    def __init__(self, role, *children, states=(), pid=32, name=None, ref=''):
        self.role, self.children, self.states = role, children, states
        self.pid, self.name, self.ref = pid, name, ref
        self.reads = 0
        self.path = '/fixture/' + ref

    def get_role(self):
        return self.role

    def get_process_id(self):
        return self.pid

    def get_state_set(self):
        return SimpleNamespace(contains=lambda state: state in self.states)

    def get_child_count(self):
        return len(self.children)

    def get_child_at_index(self, i):
        return self.children[i]

    def get_accessible_id(self):
        return self.ref

    def get_name(self):
        self.reads += 1
        if self.name is None:
            raise AssertionError('Forbidden read')
        return self.name


class Trees(unittest.TestCase):
    def setUp(self):
        self.tab = Node('PAGE_TAB', states=['SELECTED'], name='Guide', ref='t1')
        strip = Node('PAGE_TAB_LIST', Node('PAGE_TAB'), self.tab)
        page = Node('DOCUMENT_WEB', Node('PAGE_TAB_LIST', Node('PAGE_TAB', states=['SELECTED'])))
        self.frame = Node('FRAME', page, Node('ENTRY'), strip, states=['ACTIVE'], name='Guide')
        self.app = Node('APPLICATION', self.frame, Node('FRAME'))
        self.root = Node('DESKTOP', self.app, Node('APPLICATION', pid=20))

    def read(self, **kwargs):
        return lookup(self.root, 32, 'Guide', 'nonce', **kwargs)[1]

    def test_selection(self):
        first = self.read()
        self.assertEqual(first['label'], 'Guide')
        self.assertTrue(first['ref'])
        self.tab.name = 'New'
        self.assertEqual(self.read()['ref'], first['ref'])
        self.tab.ref = ''
        self.assertIsNone(self.read()['ref'])

    def test_ambiguous_missing_and_wrong_frame(self):
        self.app.children[1].states = ['ACTIVE']
        self.assertIsNone(self.read())
        self.assertEqual(self.frame.reads, 0)
        self.app.children[1].states = []
        self.frame.name = 'Other'
        self.assertIsNone(self.read())
        self.assertEqual(self.tab.reads, 0)
        self.frame.name = 'Guide'
        self.tab.states = []
        self.assertIsNone(self.read())
        self.tab.states = ['SELECTED']
        self.tab.pid = 500
        self.assertIsNone(self.read())

    def test_limits_and_scope(self):
        with self.assertRaises(TimeoutError):
            self.read(limit=3)
        with self.assertRaises(TimeoutError):
            self.read(seconds=-1)
        registered = []
        listener = SimpleNamespace(register_with_app=lambda kind, _, app: registered.append((kind, app)))
        subscribe(listener, self.app)
        self.assertIn(('object:selection-changed', self.app), registered)
        self.assertTrue(all(app is self.app for _, app in registered))

    def test_two_strips_or_two_selections_are_unknown(self):
        strip = self.frame.children[-1]
        self.frame.children += (strip,)
        self.assertIsNone(self.read())
        self.frame.children = (strip,)
        strip.children[0].states = ['SELECTED']
        self.assertIsNone(self.read())
        self.assertEqual(self.tab.reads, 0)

    def test_bound_events_skip_registry_and_skip_reused_pid(self):
        self.root.children = ()
        self.assertEqual(self.read(bound=self.app)['label'], 'Guide')
        self.app.pid = 80
        self.assertIsNone(self.read(bound=self.app))

    def test_unfamiliar_document_and_file_capabilities(self):
        doc = Node('DOCUMENT_TEXT', states=['SHOWING'], name='新しい文書')
        doc.get_document_iface = lambda: SimpleNamespace(get_current_page_number=lambda: 42)
        self.frame.children = (Node('PASSWORD_TEXT'), doc)
        self.assertEqual(self.read(), dict(label='新しい文書', kind='document', page=42))
        item = Node('LIST_ITEM', states=['SHOWING','SELECTED'], name='résumé.odt')
        self.frame.children = (Node('FILE_CHOOSER', Node('LIST', item)),)
        self.assertEqual(self.read()['kind'], 'file')
        self.frame.children = (Node('LIST', item), Node('DOCUMENT_EMAIL'))
        self.assertIsNone(self.read())

    def test_tab_wrappers_keep_unique_identity_and_bounds(self):
        strip = self.frame.children[-1]
        other = strip.children[0]
        expected = self.read()
        strip.children = (Node('GROUPING', other, Node('PANEL', self.tab)),)
        self.assertEqual(self.read(), expected)
        other.ref = self.tab.ref
        self.assertIsNone(self.read()['ref'])
        other.states = ['SELECTED']
        self.assertIsNone(self.read())
        self.assertEqual(other.reads, 0)
        strip.children = (Node('DOCUMENT_WEB', self.tab),)
        self.assertIsNone(self.read())
