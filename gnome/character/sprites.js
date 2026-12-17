import Clutter from 'gi://Clutter';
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
            if (!cache.load_sliced_image) {
                const actor = new St.Widget({layout_manager: new Clutter.FixedLayout(),
                    clip_to_allocation: true, width: 128, height: 192});
                const sheet = cache.load_file_async(file, 1024, 768, 1, 1);
                sheet.set_size(1024, 768);
                actor.add_child(sheet);
                actor.set_pivot_point(0.5, 0.5);
                this.parent.add_child(actor);
                this.atlases.set(name, {actor, sheet, ready: true});
            } else {
                this._loadSliced(cache, file, name);
            }
        }
        const entry = this.atlases.get(name);
        if (entry.ready)
            this._paint(entry);
    }

    _loadSliced(cache, file, name) {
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
                this._paint(entry);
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

    _paint({actor, sheet}) {
        const {width, index, left} = this.wanted;
        if (this.current !== actor) {
            this.current?.hide();
            this.current = actor;
            actor.show();
        }
        if (sheet)
            sheet.set_position(-(index % 8) * 128, -Math.floor(index / 8) * 192);
        const cell = sheet ?? actor.get_child_at_index(index);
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
