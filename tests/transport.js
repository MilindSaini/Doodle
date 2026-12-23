// Headless GJS, launched only inside tests.dbus_smoke's temporary session.
// Use real Gio, GVariant, GLib and Python. No Shell widgets or window APIs.
const {Gio, GLib} = imports.gi;
if (GLib.getenv('WWI_ISOLATED_TEST') !== '1')
    throw new Error('Use bash test.sh --bus');

const source = new TextDecoder().decode(GLib.file_get_contents('gnome/extension.js')[1])
    .replace(/^import .*$/gm, '').replace('export default class', 'class');
const Adapter = new Function('Extension', 'Gio', 'GLib',
    source + '\nreturn WhereWasI;')(class {}, Gio, GLib);
const loop = new GLib.MainLoop(null, false);
const adapter = new Adapter();
const steps = [['titles'], ['focus', 'VS Code', 'Login.java', 1, 2], ['mark'],
    ['focus', 'Files', 'Documentation', 2, 1], ['focus', 'Files', 'YouTube', 2, 1],
    ['recall'], ['off']];
let passed = false;
adapter._live = true;
adapter._serial = 0;
adapter._mode = 'titles';
adapter._controls = () => {};
adapter._unavailable = () => loop.quit();
adapter._render = () => {
    if (steps.length === 1) {
        const {current, previous, mark} = adapter._view;
        if (current?.title !== 'YouTube' || previous?.title !== 'Documentation' ||
            mark?.title !== 'Login.java') {
            loop.quit();
            return;
        }
        adapter._mode = 'off';
    }
    const next = steps.shift();
    if (next[0] === 'invalidate')
        adapter._generation++;
    adapter._call(...next);
};
adapter._clearView = () => {
    if (!adapter._phase && !steps.length) {
        adapter._mode = 'titles';
        adapter._seq = adapter._generation = 0;
        adapter._phase = {counts: {dispatched: 0, acknowledged: 0}, pulse() {}, suggest() {}, acceptedReturn() {}, assistance: () => 'off', cancelReturn() {}, matches: [], valid: () => true, permissions: {all: true, snapshot: () =>
            ({'code.desktop': 'titles'})}};
        const window = (id, title) => ({app_id: id + '.desktop', app: id, title,
            monitor: 1, workspace: 1, category: 'TextEditor', window_ref: GLib.uuid_string_random()});
        const browser = window('reviewer', 'Documentation');
        steps.push(['invalidate'], ['focus', window('code', 'Login.java')], ['mark'],
            ['invalidate'], ['focus', browser], ['invalidate'], ['focus', {...browser, title: 'YouTube'}],
            ['recall'], ['off']);
        adapter._call('titles');
        return;
    }
    passed = steps.length === 0 && adapter._phase.counts.dispatched === 3 &&
        adapter._phase.counts.acknowledged === 3;
    loop.quit();
};
let watch;
const handle = Gio.bus_own_name(Gio.BusType.SESSION, 'org.gnome.Shell',
    Gio.BusNameOwnerFlags.DO_NOT_QUEUE, null, () => {
        watch = Gio.bus_watch_name(Gio.BusType.SESSION, 'local.wherewasi.Companion',
            Gio.BusNameWatcherFlags.NONE, (bus, name, owner) => {
                adapter._bus = bus;
                adapter._owner = owner;
                adapter._call(...steps.shift());
            }, () => loop.quit());
    }, () => loop.quit());
GLib.timeout_add(GLib.PRIORITY_DEFAULT, 5000, () => {
    loop.quit();
    return GLib.SOURCE_REMOVE;
});
loop.run();
if (watch)
    Gio.bus_unwatch_name(watch);
Gio.bus_unown_name(handle);
if (!passed)
    throw new Error('Isolated GJS transport did not complete');
print('PASS  Headless GJS v1 and v2 extension transport to Python over private D-Bus');
