import St from 'gi://St';
import {POSES} from './player.js';

// Native slicing decodes each requested atlas once, off the Shell thread.
// Keep cells at source resolution even at 2x. Clutter scales the selected cell.
export class Sprites {
    constructor(parent, directory, onError) {
        this.parent = parent;
        this.directory = directory;
        this.onError = onError;
        this.atlases = new Map();
        this.current = null;
        this.frame = null;
    }

    draw(name, index, width, left) {
        if (!Object.hasOwn(POSES, name))
            return;
        this.wanted = {name, index, width, left};
        if (!this.atlases.has(name)) {
            const cache = St.TextureCache.get_default();
            const file = this.directory.get_child(name + '.png');
            const ready = () => {
                if (!this.parent)
                    return;
                const entry = this.atlases.get(name);
                entry.ready = entry.actor.get_n_children() === 32;
                if (!entry.ready) {
                    this.onError();
                    return;
                }
                if (this.wanted?.name === name)
                    this._paint(entry.actor);
            };
            // Ubuntu backported the extra output-size parameters to Shell 46.
            const actor = cache.load_sliced_image.length === 8
                ? cache.load_sliced_image(file, 128, 192, 128, 192, 1, 1, ready)
                : cache.load_sliced_image(file, 128, 192, 1, 1, ready);
            actor.hide();
            actor.set_size(128, 192);
            actor.set_pivot_point(0.5, 0.5);
            this.parent.add_child(actor);
            this.atlases.set(name, {actor, ready: false});
        }
        const entry = this.atlases.get(name);
        if (entry.ready)
            this._paint(entry.actor);
    }

    _paint(actor) {
        const {width, index, left} = this.wanted;
        if (this.current !== actor) {
            this.current?.hide();
            this.current = actor;
            actor.show();
        }
        const cell = actor.get_child_at_index(index);
        if (this.frame !== cell) {
            this.frame?.hide();
            this.frame = cell;
            cell.show();
        }
        actor.set_position((width - 128) / 2, (width * 1.5 - 192) / 2);
        actor.set_scale((left ? -1 : 1) * width / 128, width / 128);
    }

    destroy() {
        this.parent = null;
        this.frame = this.current = this.wanted = null;
        for (const {actor} of this.atlases.values())
            actor.destroy();
        this.atlases.clear();
    }
}
