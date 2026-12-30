"""Run the packaged extension, service and GTK checks on a disposable Wayland desktop."""
from contextlib import contextmanager
import errno
import json
import sqlite3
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
    # Only the disposable fixture supplies fake selected-tab references. Use real timers.
    layout.files['companion/accessibility.py'].write_text("""
import json, sys, time
title = json.loads(sys.stdin.readline())['title']
print(json.dumps(dict(label=title,ref=('b' if title=='Away item' else 'a')*32)),flush=True)
time.sleep(60)
""")
    entry = layout.addon / 'extension.js'
    entry.rename(layout.addon / 'production.js')
    entry.write_bytes((manage.ROOT / 'tests/shell_smoke.js').read_bytes())
    manage.atomic_write(root / 'data/applications/local.doodle.Fixture.desktop',
                        b'[Desktop Entry]\nType=Application\nName=Doodle Fixture\n'
                        b'Exec=/usr/bin/python3\nCategories=TextEditor;Utility;\n')


def run(capture=False, switch=False, away=False, continuity=False):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        stage(root)
        if continuity:
            (root/'continuity-test').touch()
        if away:
            (root/'away-test').touch()
        if capture:
            report = manage.ROOT / 'tests/fixtures/desktop-2026-12-21.json'
            labels = list(dict.fromkeys(row['name'] for row in json.loads(report.read_text())['windows']
                                        if row['group'] != 'Warmup'))
            assert len(labels) == 54
            if switch:
                labels = labels[:2]
            (root/'capture.json').write_text(json.dumps(labels))
        (root / 'run').mkdir(mode=0o700)
        env = dict(PATH='/usr/bin:/bin', LANG='C.UTF-8', HOME=directory,
                   DOODLE_ISOLATED='1', DOODLE_TEST_ROOT_DIR=directory, TMPDIR=directory,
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
            result = subprocess.run(command, env=env, stdout=log, stderr=log, timeout=360 if capture or continuity else 150)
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
            log.seek(0)
            if 'JS ERROR:' in log.read():
                raise SystemExit('Unexpected JavaScript exception in disposable Shell')
            if result.returncode:
                log.seek(0)
                raise SystemExit(log.read()[-6000:])
        if continuity:
            elapsed = int((root/'continuity-ms').read_text())
            assert elapsed >= 100000
            print('PASS  Focus switch, revoked Send, identical refreshed preview, visible answer and Retry after',elapsed,'ms')
        if not capture:
            calls = [json.loads(line) for line in (root/'fixture-calls').read_text().splitlines()]
            assert len(calls) == 6
            print('PASS  Three approved pairs of exact spy requests, valid then blocked, pending card ms',
                  (root/'ack').read_text(), 'chat worker peak KiB', max(c[1] for c in calls))
            print((root/'gtk-resource').read_text())
        if capture:
            with sqlite3.connect((root/'data/doodle/history/history.sqlite3').as_uri()+'?mode=ro', uri=True) as db:
                all_titles = [t for (t,) in db.execute("SELECT title FROM spans")]
                rows = db.execute("SELECT title,(finish_ms-begin_ms)/1000.0 FROM spans JOIN span_clock ON span=id WHERE activity='foreground' ORDER BY begin_ms").fetchall()
            assert 'OVERVIEW_BLOCKED_CANARY' not in all_titles, 'Overview canary persisted in history'
            print('GNOME capture health', (root/'health.json').read_text())
            assert [title for title,_ in rows] == labels, (len(rows),len(labels))
            assert all(3 <= seconds <= 5 for _,seconds in rows), rows
            print('PASS ', len(rows), 'distinct foreground titles in order, seconds', round(sum(d for _,d in rows),3))
            return
    if away:
        print('PASS  Headless GNOME away check-in, keyboard Review, Why, no duplicate return')
        return
    print('PASS  Headless GNOME input after lost release, drag, click, check-in, goals, observation, marking, pause, GTK settings and synthetic tab return Review')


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
        capture = root/'capture.json'
        # Leave room for compositor startup and the real 15 s + 3 s
        # departure/return. Each individual UI assertion has its own deadline.
        started = time.monotonic()
        for _ in range(3300 if capture.exists() or (root/'continuity-test').exists() else 1200):
            if (root / 'passed').exists():
                break
            if (root / 'failed').exists():
                raise SystemExit('Doodle extension check failed')
            if compositor.poll() is not None or worker.poll() is not None:
                raise SystemExit('Test desktop or service exited early')
            time.sleep(0.1)
        else:
            stage_file = root / 'stage'
            last = stage_file.read_text() if stage_file.exists() else 'extension startup'
            raise SystemExit('Timed out waiting for the Doodle extension at ' + last)
        if capture.exists():
            # The extension has finished and paused. Sample the staged service
            # only, excluding compositor startup and GTK test rendering.
            proc = Path('/proc', str(worker.pid))
            def cpu_seconds():
                ticks = (proc/'stat').read_text().rsplit(')',1)[1].split()[11:13]
                return sum(map(int, ticks)) / os.sysconf('SC_CLK_TCK')
            start, cpu = time.monotonic(), cpu_seconds()
            time.sleep(5)
            percent = 100 * (cpu_seconds()-cpu) / (time.monotonic()-start)
            rss = next(line for line in (proc/'status').read_text().splitlines()
                       if line.startswith('VmRSS:'))
            (root/'resources').write_text(f'Paused service CPU over 5 s {percent:.2f}% · {rss}')
            return
        # Only the two disposable child processes. Includes compositor and software rendering.
        snapshots = [f'GNOME scenario wall time {time.monotonic() - started:.2f} s']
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
        manifest = Path.home() / 'capture.json'
        if manifest.is_file():
            labels = json.loads(manifest.read_text())
            if len(labels) == 2:
                for title in labels:
                    Gtk.ApplicationWindow(application=app, title=title).present()
                return
        window = Gtk.ApplicationWindow(application=app, title='Synthetic document')
        window.present()
        def update():
            second = Path.home() / 'second-window'
            if second.exists():
                second.unlink()
                Gtk.ApplicationWindow(application=app, title='Second window').present()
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
    elif sys.argv[1]=='--continuity':
        run(continuity=True)
    elif sys.argv[1]=='--away':
        run(away=True)
    elif sys.argv[1] in ('--capture','--switch'):
        run(capture=True, switch=sys.argv[1] == '--switch')
    elif os.getenv('DOODLE_TEST_DISPLAY') != '1':
        raise SystemExit('Use bash test.sh --shell')
    elif sys.argv[1] == 'desktop':
        desktop()
    elif sys.argv[1] == 'editor':
        editor()
