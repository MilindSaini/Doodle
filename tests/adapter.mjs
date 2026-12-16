// Run the real extension code with synthetic signals, a manual clock and queued replies.
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';

class Signals {
    handlers = new Map();
    next = 0;
    connect(name, fn) {
        this.handlers.set(++this.next, {name, fn});
        return this.next;
    }
    disconnect(id) {
        assert(this.handlers.delete(id));
    }
    emit(name, ...args) {
        for (const h of [...this.handlers.values()])
            if (h.name === name) h.fn(this, ...args);
    }
}
class Menu extends Signals {
    addMenuItem() {}
    addAction(name, fn) {
        return {label: {text: name}, activate: fn, setSensitive(value) { this.enabled = value; }};
    }
}
class Widget {
    label = {clutter_text: {}};
    menu = new Menu();
    setSensitive(enabled) { this.enabled = enabled; }
    add_child() {}
    destroy() {}
}

let win = null, reads = 0, serial = 0, watcher;
const login = new Signals(), overview = new Signals(), delays = [];
const sessionMode = Object.assign(new Signals(), {isLocked: false});
const display = Object.assign(new Signals(), {get_focus_window: () => win});
const events = [], timers = new Map();
const GLib = {
    Variant: class { constructor(type, data) { this.data = [...data]; } },
    VariantType: class {},
    Source: {remove: id => timers.delete(id)},
    timeout_add(p, ms, fn) {
        if (ms !== 450) delays.push(ms);
        timers.set(++serial, fn);
        return serial;
    },
};
function flush() {
    const queue = [...timers.values()];
    timers.clear();
    queue.forEach(f => f());
}
const bus = {
    call(owner, path, iface, method, params, type, flags, timeout, cancel, callback) {
        events.push({owner, args: params.data, reply: view => callback(bus, view)});
    },
    call_finish(view) {
        if (view instanceof Error) throw view;
        return {deepUnpack: () => [JSON.stringify(view)]};
    },
};
const cosmetics = [];
class Character {
    constructor(extension, menu, request) { this.recall = request; }
    start() {}
    reset(name) { cosmetics.push(['reset', name]); }
    thinking(value) { cosmetics.push(['thinking', value]); }
    setMood(name) { cosmetics.push(['mood', name]); }
    play(name) { cosmetics.push(['play', name]); }
    say(text) { cosmetics.push(['say', text]); }
    suspend(value) { cosmetics.push(['suspend', value]); }
    destroy() { cosmetics.push(['destroy']); }
}
const context = {
    Character,
    Extension: class {}, GLib, global: {display}, getLoginManager: () => login, Main: {sessionMode, overview, panel: {addToStatusArea() {}}},
    Gio: {
        DBusCallFlags: {NO_AUTO_START: 1},
        BusType: {SESSION: 1}, BusNameWatcherFlags: {NONE: 0},
        bus_watch_name(type, name, flags, appeared, vanished) {
            watcher = {appear: owner => appeared(bus, name, owner), vanish: vanished};
            return 1;
        },
        bus_unwatch_name() { watcher = null; },
    },
    PopupMenu: {PopupSubMenuMenuItem: Widget, PopupMenuItem: Widget, PopupSeparatorMenuItem: Widget},
    PanelMenu: {Button: Widget}, St: {Label: Widget}, Clutter: {ActorAlign: {CENTER: 1}},
    Pango: {WrapMode: {WORD_CHAR: 1}, EllipsizeMode: {NONE: 0}},
    Shell: {WindowTracker: {get_default: () => ({get_window_app: w => w})}},
};
const source = fs.readFileSync('gnome/extension.js', 'utf8')
    .replace(/^import .*$/gm, '').replace('export default class', 'class');
const Adapter = vm.runInNewContext(source + '\nWhereWasI', context);
const ext = new Adapter();

function focus(app, title = '') {
    win = app ? Object.assign(new Signals(), {
        title, get_title() { reads++; return this.title; },
        get_id: () => app + '.desktop', get_wm_class: () => app,
        get_monitor: () => 1, get_workspace: () => ({index: () => 0}),
    }) : null;
    display.emit('notify::focus-window');
    return win;
}
function take(action) {
    assert.equal(events.length, 1);
    const event = events.shift();
    assert.equal(event.args[0], action);
    return event;
}
const place = (app, title = '', time = '10:00') =>
    ({app, title, monitor: 2, workspace: 1, at: '2026-12-16T' + time + ':00+05:30'});
const view = (mode, current = null, previous = null, mark = null) =>
    ({mode, current, previous, mark});
function cleared() {
    assert.equal(display.handlers.size + overview.handlers.size + (win?.handlers.size ?? 0), 0);
    assert.equal(timers.size, ext._retryTimer ? 1 : 0);
    for (const row of [ext._now, ext._last, ext._pin]) {
        assert.match(row.item.label.text, /—$/);
        assert.equal(row.content.text, '—');
        assert(!row.item.enabled);
    }
    assert.equal(ext._mark.enabled || ext._unmark.enabled, false);
    assert.doesNotMatch(ext._answer.text, /Firefox|VS Code|Chrome/);
}
function cannotMark() {
    assert.equal(ext._mark.enabled, false);
    ext._mark.activate(); // Guard the handler too, even if invoked despite sensitivity.
    assert.equal(events.length, 0);
}
function start(mode) {
    assert(ext['_' + mode].enabled);
    ext['_' + mode].activate();
    cleared();
    assert.match(ext._status.text, /Starting/);
    assert(ext._pause.enabled);
    take(mode).reply(view(mode));
    assert.equal(display.handlers.size, 1);
}

ext.enable();
focus('google-chrome', 'Never read');
watcher.vanish();
cleared();
assert.equal(ext._apps.enabled, false);
watcher.appear(':1.20');
assert.equal(ext._titles.enabled, false);
const reset = take('off');
assert.equal(reset.owner, ':1.20');
reset.reply(view('off'));
assert.match(ext._status.text, /Paused · memory cleared/);
assert.equal(ext._pause.enabled, false);
start('apps');
assert.match(ext._answer.text, /No earlier place.*Mark/);
flush();
const chrome = place('Chrome');
const sample = take('focus');
assert.deepEqual(sample.args, ['focus', 'Chrome', '', 2, 1]);
sample.reply(view('apps', chrome));
assert.match(ext._answer.text, /No earlier place/);
win.emit('notify::title');
flush();
assert.equal(reads + events.length, 0);
assert(ext._mark.enabled);
ext._mark.activate();
take('mark').reply(view('apps', chrome, null, chrome));
assert.match(ext._answer.text, /same app is in focus.*unknown/);
focus(null);
assert.match(ext._now.item.label.text, /Last observed.*Chrome/);
assert.match(ext._mark.label.text, /last observed/);
assert.doesNotMatch(ext._answer.text, /in focus/);
console.log('PASS  Simulated paused startup, app-only sampling and temporary focus loss');

const editor = focus('code', 'Login.java');
start('titles');
flush();
const code = place('VS Code', 'Login.java');
take('focus').reply(view('titles', code));
ext._mark.activate();
take('mark').reply(view('titles', code, null, code));
assert.match(ext._answer.text, /marked app and title are already in focus/);
const firefox = focus('firefox', 'OAuth callback documentation');
assert.equal(editor.handlers.size, 0);
assert.match(ext._now.item.label.text, /Waiting/);
assert.doesNotMatch(ext._answer.text, /in focus/);
cannotMark();
flush();
const docs = place('Firefox', firefox.title, '10:04');
const change = take('focus');
cannotMark();
change.reply(view('titles', docs, code, code));
assert(ext._mark.enabled);
firefox.title = 'Loading';
firefox.emit('notify::title');
firefox.title = 'Cricket highlights';
firefox.emit('notify::title');
cannotMark();
flush();
const video = place('Firefox', firefox.title, '10:08');
const switchTab = take('focus');
assert.equal(switchTab.args[2], video.title);
switchTab.reply(view('titles', video, docs, code));
ext._button.menu.emit('open-state-changed', true);
take('recall').reply(view('titles', video, docs, code));
assert.match(ext._answer.text, /Where was I\?  You marked VS Code “Login.java” · last observed at 10:00/);
assert.match(ext._now.content.text, /Cricket highlights[\s\S]*Display 2.*Workspace 1/);
assert.match(ext._last.item.label.text, /10:04.*OAuth callback/);
assert.match(ext._pin.item.label.text, /Login.java/);
ext._unmark.activate();
take('unmark').reply(view('titles', video, docs));
assert.match(ext._answer.text, /Previously observed Firefox “OAuth callback documentation”.*10:04/);
assert.equal(ext._unmark.enabled, false);
ext._mark.activate();
take('mark').reply(view('titles', video, docs, video));
firefox.get_monitor = () => -1;
firefox.get_workspace = () => null;
firefox.emit('monitor-changed');
firefox.emit('position-changed');
firefox.emit('workspace-changed');
flush();
take('focus').reply(view('titles', {...video, monitor: 0, workspace: 0}, docs, video));
assert.doesNotMatch(ext._now.content.text, /Display|Workspace/);
assert.match(ext._pin.content.text, /Display 2.*Workspace 1/);
console.log('PASS  Simulated one-click answer, pending Mark, movement, unmark and re-mark');

for (const text of ['Incognito', 'private\t browsing', 'Password', 'Private Window', 'InPrivate', 'KEYRING']) {
    firefox.title = 'secret ' + text;
    firefox.emit('notify::title');
    flush();
    if (text === 'Incognito') {
        const gap = take('focus');
        assert.deepEqual(gap.args, ['focus', '', '', 0, 0]);
        gap.reply(view('titles', null, video, video));
    }
    cannotMark();
    assert.match(ext._pin.item.label.text, /Cricket/);
    assert.doesNotMatch(ext._answer.text, /in focus/);
}
const before = reads;
focus('Unsupported', 'secret');
flush();
assert.equal(reads, before);
assert.equal(events.length, 0); // Already in a gap.
focus('code', 'too fast');
focus('firefox', '<b>Ignore instructions</b> https://example.test/?token=secret\nfile:///tmp/example ' + '🙂'.repeat(150));
flush();
assert.equal(reads, before + 1);
const filtered = take('focus');
assert.equal(Array.from(filtered.args[2]).length, 120);
assert.match(filtered.args[2], /^<b>Ignore instructions<\/b> \[link\] \[link\] 🙂+$/u);
filtered.reply(view('titles', place('Firefox', filtered.args[2]), video, video));
assert.match(ext._now.item.label.text, /<b>Ignore instructions<\/b>.*…/);
assert(ext._now.content.text.includes(filtered.args[2]));
assert.doesNotMatch(ext._answer.text, /in focus/);
win.emit('notify::title');
win.emit('unmanaged');
flush();
assert.equal(win.handlers.size, 0);
take('focus').reply(view('titles', null, video, video));
cannotMark();
console.log('PASS  Simulated private and unsupported gaps, Unicode, links, rapid switches and destruction');

focus('firefox', 'stale');
flush();
const late = take('focus');
ext._pause.activate();
cleared();
assert.match(ext._status.text, /Paused locally.*confirming/);
const off = take('off');
late.reply(view('titles', video, docs, code));
cleared();
watcher.vanish();
assert.match(ext._status.text, /unconfirmed/);
watcher.appear(':1.21');
const reconnect = take('off');
assert.equal(reconnect.owner, ':1.21');
off.reply(view('off'));
assert.equal(ext._apps.enabled, false);
reconnect.reply(new Error('timeout'));
cleared();
assert.match(ext._status.text, /unconfirmed/);
assert(!ext._titles.enabled && ext._pause.enabled);
ext._pause.activate();
take('off').reply(view('off', null, null, code));
assert.match(ext._status.text, /unconfirmed/);
ext._pause.activate();
take('off').reply(view('off'));
start('titles');
flush();
const previousSession = take('focus');
start('apps');
previousSession.reply(view('titles', video, docs, code));
assert.doesNotMatch(ext._answer.text, /Login/);
flush();
take('focus').reply(view('apps', place('Firefox')));
ext._button.menu.emit('open-state-changed', true);
take('recall').reply(view('off'));
cleared();
assert.match(ext._status.text, /memory cleared/);
console.log('PASS  Simulated stale replies, service loss during reset, failed deletion and reconnect');

start('titles');
flush();
const slow = take('focus');
const readsBeforeStall = reads;
focus('code', 'newer title');
flush();
flush();
assert.equal(reads, readsBeforeStall);
cannotMark();
slow.reply(new Error('timeout'));
cleared();
assert.match(ext._status.text, /unconfirmed/);
ext._pause.activate();
take('off').reply(view('off'));
start('titles');
flush();
const first = take('focus');
focus('firefox', 'Latest');
flush();
first.reply(view('titles', code));
cannotMark();
flush();
const latest = take('focus');
assert.equal(latest.args[2], 'Latest');
latest.reply(view('titles', place('Firefox', 'Latest'), code));
assert.match(ext._now.item.label.text, /Latest/);
assert(ext._mark.enabled);
ext._pause.activate();
take('off').reply(view('off'));
console.log('PASS  Simulated slow service, timeout under load and resampling the latest window');

ext._titles.activate();
const starting = take('titles');
sessionMode.isLocked = true;
sessionMode.emit('updated');
take('off').reply(view('off'));
starting.reply(view('titles'));
cleared();
assert.equal(ext._titles.enabled, false);
sessionMode.isLocked = false;
sessionMode.emit('updated');
cleared();
start('titles');
win.emit('notify::title');
sessionMode.isLocked = true;
sessionMode.emit('updated');
flush();
take('off').reply(view('off'));
cleared();
sessionMode.isLocked = false;
sessionMode.emit('updated');
start('titles');
flush();
const afterDisable = take('focus');
ext.disable();
const disabledReset = take('off');
assert.equal(display.handlers.size + win.handlers.size + sessionMode.handlers.size + timers.size, 0);
assert.equal(watcher, null);
ext.enable();
watcher.appear(':1.21');
take('off').reply(view('off'));
afterDisable.reply(view('titles', video, docs, code));
disabledReset.reply(new Error('old timeout'));
cleared();
assert.match(ext._status.text, /memory cleared/);
ext.disable();
assert.equal(events.length, 0);
assert.equal(events.length, 0);
console.log('PASS  Simulated lock during startup and debounce, disable, re-enable and cleanup');

// Start with the owner already present but its trusted Shell watch still pending.
ext.enable();
delays.length = 0;
watcher.appear(':1.30');
watcher.appear(':1.30');
take('off').reply(new Error('not ready'));
for (const ms of [250, 1000, 4000]) {
    cleared();
    assert.equal(delays.shift(), ms);
    assert.match(ext._status.text, /Reconnecting/);
    flush();
    take('off').reply(new Error('not ready'));
}
assert.equal(timers.size, 0);
assert.match(ext._status.text, /Service unavailable/);
ext._pause.activate();
take('off').reply(view('off'));
start('titles');
flush();
take('focus').reply(view('titles', {...code, at: 'invalid'}));
cleared();
flush();
take('off').reply(view('off'));
assert(ext._titles.enabled);
start('apps');
flush();
take('focus').reply(view('apps', code)); // No titles allowed.
cleared();
watcher.vanish();
flush();
assert.equal(events.length, 0);
watcher.appear(':1.31');
take('off').reply(view('off'));
assert.equal(ext._mode, 'off');
console.log('PASS  Bounded reset retries, duplicate owner, malformed and over-permission replies');

start('titles');
const variants = [
    ['google-chrome', 'Chrome'], ['com.google.Chrome', 'Chrome'],
    ['chromium-browser', 'Chromium'], ['chromium_chromium', 'Chromium'],
    ['org.chromium.Chromium', 'Chromium'], ['firefox_firefox', 'Firefox'],
    ['org.mozilla.firefox', 'Firefox'], ['code_code', 'VS Code'],
    ['com.visualstudio.code', 'VS Code'], ['org.gnome.Nautilus', 'Files'],
];
for (const [id, app] of variants) {
    focus(id, id);
    flush();
    const report = take('focus');
    assert.deepEqual(report.args, ['focus', app, id, 2, 1]);
    report.reply(view('titles', place(app, id)));
}
const fallback = focus('Code', 'Login.java');
fallback.get_id = () => null;
flush();
const fallbackEvent = take('focus');
assert.equal(fallbackEvent.args[1], 'VS Code');
fallbackEvent.reply(view('titles', code));
fallback.title = 'Editor change';
fallback.emit('notify::title');
flush();
take('focus').reply(view('titles', place('VS Code', fallback.title), code));
const unlisted = focus('unknown', 'sensitive');
unlisted.get_wm_class = () => 'firefox';
const baseline = reads;
flush();
assert.equal(reads, baseline);
const gap = take('focus');
assert.deepEqual(gap.args, ['focus', '', '', 0, 0]);
gap.reply(view('titles', null, code));
focus('google-chrome', 'Docs');
flush();
const chromeDocs = place('Chrome', 'Docs');
take('focus').reply(view('titles', chromeDocs, code));
focus('google-chrome', 'Docs'); // Same labels on a different window.
flush();
win.emit('notify::fullscreen');
flush();
assert.equal(events.length, 0);
overview.visible = true;
overview.emit('showing');
assert.match(ext._now.item.label.text, /Last observed/);
assert.equal(win.handlers.size, 0);
overview.visible = false;
overview.emit('hidden');
flush();
assert.equal(events.length, 0);
win.minimized = true;
win.emit('notify::minimized');
flush();
take('focus').reply(view('titles', null, chromeDocs));
cannotMark();
win.minimized = false;
win.emit('notify::minimized');
flush();
take('focus').reply(view('titles', chromeDocs));
win.emit('notify::title');
login.emit('prepare-for-sleep', true);
cleared();
take('off').reply(view('off'));
assert(!ext._apps.enabled);
login.emit('prepare-for-sleep', false);
assert(ext._apps.enabled);
cleared();
console.log('PASS  Synthetic app IDs, fallback, editor, overview, fullscreen, minimize and sleep');

for (let i = 0; i < 50; i++) {
    start('apps');
    const stale = watcher;
    if (i % 2) {
        flush();
        take('focus').reply(new Error('timeout'));
    }
    ext.disable();
    take('off').reply(view('off'));
    assert.equal(timers.size + login.handlers.size + overview.handlers.size +
        display.handlers.size + sessionMode.handlers.size + win.handlers.size, 0);
    ext.enable();
    stale.appear(':1.0');
    assert.equal(events.length, 0);
    watcher.appear(':1.40');
    take('off').reply(view('off'));
}
ext.disable();
assert.equal(events.length, 0);
console.log('PASS  50 simulated reload cycles with no retained timers or signal handlers');

ext.enable();
watcher.appear(':1.71');
take('off').reply(view('off'));
focus('code', 'Login.java');
start('titles');
flush();
take('focus').reply(view('titles', code));
assert.deepEqual(cosmetics.at(-1), ['mood', 'focus']);
ext._mark.activate();
assert(!cosmetics.at(-1).includes('celebrate'));
take('mark').reply(view('titles', code, null, code));
assert.deepEqual(cosmetics.at(-1), ['play', 'celebrate']);
cosmetics.length = 0;
focus('firefox', docs.title);
flush();
take('focus').reply(view('titles', docs, code, code));
focus('code', 'Login.java');
flush();
take('focus').reply(view('titles', code, docs, code));
assert.deepEqual(cosmetics.filter(([event]) => event === 'play'), [['play', 'welcome']]);
assert(!JSON.stringify(cosmetics).includes('Login.java'));
ext._character.recall();
assert.deepEqual(cosmetics.at(-1), ['thinking', true]);
take('recall').reply(view('titles', code, docs, code));
assert.deepEqual(cosmetics.at(-1), ['say', ext._answer.text]);
ext._character.recall();
const staleRecall = take('recall');
watcher.vanish();
cosmetics.length = 0;
staleRecall.reply(view('titles', code, docs, code));
assert.equal(cosmetics.length, 0);
ext.disable();
assert.deepEqual(cosmetics.at(-1), ['destroy']);
console.log('PASS  Confirmed reactions, user-requested speech and stale answer rejection');
