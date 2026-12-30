// Pure helpers. Shell supplies the focused window, tracker and UUID generator.
export const desktopId = id => typeof id === 'string' &&
    /^[\w+.-]{1,180}\.desktop$/.test(id);

// Credentials and web capability outrank category and every user grant.
// Keep in sync with companion.adapters and tests/privacy-cases.json.
const web = /browser|chrom(?:e|ium)|firefox|webkit|webapp|epiphany|brave|vivaldi|librewolf|waterfox|microsoft.edge|--app[= -]|x-scheme-handler\/https?|https?:\/\//i;
const denied = /--app(?:-id)?[= -]|(?:^|\s)(?:crx_|chrome-[a-p]{32}-)|password|keyring|keepass|bitwarden|credential|incognito|inprivate|private (window|browsing|tab)/i;
const detailCategories = ['TextEditor', 'Development', 'Office', 'AudioVideo', 'Graphics', 'Science', 'Education', 'FileManager'];

export function ceiling(app, contextAll = false) {
    if (!app || denied.test(app.id + ' ' + (app.name ?? '')))
        return 'ignore';
    if (contextAll && app.category === 'Other')
        return 'apps';
    if (['WebBrowser', 'TerminalEmulator'].includes(app.category) || web.test(app.id + ' ' + (app.name ?? '')))
        return 'apps';
    return detailCategories.includes(app.category) ? 'titles' : 'ignore';
}

export function unregistered(win, tracker) {
    try {
        if (!win || win.is_private?.() || win.is_password?.())
            return false;
        const id = tracker.get_window_app(win)?.get_id();
        return !id || id.startsWith('window:');
    } catch {
        return false;
    }
}

export function identify(win, tracker, contextAll = false) {
    try {
        if (win.is_private?.() || win.is_password?.())
            return null;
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
        const generic = clean(entry.get_generic_name?.()).slice(0, 80);
        const exec = entry.get_executable?.();
        const metadata = [id, name, generic, exec, entry.get_commandline?.(),
            entry.get_startup_wm_class?.(), entry.get_string?.('X-Flatpak'),
            entry.get_string?.('X-SnapInstanceName'), entry.get_supported_types?.()?.join(' '), ...tags].join(' ');
        if (!exec || denied.test(metadata))
            return null;
        let category = detailCategories.find(tag => tags.includes(tag)) ?? 'Other';
        if (tags.includes('TerminalEmulator'))
            category = 'TerminalEmulator';
        if (web.test(metadata))
            category = 'WebBrowser';
        return category === 'Other' && !contextAll ? null : {id, name, category, generic};
    } catch {
        return null;
    }
}

export const levels = ['ignore', 'apps', 'titles', 'labels'];

export class Permissions {
    constructor(saved = {}, all = false) {
        this.savedAll = all;
        this.sessionAll = false;
        this.broad = false;
        this.contextAll = false;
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
        const cap = ceiling(app, this.contextAll && this.broad && this.sessionAll);
        if (level === 'ignore' || cap === 'ignore')
            return 'ignore';
        if (mode === 'apps' || level === 'apps')
            return 'apps';
        if (cap === 'apps')
            return this.broad && this.sessionAll ? 'titles' : 'apps';
        return level;
    }
}

export function filterTitle(value) {
    if (typeof value !== 'string' || value.length > 4096)
        return null;
    const raw = value.replace(/[\p{C}\s]+/gu, ' ').trim();
    if (/\b(?:(?:nvapi|sk)-|AIza|AQ\.)[\w.-]{16,}/i.test(raw))
        return null;
    if (/incognito|inprivate|private (window|browsing|tab)|password|keyring|bearer |api[_ -]?key|secret[=:]|token[=:]|(?:^|\s)(?:select .+ from |insert into |update .+ set |delete from )|[$#]>? /i.test(raw))
        return null;
    // Mask a parenthesized folder as a unit, including spaces in its name.
    const masked = raw.replace(/(^| )\((?:~?\/|[a-z]:\\|\\\\).*\)(?= [-–—|·] |$)/i, '$1[link]');
    return Array.from(masked.replace(/\S*(?:\/|\\|\?|www\.|@)\S*/gi, '[link]'))
        .slice(0, 120).join('').trimEnd();
}

export function sample(win, tracker, permissions, mode, exactOnly = false) {
    if (!win || win.minimized || mode === 'off')
        return null;
    const app = identify(win, tracker, permissions.contextAll);
    const level = permissions.effective(app, mode);
    if (level === 'ignore')
        return null;
    const raw = level === 'apps' ? '' : win.get_title() ?? '';
    const title = filterTitle(raw);
    if (title === null || (exactOnly && title !== raw))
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
