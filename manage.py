"""Per-user packaging and read-only diagnostics. Never imported by the service."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
UNIT = 'where-was-i.service'
UUID = 'where-was-i@companion.local'
BUS = 'local.wherewasi.Companion'
TARGET = 'graphical-session.target'
# The original install.sh had no manifest. Accept exactly the audited release.
LEGACY = {
    'companion/__init__.py': '7e0b1c32e4bc6d70b801f9c3f9b1d986cfcbd0c9bd942791cd229890dc604a48',
    'companion/core.py': '4792a215b1da4fbe79eb86d87467ce34b87803e6b9602e87ece72bae63e56c69',
    'companion/demo.py': '8213816b93e8f91f73dc22c64cb6294e6412f4bb292ed2026e44bbee3557bb7d',
    'companion/service.py': '04064ed5b92cd7a348ba5f5839a40488f461a80a03c3266735cf95e609f2b7b9',
    'gnome/extension.js': 'd1acee9fba05bae17dda169d4f5d73b3dc096bf86c033d6a9892ee5a2544c3a2',
    'gnome/metadata.json': 'a6d3346607b61f86443a9f303f0ef5e289b8b83414a43985b1b5609adb0a5038',
    UNIT: '9e37692231d21dfa0418b54d7c6eb36e6b4e79b27ee960b7cb4afa6c7e444b9d',
}


POSES = ('focus', 'curious', 'welcome', 'sleep', 'think', 'pout', 'celebrate', 'walk')
SCHEMA = 'gnome/schemas/org.gnome.shell.extensions.where-was-i.gschema.xml'
COMPILED = 'gnome/schemas/gschemas.compiled'
MODULES = ('player', 'movement', 'sprites', 'interaction', 'bubble', 'character')
STRIPS = {f'gnome/character/assets/{name}.png':
          ROOT / 'assets/doodle/gnome/doodle/strips' / f'{name}.png' for name in POSES}
PHASE_TWO = (*LEGACY, 'gnome/stylesheet.css', SCHEMA, COMPILED,
           *(f'gnome/character/{name}.js' for name in MODULES), *STRIPS)


PRIVACY = 'gnome/schemas/org.gnome.shell.extensions.where-was-i.privacy.gschema.xml'
SERVICE_MODULES = ('accessibility', 'adapters', 'context', 'credentials', 'events', 'inference',
                   'providers', 'summaries', 'timeline', 'worker')
PHASE_THREE = (*PHASE_TWO, PRIVACY, 'gnome/observer.js', 'gnome/panel.js',
           *(f'companion/{name}.py' for name in SERVICE_MODULES))


V7 = (*PHASE_THREE, 'companion/configuration.py', 'companion/catalog.py',
           'companion/settings.py')


V9 = (*V7, 'companion/history.py',
           *(f'doodle_memory/{module}.py' for module in ('__init__', 'worker', 'store', 'tracker')))


V10 = (*V9, 'gnome/character/conversation.js')
V11 = (*V10, 'companion/sources.py', 'companion/activities.py')


V12 = (*V11, 'companion/hybrid.py', 'companion/hybrid_worker.py',
           *(f'doodle_hybrid/{module}.py' for module in ('__init__', 'engine', 'history')))


V14 = (*V12, 'companion/answers.py', 'doodle_hybrid/topics.py')
V15 = (*V14, 'companion/intelligence.py')
V21 = (*V15, 'companion/bge_worker.py', 'doodle_hybrid/discovery.py')
V25 = (*V21, 'companion/proactive.py')
V26 = (*V25, 'companion/reminder_preferences.py')
V28 = (*V26, 'companion/replies.py')
V33 = (*V28, 'companion/answer_policy.py', 'companion/conversation_state.py',
           'companion/answer_contracts.py')
RUNTIME = (*V33, 'companion/native.py')


def source_path(name):
    if name == UNIT:
        return ROOT / 'systemd' / UNIT
    return STRIPS.get(name, ROOT / name)


def restore_release(sources, delta_name):
    # Apply only verified line ranges to known runtime entries in memory.
    changes = json.loads((ROOT/'docs/reports'/delta_name).read_text())
    check(set(changes) <= set(sources), 'Unexpected rollback file.')
    for name, delta in changes.items():
        raw = sources[name]
        check(sha256(raw).hexdigest() == delta['from'], 'Modified rollback source: '+name)
        lines = raw.splitlines(keepends=True)
        for begin,end,text in reversed(delta['changes']):
            lines[begin:end] = [text.encode()]
        restored = b''.join(lines)
        check(sha256(restored).hexdigest() == delta['to'], 'Invalid rollback data: '+name)
        sources[name] = restored


def package(rollback=False, *, v24=False, v25=False, v26=False, v28=False, v29=False, v30=False, v31=False, v32=False, v33=False, v34=False):
    check(sum((rollback, v24, v25, v26, v28, v29, v30, v31, v32, v33, v34)) <= 1, 'Choose one rollback target.')
    def read(name):
        path = source_path(name)
        if not rollback:
            return path.read_bytes()
        # Only read blobs from the audited pre-Phase-6 commit. Never execute
        # an older install script against the newer ownership manifest.
        commit = '63304940020d246ab1851ee47ac5cf54f4635b80'
        return subprocess.check_output(['git', '--no-replace-objects', 'cat-file', 'blob',
                                        commit + ':' + str(path.relative_to(ROOT))],
                                       cwd=ROOT, timeout=10)
    sources = {name: read(name) for name in (V21 if rollback else RUNTIME) if name != COMPILED}
    if v24 or v25 or v26 or v28 or v29 or v30 or v31 or v32 or v33 or v34:
        restore_release(sources, '6.7.6-to-6.7.5.json')
    if v24 or v25 or v26 or v28 or v29 or v30 or v31 or v32 or v33:
        del sources['companion/native.py']
        restore_release(sources, '6.7.5-to-6.7.4.json')
    if v24 or v25 or v26 or v28 or v29 or v30 or v31 or v32:
        restore_release(sources, '6.7.4-to-6.7.3.json')
    if v24 or v25 or v26 or v28 or v29 or v30 or v31:
        restore_release(sources, '6.7.3-to-6.7.2.json')
    if v24 or v25 or v26 or v28 or v29 or v30:
        restore_release(sources, '6.7.2-to-6.7.1.json')
    if v24 or v25 or v26 or v28 or v29:
        restore_release(sources, '6.7.1-to-6.7.0.json')
    if v24 or v25 or v26 or v28:
        for mod in ('companion/answer_policy.py', 'companion/conversation_state.py',
                    'companion/answer_contracts.py'):
            del sources[mod]
        restore_release(sources, '6.7.0-to-6.6.1.json')
    if v24 or v25 or v26:
        del sources['companion/replies.py']
        restore_release(sources, '6.6.0-to-6.5.0.json')
    if v24 or v25:
        del sources['companion/reminder_preferences.py']
        restore_release(sources, '6.5.0-to-6.4.0.json')
    if v24:
        restore_release(sources, '6.4.0-to-6.0.2.json')
    for name in STRIPS:
        data = sources[name]
        check(data.startswith(b'\x89PNG\r\n\x1a\n') and
              data[16:26] == bytes.fromhex('00000400 00000300 08 06'),
              f'Expected a 1024 x 768 RGBA sprite sheet for {name}.')
    # Compile only our schema in isolation. Never touch system schemas or dconf.
    with tempfile.TemporaryDirectory() as temp:
        for schema in (SCHEMA, PRIVACY):
            (Path(temp) / Path(schema).name).write_bytes(sources[schema])
        subprocess.check_call(['glib-compile-schemas', '--strict', temp], timeout=15)
        sources[COMPILED] = (Path(temp) / 'gschemas.compiled').read_bytes()
    return sources


def check(condition, message):
    if not condition:
        raise ValueError(message)


def output(*args):
    try:
        return subprocess.check_output(args, text=True, timeout=5, stderr=subprocess.DEVNULL,
                                       env={**os.environ, 'LC_ALL': 'C'}).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def answer_selections():
    """Read the same installed GSettings schema and legacy fallback as Ask."""
    try:
        from companion import bge_worker, history
        prefs = history.preferences()
        if prefs is None or not prefs.props.settings_schema.has_key('hybrid-reasoning'):
            return None
        search = {'keywords': 'Keywords', 'minilm': 'MiniLM', 'bge': 'Local BGE Small English'}
        writer = {'off': 'Built-in', 'nvidia': 'NVIDIA', 'ollama': 'Ollama', 'openrouter': 'OpenRouter', 'custom': 'OpenAI-compatible', 'gemini': 'Google Gemini', 'claude': 'Anthropic Claude'}
        return search[bge_worker.backend(prefs)], writer[prefs.get_string('hybrid-reasoning')]
    except (ImportError, KeyError, ValueError):
        return None


def supported_shell(version):
    major = re.match(r'GNOME Shell (\d+)\b', version or '')
    versions = json.loads(source_path('gnome/metadata.json').read_text())['shell-version']
    return major is not None and major[1] in versions


def systemctl(*args):
    subprocess.run(['systemctl', '--user', *args], check=True, timeout=30)


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.close()
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


class Installation:
    def __init__(self, home, data, config):
        check(all(p.is_absolute() for p in (home, data, config)), 'Expected absolute XDG paths.')
        self.app = home / '.local/share/where-was-i-starter'
        self.addon = data / 'gnome-shell/extensions' / UUID
        self.unit = config / 'systemd/user' / UNIT
        self.manifest = self.app / 'installed.json'
        self.old = self.unit.parent / 'default.target.wants' / UNIT
        self.link = self.unit.parent / (TARGET + '.wants') / UNIT
        self.files = {name: self.app / name if name.startswith(('companion/', 'doodle_memory/', 'doodle_hybrid/'))
                      else self.addon / name.removeprefix('gnome/') if name.startswith('gnome/')
                      else self.unit for name in RUNTIME}
        self.directories = (self.addon / 'character/assets', self.addon / 'character',
                            self.addon / 'schemas', self.addon, self.app / 'companion', self.app / 'doodle_memory', self.app / 'doodle_hybrid', self.app)

    def validate(self, fresh=False):
        for directory in (self.unit.parent, self.old.parent, self.link.parent,
                          *reversed(self.directories)):
            check(not directory.is_symlink(), f'Refusing symlink at {directory.name}')
            if directory.exists():
                check(directory.is_dir() and directory.stat().st_uid == os.getuid(),
                      f'Unexpected directory owner or type at {directory.name}')
        for link in (self.old, self.link):
            if os.path.lexists(link):
                check(not fresh and link.is_symlink() and os.path.abspath(link.parent / os.readlink(link)) == str(self.unit),
                      f'Unrecognized link under {link.parent.name}')
        if fresh:
            for path in (self.app, self.addon, self.unit):
                check(not os.path.lexists(path), f'Existing {path.name}. Use bash update.sh.')
            return {}
        hashes = LEGACY
        if os.path.lexists(self.manifest):
            check(self.manifest.is_file() and not self.manifest.is_symlink()
                  and self.manifest.stat().st_uid == os.getuid(), 'Unsafe installation manifest.')
            hashes = json.loads(self.manifest.read_text())
            check(isinstance(hashes, dict) and hashes.keys() in (LEGACY.keys(), set(PHASE_TWO), set(PHASE_THREE), set(V7), set(V9), set(V10), set(V11), set(V12), set(V14), set(V15), set(V21), set(V25), set(V26), set(V28), set(V33), self.files.keys()),
                  'Unexpected installation manifest.')
        for name in hashes:
            path = self.files[name]
            check(path.is_file() and not path.is_symlink() and path.stat().st_uid == os.getuid()
                  and sha256(path.read_bytes()).hexdigest() == hashes[name],
                  f'Missing, modified or unrecognized installed file {name}. Refusing changes.')

        return hashes

    def apply(self, action):
        fresh = action == 'install'
        installed = self.validate(fresh)
        links = {p: os.readlink(p) for p in (self.old, self.link) if p.is_symlink()}
        if action == 'uninstall':
            enabled = output('gnome-extensions', 'list', '--enabled')
            check(enabled is not None, 'Cannot verify the Shell extension state.')
            if UUID in enabled.splitlines():
                subprocess.run(['gnome-extensions', 'disable', UUID], check=True, timeout=15)
            systemctl('stop', UNIT)
            for path in links:
                path.unlink()
            for name in installed:
                self.files[name].unlink()
            self.manifest.unlink(missing_ok=True)
            self.remove_empty()
            systemctl('daemon-reload')
            print('Saved history is separate. Erase it before uninstall or remove only the private doodle/history folder under XDG_DATA_HOME. See README for optional timer cleanup.')
            print('Removed owned files. Sign out and back in to refresh GNOME Shell.')
            return

        for name in self.files.keys() - installed.keys():
            check(not os.path.lexists(self.files[name]), f'Unowned file at {name}. Refusing changes.')
        rollback = action == 'rollback-v21'
        if action.startswith('rollback-'):
            check(set(installed) == set(RUNTIME), 'Expected the complete Phase 6 installation.')
        sources = package(rollback, v24=action == 'rollback-v24', v25=action == 'rollback-v25',
                          v26=action == 'rollback-v26', v28=action == 'rollback-v28', v29=action == 'rollback-v29',
                          v30=action == 'rollback-v30', v31=action == 'rollback-v31', v32=action == 'rollback-v32',
                          v33=action == 'rollback-v33', v34=action == 'rollback-v34')
        check(json.loads(sources['gnome/metadata.json'])['uuid'] == UUID and
              f'WantedBy={TARGET}' in sources[UNIT].decode().splitlines() and
              f'BusName={BUS}' in sources[UNIT].decode().splitlines(), 'Inconsistent package.')
        for name, data in sources.items():
            if name.endswith('.py'):
                compile(data, name, 'exec')
        new = {self.files[name]: data for name, data in sources.items()}
        # Migrate only the exact optional standalone unit. Never enable a timer here.
        cleaner = self.unit.parent / 'doodle-history-clean.service'
        if os.path.lexists(cleaner):
            check(cleaner.is_file() and not cleaner.is_symlink() and cleaner.stat().st_uid == os.getuid(),
                  'Unsafe optional history unit.')
            integrated = (ROOT / 'systemd' / cleaner.name).read_bytes()
            legacy = (ROOT / 'systemd/legacy' / cleaner.name).read_bytes()
            check(cleaner.read_bytes() in (legacy, integrated),
                  'Unrecognized optional cleaner. Review it before updating history.')
            new[cleaner] = integrated
        new[self.manifest] = json.dumps({k: sha256(v).hexdigest() for k, v in sources.items()},
                                        sort_keys=True, indent=2).encode()
        if action.startswith('rollback-'):
            # validate() already checked ownership, digest and symlink status.
            for name in set(installed) - set(sources):
                new[self.files[name]] = None
        previous = {path: path.read_bytes() for path in new if path.exists()}
        changed = []
        try:
            for path, data in new.items():
                if previous.get(path) != data:
                    if data is None:
                        path.unlink()
                    else:
                        atomic_write(path, data)
                    changed.append(path)
            # Only touch the two exact enablement links. Preserve a disabled service.
            if (fresh or links) and self.link not in links:
                self.link.parent.mkdir(parents=True, exist_ok=True)
                self.link.symlink_to(self.unit)
            if self.old in links:
                self.old.unlink()
            systemctl('daemon-reload')
            systemctl('start' if fresh else 'try-restart', UNIT)
        except (Exception, KeyboardInterrupt):
            print('Update interrupted. Restoring files and links. Run bash doctor.sh.', file=sys.stderr)
            for path in reversed(changed):
                if path in previous:
                    atomic_write(path, previous[path])
                else:
                    path.unlink(missing_ok=True)
            if self.link not in links and self.link.is_symlink() and self.link.resolve() == self.unit.resolve():
                self.link.unlink()
            if self.old in links and not os.path.lexists(self.old):
                self.old.symlink_to(links[self.old])
            if fresh:
                self.remove_empty()
            systemctl('daemon-reload')
            raise
        print('Files installed. Sign out and back in to load the new Shell code.')
        if fresh:
            print(f'Then run gnome-extensions enable {UUID}')
        elif not links:
            print('The service was disabled and remains disabled.')

    def remove_empty(self):
        for directory in self.directories:
            try:
                directory.rmdir()
            except OSError:
                pass  # Never remove unrelated files.

    def doctor(self):
        problems = []

        def report(name, value, ok):
            print(f'{"OK" if ok else "CHECK"}  {name}  {value}')
            if not ok:
                problems.append(name)

        shell = output('gnome-shell', '--version')
        report('Shell', shell or 'unknown', supported_shell(shell))
        session = os.getenv('XDG_SESSION_TYPE', 'unknown')
        desktop = os.getenv('XDG_CURRENT_DESKTOP', 'unknown')
        report('Session', f'{desktop} / {session}', session == 'wayland' and 'GNOME' in desktop)
        gi = output('/usr/bin/python3', '-Bs', '-c', 'from gi.repository import Gio, GLib')
        report('Python Gio + GLib', 'available' if gi == '' else 'missing', gi == '')
        for namespace, version, package in [('Atspi', '2.0', 'gir1.2-atspi-2.0'),
                                            ('Secret', '1', 'gir1.2-secret-1'),
                                            ('Gtk', '4.0', 'gir1.2-gtk-4.0'),
                                            ('Adw', '1', 'gir1.2-adw-1')]:
            probe = output('/usr/bin/python3', '-Bs', '-c',
                           f'import gi; gi.require_version("{namespace}", "{version}"); '
                           f'from gi.repository import {namespace}')
            result = 'bindings available' if probe == '' else f'unavailable (Ubuntu package {package})'
            print(f'INFO  Optional {namespace}  {result}')
        compiler = output('glib-compile-schemas', '--version')
        report('Schema compiler', compiler or 'missing', compiler is not None)
        report('Extension files', self.addon.name, (self.addon / 'extension.js').is_file())
        enabled = output('gnome-extensions', 'list', '--enabled')
        active = output('gnome-extensions', 'list', '--active')
        for key, result in [('enabled', enabled), ('active', active)]:
            found = UUID in (result or '').splitlines()
            report('Extension ' + key, 'unknown' if result is None else str(found), found)
        for unit in (TARGET, UNIT):
            state = output('systemctl', '--user', 'show', '-p', 'ActiveState', '--value', unit)
            report(unit, state or 'unknown', state == 'active')
        installed = output('systemctl', '--user', 'is-enabled', UNIT)
        report('Service enablement', installed or 'disabled or unknown', installed == 'enabled')
        owner = output('busctl', '--user', '--auto-start=no', 'call', 'org.freedesktop.DBus',
                       '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'NameHasOwner', 's', BUS)
        report('Session bus', 'reachable' if owner else 'unavailable', owner is not None)
        report('Companion bus name', 'owned' if owner == 'b true' else 'absent or unknown', owner == 'b true')
        if output('/usr/bin/busctl', '--user', '--auto-start=no', 'call', 'org.gnome.ScreenSaver',
                  '/org/gnome/ScreenSaver', 'org.gnome.ScreenSaver', 'GetActive') == 'b true':
            print('INFO  GNOME screen lock active. Unlock and recheck before troubleshooting the extension.')
        if not any(os.path.lexists(p) for p in (self.app, self.addon, self.unit, self.old, self.link)):
            report('Installation', 'Not installed. Run bash install.sh.', False)
            return 1
        try:
            installed_files = self.validate()
            target = self.link.is_symlink()
            legacy = self.old.is_symlink()
            report('Graphical login link', f'graphical={target} legacy={legacy}', target and not legacy)
            different = [name for name, path in self.files.items()
                         if name not in installed_files or
                         (name != COMPILED and path.read_bytes() != source_path(name).read_bytes())]
            report('Source comparison', ', '.join(different) or 'matches', not different)
            selections = answer_selections()
            if selections:
                print(f'INFO  Ask Doodle  Search selected · {selections[0]}  Writer selected · {selections[1]}')
                print('INFO  Selections only. No model, keyring or provider test performed.')
            else:
                print('INFO  Ask Doodle selections unavailable with this installation.')
        except (ValueError, OSError) as exc:
            report('Installation', str(exc), False)
        return int(bool(problems))


def main(action):
    home = Path.home()
    layout = Installation(home, Path(os.getenv('XDG_DATA_HOME') or home / '.local/share'),
                          Path(os.getenv('XDG_CONFIG_HOME') or home / '.config'))
    if action == 'doctor':
        return layout.doctor()
    check(action in ('install', 'update', 'uninstall', 'rollback-v21', 'rollback-v24',
                     'rollback-v25', 'rollback-v26', 'rollback-v28', 'rollback-v29', 'rollback-v30', 'rollback-v31', 'rollback-v32', 'rollback-v33', 'rollback-v34'), 'Unknown operation.')
    check(os.geteuid() != 0, 'Run as the desktop user without sudo.')
    os.umask(0o077)
    if action != 'uninstall':
        check(supported_shell(output('gnome-shell', '--version')) and
              os.getenv('XDG_SESSION_TYPE') == 'wayland', 'Requires GNOME Shell 46 or 50 on Wayland.')
        check(output('/usr/bin/python3', '-Bs', '-c', 'from gi.repository import Gio, GLib') == '',
              'Missing system Python Gio or GLib.')
        systemctl('is-active', '--quiet', TARGET)
    layout.apply(action)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1]))
    except (OSError, ValueError, KeyError, SyntaxError, subprocess.SubprocessError) as error:
        sys.exit(f'{error}\nSee README.md for recovery. Run bash doctor.sh.')
