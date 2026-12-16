import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Pango from 'gi://Pango';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

export class Bubble {
    constructor() {
        this.timer = 0;
        this.actor = new St.Widget({visible: false, reactive: false,
            layout_manager: new Clutter.FixedLayout()});
        this.label = new St.Label({text: ''});
        this.label.clutter_text.line_wrap = true;
        this.label.clutter_text.line_wrap_mode = Pango.WrapMode.WORD_CHAR;
        this.label.clutter_text.ellipsize = Pango.EllipsizeMode.NONE;
        this.body = new St.Button({child: this.label, can_focus: false,
            accessible_name: 'Dismiss Doodle message'});
        this.pointer = new St.Label({reactive: false});
        this.actor.add_child(this.body);
        this.actor.add_child(this.pointer);
        this.body.connect('clicked', () => this.dismiss());
        Main.layoutManager.addChrome(this.actor, {affectsInputRegion: false, affectsStruts: false});
    }

    say(text, area, point, box, scale, dark) {
        this.dismiss();
        this.label.text = text;
        const suffix = dark ? ' dark' : '';
        this.body.style_class = 'doodle-bubble' + suffix;
        this.pointer.style_class = 'doodle-pointer' + suffix;
        this.actor.show();
        const width = Math.min(280 * scale, area.width, this.body.get_preferred_width(-1)[1]);
        const height = this.body.get_preferred_height(width)[1];
        const gap = 9 * scale;
        const up = point.y - area.y >= height + gap;
        const cx = point.x + box.width / 2;
        const left = Math.round(Math.max(area.x, Math.min(cx - width / 2, area.x + area.width - width)));
        const y = up ? point.y - height - gap : point.y + box.height + gap;
        const top = Math.max(area.y, Math.min(y, area.y + area.height - height));
        this.body.set_size(width, height);
        this.actor.set_size(width, height);
        this.actor.set_position(left, Math.round(top));
        this.pointer.text = up ? '▼' : '▲';
        const [, pw] = this.pointer.get_preferred_width(-1);
        const [, ph] = this.pointer.get_preferred_height(pw);
        this.pointer.set_position(Math.round(cx - left - pw / 2), up ? height - 5 * scale : 5 * scale - ph);
        this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 7000, () => {
            this.timer = 0;
            this.dismiss();
            return GLib.SOURCE_REMOVE;
        });
    }

    dismiss() {
        if (this.timer)
            GLib.Source.remove(this.timer);
        this.timer = 0;
        this.actor.hide();
        this.label.text = '';
        this.body.set_size(-1, -1);
    }

    destroy() {
        this.dismiss();
        Main.layoutManager.removeChrome(this.actor);
        this.actor.destroy();
    }
}
