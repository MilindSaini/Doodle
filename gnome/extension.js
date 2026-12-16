import {Character} from './character/character.js';
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Pango from 'gi://Pango';
import Shell from 'gi://Shell';
import St from 'gi://St';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import {getLoginManager} from 'resource:///org/gnome/shell/misc/loginManager.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

const SERVICE = 'local.wherewasi.Companion';
const PATH = '/local/wherewasi/Companion';
const RESET_DELAYS = [250, 1000, 4000];
const PRIVATE = /incognito|inprivate|private (window|browsing|tab)|password|keyring/i;
const APPS = Object.freeze({
    'code': 'VS Code', 'com.visualstudio.code': 'VS Code', 'code_code': 'VS Code',
    'google-chrome': 'Chrome', 'google-chrome-stable': 'Chrome',
    'com.google.chrome': 'Chrome', 'chromium': 'Chromium',
    'chromium-browser': 'Chromium', 'chromium_chromium': 'Chromium',
    'org.chromium.chromium': 'Chromium', 'firefox': 'Firefox',
    'firefox_firefox': 'Firefox', 'org.mozilla.firefox': 'Firefox',
    'org.gnome.nautilus': 'Files', 'nautilus': 'Files',
});

function validPlace(place, mode) {
    return place === null || (place && Object.values(APPS).includes(place.app) &&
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

function label(place, full = false) {
    if (!place.title)
        return place.app;
    const chars = Array.from(place.title);
    const short = !full && chars.length > 32 ? chars.slice(0, 31).join('') + '…' : place.title;
    return place.app + ' “' + short + '”';
}

function describe(place) {
    if (!place)
        return '—';
    const monitor = place.monitor ? ' · Display ' + place.monitor : '';
    const work = place.workspace ? ' · Workspace ' + place.workspace : '';
    return label(place, true) + '\n' + place.at.slice(0, 10) + ' ' +
        place.at.slice(11, 16) + monitor + work;
}

// A snapshot can tell us what was observed. Only Shell can confirm live focus.
function answer({mark, previous, current}, focused) {
    const place = mark ?? previous;
    if (!place)
        return 'No earlier place observed yet. Mark your work to find it here.';

    const source = mark ? 'You marked' : 'Previously observed';
    let text = source + ' ' + label(place) + ' · last observed at ' + place.at.slice(11, 16) + '.';
    if (mark && focused && current?.app === mark.app) {
        if (!mark.title || !current.title)
            text += ' The same app is in focus. The file or page is unknown.';
        else if (mark.title === current.title)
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
        this._ask = menu.addAction('Where was I?', () => this._character?.recall());
        this._mark = menu.addAction('Mark current place as work', () => {
            if (this._canMark())
                this._call('mark');
        });
        this._unmark = menu.addAction('Remove work marker', () => {
            if (this._view?.mark && !this._busy)
                this._call('unmark');
        });
        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._apps = menu.addAction('Start fresh · app names only', () => this._setMode('apps'));
        row('Titles may include private tabs and filenames.');
        this._titles = menu.addAction('Start fresh · include titles', () => this._setMode('titles'));
        this._pause = menu.addAction('Pause and forget everything', () => this._setMode('off'));
        menu.connect('open-state-changed', (_menu, open) => {
            if (open && this._view && !this._busy)
                this._call('recall');
        });
        this._clearView('Connecting · paused');
        Main.panel.addToStatusArea(this.uuid, this._button);

        // Cosmetic failures must leave the panel and all privacy controls usable.
        try {
            this._character = new Character(this, menu, () => this._requestAnswer());
            this._character.start();
        } catch {
            this._character?.destroy();
            this._character = null;
            row('Doodle unavailable · run doctor.sh');
        }
        this._ask.setSensitive(Boolean(this._character));

        this._sessionId = Main.sessionMode.connect('updated', () => {
            if (Main.sessionMode.isLocked && this._mode !== 'off')
                this._setMode('off');
            this._controls();
        });
        this._login = getLoginManager();
        this._sleepId = this._login.connect('prepare-for-sleep', (_manager, sleeping) => {
            this._sleeping = sleeping;
            this._character?.suspend(sleeping);
            if (sleeping && this._mode !== 'off')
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
                this._unavailable();
            });
    }

    _requestAnswer() {
        if (!this._view) {
            this._character.say(this._status.text);
            return;
        }
        // A panel-open recall or another outstanding Step already returns a snapshot.
        this._speak = true;
        if (!this._busy)
            this._call('recall');
    }

    _setMode(mode, retry = false) {
        if (!this._owner || (mode !== 'off' && !this._canStart()) ||
            (mode === 'off' && this._starting && this._mode === 'off' && this._owner === this._resetOwner))
            return;
        if (!retry)
            this._attempt = 0;
        if (mode !== 'off')
            this._needsReset = true;
        this._clearView(mode !== 'off' ? 'Starting…' : this._needsReset
            ? 'Paused locally · confirming deletion…' : 'Connecting · reset pending');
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
        if (this._focusId)
            global.display.disconnect(this._focusId);
        this._focusId = 0;
        this._detach();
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

    _track() {
        this._detach();
        const win = Main.overview.visible ? null : global.display.get_focus_window();
        // A panel or overview may temporarily take focus. Preserve the snapshot.
        if (!win) {
            this._render();
            return;
        }
        this._window = win;
        const changed = () => this._schedule(win);
        for (const signal of ['position-changed', 'monitor-changed', 'workspace-changed',
            'notify::minimized', 'notify::fullscreen', 'notify::wm-class'])
            this._windowSignals.push(win.connect(signal, changed));
        if (this._mode === 'titles')
            this._windowSignals.push(win.connect('notify::title', changed));
        this._windowSignals.push(win.connect('unmanaged', () => {
            this._detach();
            this._pending = true;
            this._render();
            if (this._busy)
                this._closed = true;
            else
                this._sendObservation();
        }));
        this._schedule(win);
    }

    _schedule(win) {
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
            if (this._busy)
                this._schedule(win);
            else
                this._observe(win);
            return GLib.SOURCE_REMOVE;
        });
    }

    _observe(win) {
        if (win.minimized) {
            this._sendObservation();
            return;
        }
        const app = Shell.WindowTracker.get_default().get_window_app(win);
        const id = app?.get_id();
        const key = !id || id.startsWith('window:') ? win.get_wm_class() : id;
        const name = APPS[key?.toLowerCase().replace(/\.desktop$/, '')];
        if (typeof name !== 'string') {
            this._sendObservation(); // An anonymous gap. Never read an unsupported title.
            return;
        }
        let title = '';
        if (this._mode === 'titles') {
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
        if (action === 'recall')
            this._character?.thinking(true);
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
                if (typeof payload !== 'string' || payload.length > 8192)
                    throw new Error('Invalid reply');
                view = JSON.parse(payload);
            } catch {
                if (this._live && request === this._serial)
                    this._unavailable();
                return;
            }
            this._accept(action, view);
        };
        try {
            this._bus.call(this._owner, PATH, SERVICE + '1', 'Step',
                new GLib.Variant('(sssii)', [action, app, title, monitor, workspace]),
                new GLib.VariantType('(s)'), Gio.DBusCallFlags.NO_AUTO_START, 2000, null, onReply);
        } catch {
            if (this._live)
                this._unavailable();
        }
    }

    _accept(action, view) {
        if (!view || !['current', 'previous', 'mark'].every(key => validPlace(view[key], view.mode))) {
            this._unavailable();
            return;
        }
        const empty = view.current === null && view.previous === null && view.mark === null;
        if (view.mode === 'off' && empty) {
            this._needsReset = false;
            this._attempt = 0;
            this._clearView('Paused · memory cleared · ready');
            if (this._firstConnection && action === 'off')
                this._character?.play('welcome');
            this._firstConnection = false;
            return;
        }
        if (view.mode !== this._mode || (this._starting && !empty)) {
            this._unavailable();
            return;
        }
        const previous = this._view;
        this._busy = false;
        this._view = view;
        this._character?.thinking(false);
        this._character?.setMood(view.current?.app === 'VS Code' ? 'focus' : 'curious');
        if (this._starting)
            this._character?.play('welcome');
        else if (action === 'mark' && view.mark)
            this._character?.play('celebrate');
        else if (action === 'focus' && !this._timer && view.mark?.title && previous?.current &&
            view.current?.app === view.mark.app && view.current.title === view.mark.title &&
            (previous.current.app !== view.mark.app || previous.current.title !== view.mark.title))
            this._character?.play('welcome');
        if (this._starting) {
            this._starting = false;
            this._overviewIds = ['showing', 'hidden'].map(signal =>
                Main.overview.connect(signal, () => this._track()));
            this._focusId = global.display.connect('notify::focus-window', () => this._track());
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
        if (action === 'focus' && !this._timer)
            this._pending = false;
        this._render();
        if (this._speak) {
            this._speak = false;
            this._character?.say(this._answer.text);
        }
    }

    _unavailable() {
        const suffix = this._needsReset ? ' · deletion unconfirmed' : '';
        this._clearView('Service unavailable · paused' + suffix, true);
        this._answer.text = this._owner ? 'Retry “Pause and forget everything”.' : 'Waiting for the service…';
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
        this._speak = false;
        this._character?.reset(failed ? 'think' : 'sleep');
        if (this._retryTimer)
            GLib.Source.remove(this._retryTimer);
        this._retryTimer = 0;
        this._closed = false;
        this._stopWatching();
        this._serial++;
        this._mode = 'off';
        this._view = null;
        this._failed = failed;
        this._busy = this._pending = this._starting = false;
        this._face.text = '(-‿-)';
        this._status.text = status;
        this._answer.text = 'Where was I?  Choose a fresh mode to begin.';
        this._detail(this._now, 'Now', null);
        this._detail(this._last, 'Before', null);
        this._detail(this._pin, 'Marked work', null);
        this._controls();
    }

    _canMark() {
        return Boolean(this._view?.current) && !this._pending && !this._busy &&
            (Main.overview.visible || this._window === global.display.get_focus_window());
    }

    _canStart() {
        return Boolean(this._owner) && !this._starting && !this._failed &&
            !this._sleeping && !Main.sessionMode.isLocked;
    }

    _controls() {
        const ready = this._canStart();
        this._apps.setSensitive(ready);
        this._titles.setSensitive(ready);
        this._pause.setSensitive(this._mode !== 'off' || (this._failed && Boolean(this._owner)));
        this._mark.setSensitive(this._canMark());
        this._unmark.setSensitive(Boolean(this._view?.mark) && !this._busy);
    }

    _render() {
        const view = this._view;
        const focused = !this._pending && !Main.overview.visible && this._window &&
            !this._window.minimized && this._window === global.display.get_focus_window();
        this._face.text = view.mark ? '(•ᴗ•)★' : '(•ᴗ•)';
        this._status.text = view.mode === 'titles' ? 'Observing apps and titles' : 'Observing apps only';
        this._answer.text = 'Where was I?  ' + answer(view, focused);
        this._detail(this._now, focused || this._pending ? 'Now' : 'Last observed', view.current, this._pending);
        this._detail(this._last, 'Before', view.previous);
        this._detail(this._pin, 'Marked work', view.mark);
        this._mark.label.text = focused ? 'Mark current place as work' : 'Mark last observed place as work';
        this._controls();
    }

    disable() {
        const resetInFlight = this._starting && this._mode === 'off';
        this._live = false;
        this._character?.destroy();
        this._character = this._ask = null;
        Gio.bus_unwatch_name(this._watchId);
        Main.sessionMode.disconnect(this._sessionId);
        this._login.disconnect(this._sleepId);
        this._login = null;
        this._clearView('Paused locally');
        if (this._owner && this._needsReset && !resetInFlight)
            this._call('off');
        this._owner = null;
        this._bus = null;
        this._button.destroy();
        this._button = this._face = this._status = this._answer = this._now = this._last = null;
        this._pin = this._mark = this._unmark = this._apps = this._titles = this._pause = null;
    }
}
