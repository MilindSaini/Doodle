import tempfile
import subprocess
import unittest
from pathlib import Path
from companion.reminder_preferences import (
    Preferences, DEFAULT, KEY, VARIANT, read_preferences, apply_preferences, reset_preferences)



def settings_for(case):
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    schemas = Path(__file__).resolve().parents[1] / 'gnome/schemas'
    subprocess.run(['glib-compile-schemas', '--strict', '--targetdir', tmp.name, schemas],
                   check=True, timeout=10)
    from gi.repository import Gio
    source = Gio.SettingsSchemaSource.new_from_directory(
        tmp.name, None, False)
    schema = source.lookup('org.gnome.shell.extensions.where-was-i.privacy',False)
    return Gio.Settings.new_full(schema, Gio.memory_settings_backend_new(), None)


class MemoryGSettings(unittest.TestCase):
    def setUp(self):
        self.settings = settings_for(self)

    def test_startup_is_read_only(self):
        self.assertEqual(read_preferences(self.settings),DEFAULT)
        self.assertIsNone(self.settings.get_user_value(KEY))

    def test_one_update_per_save(self):
        seen=[]
        handle=self.settings.connect('changed::'+KEY,
            lambda settings,_:seen.append(read_preferences(settings)))
        self.addCleanup(self.settings.disconnect,handle)
        read_preferences(self.settings)
        p=Preferences(20,30,True,1250,435)
        self.assertTrue(apply_preferences(self.settings,p))
        self.assertTrue(apply_preferences(self.settings,p))
        self.assertEqual(seen,[p])

    def test_reset_preserves_neighbor(self):
        self.settings.set_boolean('mute-suggestions',True)
        self.assertTrue(apply_preferences(self.settings,Preferences(20,60,True)))
        self.assertTrue(reset_preferences(self.settings))
        self.assertEqual(read_preferences(self.settings),DEFAULT)
        self.assertTrue(self.settings.get_boolean('mute-suggestions'))

    def test_malformed_value(self):
        from gi.repository import GLib
        for vals in [(20,30,True,555,555),(1,30,False,0,30),(15,20,True,5000,10)]:
            self.settings.set_value(KEY,GLib.Variant(VARIANT,vals))
            self.assertIsNone(read_preferences(self.settings))

    def test_wrong_type(self):
        with self.assertRaises(ValueError):
            apply_preferences(self.settings,dict(away_minutes=10))
        self.assertIsNone(self.settings.get_user_value(KEY))
