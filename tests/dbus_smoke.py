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


# These desktop entries exist only in the temporary test profile.
from pathlib import Path
apps = Path(os.environ['XDG_DATA_HOME'])/'applications'
apps.mkdir(exist_ok=True)
for label in ('reviewer','reference','code','local.fixture'):
    (apps/(label+'.desktop')).write_text(
        f'[Desktop Entry]\nName={label}\nType=Application\nExec=/bin/true\nCategories=TextEditor;\n')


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
    command(late, 'focus', 'Files', 'Documentation')
    view = command(late, 'focus', 'Files', 'YouTube')
    assert [view[k]['title'] for k in ('current', 'previous', 'mark')] == [
        'YouTube', 'Documentation', 'Login.java']
    assert command(late, 'off') == empty
    late.close_sync(None)
    if shutil.which('gjs'):
        subprocess.run(['gjs', 'tests/transport.js'], check=True, timeout=8)
    else:
        print('SKIP  Headless GJS transport requires gjs')
print('PASS  Isolated backend-first startup, three-place recall and reset')


def dispatch(bus, request):
    value = bus.call_sync(NAME, PATH, NAME + '2', 'Dispatch',
                          GLib.Variant('(s)', (json.dumps(request),)),
                          GLib.VariantType.new('(s)'), Gio.DBusCallFlags.NO_AUTO_START, 2000, None)
    return json.loads(value.unpack()[0])


from tempfile import TemporaryDirectory
from unittest.mock import patch
from companion import configuration as cfg
from tests.test_events import sample
(apps/'test.viewer.desktop').write_text(
    '[Desktop Entry]\nName=Viewer\nType=Application\nExec=/bin/true\n'
    'Categories=Office;\nMimeType=x-scheme-handler/https;\n')
actor, outsider = client(), client()
acquire_shell(actor)
with TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_CONFIG_HOME=tmp), service():
    assert ready(actor) == empty
    start = dict(version=2, op='start', mode='titles',
                 permissions={app + '.desktop': 'titles' for app in ['code', 'reference', 'reviewer']})
    state = dispatch(actor, start)

    def step(op, **data):
        global state
        request = dict(op=op, version=2, session=state['session'], seq=state['seq']+1,
                       generation=state['generation']+(op == 'invalidate'), **data)
        state = dispatch(actor, request)
        return state

    def visit(window):
        step('invalidate')
        step('focus', **window)

    def denied(fn):
        try:
            fn()
        except GLib.Error as exc:
            assert '.Denied' in str(exc) or '.Invalid' in str(exc)
        else:
            raise AssertionError('Invalid request accepted')

    denied(lambda: dispatch(outsider, start))
    denied(lambda: command(actor, 'titles'))
    from uuid import uuid4
    state = dispatch(actor, dict(start,all_apps=True))
    assert state['build']=='6.7.6'
    canary = uuid4().hex
    visit(sample('Viewer',canary,app_id='test.viewer.desktop',category='Office'))
    assert not state['current'] and canary not in json.dumps(state)
    visit(sample('Viewer','',app_id='test.viewer.desktop',category='WebBrowser'))
    assert state['current']['source']=='app only' and not state['current']['tab_label']
    state = dispatch(actor, start)
    print('PASS  Registered web handler cannot submit titles under All Apps')
    visit(sample('code', 'JWTAuthFilter.java — DemoStore — Visual Studio Code'))
    marker = state['current']['event_id']
    step('mark', event_id=marker)
    step('notes', goal='Fix JWT authentication', note='Check the token expiry test')
    visit(sample('reference', 'JWT authentication reference'))
    firefox = sample(title='JWT authentication test cases')
    visit(firefox)
    visit(dict(firefox, title='Cricket highlights'))
    step('recall')
    assert state['mark']['event_id'] == marker and len(state['links']) == 2
    assert state['current']['title'] == 'Cricket highlights'
    assert state['previous']['title'] == firefox['title']
    step('correct', event_id=state['previous']['event_id'], choice='separate')
    assert len(state['links']) == 1
    step('preview', provider='hosted', model='nvidia/nemotron-3.5-lightning:free', demo=True, limit=1)
    assert 'DemoStore' not in state['model']['preview']
    settings = cfg.defaults()
    settings.update(default_provider='openrouter', profiles={
        'openrouter': cfg.profile('openrouter', 'fixture/example'),
        'ollama': cfg.profile('ollama', 'test:1b')})
    cfg.save(settings)
    step('preview', demo=False)
    assert 'ticket' not in state['model']
    step('preview', demo=True)
    assert json.loads(state['model']['preview'])['model'] == 'fixture/example'
    notices = []
    watch = actor.signal_subscribe(NAME, NAME + '2', 'Ready', PATH, None, Gio.DBusSignalFlags.NONE,
                                   lambda *args: notices.append(args[5].unpack()[0]))
    settings['default_provider'] = 'ollama'
    cfg.save(settings)
    for _ in range(100):
        GLib.MainContext.default().iteration(False)
        if notices:
            break
        time.sleep(.02)
    actor.signal_unsubscribe(watch)
    assert notices and json.loads(notices[-1])[-1] == 'changed'
    assert 'ticket' not in step('recall')['model']
    step('preview', demo=False)
    assert json.loads(state['model']['preview'])['model'] == 'test:1b'
    assert 'Check the token expiry test' not in state['model']['preview']
    print('PASS  Saved provider switch, privacy gate and preview cancellation on isolated bus')
    denied(lambda: dispatch(actor, dict(version=2, op='recall', session=state['session'],
                                        seq=9000, generation=state['generation'])))
    cleared = dispatch(actor, dict(version=2, op='off'))
    assert cleared['mode'] == 'off' and not cleared['recent'] and not cleared['mark']
    denied(lambda: step('recall'))
    state = dispatch(actor, start)
    visit(sample())
    actor.close_sync(None)
    acquire_shell(outsider)
    assert ready(outsider) == empty
    denied(lambda: dispatch(outsider, dict(version=2, op='recall', session=state['session'],
                                           seq=state['seq']+1, generation=1)))
    outsider.close_sync(None)
print('PASS  Isolated v2 story, correction, preview only, stale sequence, reset and owner loss')

# Compile synthetic defaults. The service gets a private schema tree and in-memory settings.
from pathlib import Path
from datetime import date
from doodle_memory import default_root
import manage
assert not default_root().exists()

def archive(bus, **data):
    value = bus.call_sync(NAME, PATH, NAME + '2', 'History',
                          GLib.Variant('(s)', (json.dumps(data),)), GLib.VariantType.new('(s)'),
                          Gio.DBusCallFlags.NO_AUTO_START, 3000, None)
    return json.loads(value.unpack()[0])

def configure_history(grants=True):
    directory = Path(os.environ['XDG_DATA_HOME'])/'gnome-shell/extensions'/manage.UUID/'schemas'
    directory.mkdir(parents=True,exist_ok=True)
    privacy = manage.ROOT/manage.PRIVACY
    (directory/privacy.name).write_bytes(privacy.read_bytes())
    (directory/'90_history.gschema.override').write_text(
        "[org.gnome.shell.extensions.where-was-i.privacy]\nhistory=true\nhistory-titles=true\nhistory-notes=true\n"
        + ("permissions={'reviewer.desktop':'titles','code.desktop':'titles'}\n" if grants else
           "permissions={'reviewer.desktop':'titles'}\n"))
    subprocess.run(['glib-compile-schemas','--strict',str(directory)],check=True)

def boot():
    assert ready(actor) == empty
    for _ in range(100):
        if archive(actor,op='status')['status'] == 'History paused':
            return
        time.sleep(.02)
    raise AssertionError('History failed to open')

def pulse(activity):
    return archive(actor,op='pulse',session=state['session'],generation=state['generation'],
                   event=state['current']['event_id'],activity=activity,stamp=GLib.get_monotonic_time())

(apps/'test.viewer.desktop').write_text(
    '[Desktop Entry]\nName=Viewer\nType=Application\nExec=/bin/true\n'
    'Categories=Office;\nMimeType=x-scheme-handler/https;\n')
actor, outsider = client(), client()
acquire_shell(actor)
configure_history()
(apps/'unseen.desktop').write_text(
    '[Desktop Entry]\nName=Unseen\nType=Application\nExec=/bin/true\nCategories=Utility;\n')
with service():
    boot()
    denied(lambda: archive(outsider,op='resume'))
    denied(lambda: archive(outsider,op='hybrid',action='note-list'))
    # The size exception belongs only to a single Settings screenshot.
    screen = dict(op='hybrid', action='screen', question='Describe this', image='A'*215000)
    denied(lambda: archive(outsider, **screen))
    denied(lambda: archive(actor, **dict(screen,action='search')))
    denied(lambda: archive(actor, **dict(screen,extra='B'*5000)))
    assert 'Gemini or Claude' in archive(actor, **screen)['status']
    print('PASS  Private bus screenshot size and owner boundaries')
    assert archive(actor,op='hybrid',action='note-save-session',text='Venue check')['ok']
    assert 'Venue check' in archive(actor,op='hybrid',action='search',question='Show my notes')['reply']['message']
    archive(actor,op='hybrid',action='clear-thread',keepNotes=False)
    assert not archive(actor,op='hybrid',action='note-list')['session']
    denied(lambda: archive(outsider,op='reminder',action='stats'))
    denied(lambda: archive(actor,op='reminder',action='stats',extra=True))
    denied(lambda: archive(actor,op='reminder',action='stats',extra='x'*4096))
    assert 'reason' in archive(actor,op='reminder',action='stats')
    assert 'Open Settings' in archive(actor,op='forget',scope={'everything':True},confirm=False)['status']
    assert 'Open Settings' in archive(actor,op='forget',scope={'everything':True},confirm=True)['status']
    state = dispatch(actor,dict(start, permissions={}, all_apps=True, broad=True, context_all=True))
    for app, identity, category, title in [
            ('Unseen','unseen.desktop','Other','Orchard inventory'),
            ('Viewer','test.viewer.desktop','WebBrowser','Harvest methods')]:
        visit(sample(app,title,app_id=identity,category=category))
        assert state['current']['title']==title
        packet = archive(actor,op='hybrid',action='search',question=title.split()[0],
                         session=state['session'],generation=state['generation'])
        assert title in str(packet['reply']), packet
    visit(sample('Forged','Should disappear',category='Other'))
    assert not state['active']
    print('PASS  Context across apps through verified desktop entries, service, local ranking and reply')
    state = dispatch(actor, start)
    visit(sample('code','Synthetic work'))
    query = dict(op='hybrid', session=state['session'], generation=state['generation'],
                 action='search', question='Synthetic')
    denied(lambda: archive(outsider, **query))
    answer = archive(actor, **query)
    assert 'Synthetic work' in str(answer['facts']) and 'ticket' not in answer, answer
    assert archive(actor, op='hybrid', action='cancel') == {}
    print('PASS  Authenticated hybrid search on private bus and isolated ranking child')
    step('mark',event_id=state['current']['event_id'])
    assert pulse('foreground')['status'] == 'Recording history'
    time.sleep(1.1)
    pulse('boundary')
    step('invalidate')
    step('notes',goal='Synthetic goal',note='Verify changes')
    step('focus',**sample('reviewer','Other activity'))
    pulse('foreground')
    time.sleep(1.1)
    pulse('idle')
    time.sleep(1.1)
    pulse('boundary')
with service():
    boot()
    result = archive(actor,op='resume')['resume']
    assert result['marked']['goal']=='Synthetic goal' and result['last']['app']=='reviewer'
    query = dict(day=date.today().isoformat(),query='',marked=False)
    page = archive(actor,op='page',**query)
    assert page['summary'][0]['idle_seconds'] >= 1 and 'session' not in json.dumps(page)
    assert json.loads(archive(actor,op='context',**dict(query,marked=True))['context'])['evidence']
configure_history(False)
with service():
    boot()
    assert archive(actor,op='resume')['resume']['marked'] is None
    prep = archive(actor,op='prepare-forget',scope={'everything':True})
    assert prep['ticket']
    assert archive(actor,op='confirm-forget',ticket=prep['ticket'])['status'].startswith('Deletion confirmed')
    assert 'required' in archive(actor,op='confirm-forget',ticket=prep['ticket'])['status'].casefold()
    boot()
    assert not archive(actor,op='page',**query)['rows']
actor.close_sync(None)
outsider.close_sync(None)
print('PASS  Private history opt-in, authorization, restart, idle, notes, revocation and deletion')

# The final 1s cannot be present after restart unless Shell actually answered the stop challenge.
actor = client()
acquire_shell(actor)
with service() as proc:
    boot()
    state = dispatch(actor, start)
    visit(sample('reviewer','Shutdown fixture'))
    pulse('foreground')
    time.sleep(1.15)
    acknowledgements = []
    def answer_shutdown(*args):
        key = json.loads(args[5].unpack()[0])
        if key[2] == 'shutdown':
            archive(actor, op='pulse', challenge=key[3], session=key[0], generation=key[1],
                    event=state['current']['event_id'], activity='foreground', stamp=GLib.get_monotonic_time())
            acknowledgements.append(True)
    sub = actor.signal_subscribe(NAME, NAME+'2', 'Ready', PATH, None,
                                 Gio.DBusSignalFlags.NONE, answer_shutdown)
    proc.terminate()
    until = time.monotonic()+3
    while proc.poll() is None and time.monotonic() < until:
        GLib.MainContext.default().iteration(False)
        time.sleep(.005)
    actor.signal_unsubscribe(sub)
    assert acknowledgements
with service():
    boot()
    assert archive(actor,op='resume')['resume']['last']['title']=='Shutdown fixture'
actor.close_sync(None)
print('PASS  SIGTERM final Shell challenge and confirmed partial interval after restart')

# A fake MPRIS implementation on this private bus only. No desktop names or user metadata.
from companion.sources import Sources, PLAYER, BASE, PATH as MEDIA_PATH
from unittest.mock import Mock
name = PLAYER.replace('.Player', '.Fixture')
media = client()
media.call_sync('org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus','RequestName',
                GLib.Variant('(su)', (name, 4)), None, Gio.DBusCallFlags.NONE, 1000, None)
schema = Gio.DBusNodeInfo.new_for_xml(f"""<node>
<interface name="{BASE}"><property name="DesktopEntry" type="s" access="read"/></interface>
<interface name="{PLAYER}"><property name="PlaybackStatus" type="s" access="read"/>
<property name="Metadata" type="a{{sv}}" access="read"/></interface></node>""")
reads = []
def get_property(bus, sender, path, interface, prop):
    reads.append(prop)
    return {'DesktopEntry': GLib.Variant('s','local.fixture'),
            'PlaybackStatus': GLib.Variant('s','Playing'),
            'Metadata': GLib.Variant('a{sv}',{'xesam:title':GLib.Variant('s','Fictional track')})}[prop]
registrations = [media.register_object(MEDIA_PATH, info, None, get_property, None) for info in schema.interfaces]
prefs = Mock()
prefs.get_strv.side_effect = lambda k: [name] if k == 'media-players' else []
prefs.get_boolean.return_value = True
listener = client()
sources = Sources(prefs, listener)
sources.start('titles', {'local.fixture.desktop':'titles'})
for _ in range(200):
    GLib.MainContext.default().iteration(False)
    if sources.events.get(name,{}).get('approved_label') == 'Fictional track':
        break
    time.sleep(.01)
assert reads == ['DesktopEntry','PlaybackStatus','Metadata'], reads
assert sources.events[name]['approved_label'] == 'Fictional track'
sources.stop()
assert not sources.events
for registration in registrations:
    media.unregister_object(registration)
listener.close_sync(None)
media.close_sync(None)
print('PASS  Isolated MPRIS player, exact app and title approvals, teardown')
