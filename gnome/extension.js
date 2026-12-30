import {identify, ceiling} from './observer.js';
import {createPanel} from './panel.js';
import {recallCard} from './character/conversation.js';
import {Character} from './character/character.js';
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Pango from 'gi://Pango';
import Shell from 'gi://Shell';
import St from 'gi://St';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import {getLoginManager} from 'resource:///org/gnome/shell/misc/loginManager.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

// Module lifetime spans lock/unlock and extension re-enables in the same Shell.
let startupChecked = false;
const SERVICE = 'local.wherewasi.Companion';
const PATH = '/local/wherewasi/Companion';
const RESET_DELAYS = [250, 1000, 4000];
const PRIVATE = /incognito|inprivate|private (window|browsing|tab)|password|keyring|\b(?:(?:nvapi|sk)-|AIza|AQ\.)[\w.-]{16,}/i;
const APPS = Object.freeze({
    'code': 'VS Code', 'com.visualstudio.code': 'VS Code', 'code_code': 'VS Code',
    'google-chrome': 'Chrome', 'google-chrome-stable': 'Chrome',
    'com.google.chrome': 'Chrome', 'chromium': 'Chromium',
    'chromium-browser': 'Chromium', 'chromium_chromium': 'Chromium',
    'org.chromium.chromium': 'Chromium', 'firefox': 'Firefox',
    'firefox_firefox': 'Firefox', 'org.mozilla.firefox': 'Firefox',
    'org.gnome.nautilus': 'Files', 'nautilus': 'Files',
});

function validPlace(place, mode, panel) {
    return place === null || (place && (panel ? panel.valid(place, mode) : (Object.values(APPS).includes(place.app) && (!place.title || ['VS Code','Files'].includes(place.app)))) &&
        typeof place.title === 'string' && place.title.length <= 240 &&
        Array.from(place.title).length <= 120 && !PRIVATE.test(place.title) &&
        !/[\p{Cc}\p{Cf}]|(?:https?|file):\/\//iu.test(place.title) &&
        (mode === 'titles' || place.title === '') &&
        Number.isInteger(place.monitor) && place.monitor >= 0 &&
        Number.isInteger(place.workspace) && place.workspace >= 0 &&
        typeof place.at === 'string' &&
        /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$/.test(place.at) &&
        Number.isFinite(Date.parse(place.at)));
}

function label(place) {
    const display = place.tab_label || place.title;
    if (!display)
        return place.app;
    return place.app + ' “' + display + '”';
}

function describe(place) {
    if (!place)
        return '—';
    const monitor = place.monitor ? ' · Display ' + place.monitor : '';
    const work = place.workspace ? ' · Workspace ' + place.workspace : '';
    return label(place) + '\n' + place.at.slice(0, 10) + ' ' +
        place.at.slice(11, 16) + monitor + work +
        (place.window_ref ? '\nWindow ' + place.window_ref.slice(0, 6) + ' · ' + place.source +
            ' · selection ' + place.selection + '\nEvent ' + place.event_id.slice(0, 6) +
            ' · ' + Math.floor(place.seconds) + ' s observed focus' +
            (place.tab_label ? '\nWindow title · ' + place.title : '') +
            (place.tab_ref ? '\nSelection ' + place.tab_ref.slice(0, 6) : '') +
            (place.filename ? '\nFilename hint · ' + place.filename : '') +
            (place.project ? '\nProject hint · ' + place.project : '') +
            (place.marked_at ? '\nMarked · ' + place.marked_at.slice(11, 16) : '') : '');
}

// A snapshot can tell us what was observed. Only Shell can confirm live focus.
function answer({mark, previous, current}, focused) {
    const place = mark ?? previous;
    if (!place)
        return 'No earlier place observed yet. Mark your work to find it here.';

    const source = mark ? 'You marked' : 'Previously observed';
    const card = place.event_id ? recallCard('recall', {mark, previous}) : null;
    let text = card ? card.body + '\n' + card.meta :
        source + ' ' + label(place) + ' · last observed at ' + place.at.slice(11, 16) + '.';
    if (mark?.goal)
        text += ' Your goal · ' + mark.goal;
    if (mark?.note)
        text += '\nYour next step · ' + mark.note;
    if (mark && focused && current?.app === mark.app &&
        (!mark.window_ref || mark.window_ref === current.window_ref)) {
        if (!mark.title || !current.title)
            text += ' The same app is in focus. The file or page is unknown.';
        else if (mark.tab_ref && current.tab_ref === mark.tab_ref)
            text += ' The marked selection is in focus.';
        else if (mark.title === current.title && !mark.tab_ref)
            text += ' The marked app and title are already in focus.';
    }
    return text;
}

export default class WhereWasI extends Extension {
    enable() {
        this._live = true;
        this._firstConnection = true;
        this._speak = false;
        this._serial ??= 0;
        this._owner = null;
        this._bus = null;
        this._retryTimer = 0;
        this._attempt = 0;
        this._sleeping = false;
        this._overviewIds = [];
        this._focusId = 0;
        this._timer = 0;
        this._window = null;
        this._windowSignals = [];
        this._button = new PanelMenu.Button(0.5, 'Where Was I?');
        this._face = new St.Label({text: '(-‿-)', y_align: Clutter.ActorAlign.CENTER});
        this._button.add_child(this._face);
        const menu = this._button.menu;
        const row = (text, parent = menu) => {
            const item = new PopupMenu.PopupMenuItem(text, {reactive: false, can_focus: false});
            item.label.style = 'max-width: 32em;';
            item.label.clutter_text.line_wrap = true;
            item.label.clutter_text.line_wrap_mode = Pango.WrapMode.WORD_CHAR;
            item.label.clutter_text.ellipsize = Pango.EllipsizeMode.NONE;
            parent.addMenuItem(item);
            return item.label;
        };
        this._status = row('');
        this._answer = row('');
        // GNOME submenus expand with the keyboard and scroll on short displays.
        const detail = () => {
            const item = new PopupMenu.PopupSubMenuMenuItem('');
            item.label.style = 'max-width: 28em;';
            menu.addMenuItem(item);
            return {item, content: row('', item.menu)};
        };
        this._now = detail();
        this._last = detail();
        this._pin = detail();
        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._more = new PopupMenu.PopupSubMenuMenuItem('More');
        menu.addMenuItem(this._more);
        const quick = this._more.menu;
        this._places = row('', quick);
        quick.addAction('Where was I?', () => this._requestAnswer());
        this._mark = quick.addAction('Remember this', () =>
            this._workAction('mark', this._view?.current?.event_id));
        this._unmark = quick.addAction('Remove marker', () =>
            this._workAction('unmark', this._view?.mark?.event_id));
        quick.addMenuItem(new PopupMenu.PopupSeparatorMenuItem('AI summary'));
        this._summary = row('', quick);
        quick.addAction('Summarize my day', () => {
            const panel = this._phase;
            if (!panel)
                return;
            if (!this._character?.active || !this._character.settings.get_boolean('bubbles'))
                panel.open(true);
            else
                panel.question({action: 'search', question: 'Summarize today'});
        });
        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        const observation = new PopupMenu.PopupSubMenuMenuItem('Observation & app access');
        menu.addMenuItem(observation);
        this._apps = observation.menu.addAction('Start fresh · app names only', () => this._setMode('apps'));
        row('Titles may include private tabs and filenames.', observation.menu);
        this._titles = observation.menu.addAction('Start fresh · include titles', () => this._setMode('titles'));
        this._keep = menu.addAction('Pause observation', () => {
            this._phase?.pulse('boundary');
            this._pauseReason = 'Paused by you';
            this._setMode('off');
        });
        this._keep.visible = false;
        this._clearSession = menu.addAction('Clear current session', () => {
            this._phase?.pulse('boundary');
            this._pauseReason = 'Session cleared · saved history kept';
            this._phase?.stopQuestion?.();
            this._character?.conversation?.clear(true);
            this._setMode('off');
        });
        this._clearSession.visible = false;
        this._pause = menu.addAction('Delete saved history…', () => {
            if (this._phase?.openHistory)
                this._phase.openHistory();
            else
                this._setMode('off');
        });
        this._phase = createPanel(this, menu, row, observation.menu);
        this._startup = Boolean(this._phase && !startupChecked);
        if (this._phase)
            startupChecked = true;
        menu.connect('open-state-changed', (_menu, open) => {
            if (open)
                this._phase?.captureChoice();
            if (open)
                this._character?.conversation?.clear(true);
            if (open && this._view && !this._busy)
                this._call('recall');
        });
        this._clearView('Connecting · paused');
        Main.panel.addToStatusArea(this.uuid, this._button);

        // Cosmetic failures must leave the panel and all privacy controls usable.
        try {
            this._character = new Character(this, menu, () => this._requestAnswer());
            this._character.start();
        } catch (error) {
            console.error('Doodle character startup failed', error);
            this._character?.destroy();
            this._character = null;
            row('Doodle unavailable · run doctor.sh');
        }


        this._locked = Main.sessionMode.isLocked;
        this._blank = Boolean(Main.screenShield?.active);
        this._shieldId = Main.screenShield?.connect('active-changed', () => {
            this._blank = Boolean(Main.screenShield.active);
            if (this._blank) {
                this._pauseReason = 'Screen blanked';
                this._startup = false;
                this._phase?.hideHistory();
                this._setMode('off');
            }
            this._controls();
        });
        this._sessionId = Main.sessionMode.connect('updated', () => {
            this._locked = Main.sessionMode.isLocked;
            if (this._locked)
                this._phase?.hideHistory();
            if (this._locked)
                this._pauseReason = 'Screen locked';
            if (Main.sessionMode.isLocked)
                this._startup = false;
            if (Main.sessionMode.isLocked && (this._mode !== 'off' || this._phase))
                this._setMode('off');
            this._controls();
        });
        this._login = getLoginManager();
        this._sleepId = this._login.connect('prepare-for-sleep', (_manager, sleeping) => {
            this._sleeping = sleeping;
            if (sleeping)
                this._pauseReason = 'Computer suspended';
            if (sleeping)
                this._phase?.hideHistory();
            if (sleeping)
                this._startup = false;
            this._character?.suspend(sleeping);
            if (sleeping && (this._mode !== 'off' || this._phase))
                this._setMode('off');
            this._controls();
        });
        // Never read a previous session on enable or service replacement.
        const button = this._button;
        this._watchId = Gio.bus_watch_name(Gio.BusType.SESSION, SERVICE,
            Gio.BusNameWatcherFlags.NONE, (bus, _name, owner) => {
                if (button !== this._button || owner === this._owner)
                    return;
                this._bus = bus;
                this._owner = owner;
                this._setMode('off');
            }, () => {
                if (button !== this._button)
                    return;
                this._owner = null;
                this._bus = null;
                this._pauseReason = 'Service disconnected';
                this._unavailable();
            });
    }

    _cancelEarlier() {
        this._historyRequest = (this._historyRequest ?? 0) + 1;
        if (this._expiry)
            GLib.Source.remove(this._expiry);
        this._expiry = 0;
    }

    _earlier(deliver) {
        if (this._view?.mark || this._view?.previous || !this._phase?.recording() || !this._canStart())
            return;
        const request = this._historyRequest;
        this._phase.history({op: 'resume', bubble: true}, value => {
            if (request !== this._historyRequest || !value.resume || !(value.expires > Date.now() / 1000))
                return;
            this._expiry = GLib.timeout_add(GLib.PRIORITY_DEFAULT,
                Math.max(1, Math.floor(value.expires * 1000 - Date.now())), () => {
                    this._expiry = 0;
                    deliver(null);
                    return GLib.SOURCE_REMOVE;
                });
            deliver(value.resume);
        });
    }

    _cancelReview({session, generation, ticket}) {
        if (this._live && this._view?.session === session && this._generation === generation &&
            (!ticket || !this._view.model?.ticket || ticket === this._view.model.ticket)) {
            // Ordered on the same connection, even if the preview/confirm reply is in flight.
            this._view.model = null;
            this._call('rules');
        }
    }

    _requestAnswer() {
        if (this._character?.conversation && this._phase && this._character.active &&
            this._character.settings.get_boolean('bubbles')) {
            this._character.recall();
            return;
        }
        if (!this._view) {
            this._character?.say(this._status.text);
            return;
        }
        // A panel-open recall or another outstanding Step already returns a snapshot.
        this._speak = true;
        if (!this._busy)
            this._call('recall');
    }

    _setMode(mode, retry = false, matches = [], sessionAll = false, broad = false, contextAll = false) {
        if (!this._owner || (mode !== 'off' && !this._canStart()) ||
            (mode === 'off' && this._starting && this._mode === 'off' && this._owner === this._resetOwner))
            return;
        if (!retry)
            this._attempt = 0;
        if (mode !== 'off') {
            this._pauseReason = '';
            this._needsReset = true;
        }
        this._clearView(mode !== 'off' ? 'Starting…' : this._needsReset
            ? 'Paused locally · confirming deletion…' : 'Connecting · reset pending');
        if (this._phase) {
            this._phase.matches = matches;
            this._phase.permissions.sessionAll = sessionAll && mode === 'titles' && !matches.length;
            this._phase.permissions.broad = broad && this._phase.permissions.sessionAll;
            this._phase.permissions.contextAll = contextAll && this._phase.permissions.broad;
        }
        this._mode = mode;
        this._resetOwner = mode === 'off' ? this._owner : null;
        this._starting = true;
        this._answer.text = 'Where was I?  Waiting for the service…';
        this._call(mode);
    }

    _stopWatching() {
        for (const id of this._overviewIds)
            Main.overview.disconnect(id);
        this._overviewIds = [];
        if (this._focusConnected())
            global.display.disconnect(this._focusId);
        this._focusId = 0;
        if (this._idleWatch)
            this._idleMonitor.remove_watch(this._idleWatch);
        if (this._activeWatch)
            this._idleMonitor.remove_watch(this._activeWatch);
        this._idleWatch = this._activeWatch = 0;
        this._idle = false;
        if (this._subscription)
            this._signalBus.signal_unsubscribe(this._subscription);
        this._subscription = this._signalBus = this._ready = null;
        this._phase?.clear();
        this._pid = null;
        this._modelReady = false;
        this._seq = this._generation = 0;
        this._detach();
    }

    _focusConnected() {
        return Boolean(this._focusId) && (typeof GObject === 'undefined' ||
            !GObject.signal_handler_is_connected ||
            GObject.signal_handler_is_connected(global.display, this._focusId));
    }

    _connectFocus() {
        if (this._focusConnected())
            return true;
        this._focusId = 0;
        try {
            this._focusId = global.display.connect('notify::focus-window', () => {
                if (!this._view || !this._live || this._mode === 'off')
                    return;
                if (this._phase)
                    this._phase.counts.focus++;
                this._track();
            });
        } catch {
            // Retry only within this already-started observation session.
            return false;
        }
        return Boolean(this._focusId);
    }

    _recoverFocus() {
        if (!this._live || !this._view?.session || this._mode === 'off' || !this._canStart() ||
            this._idle || Main.overview.visible)
            return;
        const disconnected = !this._focusConnected();
        if (disconnected && !this._connectFocus())
            return;
        const win = global.display.get_focus_window();
        const actual = win && !this._phase.owns(win) ? win : null;
        if (disconnected || this._window !== actual) {
            // The time of the missed switch is unknown. Never extend the old
            // observation to the time of the repair.
            this._phase.counts.recovered++;
            this._track(true);
        } else if (actual && !this._timer && !this._pending && !this._phase.sampledApp &&
            !this._phase.matches.length) {
            // A desktop entry can appear after focus without a tracker signal.
            // Only inspect identity here. Approval still precedes every title read.
            this._phase.windowsChanged();
        }
    }

    _listen() {
        this._signalBus = this._bus;
        this._subscription = this._bus.signal_subscribe(this._owner, SERVICE + '2', 'Ready',
            PATH, null, Gio.DBusSignalFlags.NONE, (_bus, owner, _path, _iface, _name, params) => {
                if (!this._view || owner !== this._owner)
                    return;
                const key = JSON.parse(params.deepUnpack()[0]);
                if (key[2] === 'shutdown' && key[0] === this._view.session &&
                    key[1] === this._generation) {
                    this._phase.pulse(null, key[3]);
                    return;
                }
                if (key[2] === 'hybrid')
                    return; // Handled by the question's own subscription, also while paused.
                if (key[2] === 'model') {
                    if (key[0] === this._view.session && key[1] === this._generation) {
                        this._modelReady = true;
                        this._applyReady();
                    }
                    return;
                }
                // Hide the old evidence as soon as the worker signals a change.
                // The service will validate the surviving selection before any action.
                if (this._phase.returning?.shown && key[0] === this._view.session &&
                    key[1] === this._generation)
                    this._phase.cancelReturn(false, 'selection_changed');
                this._ready = key;
                this._applyReady();
            });
        this._phase.watch();
        this._idleMonitor = global.backend?.get_core_idle_monitor?.();
        if (this._idleMonitor) {
            this._idleWatch = this._idleMonitor.add_idle_watch(60000, () => {
                this._idle = true;
                this._phase.cancelReturn(true, 'idle');
                if (this._phase?.recording())
                    this._phase.pulse();
                else
                    this._track();
                this._activeWatch = this._idleMonitor.add_user_active_watch(() => {
                    this._activeWatch = 0;
                    this._idle = false;
                    if (this._phase?.recording() && this._window)
                        this._phase.pulse();
                    else
                        this._track();
                });
            });
        }
    }

    _applyReady() {
        if (this._modelReady && !this._busy) {
            this._modelReady = false;
            this._call('recall');
            return;
        }
        if (!this._ready || this._busy)
            return;
        const [session, generation, ref, event] = this._ready;
        this._ready = null;
        const row = this._view?.current;
        if (session !== this._view?.session || generation !== this._generation ||
            ref !== row?.window_ref || event !== row?.event_id || this._pending ||
            !this._window || this._window !== global.display.get_focus_window())
            return;
        let fresh;
        try {
            fresh = this._phase.sample(this._window);
        } catch {
            this._track();
            return;
        }
        if (fresh?.pid && fresh.pid === this._pid && fresh.window_ref === ref && fresh.app_id === row.app_id &&
            fresh.title === row.title)
            this._call('enrich', {event_id: event});
        else
            this._track();
    }

    _invalidate(uncertain = false) {
        this._phase.cancelReturn(uncertain || Main.overview.visible || !this._idleWatch,
            Main.overview.visible ? 'overview' : !this._idleWatch ? 'no_monitor' : 'focus_changed');
        this._phase.pulse(uncertain || Main.sessionMode.isLocked || this._sleeping ? 'gap' : 'boundary');
        this._generation++;
        this._phase.questionFocusChanged();
        this._phase.activityRequest++;
        this._phase.badge = null;
        this._phase.activityItem.label.text = 'Current activity';
        this._view.model = null;
        this._character?.conversation?.invalidate();
        this._pid = null;
        this._ready = null;
        this._call('invalidate');
    }

    _detach() {
        if (this._timer)
            GLib.Source.remove(this._timer);
        this._timer = 0;
        if (this._window) {
            for (const id of this._windowSignals)
                this._window.disconnect(id);
        }
        this._windowSignals = [];
        this._window = null;
    }

    _track(uncertain = false) {
        const hadWindow = Boolean(this._window);
        this._detach();
        const win = Main.overview.visible || this._idle ? null : global.display.get_focus_window();
        // A panel or overview may temporarily take focus. Preserve the snapshot.
        if (!win || this._phase?.owns(win)) {
            // Moving focus between Settings and the bubble while already detached
            // does not change evidence. Never skip a real focus or privacy boundary.
            if (!hadWindow && this._phase?.questionOpen && !this._view?.active &&
                !this._idle && !this._sleeping && !Main.sessionMode.isLocked && !Main.overview.visible)
                return;
            if (this._phase) {
                this._pending = false;
                this._invalidate(uncertain);
            }
            this._render();
            return;
        }
        this._window = win;
        const changed = () => this._schedule(win);
        const monitorSignal = 'main_monitor' in win ? 'notify::main-monitor' : 'monitor-changed';
        for (const signal of ['position-changed', monitorSignal, 'workspace-changed',
            'notify::minimized', 'notify::fullscreen', 'notify::wm-class',
            'notify::is-private', 'notify::is-password']) {
            try {
                this._windowSignals.push(win.connect(signal, changed));
            } catch {
                // Optional Mutter signals vary. Still sample stable focus.
            }
        }
        if (this._mode === 'titles')
            this._windowSignals.push(win.connect('notify::title', () => {
                // A newly mapped window may acquire its app identity later.
                const app = identify(win, Shell.WindowTracker.get_default());
                if (!app || (this._phase ? this._phase.watchesTitle(win, app) : ceiling(app) === 'titles'))
                    changed();
            }));
        this._windowSignals.push(win.connect('unmanaged', () => {
            this._detach();
            this._pending = true;
            this._render();
            if (this._phase) {
                this._invalidate();
                this._call('gap');
                return;
            }
            if (this._busy)
                this._closed = true;
            else
                this._sendObservation();
        }));
        this._schedule(win, uncertain);
    }

    _schedule(win, uncertain = false) {
        if (this._phase && !this._timer)
            this._invalidate(uncertain);
        // Mark must stay blocked through both the delay and the service reply.
        if (!this._pending) {
            this._pending = true;
            this._render();
        }
        if (this._timer)
            GLib.Source.remove(this._timer);
        this._timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 450, () => {
            this._timer = 0;
            if (!this._live || !this._view || win !== this._window ||
                win !== global.display.get_focus_window())
                return GLib.SOURCE_REMOVE;
            // A stream of newer observations must not mask a timeout forever.
            // Recheck the window later instead of queuing potentially stale titles.
            if (this._busy && !this._phase)
                this._schedule(win);
            else
                this._observe(win);
            return GLib.SOURCE_REMOVE;
        });
    }

    _observe(win) {
        if (this._phase) {
            let data;
            try {
                data = this._phase.sample(win);
            } catch {
                data = null;
            }
            this._pid = data?.pid;
            if (win === global.display.get_focus_window() && !Main.overview.visible) {
                this._phase.counts.stable++;
                if (data)
                    this._phase.counts.approved++;
                else
                    this._phase.counts.filtered++;
                this._call(data ? 'focus' : 'gap', data);
            }
            return;
        }
        if (win.minimized) {
            this._sendObservation();
            return;
        }
        const app = Shell.WindowTracker.get_default().get_window_app(win);
        const id = app?.get_id();
        const name = APPS[id?.toLowerCase().replace(/\.desktop$/, '')];
        if (typeof name !== 'string') {
            this._sendObservation(); // An anonymous gap. Never read an unsupported title.
            return;
        }
        let title = '';
        // A class-only match cannot authorize even a legacy observation.
        const trusted = identify(win, Shell.WindowTracker.get_default());
        if (!trusted || trusted.id !== id) {
            this._sendObservation();
            return;
        }
        if (this._mode === 'titles' && ceiling(trusted) === 'titles') {
            const value = win.get_title() ?? '';
            if (value.length > 4096) {
                this._sendObservation();
                return;
            }
            const raw = value.replace(/[\p{Cc}\p{Cf}\s]+/gu, ' ').trim();
            if (PRIVATE.test(raw)) {
                this._sendObservation();
                return;
            }
            title = Array.from(raw.replace(/(?:https?|file):\/\/\S+/gi, '[link]'))
                .slice(0, 120).join('');
        }
        const workspace = win.get_workspace();
        this._sendObservation(name, title, Math.max(0, win.get_monitor() + 1),
            workspace ? Math.max(0, workspace.index() + 1) : 0);
    }

    _sendObservation(app = '', title = '', monitor = 0, workspace = 0) {
        const old = this._view.current;
        if (old ? old.app === app && old.title === title && old.monitor === monitor &&
            old.workspace === workspace : !app) {
            this._pending = false;
            this._render();
            return;
        }
        this._call('focus', app, title, monitor, workspace);
    }

    _call(action, app = '', title = '', monitor = 0, workspace = 0) {
        if (action === 'recall' && !this._phase)
            this._character?.thinking(true);
        let message;
        const resync = action === 'resync';
        if (this._phase) {
            message = {version: 2, op: resync ? 'recall' : action};
            if (['apps', 'titles'].includes(action)) {
                Object.assign(message, {op: 'start', mode: action,
                    permissions: this._phase.permissions.snapshot()});
                if (this._phase.permissions.all)
                    message.all_apps = true;
                if (this._phase.broad)
                    message.broad = true;
                if (this._phase.permissions.contextAll)
                    message.context_all = true;
                if (this._phase.matches.length) {
                    for (const match of this._phase.matches)
                        if (match.anonymous) {
                            message.permissions = {[match.app_id]: 'apps'};
                            delete message.all_apps;
                        }
                    message.matches = this._phase.matchPolicy();
                }
            } else if (action !== 'off') {
                Object.assign(message, {session: this._view.session, seq: ++this._seq,
                    generation: this._generation});
                if (action === 'mark')
                    message.event_id = this._view.current.event_id;
                else if (app)
                    Object.assign(message, app);
            }
        }
        const request = ++this._serial;
        this._busy = true;
        this._controls();
        // Address the unique owner so a replacement cannot inherit an in-flight start.
        const onReply = (bus, result) => {
            let view;
            try {
                const [payload] = bus.call_finish(result).deepUnpack();
                if (!this._live || request !== this._serial)
                    return;
                if (typeof payload !== 'string' || payload.length > (message ? 262144 : 8192))
                    throw new Error('Invalid reply');
                view = JSON.parse(payload);
                if (message && (view.version !== 2 ||
                    (action === 'off' && (view.mode !== 'off' || view.session || view.recent.length)) ||
                    (message.op === 'start' && (view.mode !== action || !view.session || view.recent.length)) ||
                    view.seq !== (message.seq ?? 0) || view.generation !== (message.generation ?? 0) ||
                    (message.session && view.session !== message.session) ||
                    !Array.isArray(view.recent) || view.recent.length > 100 ||
                    !view.recent.every(row => row && validPlace(row, view.mode, this._phase))))
                    throw Error('Invalid v2 response');
            } catch (error) {
                if (message && action === 'off' && this._live && request === this._serial &&
                    /UnknownMethod|UnknownInterface/.test(error.message)) {
                    // No downgrade to an observation stream that lacks per-app consent.
                    this._clearView('Paused · update the service for app permissions', true);
                    this._bus.call(this._owner, PATH, SERVICE + '1', 'Step',
                        new GLib.Variant('(sssii)', ['off', '', '', 0, 0]),
                        null, Gio.DBusCallFlags.NO_AUTO_START, 2000, null, null);
                    return;
                }
                if (this._live && request === this._serial) {
                    // Ordered Dispatch may have committed before its reply timed out.
                    // A single read with the next sequence proves continuity. Never
                    // replay the lost operation or restart a paused/replaced session.
                    if (message?.session && ['focus', 'invalidate', 'enrich', 'gap', 'recall'].includes(action) &&
                        this._canStart() && !this._locked && this._view?.session === message.session &&
                        (error.matches?.(Gio.io_error_quark(), Gio.IOErrorEnum.TIMED_OUT) ||
                         error.matches?.(Gio.dbus_error_quark(), Gio.DBusError.NO_REPLY))) {
                        this._pending = true;
                        this._status.text = 'Checking observation connection…';
                        this._call('resync');
                        return;
                    }
                    this._unavailable();
                }
                return;
            }
            this._accept(action, view);
        };
        try {
            this._bus.call(this._owner, PATH, SERVICE + (message ? '2' : '1'),
                message ? 'Dispatch' : 'Step',
                message ? new GLib.Variant('(s)', [JSON.stringify(message)]) :
                    new GLib.Variant('(sssii)', [action, app, title, monitor, workspace]),
                new GLib.VariantType('(s)'), Gio.DBusCallFlags.NO_AUTO_START, message ? 6000 : 2000, null, onReply);
            if (message?.op === 'focus')
                this._phase.counts.dispatched++;
        } catch {
            if (this._live)
                this._unavailable();
        }
    }

    _accept(action, view) {
        if (!view || !['current', 'previous', 'mark'].every(key => validPlace(view[key], view.mode, this._phase))) {
            this._unavailable();
            return;
        }
        const empty = view.current === null && view.previous === null && view.mark === null;
        if (view.mode === 'off' && empty) {
            this._needsReset = false;
            this._attempt = 0;
            this._clearView(this._phase ? 'Paused · live recall cleared' : 'Paused · memory cleared · ready');
            if (this._firstConnection && action === 'off')
                this._character?.play('welcome');
            this._firstConnection = false;
            if (this._startup) {
                this._startup = false;
                const mode = this._phase.settings.get_string('startup');
                if (mode === 'context' && this._canStart())
                    this._phase.startContext();
                else if (['apps', 'titles'].includes(mode) && this._canStart())
                    this._setMode(mode);
                this._phase.login();
            }
            return;
        }
        if (view.mode !== this._mode || (this._starting && !empty)) {
            this._unavailable();
            return;
        }
        const previous = this._view;
        this._busy = false;
        this._view = view;
        if (this._phase)
            this._phase.hasUsedBefore = true;
        if (action === 'resync') {
            this._ready = null;
            this._track(true);
            return;
        }
        if (['focus', 'gap'].includes(action) && !this._timer)
            this._pending = false;
        this._phase?.acceptedReturn(action, view);
        if (action === 'focus' && this._phase && view.active && view.current)
            this._phase.counts.acknowledged++;
        if (!this._phase)
            this._character?.thinking(false);
        this._character?.conversation?.accept(action, view);
        this._character?.setMood(view.current?.adapter === 'editor' || view.current?.app === 'VS Code' ? 'focus' : 'curious');
        if (this._starting)
            this._character?.play('welcome');
        else if (action === 'mark' && view.mark && (!this._phase ||
            (previous?.mark?.event_id !== view.mark.event_id && previous?.current?.event_id === view.mark.event_id)))
            this._character?.play('celebrate');
        else if (this._phase && this._phase.assistance() === 'off' && ['focus', 'enrich'].includes(action) && view.mark && view.current &&
            !this._timer && view.mark.window_ref === view.current.window_ref &&
            (view.mark.tab_ref ? view.mark.tab_ref === view.current.tab_ref :
                view.mark.title === view.current.title) && !this._returned)
            this._character?.play('welcome');
        else if (!this._phase && action === 'focus' && !this._timer && view.mark?.title && previous?.current &&
            view.current?.app === view.mark.app && view.current.title === view.mark.title &&
            (previous.current.app !== view.mark.app || previous.current.title !== view.mark.title))
            this._character?.play('welcome');
        if (this._phase && view.mark && view.current && view.current.selection !== 'pending')
            this._returned = view.current.window_ref === view.mark.window_ref &&
                (view.mark.tab_ref ? view.mark.tab_ref === view.current.tab_ref :
                    view.mark.title === view.current.title);
        if (this._starting) {
            this._starting = false;
            this._connectFocus();
            this._overviewIds = ['showing', 'hidden'].map(signal =>
                Main.overview.connect(signal, () => this._track()));
            if (this._phase)
                this._listen();
            this._track();
            return;
        }
        if (this._closed) {
            this._closed = false;
            if (!this._window) {
                this._sendObservation();
                return;
            }
        }
        if (['focus', 'enrich', 'mark', 'unmark', 'notes'].includes(action))
            this._phase?.pulse();
        this._render();
        if (this._phase && ['focus', 'enrich'].includes(action))
            this._phase.suggest();
        if (this._speak) {
            this._speak = false;
            this._character?.say(this._answer.text);
        }
        this._applyReady();
    }

    _unavailable() {
        this._pauseReason = 'Service unavailable or observation reply rejected';
        const suffix = this._needsReset ? ' · live memory reset pending' : '';
        this._clearView('Doodle is paused' + suffix, true);
        this._answer.text = this._owner ? 'Doodle is paused. Reconnect to try again.' : 'Waiting for the service…';
        if (!this._owner || this._attempt >= RESET_DELAYS.length)
            return;
        // The owner may have appeared before it recognized the Shell connection.
        // Only retry an empty reset, never an observation or permission change.
        this._status.text = 'Reconnecting · paused' + suffix;
        this._answer.text = 'Reset pending…';
        this._retryTimer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, RESET_DELAYS[this._attempt++], () => {
            this._retryTimer = 0;
            this._setMode('off', true);
            return GLib.SOURCE_REMOVE;
        });
    }

    _detail(row, name, place, pending = false) {
        row.item.label.text = name + '   ' + (pending ? 'Waiting for a stable window…'
            : place ? place.at.slice(11, 16) + '  ' + label(place) : '—');
        row.content.text = describe(pending ? null : place);
        row.item.setSensitive(Boolean(place) && !pending);
    }

    _clearView(status, failed = false) {
        this._cancelEarlier();
        this._speak = false;
        this._character?.reset(failed ? 'think' : 'sleep');
        if (this._retryTimer)
            GLib.Source.remove(this._retryTimer);
        this._retryTimer = 0;
        this._closed = this._returned = false;
        this._stopWatching();
        this._serial++;
        this._mode = 'off';
        this._view = null;
        this._failed = failed;
        this._busy = this._pending = this._starting = false;
        this._phase?.publish(null);
        this._places.text = 'No live session';
        this._summary.text = 'Start observation to review a summary.';
        this._face.text = '(-‿-)';
        this._status.text = status;
        this._answer.text = 'Where was I?  Choose a fresh mode to begin.';
        this._detail(this._now, 'Now', null);
        this._detail(this._last, 'Before', null);
        this._detail(this._pin, 'Marked work', null);
        this._controls();
    }

    _canMark() {
        return Boolean(this._view?.current) && this._workReady() &&
            (!this._phase || (this._view.active && this._window && !this._window.minimized)) &&
            (Main.overview.visible || this._window === global.display.get_focus_window());
    }

    _workReady() {
        return !this._busy && !this._pending && !this._view?.model?.pending &&
            this._view?.current?.selection !== 'pending';
    }

    _canRemove() {
        return Boolean(this._view?.mark) && this._workReady();
    }

    _workAction(op, event) {
        const remove = op === 'unmark';
        const row = remove ? this._view?.mark : this._view?.current;
        if ((remove ? !this._canRemove() : !this._canMark()) || event !== row?.event_id)
            return false;
        this._call(op, remove && this._phase ? {event_id: event} : '');
        return true;
    }

    _canStart() {
        return Boolean(this._owner) && !this._starting && !this._failed &&
            !this._sleeping && !this._blank && !Main.sessionMode.isLocked;
    }

    _controls() {
        const ready = this._canStart();
        if (this._phase) {
            this._phase.contextItem.setSensitive(ready && !this._phase.permissions.contextAll);
            this._phase.monitorAll.setSensitive(ready && !this._phase.permissions.sessionAll);
            this._mark.visible = Boolean(this._view?.current &&
                (!this._view.mark || this._phase.reminderStats?.quick));
            this._unmark.visible = Boolean(this._view?.mark);
            this._keep.visible = this._mode !== 'off';
            if (this._clearSession)
                this._clearSession.visible = this._mode !== 'off' || Boolean(this._view);
            this._pause.visible = Boolean(this._phase?.openHistory);
            for (const detail of [this._now, this._last, this._pin])
                detail.item.visible = false;
        }
        this._apps.setSensitive(ready);
        this._titles.setSensitive(ready);
        this._pause.setSensitive(this._phase ? true : (this._mode !== 'off' || (this._failed && Boolean(this._owner))));
        this._mark.setSensitive(this._canMark());
        this._unmark.setSensitive(this._canRemove());
        this._character?.conversation?.refresh();
    }

    _render() {
        const view = this._view;
        const focused = (!this._phase || view.active) && !this._pending && !Main.overview.visible && this._window &&
            !this._window.minimized && this._window === global.display.get_focus_window();
        this._places.text = [['Last observed place', view.current], ['Before', view.previous], ['Marked work', view.mark]]
            .map(([name, place]) => name + '  ·  ' + (place ? label(place) + '  ' + place.at.slice(11, 16) : '—'))
            .join('\n');
        const model = view.model;
        this._summary.text = model?.kind === 'links' ? 'Related activity · ' + model.source + '\n' + model.body :
            model?.stage || model?.ticket ?
            (model.stage ?? 'Preview · not sent') + '\n' + model.status :
            'Offline · ' + (view.suggestion || 'Mark work or visit related places.');
        this._phase?.render(view);
        this._face.text = this._phase?.progressText || (view.mark ? '(•ᴗ•)★' : '(•ᴗ•)');
        this._status.text = view.mode === 'titles' ? 'Observing apps and titles' : 'Observing apps only';
        if (this._phase)
            this._status.text = this._phase.status(view.mode) + (this._phase.storage ? ' · ' + this._phase.storage : '');
        this._answer.text = this._phase && !view.mark && !view.previous && !view.current
            ? 'No activity yet. Check Observation & app access.'
            : 'Where was I?  ' + answer(view, focused);
        this._detail(this._now, focused || this._pending ? 'Now' : 'Last observed', view.current, this._pending);
        this._detail(this._last, 'Before', view.previous);
        this._detail(this._pin, 'Marked work', view.mark);
        this._mark.label.text = focused ? 'Remember this' : 'Remember last observed place';
        this._controls();
    }

    disable() {
        const resetInFlight = this._starting && this._mode === 'off';
        this._live = false;
        this._character?.destroy();
        this._character = null;
        Gio.bus_unwatch_name(this._watchId);
        Main.sessionMode.disconnect(this._sessionId);
        if (this._shieldId)
            Main.screenShield.disconnect(this._shieldId);
        this._login.disconnect(this._sleepId);
        this._login = null;
        this._clearView('Paused locally');
        if (this._owner && this._needsReset && !resetInFlight)
            this._call('off');
        this._phase?.destroy();
        this._phase = null;
        this._owner = null;
        this._bus = null;
        this._button.destroy();
        this._button = this._face = this._status = this._answer = this._now = this._last = null;
        this._more = this._summary = this._places = null;
        this._keep = this._clearSession = this._pin = this._mark = this._unmark = this._apps = this._titles = this._pause = null;
    }
}
