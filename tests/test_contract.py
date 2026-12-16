"""Check actual GVariant wire encoding and the Python dispatch without a display."""
import json
import unittest

try:
    from gi.repository import Gio, GLib
except ImportError:
    Gio = None

if Gio:
    from companion.service import Service, IFACE, NAME, PATH, XML
    from companion.core import Recall


class Reply:
    error = None
    value = None

    def return_value(self, result):
        self.value = json.loads(result.unpack()[0])

    def return_dbus_error(self, code, message):
        self.error = code


@unittest.skipUnless(Gio, 'PyGObject is required for the wire test')
class WireTests(unittest.TestCase):
    def setUp(self):
        self.s = Service.__new__(Service)
        self.s.core = Recall()
        self.s.appeared(None, None, ':1.10')

    def send(self, action, sender=':1.10', title=''):
        msg = Gio.DBusMessage.new_method_call(NAME, PATH, IFACE, 'Step')
        msg.set_serial(1)
        msg.set_body(GLib.Variant('(sssii)', (action, 'VS Code', title, 2, 1)))
        flags = Gio.DBusCapabilityFlags.NONE
        data = msg.to_blob(flags)
        body = Gio.DBusMessage.new_from_blob(data, flags).get_body()
        reply = Reply()
        self.s.request(None, sender, PATH, IFACE, 'Step', body, reply)
        return reply

    def test_xml_and_roundtrip(self):
        info = Gio.DBusNodeInfo.new_for_xml(XML)
        method = info.lookup_interface(IFACE).lookup_method('Step')
        self.assertEqual(''.join(a.signature for a in method.in_args), 'sssii')
        self.assertEqual(method.out_args[0].signature, 's')
        self.send('titles')
        view = self.send('focus', title='नमस्ते.py').value
        self.assertEqual(view['current']['title'], 'नमस्ते.py')
        self.assertEqual(view['current']['monitor'], 2)

    def test_owner_and_reset(self):
        self.send('apps')
        self.send('focus')
        self.send('mark')
        self.assertEqual(self.send('recall', sender=':1.12').error, IFACE+'.Denied')
        self.s.vanished(None, None)
        self.assertEqual(self.send('recall').error, IFACE+'.Denied')
        self.s.appeared(None, None, ':1.20')
        result = self.send('recall', sender=':1.20').value
        self.assertEqual(result['mode'], 'off')
        self.assertIsNone(result['mark'])

    def test_invalid_action_and_size(self):
        self.assertEqual(self.send('execute').error, IFACE+'.Invalid')
        self.assertEqual(self.send('focus', title='x'*3000).error, IFACE+'.Invalid')

    def test_malformed_signature_is_rejected_without_mutation(self):
        self.send('apps')
        before = self.send('focus').value
        reply = Reply()
        self.s.request(None, ':1.10', PATH, IFACE, 'Step',
                       GLib.Variant('(s)', ('off',)), reply)
        self.assertEqual(reply.error, IFACE + '.Invalid')
        self.assertEqual(self.send('recall').value, before)
