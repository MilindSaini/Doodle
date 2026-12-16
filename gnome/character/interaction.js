import Clutter from 'gi://Clutter';
import St from 'gi://St';

// The sprite and effects stay non-reactive. Only the face and torso accept presses.
export class Interaction {
    constructor(parent, owner) {
        this.owner = owner;
        this.hit = new St.Widget({reactive: true, can_focus: false, accessible_name: 'Doodle'});
        parent.add_child(this.hit);
        this.hit.connect('button-press-event', (_actor, event) => this._press(event));
        this.hit.connect('motion-event', (_actor, event) => this._motion(event));
        this.hit.connect('button-release-event', (_actor, event) => this._release(event));
    }

    resize(width, height) {
        this.hit.set_position(Math.round(width * 0.30), Math.round(height * 0.24));
        this.hit.set_size(Math.round(width * 0.40), Math.round(height * 0.48));
    }

    _press(event) {
        if (event.get_button() === 3) {
            if (this.grab)
                this.cancel();
            else
                this.owner.controls();
            return Clutter.EVENT_STOP;
        }
        if (event.get_button() !== 1 || this.grab)
            return Clutter.EVENT_PROPAGATE;
        const [x, y] = event.get_coords();
        this.start = {x, y, dx: x - this.owner.point.x, dy: y - this.owner.point.y};
        this.grab = global.stage.grab(this.hit);
        this.revoked = this.grab.connect('notify::revoked', () => this.cancel());
        this.owner.hold();
        return Clutter.EVENT_STOP;
    }

    _motion(event) {
        if (!this.grab)
            return Clutter.EVENT_PROPAGATE;
        const [x, y] = event.get_coords();
        const start = this.start;
        const threshold = St.Settings.get().drag_threshold * this.owner.scale;
        if (this.dragging || Math.hypot(x - start.x, y - start.y) >= threshold) {
            this.dragging = true;
            this.owner.drag(x, y, start.dx, start.dy);
        }
        return Clutter.EVENT_STOP;
    }

    _release(event) {
        if (!this.grab || event.get_button() !== 1)
            return Clutter.EVENT_PROPAGATE;
        const moved = this.dragging;
        this._drop();
        this.owner.release(moved);
        if (!moved)
            this.owner.recall();
        return Clutter.EVENT_STOP;
    }

    _drop() {
        const grab = this.grab;
        this.grab = this.start = null;
        this.dragging = false;
        grab.disconnect(this.revoked);
        if (!grab.is_revoked())
            grab.dismiss();
    }

    cancel() {
        if (!this.grab)
            return;
        this._drop();
        this.owner.cancelDrag();
    }
}
