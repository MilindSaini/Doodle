import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Pango from 'gi://Pango';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const clampTo = (n, min, max) => Math.max(min, Math.min(n, max));
const icon = name => new St.Icon({icon_name: name, icon_size: 16});

function wrapped(text, style_class) {
    const label = new St.Label({text, style_class, x_expand: true});
    const t = label.clutter_text;
    t.single_line_mode = false;
    t.line_wrap = true;
    t.line_wrap_mode = Pango.WrapMode.WORD_CHAR;
    t.ellipsize = Pango.EllipsizeMode.NONE;
    return label;
}

// Never cut within a word. Preserve whitespace and avoid partial grapheme clusters.
export function revealGroups(text) {
    const words = text.match(/\S+\s*/gu);
    if (!words || words.length > 72 || text.length > 480 ||
        words.join('') !== text || /\s[\p{M}\u200d]/u.test(text))
        return [];
    const groups = [];
    for (let i = 0; i < words.length; i += 3)
        groups.push(words.slice(i, i + 3).join(''));
    return groups;
}

export function positionBubble({area, box, point, scale}, wide, natural) {
    const inset = Math.ceil(11 * scale), gap = Math.ceil(12 * scale);
    const l = area.x + inset, t = area.y + inset;
    const r = area.x + area.width - inset, b = area.y + area.height - inset;
    const cx = point.x + box.width / 2, cy = point.y + box.height / 2;
    const width = Math.max(1, Math.min(Math.round((wide ? 400 : 320) * scale), r - l));
    const above = point.y - t - gap, below = b - point.y - box.height - gap;
    const side = Math.max(point.x - l, r - point.x - box.width) >= width + gap;
    // Keep a tall review attached above the same point when a useful scroll area fits.
    const preferred = Math.min(natural, 300 * scale);
    const edge = preferred <= above ? 'bottom' : preferred <= below ? 'top' :
        side ? (point.x - l >= width + gap ? 'right' : 'left') : above >= below ? 'bottom' : 'top';
    const vertical = edge === 'top' || edge === 'bottom';
    const limit = vertical ? (edge === 'bottom' ? above : below) : b - t;
    const height = Math.max(1, Math.min(natural, Math.max(Math.min(b - t, 154 * scale), limit)));
    const x = vertical ? cx - width / 2 : edge === 'right' ? point.x - width - gap : point.x + box.width + gap;
    const y = !vertical ? cy - height / 2 : edge === 'bottom' ? point.y - gap - height : point.y + box.height + gap;
    const left = Math.round(clampTo(x, l, r - width));
    const top = Math.round(clampTo(y, t, b - height));
    const margin = 24 * scale;
    const tx = vertical ? clampTo(cx - left, margin, width - margin) : edge === 'right' ? width : 0;
    const ty = vertical ? edge === 'bottom' ? height : 0 : clampTo(cy - top, margin, height - margin);
    return {left, top, width, height, tx, ty, edge};
}

export class Bubble {
    constructor(pet, action) {
        this.pet = pet;
        this.action = action;
        this.timer = this.layoutTimer = 0;
        this.actor = new St.Widget({visible: false, reactive: false,
            layout_manager: new Clutter.FixedLayout()});
        this.surface = new St.BoxLayout({vertical: true, style_class: 'doodle-bubble'});
        this.headerSlot = new St.BoxLayout({vertical: true});
        this.scroll = new St.ScrollView({hscrollbar_policy: St.PolicyType.NEVER,
            vscrollbar_policy: St.PolicyType.AUTOMATIC, overlay_scrollbars: true});
        this.content = new St.BoxLayout({vertical: true, style_class: 'doodle-copy'});
        if (this.scroll.set_child)
            this.scroll.set_child(this.content);
        else
            this.scroll.add_child(this.content);
        // Persistent composer slot: survives answer/status refreshes so draft,
        // cursor, selection, IME state and keyboard focus are never torn down.
        this.composerSlot = new St.BoxLayout({vertical: true, style_class: 'doodle-composer', visible: false});
        this.footerSlot = new St.BoxLayout({vertical: true});
        this.surface.add_child(this.headerSlot);
        this.surface.add_child(this.scroll);
        this.surface.add_child(this.composerSlot);
        this.surface.add_child(this.footerSlot);
        this.pointer = new St.Label({style_class: 'doodle-pointer'});
        this.actor.add_child(this.surface);
        this.actor.add_child(this.pointer);
        this.entry = this.entrySend = this.entryError = null;
        this.entrySignals = [];
        this.draft = '';
        this._savedFocus = null;
        pet.addChrome(this.actor);
    }

    get visible() {
        return this.actor.visible;
    }

    _ownsFocus() {
        const focus = global.stage.get_key_focus?.();
        if (!focus)
            return false;
        if (this.entry && (focus === this.entry || focus === this.entry.clutter_text))
            return true;
        if (focus === this.entrySend)
            return true;
        return Boolean(this.controls?.includes(focus));
    }

    _typing() {
        const focus = global.stage.get_key_focus?.();
        return Boolean(this.entry && this.composerSlot.visible &&
            (focus === this.entry || focus === this.entry.clutter_text));
    }

    rememberFocus() {
        if (this._ownsFocus() || this._savedFocus)
            return;
        const actor = global.stage.get_key_focus?.();
        const win = global.display?.get_focus_window?.() ?? null;
        this._savedFocus = actor || win ? {actor, win} : null;
    }

    _restoreFocus() {
        const saved = this._savedFocus;
        this._savedFocus = null;
        if (!saved || !this._ownsFocus())
            return;
        const current = global.display?.get_focus_window?.() ?? null;
        if (saved.win && (current !== saved.win || saved.win.minimized))
            return;
        try {
            if (saved.actor && !saved.actor.destroyed)
                saved.actor.grab_key_focus?.();
        } catch {
            // Original actor may have been destroyed while the bubble was open.
        }
    }

    _ensureComposer() {
        if (this.entry || typeof St.Entry !== 'function')
            return;
        const row = new St.BoxLayout({style_class: 'doodle-line', x_expand: true});
        const entry = new St.Entry({
            style_class: 'doodle-entry',
            hint_text: 'Ask Doodle…',
            can_focus: true,
            x_expand: true,
            accessible_name: 'Ask Doodle',
        });
        const send = new St.Button({
            style_class: 'doodle-control doodle-icon',
            child: icon('mail-send-symbolic'),
            accessible_name: 'Send question',
            can_focus: true,
            reactive: true,
        });
        const error = wrapped('', 'doodle-entry-error');
        error.visible = false;
        row.add_child(entry);
        row.add_child(send);
        this.composerSlot.add_child(row);
        this.composerSlot.add_child(error);
        this.entry = entry;
        this.entrySend = send;
        this.entryError = error;
        const text = entry.clutter_text;
        const watch = (obj, signal, fn) => {
            if (obj?.connect)
                this.entrySignals.push([obj, obj.connect(signal, fn)]);
        };
        watch(text, 'activate', () => {
            if (this.entry === entry && !this.card?.pending && !this.card?.preview &&
                this.entrySend?.reactive !== false)
                this.action('submit-question', entry.get_text());
        });
        watch(text, 'text-changed', () => {
            if (this.entry !== entry)
                return;
            this.draft = entry.get_text();
            if (this.entryError?.visible && Array.from(this.draft.trim()).length <= 300) {
                this.entryError.text = '';
                this.entryError.visible = false;
                if (this.card)
                    this._layout();
            }
        });
        watch(text, 'key-press-event', (_actor, event) =>
            this.entry === entry ? this._entryKey(event) : Clutter.EVENT_STOP);
        watch(send, 'key-press-event', (_actor, event) =>
            this.entrySend === send ? this._key(event) : Clutter.EVENT_STOP);
        watch(send, 'clicked', () => {
            if (this.entrySend === send && send.reactive !== false &&
                !this.card?.pending && !this.card?.preview)
                this.action('submit-question', entry.get_text());
        });
        if (this.draft)
            entry.set_text(this.draft);
    }

    _destroyComposer() {
        for (const [obj, id] of this.entrySignals) {
            try {
                obj.disconnect(id);
            } catch {
                // Already destroyed.
            }
        }
        this.entrySignals = [];
        this.composerSlot.destroy_all_children();
        this.composerSlot.visible = false;
        this.entry = this.entrySend = this.entryError = null;
        this.draft = '';
    }

    setComposerError(message) {
        if (!this.entryError)
            return;
        this.entryError.text = message || '';
        this.entryError.visible = Boolean(message);
        if (this.card)
            this._layout();
    }

    focusComposer() {
        if (!this.entry || !this.composerSlot.visible)
            return false;
        this.rememberFocus();
        (this.entry.clutter_text?.grab_key_focus ? this.entry.clutter_text : this.entry).grab_key_focus();
        return true;
    }

    clearComposerDraft() {
        this.draft = '';
        if (this.entry)
            this.entry.set_text('');
        if (this.entryError) {
            this.entryError.text = '';
            this.entryError.visible = false;
        }
    }

    _focusList() {
        const list = [];
        if (this.entry && this.composerSlot.visible)
            list.push(this.entry);
        if (this.entrySend && this.composerSlot.visible && this.entrySend.reactive !== false)
            list.push(this.entrySend);
        return [...(this.controls ?? []), ...list];
    }

    _entryKey(event) {
        if (!this.card)
            return Clutter.EVENT_PROPAGATE;
        const key = event.get_key_symbol();
        if (key === Clutter.KEY_Escape) {
            this.action('back');
            return Clutter.EVENT_STOP;
        }
        if (key === Clutter.KEY_Tab || key === Clutter.KEY_ISO_Left_Tab) {
            const list = this._focusList();
            const reverse = key === Clutter.KEY_ISO_Left_Tab ||
                (event.get_state() & Clutter.ModifierType.SHIFT_MASK);
            const focus = global.stage.get_key_focus?.();
            const index = list.indexOf(focus === this.entry?.clutter_text ? this.entry : focus);
            const target = list[(index + list.length + (reverse ? -1 : 1)) % list.length];
            if (!target)
                return Clutter.EVENT_PROPAGATE;
            if (target === this.entry && this.entry.clutter_text?.grab_key_focus)
                this.entry.clutter_text.grab_key_focus();
            else
                target.grab_key_focus();
            return Clutter.EVENT_STOP;
        }
        return Clutter.EVENT_PROPAGATE;
    }

    _button(parent, spec, style, child) {
        const [key, caption, , , disabled, target] = spec;
        const button = new St.Button({style_class: 'doodle-control ' + style, child,
            accessible_name: caption, can_focus: !disabled, reactive: !disabled});
        if (disabled)
            button.add_style_pseudo_class('insensitive');
        else {
            this.controls.push(button);
            // Handle navigation before St consumes the focused button's key event.
            button.connect('key-press-event', (_actor, event) =>
                this.buttons?.get(key) === button ? this._key(event) : Clutter.EVENT_STOP);
            button.connect('clicked', () => {
                if (this.buttons?.get(key) !== button)
                    return;
                if (key === 'answer') {
                    button.grab_key_focus();
                    this.finish();
                } else {
                    this.action(key, target);
                }
            });
        }
        this.buttons.set(key, button);
        parent.add_child(button);
        return button;
    }

    _key(event) {
        if (!this.card)
            return Clutter.EVENT_PROPAGATE;
        const key = event.get_key_symbol();
        const focus = global.stage.get_key_focus();
        // Explicit activation only for opening Review. St owns Send once.
        // Never activate an actor replaced by an asynchronous reply.
        if (this.card.page === 'resume' && focus && focus === this.buttons.get('review') &&
            [Clutter.KEY_space, Clutter.KEY_Return, Clutter.KEY_KP_Enter].includes(key))
            this.action('review');
        else if (focus && focus === this.buttons.get('review-question') &&
            [Clutter.KEY_space, Clutter.KEY_Return, Clutter.KEY_KP_Enter].includes(key))
            this.action('review-question');
        else if (key === Clutter.KEY_Escape)
            this.action('back');
        else if ([Clutter.KEY_space, Clutter.KEY_Return, Clutter.KEY_KP_Enter].includes(key) &&
            focus === this.buttons.get('answer'))
            this.finish();
        else if (key === Clutter.KEY_Tab || key === Clutter.KEY_ISO_Left_Tab ||
            (this.card.rows && [Clutter.KEY_Down, Clutter.KEY_Up, Clutter.KEY_Home, Clutter.KEY_End].includes(key))) {
            const tab = key === Clutter.KEY_Tab || key === Clutter.KEY_ISO_Left_Tab;
            const list = tab ? this._focusList() : this.rows.filter(row => row.reactive);
            const reverse = key === Clutter.KEY_Up || key === Clutter.KEY_ISO_Left_Tab ||
                (tab && (event.get_state() & Clutter.ModifierType.SHIFT_MASK));
            const index = list.indexOf(focus);
            const next = key === Clutter.KEY_Home ? 0 : key === Clutter.KEY_End ? list.length - 1 :
                (index + list.length + (reverse ? -1 : 1)) % list.length;
            const target = list[next];
            if (!target)
                return Clutter.EVENT_PROPAGATE;
            if (target === this.entry && this.entry.clutter_text?.grab_key_focus)
                this.entry.clutter_text.grab_key_focus();
            else
                target.grab_key_focus();
            if (this.rows.includes(target)) {
                const adj = this._adjustment();
                if (adj)
                    adj.value = clampTo(adj.value, target.y + target.height - adj.page_size, target.y);
            }
        } else if ([Clutter.KEY_Page_Up, Clutter.KEY_Page_Down, Clutter.KEY_Up, Clutter.KEY_Down].includes(key)) {
            const adj = this._adjustment();
            if (adj)
                adj.value += (key === Clutter.KEY_Up || key === Clutter.KEY_Page_Up ? -1 : 1) * adj.page_size * .8;
        } else {
            return Clutter.EVENT_PROPAGATE;
        }
        return Clutter.EVENT_STOP;
    }

    _adjustment() {
        return this.scroll.vadjustment ?? this.scroll.get_vscroll_bar?.()?.get_adjustment();
    }

    _clearContent() {
        for (const id of [this.timer, this.layoutTimer])
            if (id)
                GLib.Source.remove(id);
        this.timer = this.layoutTimer = 0;
        this.headerSlot.destroy_all_children();
        this.content.destroy_all_children();
        this.footerSlot.destroy_all_children();
        this.actor.remove_all_transitions();
        this.actor.opacity = 255;
        this.actor.translation_y = 0;
        this.actor.set_scale(1, 1);
        this.label = this.dots = null;
        this.controls = this.rows = null;
        this.buttons = null;
    }

    show(card, force = false) {
        const signature = JSON.stringify(card);
        if (!force && signature === this.signature)
            return;
        const old = this.card;
        const changed = old?.page !== card.page;
        const typing = this._typing();
        const focused = this.controls?.includes(global.stage.get_key_focus());
        const animate = this.pet.animated && changed;
        this._clearContent();
        this.card = card;
        this.signature = signature;
        this.buttons = new Map();
        this.rows = [];
        this.controls = [];
        const header = new St.BoxLayout({style_class: 'doodle-line'});
        this.headerSlot.add_child(header);
        if (card.back)
            this._button(header, ['back', 'Back'], 'doodle-icon', icon('go-previous-symbolic'));
        else
            header.add_child(icon(card.heading === 'Where was I?' ? 'find-location-symbolic' :
                card.page === 'marked' || card.page === 'saved' ? 'bookmark-new-symbolic' :
                card.page === 'ai' || card.page === 'result' ? 'starred-symbolic' : 'document-open-recent-symbolic'));
        header.add_child(wrapped(card.heading, 'doodle-heading'));
        if (card.privacy)
            header.add_child(new St.Label({text: card.privacy, style_class: 'doodle-privacy'}));
        this._button(header, ['close', 'Close Doodle answer'], 'doodle-icon', icon('window-close-symbolic'));
        this.content.style_class = card.rows ? 'doodle-list' : 'doodle-copy';
        if (card.example)
            this.content.add_child(wrapped(card.example, 'doodle-example'));
        if (card.intro)
            this.content.add_child(wrapped(card.intro, 'doodle-text'));
        for (const [i, spec] of (card.rows ?? []).entries()) {
            if (i === 4 && card.page === 'more')
                this.content.add_child(new St.Widget({style_class: 'doodle-divider'}));
            const line = new St.BoxLayout({style_class: 'doodle-line', x_expand: true});
            const glyph = icon(spec[2]);
            glyph.style_class = 'doodle-' + (spec[3] || 'lilac');
            line.add_child(glyph);
            line.add_child(wrapped(spec[1], 'doodle-text'));
            const arrow = icon('go-next-symbolic');
            arrow.style_class = 'doodle-meta';
            line.add_child(arrow);
            this.rows.push(this._button(this.content, spec, 'doodle-option', line));
        }
        if (card.body) {
            this.label = wrapped(card.body, 'doodle-text');
            this.label.accessible_name = '';
            this._button(this.content, ['answer', card.body], 'doodle-answer', this.label);
        }
        if (card.preview)
            this.content.add_child(wrapped(card.preview, 'doodle-preview'));
        if (card.goal)
            this.content.add_child(wrapped('Your goal\n' + card.goal, 'doodle-note'));
        if (card.note || card.suggestion)
            this.content.add_child(wrapped(card.note ? 'Your next step\n' + card.note :
                'Suggested next step\n' + card.suggestion, 'doodle-note'));
        if (card.meta)
            this.content.add_child(wrapped(card.meta, 'doodle-meta'));
        if (card.pending) {
            const dots = new St.BoxLayout({style_class: 'doodle-line'});
            this.content.add_child(dots);
            this.dots = Array.from({length: 3}, () => {
                const dot = new St.Label({text: '•', style_class: 'doodle-meta', accessible_name: ''});
                dots.add_child(dot);
                return dot;
            });
        }
        if (card.composer && !card.preview) {
            this._ensureComposer();
            if (this.entry) {
                if (card.composer.hint && this.entry.hint_text !== card.composer.hint)
                    this.entry.hint_text = card.composer.hint;
                if (card.composer.clearDraft)
                    this.clearComposerDraft();
                const disabled = Boolean(card.composer.disabled);
                this.entrySend.reactive = !disabled;
                this.entrySend.can_focus = !disabled;
                if (card.composer.error)
                    this.setComposerError(card.composer.error);
                this.composerSlot.visible = true;
            }
        } else {
            this.composerSlot.visible = false;
        }
        if (card.footer.length) {
            const footer = new St.BoxLayout({style_class: 'doodle-line'});
            this.footerSlot.add_child(footer);
            for (const spec of card.footer) {
                const line = new St.BoxLayout({style_class: 'doodle-line'});
                line.add_child(wrapped(spec[1], 'doodle-caption'));
                if (spec[0] === 'more')
                    line.add_child(icon('pan-up-symbolic'));
                const primary = spec === card.footer.at(-1) && spec[0] !== 'cancel';
                const button = this._button(footer, spec, primary ? 'doodle-primary' : 'doodle-secondary', line);
                button.x_expand = true;
            }
        }
        if (changed)
            this.actor.get_parent?.()?.set_child_above_sibling(this.actor, null);
        this.actor.show();
        this._layout();
        this.layoutTimer = GLib.idle_add(GLib.PRIORITY_LOW, () => {
            this.layoutTimer = 0;
            if (this.card)
                this._layout();
            return GLib.SOURCE_REMOVE;
        });
        if (!typing && focused)
            (card.preview ? (this.buttons.get('answer-question') || this.controls[0]) :
                (this.rows[0] || this.buttons.get('answer') || this.controls[0])).grab_key_focus();
        if (animate) {
            this.actor.opacity = old ? 180 : 0;
            this.actor.set_scale(.96, .96);
            this.actor.translation_y = this.offset;
            this.actor.ease({opacity: 255, scale_x: 1, scale_y: 1, translation_y: 0,
                duration: old ? 180 : 200, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
            this.rows.forEach((row, i) => {
                row.opacity = 0;
                row.translation_y = 5 * this.pet.scale;
                row.ease({opacity: 255, translation_y: 0, delay: i * 24, duration: 140,
                    mode: Clutter.AnimationMode.EASE_OUT_QUAD});
            });
        }
        if (this.pet.animated && card.pending) {
            let phase = 0;
            this.timer = GLib.timeout_add(GLib.PRIORITY_LOW, 180, () => {
                this.dots.forEach((dot, i) => dot.ease({opacity: phase % 3 === i ? 240 : 92, duration: 160}));
                phase++;
                return GLib.SOURCE_CONTINUE;
            });
        } else if (animate && card.body && !card.immediate) {
            this._reveal(card.body);
        }
    }

    _layout() {
        const {width} = positionBubble(this.pet, Boolean(this.card.preview), 1);
        this.surface.set_size(-1, -1);
        this.scroll.height = 0;
        const fixed = this.surface.get_preferred_height(width)[1];
        const inner = width - 32 * this.pet.scale;
        for (const row of this.rows)
            row.child.width = Math.max(1, inner - 12 * this.pet.scale);
        const natural = fixed + this.content.get_preferred_height(Math.max(1, inner))[1];
        const {left, top, height, tx, ty, edge} = positionBubble(this.pet, Boolean(this.card.preview), natural);
        this.scroll.height = Math.max(1, height - fixed);
        this.surface.set_size(width, height);
        this.actor.set_size(width, height);
        this.actor.set_position(left, top);
        this.actor.set_pivot_point(tx / width, ty / height);
        this.offset = (edge === 'top' ? -8 : 8) * this.pet.scale;
        this.pointer.text = {top: '▲', bottom: '▼', left: '◀', right: '▶'}[edge];
        const pw = this.pointer.get_preferred_width(-1)[1];
        const ph = this.pointer.get_preferred_height(pw)[1];
        this.pointer.set_position(Math.round(tx - pw / 2), Math.round(ty - ph / 2));
    }

    _reveal(text) {
        const groups = revealGroups(text);
        if (groups.length < 2)
            return;
        const width = this.surface.width - 32 * this.pet.scale;
        this.label.height = this.label.get_preferred_height(Math.max(1, width))[1];
        this.label.text = groups.shift();
        this.timer = GLib.timeout_add(GLib.PRIORITY_LOW, 60, () => {
            this.label.text += groups.shift();
            if (groups.length)
                return GLib.SOURCE_CONTINUE;
            this.timer = 0;
            return GLib.SOURCE_REMOVE;
        });
    }

    finish() {
        if (this.card?.pending || !this.timer)
            return;
        GLib.Source.remove(this.timer);
        this.timer = 0;
        this.label.text = this.card.body;
    }

    _empty() {
        this._clearContent();
        this._destroyComposer();
        this.surface.set_size(-1, -1);
        this.signature = this.card = null;
    }

    dismiss(animate = false) {
        const reverse = this.card && animate && this.pet.animated;
        if (reverse) {
            // Keep the rendered answer only for the short exit. Privacy resets always destroy immediately.
            this.finish();
            if (this.timer)
                GLib.Source.remove(this.timer);
            this.timer = 0;
            for (const button of this.controls ?? [])
                button.reactive = button.can_focus = false;
            if (this.entrySend)
                this.entrySend.reactive = this.entrySend.can_focus = false;
            this.actor.remove_all_transitions();
            this.actor.ease({opacity: 0, scale_x: .96, scale_y: .96, translation_y: this.offset,
                duration: 120, mode: Clutter.AnimationMode.EASE_OUT_QUAD,
                onComplete: () => this.dismiss()});
        } else {
            this._restoreFocus();
            this._empty();
            this.actor.hide();
        }
    }

    destroy() {
        this._savedFocus = null;
        this.dismiss();
        Main.layoutManager.removeChrome(this.actor);
        this.actor.destroy();
    }
}
