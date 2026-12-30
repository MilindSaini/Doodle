// Extend the supplied animation kit's simulated clock with input, settings,
// asynchronous texture loads, per-monitor geometry and real production modules.
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';

let ms = 0, serial = 0, fullscreen = -1, grab = null;
const timers = new Map(), chrome = new Set(), loads = [];
class Actor {
    signals = new Map();
    children = [];
    visible = true;
    label = {};
    constructor(props) { if (typeof props === 'object') Object.assign(this, props); }
    connect(signal, fn) { this.signals.set(++serial, {signal, fn}); return serial; }
    disconnect(id) { assert(this.signals.delete(id)); }
    emit(signal, ...args) {
        for (const s of [...this.signals.values()])
            if (s.signal === signal) s.fn(this, ...args);
    }
    add_child(child) { this.children.push(child); }
    get_child_at_index(i) { return this.children[i]; }
    get_n_children() { return this.children.length; }
    set_position(x, y) { this.x = x; this.y = y; }
    set_size(w, h) { this.width = w; this.height = h; }
    set_scale(x, y) { this.scale = [x, y]; }
    set_pivot_point() {}
    destroy_all_children() { for (const child of this.children) child.destroy(); this.children = []; }
    add_style_pseudo_class(name) { this.pseudo = name; }
    remove_all_transitions() {}
    ease({onComplete}) { onComplete?.(); }
    grab_key_focus() { global.stage.focus = this; }
    setSensitive(value) { this.enabled = value; }
    setToggleState(value) { this.state = value; }
    get_preferred_width() { return [0, 300]; }
    get_preferred_height() { return [0, 70]; }
    show() { this.visible = true; }
    hide() { this.visible = false; }
    destroy() { this.destroyed = true; this.signals.clear(); }
    addMenuItem() {}
    addAction(name, fn) { return Object.assign(new Actor(), {activate: fn}); }
    open() { this.isOpen = true; }
}
class SubMenu extends Actor { menu = new Actor(); }
class Settings extends Actor {
    values = {visible: true, size: 1, animate: true, wander: false, bubbles: true,
        'hide-fullscreen': true, 'walk-interval': 120, position: [-1, -1, -1]};
    get_boolean(key) { return this.values[key]; }
    get_int(key) { return this.values[key]; }
    get_value(key) { return {deepUnpack: () => this.values[key]}; }
    set_boolean(key, value) { this.values[key] = value; this.emit('changed', key); }
    set_int(key, value) { this.set_boolean(key, value); }
    set_value(key, variant) { this.set_boolean(key, variant.value); }
    reset(key) { this.set_boolean(key, [-1, -1, -1]); }
}
const GLib = {
    idle_add(priority, fn) { return GLib.timeout_add(priority, 1, fn); },
    get_monotonic_time: () => 1000 * ms,
    timeout_add(priority, delay, fn) {
        assert(delay > 0);
        timers.set(++serial, {fn, due: ms + delay});
        return serial;
    },
    Source: {remove(id) { assert(timers.delete(id)); }},
    Variant: class { constructor(type, value) { this.value = value; } },
};
function tick(delta) {
    ms += delta;
    for (const [id, timer] of [...timers])
        if (timer.due <= ms && timers.delete(id)) timer.fn();
}
const motion = Object.assign(new Actor(), {enable_animations: true, drag_threshold: 6});
const theme = Object.assign(new Actor(), {scale_factor: 1});
const cache = {
    load_sliced_image(file, gw, gh, w, h, zoom, resolution, ready) {
        assert.deepEqual([gw, gh, w, h, zoom, resolution], [128, 192, 128, 192, 1, 1]);
        const actor = new Actor();
        actor.children = Array.from({length: 32}, () => new Actor({visible: false}));
        loads.push({file, actor, ready});
        return actor;
    },
};
class Entry extends Actor {
    text = '';
    cursor = 0;
    selection = [0, 0];
    clutter_text = new Actor();
    constructor(props) {
        super(props);
        this.clutter_text.connect = this.connect.bind(this);
        this.clutter_text.disconnect = this.disconnect.bind(this);
        this.clutter_text.emit = this.emit.bind(this);
        this.clutter_text.grab_key_focus = () => this.grab_key_focus();
    }
    get_text() { return this.text; }
    set_text(value) { this.text = value; this.cursor = value.length; this.selection = [value.length, value.length]; this.emit('text-changed'); }
}
const St = {BoxLayout: Actor, ScrollView: Actor, Icon: Actor, PolicyType: {}, Widget: Actor, Button: Actor, Entry, Label: class extends Actor {clutter_text = {};},
    ThemeContext: {get_for_stage: () => theme}, Settings: {get: () => motion},
    TextureCache: {get_default: () => cache}, SystemColorScheme: {PREFER_DARK: 1}};
const monitors = [{x: 0, y: 0, width: 1200, height: 800}, {x: -800, y: -200, width: 800, height: 600}];
const layout = Object.assign(new Actor(), {monitors, primaryMonitor: monitors[0], primaryIndex: 0,
    getWorkAreaForMonitor(i) {
        const m = this.monitors[i];
        return {...m, y: m.y + 32, height: m.height - 80};
    },
    addChrome(actor, params) {
        if (shell.PACKAGE_VERSION === '50.1')
            assert(!('affectsInputRegion' in params));
        else
            assert.equal(params.affectsInputRegion, false);
        chrome.add(actor);
    },
    removeChrome(actor) { assert(chrome.delete(actor)); }});
const Main = {layoutManager: layout, sessionMode: new Actor(), overview: new Actor({visible: false})};
const global = {display: Object.assign(new Actor(), {get_monitor_in_fullscreen: i => fullscreen === i, get_focus_window: () => global._focusWindow ?? null}),
    get_pointer: () => [0, 0, 0],
    stage: {get_key_focus() { return this.focus; }, grab() {
        assert(!grab);
        grab = Object.assign(new Actor(), {is_revoked: () => false, dismiss() { grab = null; }});
        return grab;
    }}};
const PopupMenu = {PopupSubMenuMenuItem: SubMenu, PopupSwitchMenuItem: Actor, PopupSeparatorMenuItem: Actor};
const source = ['player', 'movement', 'interaction', 'sprites', 'conversation', 'bubble', 'character']
    .map(name => fs.readFileSync('gnome/character/' + name + '.js', 'utf8')
        .replace(/^import .*$/gm, '').replace(/^export /gm, '')).join('\n');
const shell = {PACKAGE_VERSION: '46.0', GLib, Main, St, global, PopupMenu,
    Clutter: {FixedLayout: Actor, AnimationMode: {}, EVENT_STOP: true, EVENT_PROPAGATE: false, KEY_Escape: 1, KEY_Down: 2, KEY_Return: 3, KEY_Tab: 4, KEY_ISO_Left_Tab: 5, ModifierType: {SHIFT_MASK: 1, BUTTON1_MASK: 256}},
    Pango: {WrapMode: {WORD_CHAR: 1}, EllipsizeMode: {NONE: 0}}};
const {Character, Player, geometry, walk, restore, bound, positionBubble, recallCard, resultCard, revealGroups} = vm.runInNewContext(
    source + '\n({Character, Player, geometry, walk, restore, bound, positionBubble, recallCard, resultCard, revealGroups})', shell);

const player = new Player();
player.setMood('focus', 0);
assert.equal(player.sample(2100).frame, 1);
player.setMood('focus', 2100);
assert.equal(player.sample(2100).frame, 1);
player.play('celebrate', 2200, 3);
assert(!player.play('welcome', 2300, 2));
assert(!player.play('celebrate', 2350, 3));
player.pause(2400);
assert.equal(player.sample(7000).frame, 3);
player.resume(7000);
assert.equal(player.sample(7000).frame, 3);
player.play('pout', 7100, 4, 2);
assert.equal(player.sample(7600).frame, 16);
assert.equal(player.sample(8100).name, 'focus');
assert.throws(() => player.play('missing', 0));
assert.throws(() => player.play('walk', 0, 1, 0));
console.log('PASS  Loop phase, duplicate suppression, pause, speed, priority and interruption');

for (const monitor of monitors) {
    for (const scale of [1, 1.25, 2]) {
        const box = geometry(monitor, 96, scale);
        const from = restore(box, -1, -1, 14 * scale);
        const to = bound(box, -5000, 4000);
        for (let i = 0; i <= 100; i++) {
            const pos = walk({from, to, roundTrip: true}, i / 100);
            assert(pos.x >= box.left && pos.x <= box.right && pos.y >= box.top && pos.y <= box.bottom);
        }
    }
}
const prefs = new Settings();
const directory = {get_child(name) { return name.endsWith('.png') ? name : this; }};
const extension = {getSettings: () => prefs, dir: directory};
const menu = new Actor();
let recalls = 0;
const pet = new Character(extension, menu, () => recalls++);
pet.start();
assert.equal(chrome.size, 2);
assert.deepEqual([pet.stage.width, pet.stage.height, pet.stage.x, pet.stage.y], [96, 144, 1090, 594]);
assert(!pet.stage.reactive && !pet.stage.can_focus);
assert(pet.input.hit.width > pet.stage.width / 2 && pet.input.hit.width < pet.stage.width);
pet.setMood('focus');
loads[1].ready();
loads[0].ready();
assert.equal(pet.sprites.current, loads[1].actor);
for (const name of ['focus','curious','welcome','sleep','think','pout','celebrate','walk']) {
    pet.play(name, true);
    const atlas = loads.find(item => item.file === name + '.png');
    atlas.ready();
    assert.equal(timers.size, 1);
    tick(1000);
    const frame = name === 'sleep' ? 8 : 16;
    assert.equal(pet.sprites.frame, atlas.actor.children[frame]);
    assert.equal(atlas.actor.children.filter(a => a.visible).length, 1);
    if (name === 'walk') {
        assert(pet.point.x < pet.home.x);
        tick(600);
        assert(!pet.point.left);
    }
    tick(3100);
    assert.equal(pet.sprites.current, loads[1].actor);
    assert.equal(pet.point.x, pet.home.x);
}
assert.equal(loads.length, 8);
assert.equal(timers.size, 1);
console.log('PASS  Eight atlas selections, late load, one visible frame, walk and return to mood');

const input = pet.input.hit;
const event = (x, y, button = 1, mask = 256) => ({
    get_coords: () => [x, y], get_button: () => button, get_state: () => mask,
});
const press = () => input.emit('button-press-event', event(pet.point.x + 36, pet.point.y + 60));
const release = (x = pet.point.x + 36, y = pet.point.y + 60) =>
    input.emit('button-release-event', event(x, y));
// Dropped release must never leave the entire desktop captured or Doodle paused.
press();
assert(pet.held);
assert(!grab, 'Doodle took an explicit Shell stage grab on press');
tick(6000);
assert(!pet.held);
release();
assert.equal(recalls, 0);
press();
input.emit('motion-event', event(10, 10, 1, 0));
assert(!pet.held);
release();
assert.equal(recalls, 0);
const savedPosition = prefs.values.position;
press();
global.get_pointer = () => [0, 0, 256];
tick(5500);
assert(pet.held, 'a pause while holding the mouse must not end the gesture');
global.get_pointer = () => [0, 0, 0];
pet.input.cancel();
press();
tick(4000);
input.emit('motion-event', event(120, 120));
tick(2000);
assert(pet.held && pet.input.dragging, 'active drag was cancelled by its first timeout');
assert.equal(timers.size, 1);
tick(3000);
assert(!pet.held && !pet.input.dragging);
assert.equal(prefs.values.position, savedPosition);
release();
assert.equal(recalls, 0);
console.log('PASS  Missing release, unpressed motion and drag inactivity recover without a stage grab');
press();
input.emit('motion-event', event(120, 120));
assert(pet.input.dragging && !grab);
input.emit('button-press-event', event(120, 120, 3));
assert(!pet.held && !menu.isOpen);
assert.equal(prefs.values.position, savedPosition);
assert.equal(timers.size, 1);
press();
release();
assert.equal(recalls, 1);
assert(!grab);
input.emit('button-press-event', event(1, 1, 3));
assert(menu.isOpen);
menu.isOpen = false;
press();
release(536, 460);
assert.deepEqual([pet.point.x, pet.point.y], [500, 400]);
assert.equal(recalls, 1);
press();
input.emit('motion-event', event(-789, -185));
release(-789, -185);
assert(!grab);
assert.equal(recalls, 1);
assert.equal(prefs.values.position[0], 1);
assert.deepEqual([pet.point.x, pet.point.y], [-800, -168]);
const click = key => pet.bubble.buttons.get(key).emit('clicked');
pet.say('Example only with several more words');
assert(pet.bubble.actor.x >= -800 && pet.bubble.actor.y >= -168);
click('answer');
assert.equal(pet.bubble.label.text, 'Example only with several more words');
click('more');
assert(!menu.isOpen && pet.bubble.actor.visible);
assert.equal(pet.bubble.rows.length, 6);
click('back');
tick(7100);
assert(pet.bubble.actor.visible);
click('close');
assert(!pet.bubble.visible);
pet.say('Requested context');
pet.reset();
assert.equal(pet.bubble.label, null);
press();
layout.monitors = [monitors[0]];
layout.emit('monitors-changed');
assert(!grab);
assert.equal(pet.index, 0);
assert(pet.point.x >= 0);
console.log('PASS  Click, menu, drag, negative coordinates, hotplug cancellation and bubble dismissal');

fullscreen = 0;
global.display.emit('in-fullscreen-changed');
assert(!pet.stage.visible);
assert.equal(timers.size, 0);
prefs.set_boolean('hide-fullscreen', false);
assert(pet.stage.visible);
assert.equal(timers.size, 0);
fullscreen = -1;
global.display.emit('in-fullscreen-changed');
pet.setMood('curious');
prefs.set_boolean('wander', true);
tick(151000);
assert(pet.path);
press();
pet.hide();
assert(!grab && !pet.stage.visible);
assert.equal(timers.size, 0);
pet.show();
motion.enable_animations = false;
motion.emit('notify::enable-animations');
assert.equal(timers.size, 0);
pet.play('walk', true);
assert(!pet.path);
tick(2200);
assert.equal(timers.size, 0);
motion.enable_animations = true;
motion.emit('notify::enable-animations');
Main.sessionMode.isLocked = true;
Main.sessionMode.emit('updated');
assert.equal(timers.size, 0);
assert(!pet.stage.visible);
Main.sessionMode.isLocked = false;
Main.sessionMode.emit('updated');
assert.equal(timers.size, 1);
pet.suspend(true);
assert.equal(timers.size, 0);
pet.suspend(false);
assert.equal(timers.size, 1);
pet.say('Example');
press();
pet.destroy();
loads[0].ready();
assert(!grab);
assert.equal(chrome.size + timers.size, 0);
for (const obj of [global.display, layout, Main.sessionMode, Main.overview, motion, theme, prefs])
    assert.equal(obj.signals.size, 0);
assert(loads.every(({actor}) => actor.destroyed));
console.log('PASS  Fullscreen, reduced motion, wandering, visibility, lock, suspend and resource cleanup');

for (const area of monitors) {
    for (const scale of [1, 1.25, 2]) {
        const box = geometry(area, 96, scale);
        for (const rx of [0, .5, 1]) {
            for (const ry of [0, .5, 1]) {
                const point = restore(box, rx, ry, 0);
                const p = positionBubble({area, box, point, scale}, true, 2000);
                assert(p.left >= area.x + 10 * scale && p.top >= area.y + 10 * scale);
                assert(p.left + p.width <= area.x + area.width - 10 * scale);
                assert(p.top + p.height <= area.y + area.height - 10 * scale);
            }
        }
    }
}
const complex = 'नमस्ते दुनिया 👩🏽‍💻 परिवार 👨‍👩‍👧 é <b>example</b>';
assert.equal(revealGroups(complex).join(''), complex);
assert.deepEqual(Array.from(revealGroups('a '.repeat(100))), []);
const text = 'a'.repeat(104) + '.py';
const place = {event_id: 'one', app: 'Visual Studio Code', filename: text, project: 'Doodle',
    monitor: 2, workspace: 1, at: '2026-12-17T16:45:00+05:30'};
assert.equal(recallCard('recall', {previous: place}).body,
    'You were looking at ' + text + ' in the Doodle project in VS Code.');
assert.equal(recallCard('last', {current: {app: 'Browser', at: place.at}}).body, 'You were last in Browser.');
assert.match(recallCard('last', {previous: place}).body, /no current/);
assert.match(recallCard('recall', {}, {last: {app: 'Browser', start_s: 1700000000}}).meta, /Earlier history/);
assert.equal(resultCard({body: 'unvalidated'}), null);
assert.equal(resultCard({kind: 'summary', body: complex, suggestion: 'Check'}).suggestion, 'Check');
assert.equal(resultCard({kind: 'links', body: complex, suggestion: 'bad'}).suggestion, null);
console.log('PASS  Monitor clamping, Unicode groups, full file hints, gaps, history and approved presentations');

const calls = [];
const snapshot = {session: 'test', current: place,
    previous: {app: 'Editor', title: complex, at: place.at}, mark: null};
const owner = {...extension, _generation: 1, _view: snapshot,
    _canMark: () => !owner._busy && !owner._pending,
    _canRemove: () => !owner._busy && !owner._pending,
    _phase: {act: (key, params) => calls.push([key, params])},
    _workAction(key, id) { calls.push([key, id]); return true; },
    _cancelReview() { calls.push(['rules']); snapshot.model = null; }};
shell.PACKAGE_VERSION = '50.1';
delete cache.load_sliced_image;
cache.load_file_async = () => new Actor();
const friend = new Character(owner, menu, () => assert.fail('legacy request'));
friend.start();
assert.equal(chrome.size, 2);
assert(friend.sprites.current.clip_to_allocation);
friend.sprites.draw('sleep', 31, 96, false);
assert.deepEqual([friend.sprites.frame.x, friend.sprites.frame.y], [-896, -576]);
const dialog = friend.conversation, surface = friend.bubble;
const choose = key => surface.buttons.get(key).emit('clicked');
const ack = (action, fields) => {
    Object.assign(snapshot, fields);
    dialog.accept(action, snapshot);
    dialog.refresh();
};
const keypress = key => global.stage.focus.emit('key-press-event',
    {get_key_symbol: () => key, get_state: () => 0});
friend.recall();
assert(surface.card.body.includes(complex));
assert(surface.timer);
surface.buttons.get('answer').grab_key_focus();
keypress(3);
assert.equal(surface.label.text, surface.card.body);
keypress(4);
assert.equal(global.stage.focus, surface.buttons.get('more'));
choose('more');
assert.deepEqual(Array.from(surface.rows, r => r.accessible_name), ['Last observed place', 'Marked work',
    'Where was I?', 'Remember this', 'Summarize my day', 'Review summary…']);
keypress(2);
assert.equal(global.stage.focus, surface.rows[1]);
keypress(1);
assert.equal(surface.card.page, 'recall');
choose('more');
choose('last');
assert(surface.card.body.includes(text));
assert.match(surface.card.meta, /Display 2 · Workspace 1/);
choose('more');
choose('marked');
assert.match(surface.card.body, /haven’t/);
owner._pending = true;
dialog.refresh();
assert(!surface.buttons.has('mark'));
choose('more');
assert(!surface.buttons.get('mark').reactive);
owner._pending = false;
dialog.refresh();
choose('recall');
assert.equal(surface.card.page, 'recall');
choose('more');
choose('ai');
assert.equal(calls.length, 0);
choose('more');
choose('mark');
assert.deepEqual(calls.pop(), ['mark', 'one']);
ack('mark', {mark: {...place, event_id: 'different'}});
assert.notEqual(surface.card.page, 'saved');
ack('unmark', {mark: null});
choose('mark');
ack('mark', {mark: {...place, goal: 'Fix', note: 'Test'}});
assert.equal(surface.card.page, 'saved');
assert.equal(surface.card.note, 'Test');
choose('more');
assert.equal(surface.rows[3].accessible_name, 'Remove marker');
choose('unmark');
ack('unmark', {mark: null});
assert.equal(surface.card.page, 'removed');
choose('more');
choose('review');
const preview = JSON.stringify({model: 'fake', messages: [complex.repeat(20)]});
const reviewState = {ticket: 't1', status: 'Provider', demo: true, model: 'fake', preview};
ack('preview', {model: reviewState});
assert.equal(surface.content.children[1].text, preview);
assert(!surface.timer);
choose('cancel');
assert.equal(surface.card.page, 'more');
assert.equal(calls.filter(([op]) => op === 'confirm').length, 0);
choose('back');
assert.equal(surface.card.page, 'removed');
choose('more');
choose('review');
ack('preview', {model: reviewState});
const confirm = surface.buttons.get('confirm');
confirm.emit('clicked');
confirm.emit('clicked');
assert.equal(calls.filter(([op]) => op === 'confirm').length, 1);
ack('confirm', {model: {pending: true}});
assert(friend.player.thinking && surface.timer);
choose('close');
assert(!surface.visible && !friend.player.thinking && !surface.timer);
ack('recall', {model: {stage: 'Model responded', kind: 'links', body: 'late'}});
assert(!surface.visible);
friend.recall();
choose('more');
choose('review');
ack('preview', {model: reviewState});
choose('confirm');
ack('confirm', {model: {pending: true}});
surface.buttons.get('cancel').grab_key_focus();
keypress(1);
assert.equal(surface.card.page, 'cancelled');
assert.equal(calls.at(-1)[0], 'rules');
assert(!friend.player.thinking && !surface.timer);
choose('review');
ack('preview', {model: reviewState});
choose('confirm');
ack('confirm', {model: {pending: true}});
ack('recall', {model: {stage: 'Model responded', kind: 'links', body: 'Verified words', count: 2}});
assert.equal(surface.card.heading, 'Related activity');
assert(!friend.player.thinking);
choose('more');
choose('review');
ack('preview', {model: reviewState});
dialog.invalidate();
assert(!surface.buttons.has('confirm') && !surface.card.preview);
friend.reset();
assert(!surface.label && !surface.visible && !dialog.review);
motion.enable_animations = false;
motion.emit('notify::enable-animations');
friend.recall();
assert.equal(surface.label.text, surface.card.body);
assert(!surface.timer);
friend.destroy();
assert.equal(chrome.size + timers.size, 0);
console.log('PASS  Six native actions, keyboard, marker identity, exact preview, single send, cancellation and teardown');

const daily = new Character(owner, menu, () => {});
daily.start();
const conversation = daily.conversation;
const activity = {goals:[], revision:'one', items:[]};
const beforeCheck = calls.length;
conversation.presentActivity('checkin', activity, true);
assert(!daily.bubble.buttons.has('switch'));
tick(13050);
assert(!daily.bubble.visible);
assert.equal(calls.length, beforeCheck);
conversation.presentActivity('checkin', activity);
daily.bubble.buttons.get('skip').emit('clicked');
assert.equal(calls.length, beforeCheck);
const evidence = {goals:[{id:'g1', name:complex, state:'paused'}], revision:'two',
    items:[{event_id:'one',origin_app:'app1',approved_label:'title 1'},
        {event_id:'two',origin_app:'app2',approved_label:'title 2'}],
    candidate:{ids:['one','two'], topic:'title', question:'Together?'}};
conversation.presentActivity('guess', evidence, true);
daily.bubble.buttons.get('why').emit('clicked');
assert(daily.bubble.card.body.includes('title 1') && daily.bubble.card.body.includes('title 2'));
conversation.invalidate();
assert(!daily.bubble.visible && !conversation.state);
let answer;
owner._phase.activity = (data, deliver) => {answer=deliver;};
conversation.activities('switch');
conversation.clear();
answer(evidence);
assert(!daily.bubble.visible);
const questions = [];
owner._phase.question = data => questions.push(data);
owner._phase.stopQuestion = () => questions.push('cancel');
const review = {ticket:'nonce', facts:['e1 · fictional'], endpoint:'https://example.invalid',
    model:'fixture', provider:'nvidia', status:'lexical', question:'question', preview:'{"exact":true}'};
conversation.showQuestion(review);
assert.equal(daily.bubble.card.preview, review.preview);
assert(daily.bubble.card.intro.includes(review.endpoint));
const staleSend = daily.bubble.buttons.get('send-question');
daily.bubble.buttons.get('exclude-0').emit('clicked');
assert.equal(questions[0].action,'exclude');
conversation.showQuestion({...review, ticket:'updated'});
staleSend.emit('clicked');
assert.equal(questions.length,1);
daily.bubble.buttons.get('send-question').emit('clicked');
assert.equal(questions[1].ticket,'updated');
conversation.invalidate();
assert.equal(questions.at(-1),'cancel');
assert(!daily.bubble.visible);
const natural = {...review, facts:['<b>original title'], details:['Keyword search', 'Local'],
    answer:{fact:'Permitted title', explanation:'Shared topic', suggestion:'Revisit?'}};
conversation.showQuestion(natural);
assert(daily.bubble.card.body.includes('Permitted title'));
assert(!daily.bubble.card.preview && !daily.bubble.buttons.has('send-question'));
daily.bubble.buttons.get('why-question').emit('clicked');
assert(daily.bubble.card.body.includes('<b>original title'));
daily.bubble.buttons.get('answer-question').emit('clicked');
daily.bubble.buttons.get('details-question').emit('clicked');
assert(daily.bubble.card.body.includes('Keyword search'));
daily.bubble.buttons.get('answer-question').emit('clicked');
const reviewButton = daily.bubble.buttons.get('review-question');
reviewButton.grab_key_focus();
const priorSends = questions.length;
reviewButton.emit('key-press-event', {get_key_symbol: () => 3});
assert.equal(questions.length, priorSends);
assert.equal(daily.bubble.card.preview, natural.preview);
daily.bubble.buttons.get('cancel').emit('clicked');
assert(!daily.bubble.visible);
conversation.showQuestion({...natural, revision: 'r1', members: [
    {label: 'Example', at: 1000, included: true, seconds: 37, reason: 'direct match'},
    {label: 'Maybe', at: 1100, included: false, seconds: 0, reason: 'possible semantic match'},
]});
daily.bubble.buttons.get('why-question').emit('clicked');
assert(daily.bubble.card.rows[0][1].includes('37 s included'));
assert(daily.bubble.card.rows[1][1].includes('Include Maybe'));
const adjust = daily.bubble.buttons.get('adjust-1');
adjust.emit('clicked');
assert.deepEqual({...questions.at(-1)}, {action:'adjust', revision:'r1', index:1});
conversation.showQuestion(natural);
const sentCount = questions.length;
adjust.emit('clicked');
assert.equal(questions.length, sentCount);
conversation.clear(true);
const ratings = new Map();
owner._phase.settings = {
    get_boolean: k => k === 'brief-answers' || k === 'count-feedback',
    get_uint: k => ratings.get(k) ?? 0,
    set_uint: (k, v) => { ratings.set(k, v); return true; },
};
conversation.showQuestion({...natural, ticket: null, ai: true,
    answer: {...natural.answer, interpretation:'The titles suggest an interest in solar energy topics.'}});
assert(daily.bubble.card.body.includes('solar energy topics.'));
assert(!daily.bubble.card.body.includes('Permitted title'));
daily.bubble.buttons.get('details-question').emit('clicked');
daily.bubble.buttons.get('rate-up').emit('clicked');
conversation.action('rate-up');
assert.equal(ratings.get('useful-count'), 1);
assert.equal(ratings.size, 1);
conversation.showQuestion({...natural,ticket:null,measurement:{seconds:195},
    answer:{fact:'3 min 15 s',interpretation:'Tentative topic'}});
assert(daily.bubble.card.body.includes('3 min 15 s'));
daily.bubble.buttons.get('details-question').emit('clicked');
daily.bubble.buttons.get('rate-down').emit('clicked');
conversation.action('rate-down');
assert.equal(ratings.get('unhelpful-count'),1);
conversation.clear(true);
console.log('PASS  Brief evidence, natural provider prose and opt-in rating once per answer');
daily.destroy();
assert.equal(chrome.size + timers.size, 0);
console.log('PASS  Check-in, quiet timeout, skip, supporting clues and late result cancellation');

const local = new Character(owner,menu,()=>{});
local.start();
assert(!local.dot.visible && !local.dot.reactive && !local.dot.can_focus);
local.conversation.resumeCard({ok:true,scope:'mark',longer:30},false);
assert(local.bubble.buttons.has('longer') && local.bubble.buttons.has('mute-work'));
assert(local.bubble.card.rows.some(([id,label])=>id==='longer' && label.includes('30 min')));
local.conversation.resumeCard({marked:true,place:'Poster',minutes:45},true);
assert(local.bubble.card.meta.includes('45 active minutes'));
local.conversation.resumeCard({ok:true,quick:true,scope:'goal',longer:null},false);
assert(!local.bubble.buttons.has('longer') && local.bubble.buttons.has('mute-work'));
assert(local.bubble.buttons.has('review') && !local.bubble.buttons.has('send-question'));
local.conversation.resumeCard({marked:true,place:'Poster',note:'Check date'},true);
tick(14000);
assert(local.bubble.visible && local.bubble.card.note === 'Check date');
local.bubble.buttons.get('close').grab_key_focus();
keypress(shell.Clutter.KEY_Escape);
assert(!local.bubble.visible && !local.conversation.resume);
local.conversation.resumeCard({ok:true,away:true,scope:'mark',longer:20},false);
assert(local.bubble.buttons.has('longer') && local.bubble.buttons.has('mute-work'));
for (const key of ['working','break','review','dismiss'])
    assert(local.bubble.buttons.has(key));
local.conversation.resumeCard({away:true,marked:true,window:true,seconds:15,quick:true},true);
assert(local.bubble.card.intro.includes('window') && local.bubble.card.meta.includes('15 active seconds'));
local.bubble.buttons.get('close').grab_key_focus();
keypress(shell.Clutter.KEY_Escape);
assert(!local.bubble.visible);
local.destroy();
assert.equal(chrome.size + timers.size,0);
console.log('PASS  Static reminder, intentional Review, Escape and teardown');

// Stage A & B: Onboarding, fictional example, inline St.Entry composer,
// draft survival across refreshes, Unicode bounds, focus restoration and cleanup.
{
    const phaseCalls = [];
    const savedMap = {};
    const freshPhase = {
        hasUsedBefore: false,
        recording: () => false,
        permissions: {all: false, entries: new Map()},
        matches: [],
        saved: () => savedMap,
        open: () => phaseCalls.push(['open']),
        openHistory: () => phaseCalls.push(['history']),
        askDoodle: () => phaseCalls.push(['settings-ask']),
        question: data => phaseCalls.push(['question', data]),
        stopQuestion: () => phaseCalls.push(['stop']),
        act: (k, p) => phaseCalls.push(['act', k, p]),
    };
    const freshOwner = {...extension, _owner: ':1.1', _generation: 1, _view: null, _phase: freshPhase,
        _canMark: () => Boolean(freshOwner._view) && !freshOwner._pending,
        _canRemove: () => Boolean(freshOwner._view?.mark),
        _workAction: (k, id) => { phaseCalls.push([k, id]); return true; },
        _cancelReview: () => phaseCalls.push(['rules'])};
    const appActor = new Actor();
    const appWin = {minimized: false};
    global._focusWindow = appWin;
    global.stage.focus = appActor;
    const starter = new Character(freshOwner, menu, () => {});
    starter.start();
    const chat = starter.conversation, b = starter.bubble;
    // A01: First use stays paused with inline composer ready for notes and zero service/model calls.
    starter.recall();
    assert.equal(b.card.heading, 'Hi, I’m Doodle');
    assert.equal(b.card.privacy, 'Paused');
    assert.equal(b.card.footer.length, 2);
    assert(b.composerSlot.visible && b.entry);
    assert.equal(phaseCalls.length, 0);
    // A02: Fictional example never enters service, history or provider previews.
    b.buttons.get('example').emit('clicked');
    assert.equal(b.card.page, 'example');
    assert.equal(b.card.privacy, 'Example only');
    assert.match(b.card.body, /Balcony Garden/);
    assert.equal(phaseCalls.length, 0);
    b.buttons.get('close').emit('clicked');
    assert(!b.visible && !freshOwner._view && phaseCalls.length === 0);

    // B01/B02: Inline St.Entry opens without Settings, draft/cursor/selection/focus
    // survive delayed refreshes, and Unicode length limits are enforced.
    freshPhase.hasUsedBefore = true;
    freshOwner._view = {session: 's1', mode: 'titles', current: place, previous: null, mark: null};
    chat.openAsk(true);
    assert(!phaseCalls.some(([k]) => k === 'open' || k === 'settings-ask'));
    assert(b.composerSlot.visible && b.entry);
    assert.equal(global.stage.focus, b.entry);
    assert.equal(b.card.privacy, 'Titles');
    assert(b.card.footer.length <= 2);
    b.entry.set_text('How long');
    b.entry.cursor = 4;
    b.entry.selection = [2, 4];
    // Delayed status refresh while user is typing.
    freshOwner._view = {...freshOwner._view, previous: {app: 'Editor', title: 'Other', at: place.at}};
    chat.refresh();
    assert.equal(b.entry.get_text(), 'How long');
    assert.equal(b.entry.cursor, 4);
    assert.deepEqual(b.entry.selection, [2, 4]);
    assert.equal(global.stage.focus, b.entry);
    // Empty and >300 Unicode code points are rejected without truncation or dispatch.
    b.entry.set_text('   ');
    b.entry.emit('activate');
    assert(b.entryError.visible);
    assert(!phaseCalls.some(([k]) => k === 'question'));
    b.entry.set_text('😀'.repeat(301));
    b.entry.emit('activate');
    assert.match(b.entryError.text, /301\/300/);
    assert(!phaseCalls.some(([k]) => k === 'question'));
    // Valid question dispatches once and ignores double-submit while pending.
    b.entry.set_text('Balcony Garden?');
    b.entry.emit('activate');
    assert.equal(phaseCalls.filter(([k]) => k === 'question').length, 1);
    assert.deepEqual({...phaseCalls.at(-1)[1]}, {action: 'search', question: 'Balcony Garden?', fromBubble: true});
    chat.beginQuestion({pending: true, status: 'Checking…'});
    b.entry.set_text('Duplicate');
    b.entry.emit('activate');
    assert.equal(phaseCalls.filter(([k]) => k === 'question').length, 1);
    // Friendly reply view hides developer jargon and supports disambiguation choices.
    chat.showQuestion({
        answer: {fact: 'Local evidence · raw', explanation: 'Details', retrieval: 'Keyword search'},
        facts: ['Budget A', 'Budget B'],
        details: ['local-bge', '12 ms'],
        choices: [{label: 'Grocery budget', question: '"Grocery budget"'}, {label: 'Dinner budget', question: '"Dinner budget"'}],
        reply: {kind: 'clarify', message: 'Did you mean Grocery budget or Dinner budget?',
            qualification: '', next_step: '', source: 'activity', evidence_refs: ['a', 'b'],
            actions: ['clarify', 'show_sources'], coverage: 'partial', review_required: false},
    });
    assert(!b.card.body.includes('Local evidence'));
    assert(!b.card.body.includes('local-bge'));
    assert.equal(b.card.rows.length, 3);
    assert.equal(b.card.rows[2][1], 'Both');
    b.buttons.get('clarify-0').emit('clicked');
    assert.deepEqual({...phaseCalls.at(-1)[1]}, {action: 'search', question: '"Grocery budget"', fromBubble: true});
    b.buttons.get('clarify-both').emit('clicked');
    assert.deepEqual({...phaseCalls.at(-1)[1]}, {action: 'search', question: 'both', fromBubble: true});
    for (const [action, button, flag] of [
        ['open_note_settings', 'note-settings', 'focusNotes'],
        ['open_reminders', 'reminder-settings', 'focusReminders'],
    ]) {
        for (const answer of [undefined, {fact: 'Local'}]) {
            freshPhase[flag] = false;
            chat.showQuestion({answer, reply: {state: 'blocked', message: 'Setup', actions: [action]}});
            b.buttons.get(button).emit('clicked');
            assert(freshPhase[flag]);
            assert.equal(phaseCalls.at(-1)[0], 'open');
        }
    }
    chat.showQuestion({refreshReview: true, preview: 'frozen request', frozenActivity: true,
        reply: {message: 'Focus changed', earlier_answer: 'Original text'}, turnId: 't', attemptId: 'a'});
    chat.invalidate();
    assert.equal(b.card.preview, 'frozen request');
    assert(b.card.body.includes('Original text'));
    assert(!b.buttons.has('send-question') && !b.composerSlot.visible);
    b.buttons.get('retry-question').emit('clicked');
    assert.deepEqual({...phaseCalls.at(-1)[1]}, {action: 'retry', turnId: 't', attemptId: 'a'});
    // B03: Review hides composer and never auto-focuses Send once; Escape restores focus only if window unchanged.
    chat.showQuestion({ticket: 't9', provider: 'nvidia', model: 'm', endpoint: 'https://e.invalid',
        question: 'Q', facts: ['item'], preview: '{"ok":true}'});
    assert(!b.composerSlot.visible);
    assert.notEqual(global.stage.focus, b.buttons.get('send-question'));
    b.buttons.get('close').grab_key_focus();
    keypress(shell.Clutter.KEY_Escape);
    assert(!b.visible && global.stage.focus === appActor);
    // Do NOT steal focus back if user switched to a different window.
    chat.openAsk(true);
    global._focusWindow = {minimized: false};
    b.entry.emit('key-press-event', {get_key_symbol: () => shell.Clutter.KEY_Escape, get_state: () => 0});
    assert(!b.visible && global.stage.focus !== appActor);
    // B05: 100 open/close cycles leave zero leaked timers or handlers.
    const beforeTimers = timers.size;
    for (let i = 0; i < 100; i++) {
        chat.openAsk(true);
        b.entry.set_text('Cycle ' + i);
        chat.clear(true);
    }
    assert.equal(timers.size, beforeTimers);
    assert.equal(b.entry, null);
    assert.equal(b.draft, '');
    // B04: Hidden character suppresses inline Ask.
    prefs.set_boolean('visible', false);
    assert(!chat.canAskInline());
    prefs.set_boolean('visible', true);
    global._focusWindow = null;
    starter.destroy();
    assert.equal(chrome.size + timers.size, 0);
    console.log('PASS  Stage A/B onboarding, fictional example, inline St.Entry, draft survival, focus safety and 100 cycles');
}
