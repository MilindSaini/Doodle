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
        events.push({owner, method, timeout, args: params.data, reply: view => callback(bus, view)});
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
const windowTracker = Object.assign(new Signals(), {get_window_app: w => w});
const context = {
    createPanel: () => null, // Legacy v1 protocol harness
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
    Shell: {WindowTracker: {get_default: () => windowTracker}},
};
Object.assign(context, await import('data:text/javascript;base64,' +
    fs.readFileSync('gnome/observer.js').toString('base64')));
const source = fs.readFileSync('gnome/character/conversation.js', 'utf8').replace(/^import .*$/gm, '').replace(/^export /gm, '') +
    '\n' + fs.readFileSync('gnome/extension.js', 'utf8')
    .replace(/^import .*$/gm, '').replace('export default class', 'class');
const Adapter = vm.runInNewContext(source + '\nWhereWasI', context);
const ext = new Adapter();

function focus(app, title = '') {
    win = app ? Object.assign(new Signals(), {
        title, get_title() { reads++; return this.title; },
        get_app_info: () => ext._phase ? null : ({get_id: () => app+'.desktop', get_display_name: () => app, get_executable: () => 'editor',
            get_categories: () => 'TextEditor;', get_commandline: () => 'editor'}),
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
const firefox = focus('nautilus', 'OAuth callback documentation');
assert.equal(editor.handlers.size, 0);
assert.match(ext._now.item.label.text, /Waiting/);
assert.doesNotMatch(ext._answer.text, /in focus/);
cannotMark();
flush();
const docs = place('Files', firefox.title, '10:04');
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
const video = place('Files', firefox.title, '10:08');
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
assert.match(ext._answer.text, /Previously observed Files “OAuth callback documentation”.*10:04/);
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
focus('nautilus', '<b>Ignore instructions</b> https://example.test/?token=secret\nfile:///tmp/example ' + '🙂'.repeat(150));
flush();
assert.equal(reads, before + 1);
const filtered = take('focus');
assert.equal(Array.from(filtered.args[2]).length, 120);
assert.match(filtered.args[2], /^<b>Ignore instructions<\/b> \[link\] \[link\] 🙂+$/u);
filtered.reply(view('titles', place('Files', filtered.args[2]), video, video));
assert.match(ext._now.item.label.text, /<b>Ignore instructions<\/b>.*🙂”$/);
assert(ext._now.content.text.includes(filtered.args[2]));
assert.doesNotMatch(ext._answer.text, /in focus/);
win.emit('notify::title');
win.emit('unmanaged');
flush();
assert.equal(win.handlers.size, 0);
take('focus').reply(view('titles', null, video, video));
cannotMark();
console.log('PASS  Simulated private and unsupported gaps, Unicode, links, rapid switches and destruction');

focus('nautilus', 'stale');
flush();
const late = take('focus');
ext._pause.activate();
cleared();
assert.match(ext._status.text, /Paused locally.*confirming/);
const off = take('off');
late.reply(view('titles', video, docs, code));
cleared();
watcher.vanish();
assert.match(ext._status.text, /live memory reset pending/);
watcher.appear(':1.21');
const reconnect = take('off');
assert.equal(reconnect.owner, ':1.21');
off.reply(view('off'));
assert.equal(ext._apps.enabled, false);
reconnect.reply(new Error('timeout'));
cleared();
assert.match(ext._status.text, /live memory reset pending/);
assert(!ext._titles.enabled && ext._pause.enabled);
ext._pause.activate();
take('off').reply(view('off', null, null, code));
assert.match(ext._status.text, /live memory reset pending/);
ext._pause.activate();
take('off').reply(view('off'));
start('titles');
flush();
const previousSession = take('focus');
start('apps');
previousSession.reply(view('titles', video, docs, code));
assert.doesNotMatch(ext._answer.text, /Login/);
flush();
take('focus').reply(view('apps', place('Files')));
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
assert.match(ext._status.text, /live memory reset pending/);
ext._pause.activate();
take('off').reply(view('off'));
start('titles');
flush();
const first = take('focus');
focus('nautilus', 'Latest');
flush();
first.reply(view('titles', code));
cannotMark();
flush();
const latest = take('focus');
assert.equal(latest.args[2], 'Latest');
latest.reply(view('titles', place('Files', 'Latest'), code));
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
assert.match(ext._status.text, /Doodle is paused/);
assert.match(ext._answer.text, /Reconnect to try again/);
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
    const beforeRead = reads;
    focus(id, id);
    flush();
    if (!events.length) { assert.equal(reads, beforeRead); assert.equal(ext._view.current.app, app); continue; }
    const report = take('focus');
    const allowed = ['VS Code','Files'].includes(app) ? id : '';
    assert.deepEqual(report.args, ['focus', app, allowed, 2, 1]);
    report.reply(view('titles', place(app, allowed)));
}
const fallback = focus('Code', 'Login.java');
fallback.get_id = () => null;
flush();
const fallbackEvent = take('focus');
assert.equal(fallbackEvent.args[1], '');
assert.equal(fallbackEvent.args[2], '');
fallbackEvent.reply(view('titles'));
fallback.title = 'Editor change';
fallback.emit('notify::title');
flush();
assert.equal(events.length, 0);
const unlisted = focus('unknown', 'sensitive');
unlisted.get_wm_class = () => 'firefox';
const baseline = reads;
flush();
assert.equal(reads, baseline);
assert.equal(events.length, 0); // consecutive unknown windows remain one gap
focus('google-chrome', 'Docs');
flush();
const chromeDocs = place('Chrome');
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

// Exercise v2 using the actual panel, observer and controller and synthetic Shell widgets.
Menu.prototype.removeAll = function () {};
Widget.prototype.set_text = function (value) { this.text = value; };
Widget.prototype.get_text = function () { return this.text ?? ''; };
Widget.prototype.clutter_text = {set_max_length() {}};
context.St.Entry = context.PopupMenu.PopupBaseMenuItem = Widget;
const settings = Object.assign(new Signals(), {
    get_boolean: () => false,
    get_string: () => 'off',
    get_value: () => ({deepUnpack: () => ({})}),
});
context.Gio.DBusSignalFlags = {NONE: 0};
GLib.uuid_string_random = () => 'ref' + ++serial;
bus.signal_subscribe = () => 1;
bus.signal_unsubscribe = id => assert.equal(id, 1);
context.createPanel = vm.runInNewContext(['observer', 'panel'].map(name =>
    fs.readFileSync('gnome/' + name + '.js', 'utf8')
        .replace(/^import .*$/gm, '').replace(/^export /gm, '')).join('\n') + '\ncreatePanel', context);
ext.getSettings = () => settings;
ext.enable();
watcher.appear(':1.72');
let state = {};
function replyHistory() {
    const msg = events.shift();
    assert.equal(msg.method, "History");
    assert.deepEqual(JSON.parse(msg.args[0]).scope, {everything: true});
    msg.reply({status: "Deletion confirmed"});
    return true;
}
function reply(op, fields = {}) {
    const next = events.shift();
    const data = JSON.parse(next.args[0]);
    assert.equal(data.op, op);
    if (op === 'off' || op === 'start')
        state = {...view(data.mode ?? 'off'), session: data.mode ? 'new' : null, version: 2,
            links: [], recent: [], corrections: {}};
    Object.assign(state, {seq: data.seq ?? 0, generation: data.generation ?? 0}, fields);
    next.reply(state);
    return data;
}
reply('off');
// A greeting can run in manual mode. Repeat login attempts on the same date stay quiet.
{
    const phase = ext._phase;
    const before = reads;
    const original = {...settings};
    let date = '', greetings = 0;
    GLib.DateTime = {new_now_local: () => ({format: () => '2026-05-01'})};
    settings.get_boolean = key => key === 'daily-check-in';
    settings.get_string = () => date;
    settings.set_string = (_, value) => Boolean(date = value);
    phase.available = () => true;
    ext._character.conversation = {revision: 0, presentActivity(page) {
        assert.equal(page, 'checkin');
        greetings++;
    }};
    phase.activity = (data, deliver) => {
        assert.equal(data.action, 'list');
        deliver({goals: []});
    };
    phase.login();
    flush();
    phase.login();
    flush();
    assert.equal(greetings, 1);
    assert.equal(reads, before);
    assert.equal(events.length, 0);
    delete phase.available;
    delete phase.activity;
    delete ext._character.conversation;
    delete settings.set_string;
    Object.assign(settings, original);
}
const appWin = focus('novel', 'Title');
appWin.main_monitor = null;
appWin.get_app_info = () => ({get_id: appWin.get_id, get_executable: () => 'editor', get_categories: () => 'TextEditor;', get_display_name: () => 'Novel'});
reads = 0;
ext._apps.activate();
reply('start');
reply('invalidate');
flush();
assert(!JSON.stringify(reply('gap')).includes('novel'));
assert.equal(reads, 0);
ext._phase.requestId = appWin.get_id();
ext._phase.actions[2].activate();
reply('off');
ext._titles.activate();
assert.equal(reply('start').permissions['novel.desktop'], 'titles');
reply('invalidate');
flush();
const request = JSON.parse(events[0].args[0]);
assert.equal(request.title, 'Title');
const current = {...place('Novel', request.title), window_ref: request.window_ref,
    app_id: request.app_id, category: 'TextEditor', tab_label: null, event_id: 'event1',
    source: 'window title', selection: 'denied', seconds: 0};
reply('focus', {active: true, current, recent: [current]});
{
    const health = ext._phase.observationHealth(ext._view);
    assert(health.connected);
    assert.equal(health.approved, 1);
    assert.equal(health.dispatched, 1);
    assert.equal(health.acknowledged, 1);
    assert(!JSON.stringify(health).includes('novel.desktop'));
    context.GObject = {signal_handler_is_connected: (obj, id) => obj.handlers.has(id)};
    display.disconnect(ext._focusId);
    assert(!ext._focusConnected());
    ext._recoverFocus();
    assert(ext._focusConnected());
    assert.equal(ext._phase.counts.recovered, 1);
    reply('invalidate', {active: false});
    flush();
    reply('focus', {active: true, current, recent: [current]});
    delete context.GObject;
}
assert(ext._mark.enabled);
// Only a typed transport timeout on an existing v2 session allows a
// read-only check. Never replay a title, permission change, mark or send.
{
    context.Gio.io_error_quark = () => 1;
    context.Gio.IOErrorEnum = {TIMED_OUT: 24};
    const delay = Object.assign(new Error('timeout'), {matches: (domain, code) => domain === 1 && code === 24});
    appWin.emit('notify::title');
    reply('invalidate', {active:false});
    flush();
    const slow = events.shift();
    assert.equal(JSON.parse(slow.args[0]).op, 'focus');
    assert(slow.timeout > 2000);
    slow.reply(delay);
    assert(!ext._mark.enabled);
    const probe = reply('recall', {active:true, current, recent:[current]});
    assert.equal(probe.seq, JSON.parse(slow.args[0]).seq + 1);
    assert(!probe.title && !probe.permissions);
    reply('invalidate', {active:false});
    flush();
    reply('focus', {active:true, current, recent:[current]});
    assert(ext._mark.enabled);
}
ext._mark.activate();
const marker = {...current, goal: 'Work', note: 'Try this'};
reply('mark', {mark: marker});
assert.match(ext._answer.text, /Your goal · Work/);
assert.equal(ext._view.mark.note, "Try this");
assert(!ext._mark.visible && ext._unmark.visible && ext._pause.visible);
assert.match(ext._now.content.text, /Window ref/);
assert(!ext._now.item.visible);
assert.match(ext._places.text, /Marked.*Novel/);
assert.match(ext._summary.text, /Offline/);
appWin.emit('notify::title');
reply('invalidate', {active: false});
cannotMark();
let historyOpened = 0;
const origOpenHistory = ext._phase.openHistory.bind(ext._phase);
ext._phase.openHistory = () => { historyOpened++; };
ext._pause.activate();
assert.equal(historyOpened, 1);
assert.equal(events.length, 0);
ext._phase.openHistory = origOpenHistory;
ext._clearSession.activate();
reply('off');
assert.equal(events.length, 0);
assert(!ext._view && !ext._clearSession.visible && ext._pause.visible);
ext._recoverFocus();
assert.equal(events.length, 0);
assert.equal(ext._phase.counts.dispatched, 0);
assert(!ext._focusConnected());
ext.disable();
assert.equal(settings.handlers.size + appWin.handlers.size + timers.size, 0);
console.log('PASS  Phase 3 panel, default deny, consent, mark, sources and purge');

let notify;
bus.signal_subscribe = (...args) => { notify = args.at(-1); return 1; };
ext.enable();
watcher.appear(':1.90');
reply('off');
ext._phase.permissions.set('novel.desktop', 'labels');
appWin.get_pid = () => 123;
ext._titles.activate();
reply('start');
reply('invalidate');
flush();
const pending = {...current, selection: 'pending',
    window_ref: JSON.parse(events[0].args[0]).window_ref};
assert.equal(reply('focus', {active: true, current: pending, recent: [pending]}).pid, 123);
cannotMark();
const signal = ['new', 1, pending.window_ref, pending.event_id];
const ready = () => notify(bus, ':1.90', null, null, null, {deepUnpack: () => [JSON.stringify(signal)]});
ready();
const enriched = {...pending, selection: 'observed', source: 'selected label', tab_label: 'Tab'};
reply('enrich', {current: enriched, recent: [enriched]});
assert.match(ext._now.content.text, /selected label/);
ext._mark.activate();
reply('mark', {mark: enriched});
const celebration = cosmetics.filter(e => e[1] === 'celebrate').length;
ext._mark.activate();
reply('mark', {mark: enriched});
assert.equal(cosmetics.filter(e => e[1] === 'celebrate').length, celebration);
appWin.emit('notify::main-monitor');
ready();
reply('invalidate', {active: false});
assert.equal(events.length, 0);
flush();
const lateV2 = events.shift();
sessionMode.isLocked = true;
sessionMode.emit('updated');
reply('off');
lateV2.reply({...state, current: enriched});
assert(!ext._view);
assert.doesNotMatch(ext._now.content.text, /Tab/);
sessionMode.isLocked = false;
ext.disable();
assert.equal(appWin.handlers.size + timers.size + settings.handlers.size, 0);
console.log('PASS  Phase 3 selection validation, single celebration, stale callback and lock purge');

settings.get_string = () => 'apps';
settings.get_boolean = key => key === 'all-apps';
ext.enable();
watcher.appear(':1.91');
reply('off');
assert.equal(events.length, 0, 're-enable must stay paused');
context.global.get_window_actors = () => [{meta_window: appWin}, {meta_window: appWin}];
reads = 0;
assert.equal(ext._phase.openApps()['novel.desktop'], 'Novel');
assert.equal(reads, 0);
ext._apps.activate();
assert.equal(reply('start').all_apps, true);
reply('invalidate');
flush();
assert.equal(reply('focus').title, '');
assert.equal(reads, 0);
settings.get_boolean = () => false;
settings.emit('changed::all-apps');
reply('off');
{
    const panel = ext._phase;
    assert.equal(windowTracker.handlers.size, 0);
    panel.permissions.set('hidden.desktop', 'ignore');
    panel.permissions.set('limited.desktop', 'apps');
    panel.monitorAll.activate();
    const start = reply('start');
    assert.equal(start.mode, 'titles');
    assert.equal(start.all_apps, true);
    assert.equal(start.permissions['hidden.desktop'], 'ignore');
    assert.equal(settings.get_boolean('all-apps'), false);
    reply('invalidate');
    flush();
    assert.equal(reply('focus').title, 'Title');
    assert.match(ext._status.text, /All apps this session/);
    const register = w => {
        w.get_app_info = () => ({get_id: w.get_id, get_executable: () => 'editor', get_categories: () => 'TextEditor;', get_display_name: w.get_wm_class});
    };
    reads = 0;
    for (const id of ['hidden', 'limited']) {
        register(focus(id, 'Do not read'));
        reply('invalidate');
        flush();
        if (id === 'hidden')
            reply('gap');
        else
            assert.equal(reply('focus').title, '');
    }
    // A newly launched app can receive focus before a desktop entry is available.
    const newcomer = focus('late', 'New window');
    reply('invalidate');
    flush();
    reply('gap');
    assert.equal(reads, 0);
    register(newcomer);
    windowTracker.emit('tracked-windows-changed');
    reply('invalidate');
    flush();
    const observed = reply('focus');
    assert.equal(observed.app_id, 'late.desktop');
    assert.equal(observed.title, 'New window');
    assert.equal(reads, 1);
    const updates = [];
    panel.child = {get_identifier: () => '123'};
    panel.publish = (_v, _p, apps) => { if (apps) updates.push(apps); };
    panel.command({op: 'app-page', data: {visible: true}});
    context.global.get_window_actors = () => [appWin, newcomer].map(meta_window => ({meta_window}));
    windowTracker.emit('tracked-windows-changed');
    windowTracker.emit('tracked-windows-changed');
    flush();
    assert.equal(updates.length, 1);
    assert.equal(updates[0]['late.desktop'], 'late');
    assert.equal(reads, 1, 'refresh must not read window titles');
    context.global.get_window_actors = () => [{meta_window: appWin}];
    windowTracker.emit('tracked-windows-changed');
    flush();
    assert.equal(updates[1]['late.desktop'], undefined);
    assert.equal(events.length, 0);
    windowTracker.emit('tracked-windows-changed');
    ext._keep.activate();
    reply('off');
    flush();
    assert.equal(windowTracker.handlers.size, 0);
    assert.equal(panel.permissions.all, false);
    assert.equal(panel.appsTimer, 0);
    assert.equal(newcomer.handlers.size, 0);
    assert.equal(panel.permissions.entries.get('hidden.desktop'), 'ignore');
    panel.child = null;
    delete panel.publish;
    win = appWin;
}
console.log('PASS  One-click all apps, delayed identification, restrictions, automatic inventory and pause');
ext._phase.requestId = appWin.get_id();
ext._phase.requestWindow = appWin;
ext._phase.addTitle.activate();
const grants = reply('start').matches;
assert.equal(grants[0].title, 'Title');
reply('invalidate');
flush();
assert.equal(reply('focus').window_ref, grants[0].window_ref);
appWin.title = 'Unapproved';
appWin.emit('notify::title');
reply('invalidate');
flush();
assert(!JSON.stringify(reply('gap')).includes('Unapproved'));
ext._keep.activate();
reply('off');
assert.equal(events.length, 0);
assert.equal(ext._phase.matches.length, 0);
ext.disable();
assert.equal(appWin.handlers.size + timers.size + settings.handlers.size, 0);
console.log('PASS  All apps, private app picker, scope reset and exact title restrictions');

const Login = vm.runInNewContext(source + '\nWhereWasI', {...context});
const loginExt = new Login();
loginExt.getSettings = () => settings;
loginExt.enable();
watcher.appear(':1.92');
assert.equal(events.length, 1);
reply('off');
assert.equal(reply('start').mode, 'apps');
reply('invalidate');
flush();
reply('gap');
assert.match(loginExt._status.text, /No apps approved/);
loginExt._keep.activate();
reply('off');
assert.equal(events.length, 0);
watcher.appear(':1.93');
reply('off');
assert.equal(events.length, 0);
loginExt.disable();
console.log('PASS  Startup follows confirmed reset once, service replacement stays paused');

// The probe goes through the real GJS panel and never resends title or app content.
settings.get_boolean = key => ['history','all-apps'].includes(key);
GLib.get_monotonic_time = () => 4000000;
ext.enable();
watcher.appear(':1.95');
reply('off');
reads = 0;
ext._apps.activate();
reply('start');
reply('invalidate');
flush();
const reading = {...current, title: '', window_ref: JSON.parse(events[0].args[0]).window_ref};
reply('focus', {current:reading, active:true, recent:[reading]});
function expectProbe(activity) {
    const msg = events.shift();
    assert.equal(msg.method, 'History');
    const data = JSON.parse(msg.args[0]);
    assert.equal(data.activity, activity);
    assert.equal(data.event, reading.event_id);
    assert(!('title' in data || 'app' in data));
    msg.reply({status:'Recording history'});
}
expectProbe('unknown');
ext._idleMonitor = {get_idletime: () => 65000};
ext._phase.pulse();
expectProbe('idle');
ext._idleMonitor.get_idletime = () => 0;
ext._phase.pulse();
expectProbe('foreground');
assert.equal(reads, 0);
ext._keep.activate();
expectProbe('boundary');
reply('off');
assert.equal(events.length,0);
ext.disable();
assert.equal(settings.handlers.size + timers.size + appWin.handlers.size,0);
console.log('PASS  History probes, idle states, app-only restrictions and pause without disk deletion');

// Individual saved grants must handle focus arriving before the desktop entry.
settings.get_boolean = () => false;
settings.get_value = () => ({deepUnpack: () => ({'later.desktop': 'titles'})});
ext.enable();
watcher.appear(':1.96');
reply('off');
const delayed = focus('later', 'Public worksheet');
reads = 0;
ext._titles.activate();
reply('start');
reply('invalidate');
flush();
reply('gap');
assert.equal(reads, 0);
delayed.get_app_info = () => ({get_id: delayed.get_id, get_executable: () => 'editor',
    get_categories: () => 'TextEditor;', get_display_name: () => 'Later'});
windowTracker.emit('tracked-windows-changed');
reply('invalidate');
flush();
assert.equal(reply('focus').title, 'Public worksheet');
ext._keep.activate();
reply('off');
assert.equal(windowTracker.handlers.size, 0);
ext.disable();

// Settings may start only the paused session it displayed. A stale click must
// never grant access after pause, a lock, or a permissions change.
ext.enable();
watcher.appear(':1.97');
reply('off');
const panel = ext._phase;
panel.appPage = true;
panel.permissions.set('temporary.desktop', 'titles');
panel.command({op:'broad',session:null,data:{enabled:true,revision:panel.accessRevision}});
const broadStart = reply('start');
assert(broadStart.broad && broadStart.all_apps && panel.broad);
reply('invalidate');
panel.command({op:'broad',session:ext._view.session,data:{enabled:false}});
reply('off');
assert(!panel.broad && !panel.permissions.sessionAll);
panel.command({op:'context-all',session:null,data:{enabled:true,revision:panel.accessRevision-1}});
assert.equal(events.length,0);
panel.command({op:'context-all',session:null,data:{enabled:true,revision:panel.accessRevision}});
const contextStart = reply('start');
assert(contextStart.context_all && contextStart.broad && contextStart.all_apps);
assert.match(panel.status('titles'), /Context across apps/);
reply('invalidate');
panel.command({op:'context-all',session:ext._view.session,data:{enabled:false,revision:panel.accessRevision}});
reply('off');
assert(!panel.permissions.contextAll && !panel.broad);
const startSaved = panel.observationHealth(null).startRevision;
assert(Number.isInteger(startSaved));
const command = {op:'start-saved', data:{revision:startSaved, mode:'titles'}, session:null};
panel.command(command);
const savedStart = reply('start');
assert.equal(savedStart.permissions['later.desktop'],'titles');
assert(!savedStart.all_apps);
assert(!('temporary.desktop' in savedStart.permissions));
reply('invalidate');
panel.command(command);
assert.equal(events.length,0);
ext._keep.activate();
reply('off');
panel.command(command);
assert.equal(ext._mode, 'off');
assert.equal(events.length,0);
ext.disable();
console.log('PASS  Settings starts saved access only while paused and rejects stale requests');

// Exercise the actual Panel deadline, acknowledgement and teardown with fake actors.
{
    const p = Object.create(Object.getPrototypeOf(panel));
    const menu = new Signals();
    const icons = [new Signals(), new Signals(), new Signals()];
    context.Main.panel.statusArea = {screenSharing:icons[0],screenRecording:icons[1],
        quickSettings:{_remoteAccess:{_indicator:icons[2]}}};
    const dot = {visible:false, mapped:true};
    const pet = {active:true, menu, stage:{mapped:true}, dot, settings:{get_boolean:()=>true},
        conversation:{revision:1}, bubble:{visible:false}};
    const current = {app_id:'random.desktop',event_id:'event',window_ref:'window',title:'Fixture'};
    win = {is_fullscreen:()=>false};
    const v = {active:true,mode:'titles',session:'s',build:'6.7.6',generation:1,current};
    const o = p.owner = {_view:v,_window:win,_generation:1,_live:true,_idleWatch:1,_pid:1,
        _idleMonitor:{get_idletime:()=>0},_character:pet,_canStart:()=>true};
    p.returnItem = {};
    p.sample = () => ({...current,pid:1});
    p.notifications = Object.assign(new Signals(),{get_boolean:()=>true});
    p.settings = {get_boolean:()=>false,get_string:()=>'cue'};
    context.global.backend = {get_core_idle_monitor:()=>o._idleMonitor};
    GLib.get_monotonic_time = ()=>1;
    let shown = 0;
    p.history = (data, cb) => {
        if (data.action === 'shown') shown++;
        cb({offer:true,ok:true});
    };
    const start = () => p.acceptedReturn('enrich',{...v,reminder:{candidate:'r',delay:5000}});
    const initial = timers.size;
    const progress = {quick:true, active:true, mode:'cue', reason:'away', anchor:true,
        awayMs:2500, awayTarget:15000, stableMs:0, stableTarget:3000};
    o._face = {};
    p.setReturnStats(progress);
    assert.equal(o._face.text,'Test · Away 2/15s');
    assert.equal(timers.size,initial+1);
    GLib.get_monotonic_time = () => 12500001;
    flush();
    assert.equal(o._face.text,'Test · Return now');
    assert.equal(timers.size,initial);
    p.setReturnStats({...progress,reason:'returning'});
    assert.equal(o._face.text,'Test · Back 0/3s');
    p.cancelReturn(true,'idle');
    assert.equal(timers.size,initial);
    assert.equal(p.reminderStats.reason,'idle');
    p.setReturnStats(null);
    assert.equal(o._face.text,'(•ᴗ•)');
    const oldHistory = p.history;
    let send;
    p.history = (data,cb) => { send = cb; };
    p.command({op:'quick-start',session:'old'});
    assert(!send);
    p.command({op:'quick-start',session:v.session});
    o._generation++;
    send(progress);
    assert.equal(p.reminderStats,null);
    o._generation--;
    p.history = oldHistory;
    for (const key of ['_busy','_pending','_locked','_sleeping','_idle','_blank']) {
        o[key] = true;
        start();
        assert(!p.returning);
        o[key] = false;
    }
    for (let i=0; i<1000; i++) {
        start();
        start();
        assert.equal(timers.size,initial+1);
        p.cancelReturn();
    }
    assert.equal(timers.size,initial);
    assert.equal(icons[0].handlers.size + menu.handlers.size + p.notifications.handlers.size,0);
    start();
    flush();
    assert(dot.visible && shown === 1);
    icons[0].visible = true;
    icons[0].emit('notify::visible');
    assert(!dot.visible && !p.returning && timers.size === initial);
    assert(p.cooldown(true));
    p.lastTestDisplay = true;
    GLib.get_monotonic_time = () => 42500001;
    assert(!p.cooldown(true) && p.cooldown(false));
    // A07, A08, A20, A24. The idle signal is aggregate time only.
    icons[0].visible = false;
    p.settings.settings_schema = {has_key:()=>true};
    let idle = 2999, wake = null;
    o._idleMonitor = {
        get_idletime:()=>idle,
        add_idle_watch(ms,fn) { assert.equal(ms,3000); assert(!wake); wake=fn; return 7; },
        remove_watch(id) { assert.equal(id,7); wake=null; },
    };
    const away = () => {
        p.lastDisplay = null;
        p.acceptedReturn('focus',{...v,reminder:{kind:'away',candidate:'a',delay:15000,limit:15000}});
        flush();
    };
    const before = shown;
    away();
    assert(wake && !dot.visible && timers.size===initial+1);
    idle=4000;
    wake();
    flush();
    assert(dot.visible && shown===before+1 && !wake);
    p.cancelReturn();
    idle=3000;
    away();
    assert(dot.visible && shown===before+2);
    p.cancelReturn();
    for (idle of [-1,60000]) {
        away();
        assert(!dot.visible && !p.returning);
    }
    idle=2999;
    away();
    flush();
    assert(!wake && !dot.visible && !p.returning);
    for (let i=0;i<1000;i++) {
        away();
        assert(wake);
        p.cancelReturn();
        assert(!wake && timers.size===initial);
    }
    assert.equal(icons[0].handlers.size + menu.handlers.size + p.notifications.handlers.size,0);
    for (const k of ['_locked','_sleeping','_blank','_busy','_idle','_pending']) {
        o[k]=true;
        away();
        assert(!p.returning);
        o[k]=false;
    }
    const monitor=o._idleMonitor;
    o._idleMonitor=null;
    away();
    assert(!p.returning);
    o._idleMonitor=monitor;
    idle=3000;
    for (const k of ['held','fullscreen']) {
        pet[k]=true;
        away();
        assert(!dot.visible);
        pet[k]=false;
    }
    p.notifications.get_boolean=()=>false;
    away();
    assert(!dot.visible);
    p.notifications.get_boolean=()=>true;
    pet.active=false;
    away();
    assert(!dot.visible);
    pet.active=true;
    p.acceptedReturn('focus',{...v,build:'6.0.2',reminder:{kind:'away',candidate:'old',delay:1}});
    assert(!p.returning && !dot.visible);
    assert.equal(shown,before+2);
    // Phase 6.5. Same local-time boundaries as the service, including overnight.
    p.activityItem = {label:{}};
    pet.conversation.quiet = () => {};
    p.quietRange = [1320,420];
    for (let i = 0; i < 1440; i++)
        assert.equal(p.quietHours(new Date(2026,0,20,0,i)), i < 420 || i >= 1320);
    p.quietRange = [510,1020];
    for (let i = 0; i < 1440; i++)
        assert.equal(p.quietHours(new Date(2026,0,20,0,i)), i >= 510 && i < 1020);
    p.quietRange = false;
    p.lastDisplay = null;
    start();
    flush();
    assert(dot.visible);
    let timing = [10,10,true,60,60];
    p.settings.get_value = () => ({deepUnpack:()=>timing});
    p.readReminderTiming(true);
    assert(!dot.visible && !p.returning && !p.available() && !p.quietTimer);
    start();
    assert(!p.returning);
    timing = [10,45,true,1320,420];
    p.readReminderTiming(true);
    const one = p.quietTimer;
    assert(one && timers.has(one));
    p.readReminderTiming(true);
    assert(!timers.has(one) && timers.has(p.quietTimer));
    timing = [10,45,false,1320,420];
    p.readReminderTiming(true);
    assert(!p.quietHours() && !p.quietTimer && timers.size === initial);
    let reply, result, delivered = false;
    p.history = (data,callback) => {
        if (data.op === 'activities') reply = callback;
        else result = data;
    };
    p.activity({action:'list',automatic:'login'}, () => { delivered = true; });
    p.timingRevision++;
    reply({revision:1,reservation:'old',goals:[]});
    assert.equal(result.action, 'abort-prompt');
    assert(!delivered);
    p.reminderStats = {muteRevision:'fresh'};
    result = null;
    p.command({op:'unmute-work',session:v.session,data:{revision:'stale'}});
    assert(!result);
    p.command({op:'unmute-work',session:v.session,data:{revision:'fresh'}});
    assert.equal(result.action,'unmute-work');
    assert.equal(result.revision,'fresh');
    console.log('PASS  Quiet boundaries, stale login, dot removal, timer cleanup and mute scope');
    console.log('PASS  A07 A08 A20 A24 A26 away idle gate, deadlines, vetoes, cleanup and version mismatch');
    console.log('PASS  Quick progress, stale controls, callback cleanup and regular cooldown');
    console.log('PASS  Return deadline, 1000 cancellations, single display and sharing veto');

    // Stage B: askDoodle routes inline when character is active; falls back to Settings when hidden.
    let openedInline = 0, openedSettings = 0;
    p.open = () => openedSettings++;
    pet.active = true;
    pet.fullscreen = false;
    pet.settings = {get_boolean: () => true};
    pet.conversation = {...pet.conversation, openAsk: () => openedInline++, clear: () => {}};
    p.askDoodle();
    assert.equal(openedInline, 1);
    assert.equal(openedSettings, 0);
    pet.settings = {get_boolean: () => false};
    p.askDoodle();
    assert.equal(openedInline, 1);
    assert.equal(openedSettings, 1);
    pet.active = false;
    pet.settings = {get_boolean: () => true};
    p.askDoodle();
    assert.equal(openedSettings, 2);

    // Stage B: repeated follow-up queries never leak Ready subscriptions.
    let subscribed = 0, unsubscribed = 0;
    p.questionSerial = 0;
    o._bus = {
        signal_subscribe: () => ++subscribed,
        signal_unsubscribe: () => unsubscribed++,
    };
    o._owner = ':1.9';
    p.history = () => {};
    p.publish = () => {};
    pet.active = true;
    pet.fullscreen = false;
    pet.conversation.beginQuestion = () => {};
    pet.conversation.showQuestion = () => {};
    for (let i = 0; i < 20; i++)
        p.question({action: 'search', question: 'Q' + i, fromBubble: true});
    assert.equal(subscribed - unsubscribed, 1);
    p.stopQuestion();
    assert.equal(subscribed - unsubscribed, 0);
    const accepted = {reply: {state: 'answered'}, expires: Date.now() / 1000 + 450};
    p.armQuestion(accepted);
    assert(delays.at(-1) > 400000);
    p.armQuestion({...accepted, reply: {state: 'failed', earlier_answer: 'Last good answer'}});
    assert(delays.at(-1) > 400000);
    p.armQuestion({...accepted, ticket: 'short'});
    assert(delays.at(-1) <= 90000);
    const originalTimer = p.questionTimer;
    p.questionOpen = p.settingsOnly = true;
    p.questionResult = {ticket: 'old', preview: 'exact request', frozenActivity: true,
        reply: {state: 'review', retry_allowed: true}, turnId: 'turn', attemptId: 'attempt'};
    let rendered = 0;
    pet.conversation.showQuestion = () => rendered++;
    p.questionFocusChanged();
    const frozen = p.questionResult;
    assert(frozen.refreshReview && !frozen.ticket && frozen.preview === 'exact request');
    assert.equal(rendered, 0);
    p.questionFocusChanged();
    assert.equal(p.questionResult, frozen);
    assert.equal(p.questionTimer, originalTimer);
    let refresh = null;
    p.history = data => { refresh = data; };
    p.question({action: 'confirm', ticket: 'old'}, true);
    assert.equal(refresh, null);
    p.question({action: 'retry', turnId: 'turn', attemptId: 'attempt'}, true);
    assert.equal(refresh.action, 'retry');
    assert(!refresh.ticket);
    p.stopQuestion();
    // A cancelled activity request leaves a neutral explanation, never stale evidence.
    let callback;
    p.history = (_, deliver) => { callback = deliver; };
    p.question({action: 'search', question: 'Earlier'});
    o._generation++;
    callback({ticket:'stale',preview:'Old evidence',status:'Answer ready'});
    assert.match(p.questionResult.status, /Focus changed/);
    assert(!JSON.stringify(p.questionResult).includes('Old evidence'));
    p.stopQuestion();
    console.log('PASS  Inline Ask routing, hidden fallback and Ready subscription cleanup');

    // Screenshot requests can only come from Session. No send action in the bubble.
    p.child = {};
    p.question({action:'search', question:'/screen', fromBubble:true});
    assert(p.focusScreen);
    const seen = [];
    p.history = (data, deliver) => { seen.push(data); callback = deliver; };
    p.command({op:'hybrid', data:{action:'screen', image:'fixture', question:'Color?'},
        session:o._view?.session ?? null});
    assert.equal(seen.at(-1).action, 'screen');
    assert(p.settingsOnly);
    callback({ticket:'one', imageHash:'abc', independent:true, reply:{state:'review'}});
    p.question({action:'confirm-gen',ticket:'one'});
    assert.equal(seen.length, 1);
    p.command({op:'hybrid',data:{action:'confirm-gen',ticket:'one'},session:o._view?.session ?? null});
    assert.equal(seen.at(-1).action,'confirm-gen');
    assert(!seen.at(-1).image);
    const previousRenders = rendered;
    callback({reply:{state:'answered', source:'screen',message:'Blue.'}, independent:true});
    assert.equal(rendered,previousRenders+1);
    p.stopQuestion();
    console.log('PASS  Screenshot review in GTK only, answer appears in the bubble');
    // Stage 6.6.1: Panel never sends bare confirm:true deletion; rejects legacy forget command.
    let sentOps = [];
    p.history = data => sentOps.push(data);
    p.child = {};
    p.publish = () => {};
    p.owner._sleeping = p.owner._locked = p.owner._blank = false;
    p.owner._live = true;
    p.command({op: 'history', data: {op: 'forget', scope: {everything: true}, confirm: true}});
    assert.equal(sentOps.length, 0);
    p.command({op: 'history', data: {op: 'confirm-forget', ticket: 'forged'}});
    assert.equal(sentOps.length, 0);
    // Active-mode confirm-forget must send confirm-forget BEFORE _setMode('off')
    // (otherwise archive.stop() bumps self.epoch and expires the ticket).
    const order = [];
    const origSetMode = p.owner._setMode;
    const origPublish = p.publish;
    let savedCb = null;
    p.owner._setMode = mode => order.push('setMode:' + mode);
    p.owner._answer = {text: ''};
    p.owner._status = {text: ''};
    p.publish = (_v, _a, _l, extra) => order.push(['publish', extra]);
    p.history = (data, cb) => {
        order.push('history:' + data.op);
        if (cb)
            savedCb = cb;
    };
    p.command({op: 'history', data: {op: 'prepare-forget', scope: {everything: true}}});
    assert.equal(order[0], 'history:prepare-forget');
    savedCb({ticket: 't-123', key: 'everything', label: 'all saved activity'});
    order.length = 0;
    p.command({op: 'history', data: {op: 'confirm-forget', ticket: 't-123'}});
    p.command({op: 'history', data: {op: 'confirm-forget', ticket: 't-123'}}); // Double-click replay blocked.
    assert.equal(order[0], 'history:confirm-forget');
    assert(!order.includes('setMode:off'));
    savedCb({status: 'Deletion confirmed · paused', quarantined: false});
    assert(order.includes('setMode:off'));
    order.length = 0;
    p.history = (data, cb) => {
        order.push('history:' + data.op);
        if (cb)
            cb({status: 'Deletion unconfirmed', detail: 'I couldn’t confirm whether the deletion finished. Check saved history when the service reconnects.'});
    };
    p.eraseTicket = 't-456';
    p.command({op: 'history', data: {op: 'confirm-forget', ticket: 't-456'}});
    assert.match(p.owner._answer.text, /couldn’t confirm whether the deletion finished/);
    p.owner._setMode = origSetMode;
    p.publish = origPublish;
    console.log('PASS  6.6.1 panel blocks bare confirm:true, forged/replay tickets, and keeps confirm-forget ordering');
}
