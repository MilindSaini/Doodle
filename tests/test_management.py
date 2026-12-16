"""Exercise file operations in disposable directories. Never run desktop commands."""
from contextlib import redirect_stdout, redirect_stderr
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import call, patch

import manage


class PackagingTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.layout = manage.Installation(root, root / 'data', root / 'config')
        self.commands = self.mock('manage.subprocess.run')
        self.mock('manage.output').return_value = manage.UUID
        stdout = redirect_stdout(io.StringIO())
        stdout.__enter__()
        self.addCleanup(stdout.__exit__, None, None, None)

    def mock(self, name):
        mock = patch(name)
        self.addCleanup(mock.stop)
        return mock.start()

    def test_install_update_remove_keep_extras(self):
        layout = self.layout
        layout.apply('install')
        layout.validate()
        with self.assertRaises(ValueError):
            layout.apply('install')
        self.assertEqual(layout.link.resolve(), layout.unit)
        extras = [layout.addon / 'other.js', layout.app / 'companion/note', layout.unit.parent / 'other']
        for path in extras:
            path.write_text('keep')
        layout.apply('update')
        self.assertEqual(layout.unit.read_bytes(), (manage.ROOT / manage.UNIT).read_bytes())
        layout.apply('uninstall')
        self.assertFalse(layout.link.is_symlink())
        self.assertFalse(any(path.exists() for path in layout.files.values()))
        self.assertTrue(all(path.read_text() == 'keep' for path in extras))

    def legacy(self):
        layout = self.layout
        layout.apply('install')
        layout.old.parent.mkdir()
        layout.link.rename(layout.old)
        layout.manifest.unlink()
        # The original seven-file installation did not include the visual layer.
        for name in layout.files.keys() - manage.LEGACY.keys():
            layout.files[name].unlink()
        layout.unit.write_text('[Install]\nWantedBy=default.target\n')
        # Make this synthetic old release recognizable only within this test.
        fingerprints = {name: manage.sha256(path.read_bytes()).hexdigest()
                        for name, path in layout.files.items() if name in manage.LEGACY}
        substitute = patch.dict(manage.LEGACY, fingerprints)
        substitute.start()
        self.addCleanup(substitute.stop)
        self.commands.reset_mock()
        return layout

    def test_migration_only_removes_old_owned_link(self):
        layout = self.legacy()
        extra = layout.old.parent / 'another.service'
        extra.symlink_to(layout.unit)
        layout.apply('update')
        layout.validate()
        self.assertFalse(layout.old.is_symlink())
        self.assertTrue(extra.is_symlink())
        self.assertEqual(layout.link.resolve(), layout.unit)
        self.assertEqual(self.commands.call_args_list, [
            call(['systemctl', '--user', 'daemon-reload'], check=True, timeout=30),
            call(['systemctl', '--user', 'try-restart', manage.UNIT], check=True, timeout=30)])

    def test_failure_restores_old_files_and_links(self):
        layout = self.legacy()
        old = layout.unit.read_bytes()
        self.commands.side_effect = [None, OSError('fake restart failure'), None]
        with redirect_stderr(io.StringIO()), self.assertRaises(OSError):
            layout.apply('update')
        self.assertEqual(layout.unit.read_bytes(), old)
        self.assertFalse(layout.manifest.exists())
        self.assertFalse(layout.link.is_symlink())
        self.assertEqual(layout.old.resolve(), layout.unit)
        layout.validate()

    def test_disabled_stays_disabled(self):
        layout = self.legacy()
        layout.old.unlink()
        layout.apply('update')
        self.assertFalse(layout.link.is_symlink())

    def test_collision_symlink_and_modified_files_are_refused(self):
        layout = self.legacy()
        layout.link.symlink_to('other.service')
        with self.assertRaises(ValueError):
            layout.apply('update')
        layout.link.unlink()
        foreign = layout.app / 'other'
        foreign.write_text('unrelated')
        path = layout.files['gnome/extension.js']
        path.unlink()
        path.symlink_to(foreign)
        with self.assertRaises(ValueError):
            layout.apply('uninstall')
        path.unlink()
        path.write_text('local change')
        with self.assertRaises(ValueError):
            layout.apply('update')
        self.commands.assert_not_called()
        self.assertEqual(path.read_text(), 'local change')
        self.assertEqual(foreign.read_text(), 'unrelated')

    def test_manifest_cannot_extend_file_list(self):
        layout = self.layout
        layout.apply('install')
        entries = json.loads(layout.manifest.read_text())
        entries['../other'] = 'extra'
        layout.manifest.write_text(json.dumps(entries))
        with self.assertRaises(ValueError):
            layout.apply('uninstall')

    def test_doctor_is_read_only(self):
        layout = self.layout
        layout.apply('install')
        self.commands.reset_mock()
        before = {p: p.read_bytes() for p in layout.files.values()}
        with patch('manage.output', return_value=None):
            self.assertEqual(layout.doctor(), 1)
        self.commands.assert_not_called()
        self.assertEqual(before, {p: p.read_bytes() for p in layout.files.values()})

    def test_unit_contract_and_order(self):
        unit = (manage.ROOT / manage.UNIT).read_text().splitlines()
        for line in ['PartOf=graphical-session.target', 'After=graphical-session-pre.target',
                     'WantedBy=graphical-session.target', 'Restart=on-failure',
                     'RestartForceExitStatus=SIGTERM', 'Type=dbus', 'BusName=' + manage.BUS,
                     'ExecStart=/usr/bin/python3 -Bs -m companion.service',
                     'WorkingDirectory=%h/.local/share/where-was-i-starter']:
            self.assertIn(line, unit)
        self.assertNotIn('After=graphical-session.target', unit)
        self.assertNotIn('WantedBy=default.target', unit)
        self.assertEqual(json.loads((manage.ROOT / 'gnome/metadata.json').read_text())['uuid'],
                         manage.UUID)

    def test_phase_one_manifest_upgrade_and_owned_removal(self):
        layout = self.legacy()
        layout.manifest.write_text(json.dumps(manage.LEGACY))
        layout.apply('update')
        self.assertEqual(set(layout.validate()), set(manage.RUNTIME))
        self.assertEqual(len(list(layout.addon.rglob('*.png'))), 8)
        for extension in ('*.svg', '*.html', 'rig.js', '*.mjs'):
            self.assertFalse(list(layout.addon.rglob(extension)))
        self.assertTrue((layout.addon / 'schemas/gschemas.compiled').is_file())
        extra = layout.addon / 'character/assets/custom.png'
        extra.write_bytes(b'unowned')
        layout.apply('uninstall')
        self.assertEqual(extra.read_bytes(), b'unowned')
        self.assertFalse((layout.addon / 'character/assets/walk.png').exists())

    def test_character_file_collision_and_parent_symlink(self):
        layout = self.legacy()
        other = layout.addon / 'character/assets/focus.png'
        other.write_bytes(b'unowned')
        with self.assertRaises(ValueError):
            layout.apply('update')
        self.assertEqual(other.read_bytes(), b'unowned')
        other.unlink()
        other.parent.rmdir()
        other.parent.symlink_to(layout.app)
        with self.assertRaises(ValueError):
            layout.apply('update')
        self.commands.assert_not_called()
