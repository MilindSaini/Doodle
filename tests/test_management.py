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
        self.assertEqual(layout.unit.read_bytes(), manage.source_path(manage.UNIT).read_bytes())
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

    def test_doctor_reports_effective_search_and_writer_without_inference(self):
        from gi.repository import Gio
        self.layout.apply('install')
        schema_dir = self.layout.addon / 'schemas'
        source = Gio.SettingsSchemaSource.new_from_directory(str(schema_dir), None, False)
        schema = source.lookup('org.gnome.shell.extensions.where-was-i.privacy', False)
        prefs = Gio.Settings.new_full(schema, Gio.memory_settings_backend_new(), None)
        with (patch('companion.history.preferences', return_value=prefs),
              patch('companion.bge_worker.score', side_effect=AssertionError),
              patch('companion.credentials.lookup', side_effect=AssertionError),
              patch('companion.inference.request', side_effect=AssertionError)):
            self.assertEqual(manage.answer_selections(), ('Keywords', 'Built-in'))
            prefs.set_boolean('hybrid-minilm', True)
            self.assertEqual(manage.answer_selections(), ('MiniLM', 'Built-in'))
            prefs.set_string('hybrid-backend', 'bge')
            prefs.set_string('hybrid-reasoning', 'nvidia')
            self.assertEqual(manage.answer_selections(), ('Local BGE Small English', 'NVIDIA'))
            with patch('manage.output', return_value='b true'), redirect_stdout(io.StringIO()) as log:
                self.layout.doctor()
            self.assertIn('Local BGE Small English', log.getvalue())
            self.assertIn('NVIDIA', log.getvalue())
            self.assertIn('screen lock', log.getvalue())

    def test_unit_contract_and_order(self):
        unit = manage.source_path(manage.UNIT).read_text().splitlines()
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

    def test_phase_two_manifest_upgrade(self):
        layout = self.layout
        layout.apply('install')
        manifest = layout.validate()
        for name in set(manifest) - set(manage.PHASE_TWO):
            layout.files[name].unlink()
            del manifest[name]
        layout.manifest.write_text(json.dumps(manifest))
        layout.apply('update')
        self.assertEqual(set(layout.validate()), set(manage.RUNTIME))
        self.assertTrue((layout.addon/'panel.js').is_file())
        self.assertTrue((layout.app/'companion/accessibility.py').is_file())
        self.assertFalse((layout.app/'scenario.json').exists())

    def test_packaged_imports(self):
        import ast
        import re
        from pathlib import PurePosixPath
        files = manage.package()
        for name, raw in files.items():
            if name.endswith('.js'):
                for relative in re.findall(r"from './([^']+)'", raw.decode()):
                    self.assertIn(str(PurePosixPath(name).parent / relative), files)
            if name.endswith('.py'):
                for node in ast.walk(ast.parse(raw)):
                    if isinstance(node, ast.ImportFrom) and node.level:
                        modules = [node.module] if node.module else [a.name for a in node.names]
                        for dependency in modules:
                            self.assertIn(name.split('/')[0] + '/' + dependency + '.py', files)
        self.assertEqual(len(manage.V21), 58)
        self.assertEqual(set(manage.V25)-set(manage.V21), {'companion/proactive.py'})
        self.assertEqual(set(manage.V26)-set(manage.V25), {'companion/reminder_preferences.py'})
        self.assertEqual(set(files)-set(manage.V26), {
            'companion/replies.py', 'companion/answer_policy.py',
            'companion/conversation_state.py', 'companion/answer_contracts.py', 'companion/native.py',
        })
        self.assertEqual(len(files), 65)

    def test_reverse_v21_preserves_extras(self):
        layout = self.layout
        layout.apply('install')
        extra = layout.app / 'unrelated'
        extra.write_text('keep')
        sources = {k:v for k,v in manage.package().items() if k in manage.V21}
        with patch('manage.package',return_value=sources):
            layout.apply('rollback-v21')
        self.assertEqual(set(layout.validate()), set(manage.V21))
        self.assertFalse(layout.files['companion/proactive.py'].exists())
        self.assertEqual(extra.read_text(),'keep')

    def test_A26_upgrade_and_reverse_v24(self):
        layout = self.layout
        prior = manage.package(v24=True)
        self.assertEqual(json.loads(prior['gnome/metadata.json'])['version'],24)
        self.assertNotIn(b'away-assistance',prior[manage.PRIVACY])
        with patch('manage.package',return_value=prior):
            layout.apply('install')
        extra = layout.app/'unowned'
        extra.write_text('sentinel')
        layout.apply('update')
        self.assertEqual(json.loads(layout.files['gnome/metadata.json'].read_bytes())['version'],35)
        layout.apply('rollback-v24')
        self.assertEqual(set(layout.validate()),set(prior))
        for name,raw in prior.items():
            self.assertEqual(layout.files[name].read_bytes(),raw)
        self.assertEqual(extra.read_text(),'sentinel')

    def test_upgrade_and_rollback_v25(self):
        layout = self.layout
        prior = manage.package(v25=True)
        self.assertEqual(json.loads(prior['gnome/metadata.json'])['version'], 25)
        self.assertEqual(set(prior), set(manage.V25))
        self.assertNotIn(b'reminder-preferences', prior[manage.PRIVACY])
        with patch('manage.package', return_value=prior):
            layout.apply('install')
        sentinel = layout.app/'unowned'
        sentinel.write_text('keep')
        layout.apply('update')
        self.assertEqual(set(layout.validate()), set(manage.RUNTIME))
        self.assertIn(b'reminder-preferences', layout.files[manage.PRIVACY].read_bytes())
        layout.apply('rollback-v25')
        self.assertFalse(layout.files['companion/reminder_preferences.py'].exists())
        self.assertFalse(layout.files['companion/replies.py'].exists())
        self.assertEqual(set(layout.validate()), set(prior))
        for name, raw in prior.items():
            self.assertEqual(layout.files[name].read_bytes(), raw)
        self.assertEqual(sentinel.read_text(), 'keep')

    def test_upgrade_and_rollback_v26(self):
        layout = self.layout
        prior = manage.package(v26=True)
        self.assertEqual(json.loads(prior['gnome/metadata.json'])['version'], 26)
        self.assertEqual(set(prior), set(manage.V26))
        with patch('manage.package', return_value=prior):
            layout.apply('install')
        sentinel = layout.app/'unowned'
        sentinel.write_text('keep')
        layout.apply('update')
        self.assertEqual(set(layout.validate()), set(manage.RUNTIME))
        self.assertTrue(layout.files['companion/replies.py'].exists())
        layout.apply('rollback-v26')
        self.assertFalse(layout.files['companion/replies.py'].exists())
        self.assertEqual(set(layout.validate()), set(prior))
        for name, raw in prior.items():
            self.assertEqual(layout.files[name].read_bytes(), raw)
        self.assertEqual(sentinel.read_text(), 'keep')

    def test_upgrade_and_rollback_v34(self):
        prior = manage.package(v34=True)
        self.assertEqual(json.loads(prior['gnome/metadata.json'])['version'], 34)
        with patch('manage.package', return_value=prior):
            self.layout.apply('install')
        self.layout.apply('update')
        self.assertEqual(json.loads(self.layout.files['gnome/metadata.json'].read_bytes())['version'], 35)
        self.layout.apply('rollback-v34')
        self.assertEqual(set(self.layout.validate()), set(prior))
        for key, data in prior.items():
            self.assertEqual(self.layout.files[key].read_bytes(), data, key)

    def test_upgrade_and_rollback_v33(self):
        prior = manage.package(v33=True)
        self.assertEqual(json.loads(prior['gnome/metadata.json'])['version'], 33)
        with patch('manage.package', return_value=prior):
            self.layout.apply('install')
        self.layout.apply('update')
        self.assertEqual(json.loads(self.layout.files['gnome/metadata.json'].read_bytes())['version'], 35)
        self.layout.apply('rollback-v33')
        self.assertEqual(set(self.layout.validate()), set(prior))
        for key, data in prior.items():
            self.assertEqual(self.layout.files[key].read_bytes(), data, key)

    def test_upgrade_and_rollback_v32(self):
        prior = manage.package(v32=True)
        self.assertEqual(json.loads(prior['gnome/metadata.json'])['version'], 32)
        with patch('manage.package', return_value=prior):
            self.layout.apply('install')
        self.layout.apply('update')
        self.assertEqual(json.loads(self.layout.files['gnome/metadata.json'].read_bytes())['version'], 35)
        self.layout.apply('rollback-v32')
        self.assertEqual(set(self.layout.validate()), set(prior))
        for key, data in prior.items():
            self.assertEqual(self.layout.files[key].read_bytes(), data, key)

    def test_upgrade_and_rollback_v31(self):
        prior = manage.package(v31=True)
        self.assertEqual(json.loads(prior['gnome/metadata.json'])['version'], 31)
        with patch('manage.package', return_value=prior):
            self.layout.apply('install')
        self.layout.apply('update')
        self.assertEqual(json.loads(self.layout.files['gnome/metadata.json'].read_bytes())['version'], 35)
        self.layout.apply('rollback-v31')
        self.assertEqual(set(self.layout.validate()), set(prior))
        for key, data in prior.items():
            self.assertEqual(self.layout.files[key].read_bytes(), data, key)

    def test_rollback_v30_includes_credential_repair(self):
        prior = manage.package(v30=True)
        self.assertEqual(json.loads(prior['gnome/metadata.json'])['version'], 30)
        self.assertIn(b'service.lookup_sync', prior['companion/credentials.py'])
        with patch('manage.package', return_value=prior):
            self.layout.apply('install')
        self.layout.apply('update')
        self.assertEqual(set(self.layout.validate()), set(prior) | {"companion/native.py"})
        self.layout.apply('rollback-v30')
        self.assertEqual(set(self.layout.validate()), set(prior))
        for key, data in prior.items():
            self.assertEqual(self.layout.files[key].read_bytes(), data, key)

    def test_F07_upgrade_and_rollback_v29(self):
        from companion import configuration as cfg
        from gi.repository import Gio
        import os
        layout = self.layout
        old = manage.package(v29=True)
        self.assertEqual(json.loads(old['gnome/metadata.json'])['version'], 29)
        with patch('manage.package',return_value=old):
            layout.apply('install')
        with patch.dict(os.environ,XDG_CONFIG_HOME=str(layout.app.parent / 'config')):
            profile = cfg.defaults()
            profile['profiles']['ollama'] = cfg.profile('ollama','fake:1b')
            profile['profiles']['nvidia'] = cfg.profile('nvidia','fake/demo')
            profile['default_provider'] = 'ollama'
            cfg.save(profile)
            from subprocess import Popen
            root = layout.app.parent/'doodle'/'history'
            def storage(command):
                # Import the installed code in a separate interpreter at each step.
                with Popen(['/usr/bin/python3','-BsE','-c',
                            'from doodle_memory.store import History; import time,sys; '
                            'from pathlib import Path; h=History(Path(sys.argv[1])); '
                            'now=time.time(); '+command+'; h.close()',str(root)],cwd=layout.app) as proc:
                    self.assertEqual(proc.wait(5),0)
            storage("h.save_goals(goals={'a':dict(id='a',name='Fictional',state='paused',saved=now,"
                    "note='Original',note_saved=now,selected=now,day='2026-12-25',session='s')},links={})")
            backend = Gio.memory_settings_backend_new()
            def privacy():
                source = Gio.SettingsSchemaSource.new_from_directory(str(layout.addon/'schemas'),None,False)
                return Gio.Settings.new_full(source.lookup('org.gnome.shell.extensions.where-was-i.privacy',False),backend,None)
            prior = privacy()
            prior.set_string('hybrid-reasoning','nvidia')
            prior.set_boolean('history',True)
            layout.apply('update')
            upgraded = privacy()
            self.assertEqual(upgraded.get_string('hybrid-reasoning'),'nvidia')
            self.assertTrue(upgraded.get_boolean('history'))
            for key in ('general-cloud-text','share-notes-cloud','ollama-auto-local','hybrid-sharing'):
                self.assertFalse(upgraded.get_boolean(key))
            storage("g,_,_=h.load_goals(); assert g['a']['note']=='Original'; "
                    "g['b']=dict(g['a'],id='b',note='Added'); h.save_goals(goals=g,links={})")
            layout.apply('rollback-v29')
            self.assertEqual(cfg.load(), profile)
            storage("g,_,_=h.load_goals(); assert {k:v['note'] for k,v in g.items()}=={'a':'Original','b':'Added'}")
            self.assertEqual(set(layout.validate()),set(old))
            for key, value in old.items():
                self.assertEqual(layout.files[key].read_bytes(), value, key)

    def test_upgrade_and_rollback_v28(self):
        layout = self.layout
        prior = manage.package(v28=True)
        self.assertEqual(json.loads(prior['gnome/metadata.json'])['version'], 28)
        self.assertEqual(set(prior), set(manage.V28))
        with patch('manage.package', return_value=prior):
            layout.apply('install')
        sentinel = layout.app/'unowned'
        sentinel.write_text('keep')
        layout.apply('update')
        self.assertEqual(set(layout.validate()), set(manage.RUNTIME))
        self.assertEqual(json.loads((layout.addon/'metadata.json').read_text())['version'], 35)
        for mod in ('companion/answer_policy.py', 'companion/conversation_state.py', 'companion/answer_contracts.py'):
            self.assertTrue(layout.files[mod].exists())
        layout.apply('rollback-v28')
        for mod in ('companion/answer_policy.py', 'companion/conversation_state.py', 'companion/answer_contracts.py'):
            self.assertFalse(layout.files[mod].exists())
        self.assertEqual(set(layout.validate()), set(prior))
        for name, raw in prior.items():
            self.assertEqual(layout.files[name].read_bytes(), raw)
        self.assertEqual(sentinel.read_text(), 'keep')

    def test_upgrade_v21(self):
        layout = self.layout
        layout.apply('install')
        manifest = layout.validate()
        for name in set(manifest) - set(manage.V21):
            layout.files[name].unlink()
            del manifest[name]
        layout.manifest.write_text(json.dumps(manifest))
        self.assertEqual(set(layout.validate()),set(manage.V21))
        layout.apply('update')
        self.assertEqual(set(layout.validate()),set(manage.RUNTIME))

    def test_upgrade_version_fifteen(self):
        layout = self.layout
        layout.apply('install')
        manifest = layout.validate()
        for name in set(manifest) - set(manage.V15):
            layout.files[name].unlink()
            del manifest[name]
        self.assertEqual(len(manifest), 56)
        layout.manifest.write_text(json.dumps(manifest))
        layout.apply('update')
        self.assertEqual(set(layout.validate()), set(manage.RUNTIME))

    def test_upgrade_version_fourteen(self):
        layout = self.layout
        layout.apply('install')
        manifest = layout.validate()
        for extra in set(manifest) - set(manage.V14):
            layout.files[extra].unlink()
            del manifest[extra]
        self.assertEqual(len(manifest), 55)
        layout.manifest.write_text(json.dumps(manifest))
        layout.apply('update')
        self.assertEqual(set(layout.validate()),set(manage.RUNTIME))

    def test_upgrade_version_twelve(self):
        layout = self.layout
        layout.apply('install')
        manifest = layout.validate()
        for extra in set(manifest) - set(manage.V12):
            layout.files[extra].unlink()
            del manifest[extra]
        self.assertEqual(len(manifest), 53)
        layout.manifest.write_text(json.dumps(manifest))
        layout.apply('update')
        self.assertEqual(set(layout.validate()),set(manage.RUNTIME))

    def test_upgrade_version_eleven(self):
        layout = self.layout
        layout.apply('install')
        manifest = layout.validate()
        for extra in set(manifest) - set(manage.V11):
            layout.files[extra].unlink()
            del manifest[extra]
        self.assertEqual(len(manifest), 48)
        layout.manifest.write_text(json.dumps(manifest))
        layout.apply('update')
        self.assertTrue((layout.app / 'doodle_hybrid/engine.py').is_file())
        self.assertEqual(set(layout.validate()), set(manage.RUNTIME))

    def test_upgrade_conversation_manifest(self):
        layout = self.layout
        layout.apply('install')
        manifest = layout.validate()
        for extra in set(manifest) - set(manage.V10):
            layout.files[extra].unlink()
            del manifest[extra]
        self.assertEqual(len(manifest), 46)
        layout.manifest.write_text(json.dumps(manifest))
        layout.apply('update')
        self.assertEqual(set(layout.validate()), set(manage.RUNTIME))

    def test_upgrade_pre_conversation_manifest(self):
        layout = self.layout
        layout.apply('install')
        manifest = layout.validate()
        name = 'gnome/character/conversation.js'
        for extra in set(manifest) - set(manage.V9):
            layout.files[extra].unlink()
            del manifest[extra]
        self.assertEqual(set(manifest), set(manage.V9))
        layout.manifest.write_text(json.dumps(manifest))
        layout.apply('update')
        self.assertEqual(layout.files[name].read_bytes(), manage.package()[name])

    def test_phase_three_manifest_upgrade(self):
        layout = self.layout
        layout.apply('install')
        manifest = layout.validate()
        self.assertEqual(len(manage.PHASE_THREE), 37)
        for name in set(manifest) - set(manage.PHASE_THREE):
            layout.files[name].unlink()
            del manifest[name]
        layout.manifest.write_text(json.dumps(manifest))
        layout.apply('update')
        self.assertEqual(set(layout.validate()), set(manage.RUNTIME))
        self.assertTrue((layout.app/'companion/settings.py').is_file())
        layout.apply('uninstall')
        self.assertFalse(layout.app.exists())

    def test_migrate_only_existing_kit_timer_service(self):
        cleaner = self.layout.unit.parent / 'doodle-history-clean.service'
        cleaner.parent.mkdir(parents=True, exist_ok=True)
        cleaner.write_bytes((manage.ROOT/'systemd/legacy'/cleaner.name).read_bytes())
        self.layout.apply('install')
        self.assertIn('where-was-i-starter',cleaner.read_text())
        self.assertIn('companion.history --purge',cleaner.read_text())
        self.assertFalse(cleaner.with_suffix('.timer').exists())

    def test_v7_staged_service_import(self):
        from subprocess import Popen, PIPE
        self.layout.apply('install')
        installed = self.layout.validate()
        for name in set(installed) - set(manage.V7):
            self.layout.files[name].unlink()
            del installed[name]
        self.layout.manifest.write_text(json.dumps(installed))
        self.layout.apply('update')
        with Popen(['/usr/bin/python3','-BsE','-c',
                    'import companion.service,doodle_memory;print(doodle_memory.__file__)'],
                   cwd=self.layout.app, stdout=PIPE, text=True) as proc:
            self.assertEqual(Path(proc.communicate(timeout=5)[0].strip()),
                             self.layout.app/'doodle_memory/__init__.py')
            self.assertEqual(proc.returncode, 0)
