import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import St from 'gi://St';

const GESTURE_IDLE_MS = 5000;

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
        this.hit.set_position(Math.round(width * 0.18), Math.round(height * 0.14));
        this.hit.set_size(Math.round(width * 0.64), Math.round(height * 0.70));
    }

    _press(event) {
        if (event.get_button() === 3) {
            if (this.start)
                this.cancel();
            else
                this.owner.controls();
            return Clutter.EVENT_STOP;
        }
        if (event.get_button() !== 1)
            return Clutter.EVENT_PROPAGATE;
        if (this.start)
            this.cancel();

        // Clutter routes this pointer sequence to the pressed actor. An explicit
        // stage grab would also capture unrelated desktop input on a lost release.
        const [x, y] = event.get_coords();
        this.start = {x, y, dx: x - this.owner.point.x, dy: y - this.owner.point.y};
        const dot = this.owner.dot;
        this.start.returnDot = dot?.visible && this.start.dx >= dot.x && this.start.dx <= dot.x + dot.width &&
            this.start.dy >= dot.y && this.start.dy <= dot.y + dot.height;
        if (!this.start.returnDot)
            this.owner.owner?._phase?.cancelReturn?.();
        this.deadline = GLib.get_monotonic_time() + GESTURE_IDLE_MS * 1000;
        this._armTimeout();
        this.owner.hold();
        return Clutter.EVENT_STOP;
    }

    _armTimeout(delay = GESTURE_IDLE_MS) {
        this.timeout = GLib.timeout_add(GLib.PRIORITY_DEFAULT, delay, () => {
            this.timeout = 0;
            const remaining = this.deadline - GLib.get_monotonic_time();
            if (remaining > 0)
                this._armTimeout(Math.ceil(remaining / 1000));
            else if (global.get_pointer()[2] & Clutter.ModifierType.BUTTON1_MASK)
                this._armTimeout();
            else
                this.cancel();
            return GLib.SOURCE_REMOVE;
        });
    }

    _motion(event) {
        if (!this.start)
            return Clutter.EVENT_PROPAGATE;
        if (!(event.get_state() & Clutter.ModifierType.BUTTON1_MASK)) {
            this.cancel();
            return Clutter.EVENT_PROPAGATE;
        }
        this.deadline = GLib.get_monotonic_time() + GESTURE_IDLE_MS * 1000;
        this._move(event);
        return Clutter.EVENT_STOP;
    }

    _move(event) {
        const [x, y] = event.get_coords();
        const start = this.start;
        const threshold = Math.min(4, St.Settings.get().drag_threshold) * this.owner.scale;
        if (this.dragging || Math.hypot(x - start.x, y - start.y) >= threshold) {
            this.dragging = true;
            this.owner.drag(x, y, start.dx, start.dy);
        }
    }

    _release(event) {
        if (!this.start || event.get_button() !== 1)
            return Clutter.EVENT_PROPAGATE;
        // A quick flick can end before the last motion event is delivered.
        this._move(event);
        const returnDot = this.start.returnDot;
        const moved = this.dragging;
        this._drop();
        this.owner.release(moved);
        if (!moved && returnDot)
            this.owner.owner._phase.returnAction('open');
        else if (!moved)
            this.owner.recall();
        return Clutter.EVENT_STOP;
    }

    _drop() {
        if (this.timeout)
            GLib.Source.remove(this.timeout);
        this.timeout = 0;
        this.start = null;
        this.dragging = false;
    }

    cancel() {
        if (!this.start)
            return;
        this._drop();
        this.owner.cancelDrag();
    }
}
