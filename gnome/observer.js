// Pure helpers. Shell supplies the focused window, tracker and UUID generator.
export const desktopId = id => typeof id === 'string' &&
    /^[\w+.-]{1,180}\.desktop$/.test(id);

export function identify(win, tracker) {
    try {
        const app = tracker.get_window_app(win);
        const id = app?.get_id();
        if (!desktopId(id))
            return null;
        const entry = app.get_app_info();
        if (entry?.get_id() !== id)
            return null;
        const clean = value => (value ?? '').replace(/[\p{C}\s]+/gu, ' ').trim();
        const name = clean(entry.get_display_name() || entry.get_name());
        if (!name || name.length > 100 || name !== filterTitle(name) || /[\/\\?]/.test(name))
            return null;
        const tags = (entry.get_categories?.() ?? '').split(';');
        const category = ['TerminalEmulator', 'WebBrowser', 'TextEditor', 'Development',
            'Office', 'Utility'].find(tag => tags.includes(tag)) ?? 'Other';
        return {id, name, category, generic: clean(entry.get_generic_name?.()).slice(0, 80)};
    } catch {
        return null;
    }
}

export const levels = ['ignore', 'apps', 'titles', 'labels'];

export class Permissions {
    constructor(saved = {}, all = false) {
        this.savedAll = all;
        this.sessionAll = false;
        this.entries = new Map(Object.entries(saved).filter(([id, level]) =>
            desktopId(id) && levels.includes(level)).slice(0, 128));
    }

    get all() {
        return this.savedAll || this.sessionAll;
    }

    set(id, level) {
        if (!desktopId(id) || !levels.includes(level))
            return false;
        if (this.entries.has(id) || this.entries.size < 128)
            this.entries.set(id, level);
        else
            return false;
        return true;
    }

    snapshot() {
        return Object.fromEntries(this.entries);
    }

    effective(app, mode) {
        if (!app || !['apps', 'titles'].includes(mode))
            return 'ignore';
        const level = this.entries.get(app.id) ?? (this.all ? 'titles' : 'ignore');
        if (level === 'ignore')
            return level;
        if (mode === 'apps' || app.category === 'TerminalEmulator')
            return 'apps';
        return level;
    }
}

export function filterTitle(value) {
    if (typeof value !== 'string' || value.length > 4096)
        return null;
    const raw = value.replace(/[\p{C}\s]+/gu, ' ').trim();
    if (/\b(?:nvapi|sk)-[\w.-]{16,}/i.test(raw))
        return null;
    if (/incognito|inprivate|private (window|browsing|tab)|password|keyring|bearer |api[_ -]?key|secret[=:]|token[=:]|(?:^|\s)(?:select .+ from |insert into |update .+ set |delete from )|[$#]>? /i.test(raw))
        return null;
    return Array.from(raw.replace(/\S*(?:\/|\\|\?|www\.|@)\S*/gi, '[link]'))
        .slice(0, 120).join('').trimEnd();
}

export function sample(win, tracker, permissions, mode) {
    if (!win || win.minimized || mode === 'off')
        return null;
    const app = identify(win, tracker);
    const level = permissions.effective(app, mode);
    if (level === 'ignore')
        return null;
    const title = level === 'apps' ? '' : filterTitle(win.get_title() ?? '');
    if (title === null)
        return null;
    const data = {app_id: app.id, app: app.name, category: app.category, title,
        monitor: Math.max(0, win.get_monitor() + 1),
        workspace: Math.max(0, (win.get_workspace()?.index() ?? -1) + 1)};
    if (level === 'labels' && title && !title.includes('[link]'))
        data.pid = Math.max(0, win.get_pid?.() ?? 0);
    return data;
}

// Hold only live approved windows. Never put a Mutter sequence on the wire.
export class Windows {
    constructor(random, closed = () => {}) {
        this.closed = closed;
        this.random = random;
        this.windows = new Map();
    }

    ref(win) {
        const key = win.get_stable_sequence?.() ?? win;
        const known = this.windows.get(key);
        if (known)
            return known.ref;
        if (this.windows.size >= 512)
            throw Error('Window limit');
        const ref = this.random();
        const signal = win.connect('unmanaged', () => {
            win.disconnect(signal);
            this.windows.delete(key);
            this.closed(win);
        });
        this.windows.set(key, {ref, win, signal});
        return ref;
    }

    clear() {
        for (const {win, signal} of this.windows.values())
            win.disconnect(signal);
        this.windows.clear();
    }
}
