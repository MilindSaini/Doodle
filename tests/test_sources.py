import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from gi.repository import Gio
from companion.sources import Sources


class FolderTests(unittest.TestCase):
    def test_opt_in_types_moves_exclusions_and_late_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            prefs = Mock()
            prefs.get_strv.side_effect = lambda k: {'folders':[str(root)], 'folder-excludes':['skip*']}.get(k, [])
            source = Sources(prefs, None)
            with patch.object(Gio.File, 'new_for_path') as file:
                source.start('apps')
                file.assert_not_called()
                source.start('titles')
                file.assert_called_once()
            generation = source.generation
            def change(path, other=None):
                source.changed(None, Gio.File.new_for_path(str(path)),
                    Gio.File.new_for_path(str(other)) if other else None,
                    Gio.FileMonitorEvent.RENAMED if other else Gio.FileMonitorEvent.CHANGES_DONE_HINT,
                    root, root.stat(), generation)
            for name in ['letter.odt', 'list.xlsx', 'paint.png', 'sound.ogg', '.hidden', 'skip.txt', 'x.tmp']:
                path = root / name
                path.touch()
                change(path)
                change(path)
            self.assertEqual(len(source.events), 4)
            a, b = root / 'paint.png', root / 'new.png'
            original = source.events[a]['event_id']
            a.rename(b)
            change(a, b)
            self.assertEqual(source.events[b]['event_id'], original)
            self.assertNotIn(directory, str(list(source.events.values())))
            (root/'link').symlink_to(b)
            change(root/'link')
            self.assertEqual(len(source.events), 4)
            change(b, root.parent/'unapproved')
            self.assertNotIn(b, source.events)
            source.stop()
            change(b)
            self.assertFalse(source.events)


    def test_lost_root_invalidates_previous_observations(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'allowed'
            root.mkdir()
            identity = root.stat()
            source = Sources(None, None)
            source.active = True
            source.record(root/'entry', 'folder change', 'entry', 'file')
            root.rename(root.parent / 'elsewhere')
            source.changed(None, Gio.File.new_for_path(str(root)), None, Gio.FileMonitorEvent.DELETED,
                           root, identity, source.generation)
            self.assertFalse(source.active)
            self.assertFalse(source.events)
            self.assertTrue(source.unavailable)

    def test_gio_monitor_temporary_directory_only(self):
        from gi.repository import GLib
        import time
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            settings = Mock()
            settings.get_strv.side_effect = lambda k: [str(root)] if k == 'folders' else []
            source = Sources(settings, None)
            source.start('titles')
            try:
                if source.unavailable:
                    self.skipTest('Gio directory monitoring unavailable')
                target = root / 'test.odt'
                target.touch()
                deadline = time.monotonic() + 2
                while not source.events and time.monotonic() < deadline:
                    GLib.MainContext.default().iteration(False)
                    time.sleep(.01)
                self.assertEqual(source.events[target]['approved_label'], target.name)
            finally:
                source.stop()


class MediaTests(unittest.TestCase):
    @patch('companion.sources.Gio.bus_watch_name_on_connection', return_value=1)
    def test_player_requires_grants_and_never_counts_focus(self, watch):
        from gi.repository import GLib
        from companion.sources import Playback, PREFIX
        from uuid import uuid4
        name = 'p' + uuid4().hex
        source = Sources(None, Mock())
        player = Playback(source, PREFIX + name, {}, True)
        player.get = Mock()
        with patch('companion.adapters.registered',return_value='titles'):
            player.authorize(GLib.Variant('s', name))
        player.get.assert_not_called()
        player.policy = {name+'.desktop':'apps'}
        with patch('companion.adapters.registered',return_value='titles'):
            player.authorize(GLib.Variant('s', name))
        player.status(GLib.Variant('s','Playing'))
        self.assertEqual(player.get.call_count, 1)
        player.policy[name+'.desktop']='titles'
        with patch('companion.adapters.registered',return_value='titles'):
            player.authorize(GLib.Variant('s', name))
        player.status(GLib.Variant('s','Playing'))
        self.assertEqual(player.get.call_args.args[1], 'Metadata')
        player.title(GLib.Variant('a{sv}',{'xesam:title': GLib.Variant('s', '音楽'),
                                          'xesam:url': GLib.Variant('s','https://private')}))
        item = source.events[player.name]
        self.assertEqual(item['approved_label'], '音楽')
        self.assertFalse(item['eligible'])
        self.assertEqual(item['seconds'],0)
        player.status(GLib.Variant('s','Paused'))
        self.assertEqual(source.events[player.name]['approved_label'], name)
        player.disconnected()
        self.assertFalse(source.events)
