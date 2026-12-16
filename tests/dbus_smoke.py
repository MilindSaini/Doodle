"""Run only on the temporary session bus created by test.sh."""
from contextlib import contextmanager
import json
import os
import shutil
import subprocess
import time
from gi.repository import Gio, GLib
from companion.service import SHELL, NAME, IFACE, PATH

if os.environ.get('WWI_ISOLATED_TEST') != '1':
    raise SystemExit('Use bash test.sh, which creates an isolated D-Bus session first.')


def client():
    return Gio.DBusConnection.new_for_address_sync(
        os.environ['DBUS_SESSION_BUS_ADDRESS'],
        Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT |
        Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)


def command(bus, action, app='', title=''):
    data = bus.call_sync(NAME, PATH, IFACE, 'Step',
                         GLib.Variant('(sssii)', (action, app, title, 1, 2)),
                         GLib.VariantType.new('(s)'), Gio.DBusCallFlags.NONE, 1000, None)
    return json.loads(data.unpack()[0])


def acquire_shell(bus):
    reply = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
                          'org.freedesktop.DBus', 'RequestName',
                          GLib.Variant('(su)', (SHELL, 4)), None,
                          Gio.DBusCallFlags.NONE, 2000, None)
    assert reply.unpack()[0] == 1


def ready(bus):
    for _ in range(100):
        try:
            return command(bus, 'recall')
        except GLib.Error:
            time.sleep(0.03)
    raise AssertionError('No service reply')


@contextmanager
def service():
    proc = subprocess.Popen(['/usr/bin/python3', '-B', '-m', 'companion.service'])
    try:
        yield proc
    finally:
        proc.terminate()
        proc.wait(timeout=4)


empty = dict(mode='off', current=None, previous=None, mark=None)
mock = client()
acquire_shell(mock)
with service() as backend:
    assert ready(mock)['mode'] == 'off'
    command(mock, 'titles')
    command(mock, 'focus', 'VS Code', 'one.py')
    command(mock, 'mark')
    view = command(mock, 'focus', 'Chrome', 'News')
    assert view['mark']['title'] == 'one.py'
    assert view['previous']['app'] == 'VS Code'
    other = client()
    try:
        command(other, 'recall')
    except GLib.Error as exc:
        assert '.Denied' in str(exc), exc
    else:
        raise AssertionError('Second bus client could read the session')
    mock.close_sync(None)
    acquire_shell(other)
    assert ready(other) == empty
    command(other, 'apps')
    command(other, 'focus', 'Firefox')
    assert command(other, 'mark')['mark']['app'] == 'Firefox'

    backend.kill()  # Only our private test child. No systemd manager is involved.
    assert backend.wait(timeout=4) < 0

# Keep the same simulated Shell connection while replacing the service process.
with service():
    assert ready(other) == empty
    assert command(other, 'focus', 'Chrome', 'ignored') == empty
    other.close_sync(None)
print('PASS  Isolated D-Bus round trip, sender denial, Shell owner change, crash and replacement')

# Ensure the service can acquire the name before Shell even exists.
late = client()
with service():
    for _ in range(100):
        result = late.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
                                'org.freedesktop.DBus', 'NameHasOwner',
                                GLib.Variant('(s)', (NAME,)), None,
                                Gio.DBusCallFlags.NONE, 1000, None)
        if result.unpack()[0]:
            break
        time.sleep(0.03)
    else:
        raise AssertionError('Service did not acquire its name without Shell')
    acquire_shell(late)
    assert ready(late) == empty
    command(late, 'titles')
    command(late, 'focus', 'VS Code', 'Login.java')
    command(late, 'mark')
    command(late, 'focus', 'Chrome', 'Documentation')
    view = command(late, 'focus', 'Chrome', 'YouTube')
    assert [view[k]['title'] for k in ('current', 'previous', 'mark')] == [
        'YouTube', 'Documentation', 'Login.java']
    assert command(late, 'off') == empty
    late.close_sync(None)
    if shutil.which('gjs'):
        subprocess.run(['gjs', 'tests/transport.js'], check=True, timeout=8)
    else:
        print('SKIP  Headless GJS transport requires gjs')
print('PASS  Isolated backend-first startup, three-place recall and reset')
