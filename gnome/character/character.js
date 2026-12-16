import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {Player, POSES, PRIORITY} from './player.js';
import {bound, excursion, fractions, geometry, monitorAt, restore, walk} from './movement.js';
import {Sprites} from './sprites.js';
import {Bubble} from './bubble.js';
import {Interaction} from './interaction.js';

const now = () => GLib.get_monotonic_time() / 1000;
const SIZES = [72, 96, 128];
const SIZE_NAMES = ['Small', 'Medium', 'Large'];

export class Character {
    constructor(extension, menu, requestRecall) {
        this.settings = extension.getSettings();
        this.directory = extension.dir.get_child('character').get_child('assets');
        this.menu = menu;
        this.requestRecall = requestRecall;
        this.player = new Player();
        this.links = [];
        this.timer = 0;
        this.active = false;
        this.suspended = false;
        this.motion = St.Settings.get();
        this.theme = St.ThemeContext.get_for_stage(global.stage);
    }

    start() {
        this.stage = new St.Widget({visible: false, reactive: false, can_focus: false,
            layout_manager: new Clutter.FixedLayout()});
        Main.layoutManager.addChrome(this.stage, {affectsInputRegion: false,
            affectsStruts: false, trackFullscreen: false});
        this.sprites = new Sprites(this.stage, this.directory, () => this._failed());
        this.input = new Interaction(this.stage, this);
        this.bubble = new Bubble();
        this._buildMenu();
        const watch = (obj, signal) => {
            this.links.push([obj, obj.connect(signal, () => this.sync())]);
        };
        watch(this.settings, 'changed');
        watch(this.theme, 'notify::scale-factor');
        watch(this.motion, 'notify::enable-animations');
        watch(this.motion, 'notify::color-scheme');
        watch(Main.layoutManager, 'monitors-changed');
        watch(global.display, 'workareas-changed');
        watch(global.display, 'in-fullscreen-changed');
        watch(Main.overview, 'showing');
        watch(Main.overview, 'hidden');
        watch(Main.sessionMode, 'updated');
        this.sync();
    }

    _buildMenu() {
        this.controlsItem = new PopupMenu.PopupSubMenuMenuItem('Doodle');
        this.menu.addMenuItem(this.controlsItem);
        const menu = this.controlsItem.menu;
        this.switches = new Map();
        for (const [key, text] of [
            ['visible', 'Show Doodle'], ['animate', 'Animate Doodle'],
            ['wander', 'Occasional walks'], ['bubbles', 'Speech bubbles'],
            ['hide-fullscreen', 'Hide in fullscreen'],
        ]) {
            const item = new PopupMenu.PopupSwitchMenuItem(text, this.settings.get_boolean(key));
            item.connect('toggled', (_item, enabled) => this.settings.set_boolean(key, enabled));
            this.switches.set(key, item);
            menu.addMenuItem(item);
        }
        this.sizeItem = menu.addAction('', () =>
            this.settings.set_int('size', (this.settings.get_int('size') + 1) % SIZES.length));
        menu.addAction('Reset position', () => {
            this.settings.reset('position');
            this.sync();
        });
        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem('Preview animations'));
        this.previews = [];
        for (const [name, caption] of Object.entries(POSES))
            this.previews.push(menu.addAction(caption, () => this.play(name, true)));
    }

    controls() {
        // Use the real panel menu with its existing Mark, Unmark and Pause actions.
        this.bubble.dismiss();
        this.menu.open();
    }

    recall() {
        if (this.active && this.settings.get_boolean('bubbles'))
            this.requestRecall();
        else
            this.controls();
    }

    say(text) {
        if (!this.active || this.held || !this.settings.get_boolean('bubbles'))
            return;
        this.bubble.say(text, this.area, this.point, this.box, this.scale,
            this.motion.color_scheme === St.SystemColorScheme.PREFER_DARK);
    }

    show() {
        this.settings.set_boolean('visible', true);
    }

    hide() {
        this.settings.set_boolean('visible', false);
    }

    suspend(sleeping) {
        this.suspended = sleeping;
        this.sync();
    }

    _layout(index) {
        this.index = index;
        this.area = Main.layoutManager.getWorkAreaForMonitor(index);
        this.box = geometry(this.area, SIZES[this.settings.get_int('size')], this.scale);
        this.stage.set_size(this.box.width, this.box.height);
        this.input.resize(this.box.width, this.box.height);
    }

    _home() {
        const layout = Main.layoutManager;
        const [index, rx, ry] = this.settings.get_value('position').deepUnpack();
        const valid = index >= 0 && index < layout.monitors.length;
        this._layout(valid ? index : layout.primaryIndex);
        this.home = restore(this.box, valid ? rx : -1, valid ? ry : -1, 14 * this.scale);
        this._move(this.home);
    }

    _move(point) {
        this.point = point;
        this.stage.set_position(point.x, point.y);
    }

    sync() {
        this.active = false;
        this._stop();
        this.input.cancel();
        this.bubble.dismiss();
        this.path = null;
        this.scale = this.theme.scale_factor;
        const layout = Main.layoutManager;
        for (const [key, item] of this.switches)
            item.setToggleState(this.settings.get_boolean(key));
        this.sizeItem.label.text = 'Size · ' + SIZE_NAMES[this.settings.get_int('size')] + '  ›';
        const allowed = !this.failed && !this.suspended && this.settings.get_boolean('visible') &&
            !Main.sessionMode.isLocked && !Main.overview.visible &&
            layout.primaryMonitor && layout.primaryIndex >= 0;
        if (allowed) {
            this._home();
            this.fullscreen = global.display.get_monitor_in_fullscreen(this.index);
            this.active = this.box.width > 0 &&
                !(this.fullscreen && this.settings.get_boolean('hide-fullscreen'));
        }
        this.animated = this.active && !this.fullscreen &&
            this.motion.enable_animations && this.settings.get_boolean('animate');
        this.switches.get('wander').setSensitive(this.animated);
        for (const item of this.previews)
            item.setSensitive(this.active);
        if (!this.active) {
            this.stage.hide();
            this.player.reset();
            return;
        }
        if (this.player.shot?.name === 'walk')
            this.player.shot = null;
        this.stage.show();
        this._deferWalk();
        this._draw();
    }

    _deferWalk() {
        const seconds = this.settings.get_int('walk-interval');
        this.nextWalk = now() + seconds * (0.75 + Math.random() * 0.5) * 1000;
    }

    setMood(name) {
        if (this.player.mood === name)
            return;
        this.player.setMood(name, now());
        this._draw();
    }

    reset(name = 'sleep') {
        this.bubble.dismiss();
        this.player.reset();
        this.player.setMood(name, now());
        this._deferWalk();
        this._draw();
    }

    thinking(value) {
        if (value === this.player.thinking)
            return;
        this.player.thinking = value;
        if (value && this.path)
            this.player.shot = null;
        this._draw();
    }

    play(name, manual = false) {
        if (!this.active || this.held)
            return;
        if (manual)
            this.bubble.dismiss();
        const priority = manual ? PRIORITY.manual :
            name === 'celebrate' ? PRIORITY.mark : PRIORITY.reaction;
        if (name === 'walk' && this.animated) {
            const end = excursion(this.box, this.point, this.box.width * 1.5);
            this.walkTo(end.x, end.y, true, manual);
        } else if (this.player.play(name, now(), priority)) {
            this._draw();
        }
    }

    walkTo(x, y, roundTrip = false, manual = false) {
        if (!this.animated || this.held || !this.active)
            return;
        const to = bound(this.box, x, y);
        if (this.player.play('walk', now(), manual ? PRIORITY.manual : PRIORITY.walk)) {
            this.path = {from: this.point, to, roundTrip};
            if (!roundTrip)
                this.home = to;
            this._deferWalk();
            this._draw();
        }
    }

    hold() {
        this.held = true;
        this._stop();
        this.bubble.dismiss();
        this.player.pause(now());
    }

    drag(x, y, dx, dy) {
        const index = monitorAt(Main.layoutManager.monitors, x, y, this.index);
        if (index !== this.index) {
            if (global.display.get_monitor_in_fullscreen(index) && this.settings.get_boolean('hide-fullscreen'))
                return;
            this._layout(index);
        }
        this._move(bound(this.box, x - dx, y - dy));
    }

    release(moved) {
        this.held = false;
        this.player.resume(now());
        if (moved) {
            this.player.reset();
            const [rx, ry] = fractions(this.box, this.point);
            this.settings.set_value('position', new GLib.Variant('(idd)', [this.index, rx, ry]));
            this.sync();
        } else {
            if (this.path)
                this.player.shot = null;
            this._deferWalk();
            this._draw();
        }
    }

    cancelDrag() {
        this.held = false;
        this.player.reset();
        if (this.active)
            this.sync();
    }

    _stop() {
        if (this.timer)
            GLib.Source.remove(this.timer);
        this.timer = 0;
    }

    _draw() {
        this._stop();
        if (!this.active || this.held)
            return;
        const time = now();
        const sample = this.player.sample(time);
        if (this.path && sample.name !== 'walk') {
            this.path = null;
            this._move(this.home);
        }
        if (this.animated && time >= this.nextWalk && this.settings.get_boolean('wander') &&
            !this.player.shot && !this.player.thinking && !this.bubble.timer &&
            this.player.mood !== 'sleep' && !this.menu.isOpen) {
            this.play('walk');
            return;
        }
        if (this.path)
            this._move(walk(this.path, sample.phase));
        try {
            this.sprites.draw(sample.name, this.animated ? sample.frame : 0,
                this.box.width, Boolean(this.path && this.point.left));
        } catch {
            this._failed();
            return;
        }
        if (!this.animated && !this.player.shot)
            return;
        const delay = this.animated ? sample.interval : sample.remaining;
        this.timer = GLib.timeout_add(GLib.PRIORITY_LOW, Math.max(1, Math.ceil(delay)), () => {
            this.timer = 0;
            this._draw();
            return GLib.SOURCE_REMOVE;
        });
    }

    _failed() {
        this.failed = true;
        this.controlsItem.label.text = 'Doodle unavailable · check installation';
        this.sync();
    }

    destroy() {
        this.active = false;
        this._stop();
        for (const [object, id] of this.links)
            object.disconnect(id);
        this.links = [];
        this.input?.cancel();
        this.bubble?.destroy();
        this.sprites?.destroy();
        if (this.stage) {
            Main.layoutManager.removeChrome(this.stage);
            this.stage.destroy();
        }
        this.controlsItem?.destroy();
    }
}
