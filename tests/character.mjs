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
const St = {Widget: Actor, Button: Actor, Label: class extends Actor {clutter_text = {};},
    ThemeContext: {get_for_stage: () => theme}, Settings: {get: () => motion},
    TextureCache: {get_default: () => cache}, SystemColorScheme: {PREFER_DARK: 1}};
const monitors = [{x: 0, y: 0, width: 1200, height: 800}, {x: -800, y: -200, width: 800, height: 600}];
const layout = Object.assign(new Actor(), {monitors, primaryMonitor: monitors[0], primaryIndex: 0,
    getWorkAreaForMonitor(i) {
        const m = this.monitors[i];
        return {...m, y: m.y + 32, height: m.height - 80};
    },
    addChrome(actor, params) { assert.equal(params.affectsInputRegion, false); chrome.add(actor); },
    removeChrome(actor) { assert(chrome.delete(actor)); }});
const Main = {layoutManager: layout, sessionMode: new Actor(), overview: new Actor({visible: false})};
const global = {display: Object.assign(new Actor(), {get_monitor_in_fullscreen: i => fullscreen === i}),
    stage: {grab() {
        assert(!grab);
        grab = Object.assign(new Actor(), {is_revoked: () => false, dismiss() { grab = null; }});
        return grab;
    }}};
const PopupMenu = {PopupSubMenuMenuItem: SubMenu, PopupSwitchMenuItem: Actor, PopupSeparatorMenuItem: Actor};
const source = ['player', 'movement', 'interaction', 'sprites', 'bubble', 'character']
    .map(name => fs.readFileSync('gnome/character/' + name + '.js', 'utf8')
        .replace(/^import .*$/gm, '').replace(/^export /gm, '')).join('\n');
const {Character, Player, geometry, walk, restore, bound} = vm.runInNewContext(
    source + '\n({Character, Player, geometry, walk, restore, bound})',
    {GLib, Main, St, global, PopupMenu, Clutter: {FixedLayout: Actor},
        Pango: {WrapMode: {WORD_CHAR: 1}, EllipsizeMode: {NONE: 0}}});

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
assert(pet.input.hit.width < pet.stage.width / 2);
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
const event = (x, y, button = 1) => ({get_coords: () => [x, y], get_button: () => button});
const press = () => input.emit('button-press-event', event(pet.point.x + 36, pet.point.y + 60));
const release = () => input.emit('button-release-event', event(0, 0));
press();
release();
assert.equal(recalls, 1);
assert(!grab);
input.emit('button-press-event', event(1, 1, 3));
assert(menu.isOpen);
menu.isOpen = false;
press();
input.emit('motion-event', event(-789, -185));
release();
assert(!grab);
assert.equal(recalls, 1);
assert.equal(prefs.values.position[0], 1);
assert.deepEqual([pet.point.x, pet.point.y], [-800, -168]);
pet.say('Example only');
assert.equal(pet.bubble.label.text, 'Example only');
assert(pet.bubble.actor.x >= -800 && pet.bubble.actor.y >= -168);
pet.bubble.body.emit('clicked');
assert.equal(pet.bubble.label.text, '');
pet.say('Test');
tick(7100);
assert(!pet.bubble.actor.visible);
pet.say('Requested context');
pet.reset();
assert.equal(pet.bubble.label.text, '');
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
