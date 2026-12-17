import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {Permissions, Windows, identify, filterTitle, levels, sample} from './observer.js';

const focused = () => global.display.get_focus_window();
const tracker = () => Shell.WindowTracker.get_default();

export function createPanel(extension, menu, row, observation) {
    return new Panel(extension, menu, row, observation);
}

class Panel {
    constructor(extension, menu, row, observation) {
        this.owner = extension;
        this.historyGeneration = 0;
        this.historyCall = 0;
        this.storage = '';
        this.windows = new Windows(() => GLib.uuid_string_random(), win => {
            // Keep the reference for validating history, release the destroyed Mutter window.
            for (const match of this.matches) {
                if (match.win === win)
                    match.win = null;
            }
        });
        this.settings = extension.getSettings('org.gnome.shell.extensions.where-was-i.privacy');
        this.matches = [];
        const reload = () => {
            if (this.writing)
                return;
            this.permissions = new Permissions(this.saved(), this.settings.get_boolean('all-apps'));
            if (this.owner._owner) {
                this.pause();
                this.hideHistory();
            }
        };
        reload();
        this.settingIds = ['permissions', 'all-apps', 'history', 'history-titles', 'history-notes'].map(key =>
            this.settings.connect('changed::' + key, reload));

        const manage = observation;
        manage.addMenuItem(new PopupMenu.PopupSeparatorMenuItem('Manage current app'));
        this.identity = row('', manage);
        const choices = ['Ignore', 'App only', 'Allow titles', 'Allow titles and selected labels'];
        this.addTitle = manage.addAction('Add current tab title · restart with titles', () => {
            const win = focused();
            const app = this.requested();
            if (!this.canMatch(app) || win !== this.requestWindow || !extension._canStart())
                return;
            const title = win.get_title();
            if (!title || title !== filterTitle(title) || title.includes('[link]')) {
                extension._answer.text = 'Cannot add a private, shortened or filtered title.';
                return;
            }
            if (this.matches.some(m => m.win === win && m.title === title))
                return;
            extension._setMode('titles', false, [...this.matches.filter(m => m.win), {win, title, app_id: app.id}]);
        });
        this.matchHelp = row('Approved only · matches the exact title in this window, including identical tabs. Pause to clear.', manage);
        this.actions = levels.map((level, i) => manage.addAction(choices[i], () => {
            const app = this.requested();
            if (!app)
                return;
            if (!this.permissions.set(app.id, level)) {
                extension._answer.text = 'Permission limit reached. Remove an approval first.';
                return;
            }
            this.pause();
            this.hideHistory();
            // Restrictions survive the next login, including a later change to All apps.
            const saved = this.saved();
            const previous = saved[app.id] ?? (this.permissions.all ? 'titles' : 'ignore');
            if (level === 'ignore' || levels.indexOf(previous) > i) {
                saved[app.id] = level;
                this.save(saved);
            }
        }));
        row('Changes pause recall. Reducing access deletes saved history for that app. Save approvals for history.', manage);
        this.remember = manage.addAction('Save permission for this app', () => {
            const app = this.requested();
            if (!app)
                return;
            const saved = new Permissions(this.saved(), this.permissions.all);
            if (this.permissions.all && !this.permissions.entries.has(app.id))
                return;
            if (saved.set(app.id, this.permissions.entries.get(app.id) ?? 'ignore'))
                this.save(saved.snapshot());
        });
        manage.addAction('Remove all saved and temporary permissions', () => {
            this.settings.set_string('startup', 'off');
            this.settings.set_boolean('all-apps', false);
            this.permissions = new Permissions();
            this.pause();
            this.save({});
        });
        manage.connect('open-state-changed', (_menu, open) => {
            if (!open)
                return;
            const app = identify(focused(), tracker());
            this.requestId = app?.id;
            this.requestWindow = focused();
            this.addTitle.visible = this.canMatch(app);
            this.matchHelp.visible = this.addTitle.visible;
            this.addTitle.setSensitive(this.addTitle.visible && extension._canStart());
            this.identity.text = app ? [app.name, app.id, app.generic || app.category,
                choices[levels.indexOf(this.permissions.effective(app, 'titles'))],
                this.saved()[app.id] ? 'Saved level · ' + this.saved()[app.id] : 'Unsaved']
                .join('\n') : 'No verified desktop entry';
            for (const item of [...this.actions, this.remember])
                item.setSensitive(Boolean(app));
        });

        menu.addAction('Settings…', () => this.open());
    }

    canMatch(app) {
        return Boolean(app && app.category !== 'TerminalEmulator' && !this.permissions.all &&
            !this.permissions.entries.has(app.id) && this.matches.filter(m => m.win).length < 16);
    }

    matchPolicy() {
        return this.matches.map(m => {
            m.window_ref = this.windows.ref(m.win);
            return {app_id: m.app_id, title: m.title, window_ref: m.window_ref};
        });
    }

    status(mode) {
        const count = [...this.permissions.entries.values()].filter(v => v !== 'ignore').length;
        const active = this.matches.filter(m => m.win).length;
        if (!this.permissions.all && !count && !active)
            return 'No apps approved · open Settings';
        const scope = this.permissions.all ? 'All apps except exclusions' :
            count + ' approved' + (active ? ' · ' + active + (active === 1 ? ' title match' : ' title matches') : '');
        return scope + (mode === 'titles' ? ' · titles allowed' : ' · app names only');
    }

    openApps() {
        const apps = new Map();
        for (const actor of global.get_window_actors()) {
            const win = actor.meta_window;
            if (!win || win.skip_taskbar || this.owns(win))
                continue;
            const app = identify(win, tracker());
            if (app)
                apps.set(app.id, app.name);
            if (apps.size >= 128)
                break;
        }
        return Object.fromEntries(apps);
    }

    recording() {
        return this.settings.get_boolean('history');
    }

    watch() {
        if (!this.recording())
            return;
        this.watchId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 3000, () => {
            this.pulse();
            return GLib.SOURCE_CONTINUE;
        });
    }

    pulse(boundary = null, challenge = undefined) {
        const owner = this.owner;
        const row = owner._view?.current;
        if (!row || !this.recording() || !owner._view.active)
            return;
        let activity = boundary;
        if (!activity) {
            const win = owner._window;
            if (owner._pending || owner._timer || owner._sleeping || !win || win !== focused() ||
                win.minimized || this.owns(win) || owner._view.generation !== owner._generation)
                return;
            try {
                const actual = this.sample(win);
                if (!actual || actual.app_id !== row.app_id || actual.window_ref !== row.window_ref ||
                    actual.title !== row.title || actual.monitor !== row.monitor ||
                    actual.workspace !== row.workspace || actual.pid !== owner._pid) {
                    this.pulse('gap');
                    owner._track();
                    return;
                }
                activity = owner._idleMonitor ?
                    (owner._idleMonitor.get_idletime() >= 60000 ? 'idle' : 'foreground') : 'unknown';
            } catch {
                activity = 'gap';
            }
        }
        this.history({op: 'pulse', session: owner._view.session, generation: owner._generation,
            event: row.event_id, activity, challenge, stamp: GLib.get_monotonic_time()});
    }

    hideHistory() {
        this.historyGeneration++;
        this.storage = '';
        this.publish(null, false, undefined, {});
    }

    forget(scope) {
        this.owner._setMode('off');
        this.owner._answer.text = 'Deletion unconfirmed';
        this.history({op: 'forget', scope, confirm: true});
    }

    history(data, deliver = null) {
        const owner = this.owner;
        if (!owner._owner || !owner._bus || !owner._live || owner._sleeping || owner._locked || owner._blank)
            return;
        const generation = this.historyGeneration;
        const pulse = data.op === 'pulse';
        const serial = pulse || deliver ? null : ++this.historyCall;
        const child = this.child;
        owner._bus.call(owner._owner, '/local/wherewasi/Companion', 'local.wherewasi.Companion2',
            'History', new GLib.Variant('(s)', [JSON.stringify(data)]), new GLib.VariantType('(s)'),
            Gio.DBusCallFlags.NO_AUTO_START, data.op === 'confirm' ? 19000 : 4000, null, (bus, result) => {
                if (owner._locked || owner._blank || owner._sleeping || !owner._live ||
                    (generation !== this.historyGeneration && data.op !== 'forget') ||
                    (!pulse && !deliver && serial !== this.historyCall))
                    return;
                let value;
                try {
                    value = JSON.parse(bus.call_finish(result).deepUnpack()[0]);
                } catch {
                    value = {status: data.op === 'forget' ? 'Deletion unconfirmed' : 'History unavailable'};
                }
                if (deliver) {
                    deliver(value);
                    return;
                }
                if (pulse) {
                    if (this.storage !== value.status && owner._view) {
                        this.storage = value.status;
                        owner._render();
                    }
                    return;
                }
                if (data.op === 'forget') {
                    owner._answer.text = value.status;
                    owner._status.text = value.status;
                }
                if (child && child === this.child)
                    this.publish(owner._view, false, undefined, value);
            });
    }

    owns(win) {
        return Boolean(this.child && String(win.get_pid?.()) === this.child.get_identifier());
    }

    open(summary = false) {
        this.showSummary = summary;
        if (this.child) {
            this.publish(this.owner._view, true);
            return;
        }
        try {
            const flags = Gio.SubprocessFlags;
            const launcher = new Gio.SubprocessLauncher({flags: flags.STDIN_PIPE | flags.STDOUT_PIPE});
            launcher.set_cwd(GLib.build_filenamev([GLib.get_home_dir(), '.local', 'share',
                'where-was-i-starter']));
            const child = launcher.spawnv(['/usr/bin/python3', '-Bs', '-m', 'companion.settings', '--panel']);
            this.child = child;
            const stream = new Gio.DataInputStream({base_stream: child.get_stdout_pipe()});
            const receive = (source, result) => {
                if (child !== this.child)
                    return;
                try {
                    const [line] = source.read_line_finish_utf8(result);
                    if (!line)
                        return;
                    this.command(JSON.parse(line));
                    source.read_line_async(0, null, receive);
                } catch {
                    child.force_exit();
                }
            };
            stream.read_line_async(0, null, receive);
            child.wait_check_async(null, (proc, result) => {
                if (this.child !== proc)
                    return;
                this.child = this.next = null;
                this.writingView = false;
                try {
                    proc.wait_check_finish(result);
                } catch {
                    this.owner._answer.text = 'Settings unavailable · run bash doctor.sh';
                }
            });
            this.publish(this.owner._view);
        } catch {
            this.owner._answer.text = 'Settings unavailable · run bash doctor.sh';
        }
    }

    command({op, data, session, anchor}) {
        if (op === 'history') {
            if (this.owner._sleeping || !this.owner._live)
                return;
            if (data.op === 'forget' && data.confirm === true)
                this.forget(data.scope);
            else if (['resume', 'page', 'context', 'status', 'preview', 'confirm'].includes(data.op))
                this.history(data);
            return;
        }
        if (op === 'list-apps') {
            this.publish(this.owner._view, false, this.openApps());
            return;
        }
        if (op === 'pose') {
            this.owner._character?.play(data, true);
            return;
        }
        const view = this.owner._view;
        if (!view || session !== view.session || anchor !== (view.mark?.event_id ?? null) ||
            !['notes', 'correct', 'preview', 'confirm', 'rules'].includes(op))
            return;
        if (op === 'notes') {
            const goal = filterTitle(data.goal), note = filterTitle(data.note);
            if (goal === null || note === null)
                return;
            data = {goal, note};
        }
        if (op === 'confirm' && (!data.ticket || data.ticket !== view.model?.ticket))
            return;
        if (op === 'correct' && !view.recent.some(row => row.event_id === data.event_id))
            return;
        this.act(op, data);
    }

    render(view) {
        this.publish(view);
    }

    // Only one write and the most recent snapshot can be pending on the private pipe.
    publish(view, present = false, apps = undefined, history = undefined) {
        const child = this.child;
        if (!child)
            return;
        this.next = {view, summary: this.showSummary || this.next?.summary, history: history ?? this.next?.history, apps: apps ?? this.next?.apps, present: present || Boolean(this.next?.present)};
        this.showSummary = false;
        if (this.writingView)
            return;
        const send = () => {
            const bytes = new TextEncoder().encode(JSON.stringify(this.next) + '\n');
            this.next = null;
            this.writingView = true;
            child.get_stdin_pipe().write_all_async(bytes, 0, null, (stream, result) => {
                if (child !== this.child)
                    return;
                this.writingView = false;
                try {
                    stream.write_all_finish(result);
                    if (this.next)
                        send();
                } catch {
                    child.force_exit();
                }
            });
        };
        send();
    }

    saved() {
        return this.settings.get_value('permissions').deepUnpack();
    }

    save(values) {
        this.writing = true;
        const saved = Object.keys(values).length <= 128 &&
            this.settings.set_value('permissions', new GLib.Variant('a{ss}', values));
        this.writing = false;
        this.hideHistory();
        if (!saved)
            this.owner._answer.text = 'Could not save preferences. Check permissions before restarting.';
    }

    requested() {
        const app = identify(focused(), tracker());
        return app?.id === this.requestId ? app : null;
    }

    pause() {
        if (this.owner._mode !== 'off')
            this.owner._setMode('off');
    }

    act(op, data) {
        if (!this.owner._busy && this.owner._view)
            this.owner._call(op, data);
    }

    sample(win) {
        const mode = this.owner._mode;
        const grants = this.matches.filter(m => m.win === win);
        if (grants.length) {
            const app = identify(win, tracker());
            if (!app || app.category === 'TerminalEmulator' || mode !== 'titles' ||
                !grants.some(m => m.app_id === app.id))
                return null;
            const event = sample(win, tracker(), new Permissions({[app.id]: 'titles'}), mode);
            const match = event && grants.find(m => m.title === event.title && m.title === win.get_title());
            return match ? {...event, window_ref: match.window_ref} : null;
        }
        const event = sample(win, tracker(), this.permissions, mode);
        if (event)
            event.window_ref = this.windows.ref(win);
        return event;
    }

    valid(place, mode) {
        if (!place)
            return true;
        const matched = mode === 'titles' && this.matches.some(m => m.app_id === place.app_id &&
            m.window_ref === place.window_ref && m.title === place.title);
        const level = matched ? 'titles' :
            this.permissions.effective({id: place.app_id, category: place.category}, mode);
        return level !== 'ignore' && typeof place.app === 'string' && place.app.length <= 100 &&
            filterTitle(place.app) === place.app && filterTitle(place.title) === place.title &&
            (level !== 'apps' || (!place.title && !place.filename && !place.project)) &&
            (!place.filename || (typeof place.filename === 'string' && place.title.includes(place.filename))) &&
            (!place.project || (typeof place.project === 'string' && place.title.includes(place.project))) &&
            (place.tab_label === null || (level === 'labels' && typeof place.tab_label === 'string' &&
                filterTitle(place.tab_label) === place.tab_label)) &&
            typeof place.event_id === 'string' && typeof place.window_ref === 'string';
    }

    clear() {
        if (this.watchId)
            GLib.Source.remove(this.watchId);
        this.watchId = 0;
        this.historyGeneration++;
        this.storage = '';
        this.publish(null, false, undefined, {});
        this.matches = [];
        this.requestWindow = null;
        this.windows.clear();
        this.requestId = null;
        this.identity.text = '';
        this.render(null);
    }

    destroy() {
        this.child?.force_exit();
        this.child = this.next = null;
        for (const id of this.settingIds)
            this.settings.disconnect(id);
        this.clear();
    }
}
