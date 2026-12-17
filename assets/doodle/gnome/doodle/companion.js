// GNOME Shell 46. This renderer consumes mood names, never app titles or raw events.
import St from 'gi://St';
import GLib from 'gi://GLib';
import Clutter from 'gi://Clutter';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

const poses = {
    focus: 'Coding', curious: 'Side-eye', welcome: 'Welcome back',
    sleep: 'Sleep', think: 'Think', pout: 'Pout',
    celebrate: 'Celebrate', walk: 'Walk',
};
export class Doodle {
    constructor(extension, menu) {
        this._dir = extension.dir.get_child('doodle').get_child('strips');
        this._base = 'sleep';
        this._preview = null;
        this._visible = true;
        this._clock = 0;
        this._links = [];
        this._motion = St.Settings.get();
        this._theme = St.ThemeContext.get_for_stage(global.stage);
        this._stage = new St.Widget({reactive: false, can_focus: false,
            layout_manager: new Clutter.FixedLayout(), clip_to_allocation: true});
        this._image = new St.Widget({reactive: false, can_focus: false});
        this._stage.add_child(this._image);
        this._panel = new PopupMenu.PopupSubMenuMenuItem('Doodle');
        menu.addMenuItem(this._panel);
        this._switch = new PopupMenu.PopupSwitchMenuItem('Show companion', true);
        this._panel.menu.addMenuItem(this._switch);
        this._switch.connect('toggled', (_item, on) => {
            this._visible = on;
            this._reset();
        });
        for (const [name,label] of Object.entries(poses))
            this._panel.menu.addAction(label, () => this.play(name));
        Main.layoutManager.addChrome(this._stage, {
            affectsInputRegion: false, affectsStruts: false, trackFullscreen: true,
        });
        const listen = (obj, signal) => {
            this._links.push([obj, obj.connect(signal, () => this._reset())]);
        };
        listen(global.display,'workareas-changed');
        listen(global.display,'in-fullscreen-changed');
        listen(Main.layoutManager,'monitors-changed');
        listen(Main.overview,'showing');
        listen(Main.overview,'hidden');
        listen(Main.sessionMode,'updated');
        listen(this._theme,'notify::scale-factor');
        listen(this._motion,'notify::enable-animations');
        this._reset();
    }

    setMood(name) {
        if (!Object.hasOwn(poses, name)) throw new Error('Unknown pose');
        if (this._base === name && (name !== 'sleep' || !this._preview)) return;
        this._base = name;
        this._preview = null;
        this._reset();
    }

    play(name) {
        if (!Object.hasOwn(poses, name)) throw new Error('Unknown pose');
        this._preview = name;
        this._reset();
    }

    _stop() {
        if (this._clock) GLib.Source.remove(this._clock);
        this._clock = 0;
    }

    _reset() {
        this._stop();
        const layout = Main.layoutManager;
        const i = layout.primaryIndex;
        if (!this._visible || !layout.primaryMonitor || i < 0 ||
            Main.sessionMode.isLocked || Main.overview.visible ||
            global.display.get_monitor_in_fullscreen(i)) {
            this._stage.hide();
            this._preview = null;
            return;
        }
        const area = layout.getWorkAreaForMonitor(i);
        const step = this._theme.scale_factor;
        const width = 96 * step, height = 144 * step;
        const pad = 14 * step;
        const x = area.x + area.width - width - pad;
        const y = area.y + area.height - height - pad;
        const distance = Math.max(0,Math.min(144*step,area.width-width-2*pad));
        const name = this._preview ?? this._base;
        const uri = this._dir.get_child(name + '.png').get_uri().replaceAll("'", '%27');
        this._stage.set_size(width,height);
        this._image.set_size(8*width,4*height);
        if (name !== this._last) {
            this._image.set_style("background-image: url('" + uri + "'); background-size: contain;");
            this._last = name;
        }
        this._stage.show();
        const draw = (frame, u) => {
            const dx = name === 'walk' ? distance * Math.sin(Math.PI*u)**2 : 0;
            this._stage.set_position(Math.round(x - dx),y);
            this._image.set_position(-width*(frame%8),-height*Math.floor(frame/8));
        };
        const animate = this._motion.enable_animations;
        const start = GLib.get_monotonic_time();
        const duration = name === 'sleep' ? 4000 : 2000;
        draw(0,0);
        if (!animate && !this._preview) return;
        this._clock = GLib.timeout_add(GLib.PRIORITY_DEFAULT, animate ? Math.round(duration/32) : duration, () => {
            const cycles = (GLib.get_monotonic_time()-start)/(duration*1000);
            if (this._preview && cycles >= 1) {
                this._clock = 0;
                this._preview = null;
                this._reset();
                return GLib.SOURCE_REMOVE;
            }
            const u = cycles % 1;
            if (animate) draw(Math.floor(32*u),u);
            return GLib.SOURCE_CONTINUE;
        });
    }

    destroy() {
        this._stop();
        for (const [obj,id] of this._links) obj.disconnect(id);
        this._links = [];
        Main.layoutManager.removeChrome(this._stage);
        this._stage.destroy();
        this._panel.destroy();
    }
}
