"""Run the packaged extension, service and GTK checks on a disposable Wayland desktop."""
from contextlib import contextmanager
import errno
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import manage


def stage(root):
    layout = manage.Installation(root, root / 'data', root / 'config')
    for name, data in manage.package().items():
        if name != manage.UNIT:
            manage.atomic_write(layout.files[name], data)
    # Only the disposable copy loads the test driver.
    # The real worker, validation, D-Bus and renderer run unmodified. Replace
    # the HTTP boundary only inside this disposable package.
    adapter = layout.files['companion/inference.py']
    with adapter.open('a') as staged:
        staged.write((manage.ROOT / 'tests/shell_transport.py').read_text())
    entry = layout.addon / 'extension.js'
    entry.rename(layout.addon / 'production.js')
    entry.write_bytes((manage.ROOT / 'tests/shell_smoke.js').read_bytes())
    manage.atomic_write(root / 'data/applications/local.doodle.Fixture.desktop',
                        b'[Desktop Entry]\nType=Application\nName=Doodle Fixture\n'
                        b'Exec=/usr/bin/python3\nCategories=TextEditor;Utility;\n')


def run():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        stage(root)
        (root / 'run').mkdir(mode=0o700)
        env = dict(PATH='/usr/bin:/bin', LANG='C.UTF-8', HOME=directory,
                   XDG_CONFIG_HOME=str(root / 'config'), XDG_DATA_HOME=str(root / 'data'),
                   XDG_STATE_HOME=str(root / 'state'), XDG_CACHE_HOME=str(root / 'cache'),
                   XDG_RUNTIME_DIR=str(root / 'run'), XDG_SESSION_TYPE='wayland',
                   GSETTINGS_BACKEND='keyfile', WAYLAND_DISPLAY='wayland-0',
                   GDK_BACKEND='wayland', GTK_A11Y='none', GSK_RENDERER='cairo',
                   LIBGL_ALWAYS_SOFTWARE='1', DOODLE_TEST_DISPLAY='1',
                   DOODLE_TEST_ROOT=str(manage.ROOT))
        subprocess.run(['gsettings', 'set', 'org.gnome.shell', 'enabled-extensions',
                        str([manage.UUID])], env=env, check=True)
        command = ['dbus-run-session', '--', sys.executable, '-B', '-m', 'tests.shell_smoke', 'desktop']
        with (root / 'session.log').open('w+') as log:
            result = subprocess.run(command, env=env, stdout=log, stderr=log, timeout=60)
            # The private document portal may still be unmounting after the bus exits.
            # Wait for its own cleanup before TemporaryDirectory walks the profile.
            portal = root / 'run/doc'
            for _ in range(50):
                try:
                    if portal.stat().st_dev == root.stat().st_dev:
                        break
                except FileNotFoundError:
                    break
                except OSError as error:
                    if error.errno not in (errno.ENOTCONN, errno.ECONNABORTED):
                        raise
                time.sleep(.05)
            if (root/'resources').exists():
                print((root/'resources').read_text().strip())
            if result.returncode:
                log.seek(0)
                raise SystemExit(log.read()[-6000:])
    print('PASS  Headless GNOME input after lost release, drag, click, check-in, goals, observation, marking, pause and GTK settings')


@contextmanager
def running(command, **kwargs):
    with subprocess.Popen(command, **kwargs) as child:
        try:
            yield child
        finally:
            child.terminate()


def desktop():
    root = Path.home()
    from companion import configuration as cfg
    config = cfg.defaults()
    config['profiles']['ollama'] = cfg.profile('ollama','fixture:1b')
    assert cfg.path().is_relative_to(root / 'config') and (root / 'run').is_dir()
    cfg.save(config)
    service = [sys.executable, '-Bs', '-m', 'companion.service']
    shell = ['gnome-shell', '--headless', '--wayland', '--no-x11', '--virtual-monitor', '1280x800']
    with (running(service, cwd=root / '.local/share/where-was-i-starter') as worker,
          running(shell) as compositor):
        for _ in range(300):
            if (root / 'passed').exists():
                break
            if (root / 'failed').exists():
                raise SystemExit('Doodle extension check failed')
            if compositor.poll() is not None or worker.poll() is not None:
                raise SystemExit('Test desktop or service exited early')
            time.sleep(0.1)
        else:
            raise SystemExit('Timed out waiting for the Doodle extension')
        # Only the two disposable child processes. Includes compositor and software rendering.
        snapshots = []
        for name, child in [('GNOME Shell',compositor),('Service',worker)]:
            proc = Path('/proc', str(child.pid))
            if (proc/'status').is_file():
                status = (proc/'status').read_text().splitlines()
                rss, peak = (int(next(line.split()[1] for line in status if line.startswith(key)))
                             for key in ('VmRSS:', 'VmHWM:'))
                cpu = sum(map(int,(proc/'stat').read_text().rsplit(')',1)[1].split()[11:13]))
                snapshots.append(f'{name} RSS {rss/1024:.2f} MiB, peak {peak/1024:.2f} MiB, '
                                 f'{cpu/os.sysconf("SC_CLK_TCK"):.2f} s CPU since launch')
        (root/'resources').write_text('\n'.join(snapshots))
        env = dict(os.environ, GSETTINGS_BACKEND='memory',
                   DBUS_SESSION_BUS_ADDRESS='unix:path=/dev/null')
        subprocess.run([sys.executable, '-B', '-m', 'tests.settings_smoke'],
                       env=env, check=True, timeout=15)


def editor():
    import gi
    gi.require_version('Gtk', '4.0')
    from gi.repository import Gtk, GLib

    def activate(app):
        window = Gtk.ApplicationWindow(application=app, title='Synthetic document')
        window.present()
        def update():
            flag = Path.home() / 'fixture-title'
            if flag.exists():
                window.set_title(flag.read_text())
            return True
        GLib.timeout_add(100, update)

    app = Gtk.Application(application_id='local.doodle.Fixture')
    app.connect('activate', activate)
    app.run([])


if __name__ == '__main__':
    if len(sys.argv) == 1:
        run()
    elif os.getenv('DOODLE_TEST_DISPLAY') != '1':
        raise SystemExit('Use bash test.sh --shell')
    elif sys.argv[1] == 'desktop':
        desktop()
    elif sys.argv[1] == 'editor':
        editor()
