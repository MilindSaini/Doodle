import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {Permissions, Windows, ceiling, identify, unregistered, filterTitle, levels, sample} from './observer.js';

const focused = () => global.display.get_focus_window();
const tracker = () => Shell.WindowTracker.get_default();

export function createPanel(extension, menu, row, observation) {
    return new Panel(extension, menu, row, observation);
}

class Panel {
    constructor(extension, menu, row, observation) {
        this.owner = extension;
        this.historyGeneration = 0;
        this.questionSerial = 0;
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
        this.accessRevision = 0;
        const reload = () => {
            if (this.writing)
                return;
            this.accessRevision++;
            this.permissions = new Permissions(this.saved(), this.settings.get_boolean('all-apps'));
            if (this.owner._owner && this.activityItem) {
                this.owner._character?.conversation?.clear(true);
                this.clearActivities(true);
                this.owner._pauseReason = 'Access or history settings changed';
                this.pause();
                this.hideHistory();
            }
        };
        reload();
        this.settingIds = ['permissions', 'all-apps', 'history', 'history-titles', 'history-notes', 'folders', 'folder-excludes', 'media-players', 'media-titles'].map(key =>
            this.settings.connect('changed::' + key, reload));

        const manage = observation;
        this.contextItem = manage.addAction('Start fresh · Context across apps', () => this.startContext());
        this.monitorAll = manage.addAction('Start fresh · all apps and titles this session', () => {
            if (extension._canStart() && !this.permissions.sessionAll)
                extension._setMode('titles', false, [], true);
        });
        manage.addMenuItem(new PopupMenu.PopupSeparatorMenuItem('Manage current app'));
        this.identity = row('', manage);
        const choices = ['Ignore', 'App only', 'Allow titles', 'Allow titles and selected labels'];
        this.anonymous = manage.addAction('Allow this unregistered window · identity only', () => {
            const win = focused();
            if (!win || win !== this.requestWindow || !unregistered(win, tracker()) || !extension._canStart())
                return;
            extension._setMode('apps', false, [{win, anonymous: true,
                app_id: 'window-' + GLib.uuid_string_random() + '.desktop'}]);
        });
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
            for (const key of ['folders', 'folder-excludes', 'media-players', 'media-titles'])
                this.settings.reset(key);
            this.settings.set_boolean('all-apps', false);
            this.permissions = new Permissions();
            this.pause();
            this.save({});
        });
        manage.connect('open-state-changed', (_menu, open) => {
            if (!open)
                return;
            const app = identify(focused(), tracker(), this.permissions.contextAll);
            this.requestId = app?.id;
            this.requestWindow = focused();
            this.anonymous.visible = Boolean(!app && unregistered(this.requestWindow, tracker()) && !this.owns(this.requestWindow));
            this.addTitle.visible = this.canMatch(app);
            this.matchHelp.visible = this.addTitle.visible;
            this.addTitle.setSensitive(this.addTitle.visible && extension._canStart());
            this.identity.text = app ? [app.name, app.id, app.generic || app.category,
                choices[levels.indexOf(this.permissions.effective(app, 'titles'))],
                this.saved()[app.id] ? 'Saved level · ' + this.saved()[app.id] : 'Unsaved']
                .join('\n') : 'No verified desktop entry';
            for (const [index, item] of this.actions.entries())
                item.setSensitive(Boolean(app) && (index < 2 || ceiling(app) === 'titles'));
            this.remember.setSensitive(Boolean(app));
        });

        this.relationHelp = row('');
        this.relationHelp.visible = false;
        this.relationshipItems = new Map();
        for (const [action,label] of [['separate','Different task'],['related','Part of this task'],
            ['undo','Undo relationship'],['end-break','End break']]) {
            const item = menu.addAction(label, () => this.declare(action));
            item.visible = false;
            this.relationshipItems.set(action,item);
        }
        this.returnItem = menu.addAction('Review return reminder', () => this.returnAction('open'));
        this.returnItem.visible = false;
        this.activityRequest = 0;
        this.activityItem = extension._more.menu.addAction('Current activity', () => this.showActivities('activity'));
        extension._more.menu.addAction('Switch activity', () => this.showActivities('switch'));
        extension._more.menu.addAction('Ask Doodle', () => this.askDoodle());
        for (const key of ['hybrid-sharing', 'hybrid-summaries', 'hybrid-reasoning', 'hybrid-minilm', 'hybrid-backend',
            'general-cloud-text', 'share-notes-cloud', 'ollama-keep-warm', 'ollama-auto-local', 'ollama-auto-model', 'credential-revision', 'brief-answers'])
            this.settingIds.push(this.settings.connect('changed::' + key, () => {
                if (this.questionOpen)
                    this.closeQuestion();
            }));
        extension._more.menu.addAction('Check in', () => this.showActivities('checkin'));
        if (this.settings.settings_schema?.has_key?.('away-assistance'))
            this.settingIds.push(this.settings.connect('changed::away-assistance', () => {
                this.cancelReturn();
                this.setReturnStats(null);
            }));
        this.settingIds.push(this.settings.connect('changed::return-assistance', () => {
            this.cancelReturn();
            this.setReturnStats(null);
        }));
        if (this.settings.settings_schema?.has_key?.('reminder-preferences')) {
            this.settingIds.push(this.settings.connect('changed::reminder-preferences', () =>
                this.readReminderTiming(true)));
            this.readReminderTiming(false);
        }
        this.settingIds.push(this.settings.connect('changed::mute-suggestions', () => {
            this.cancelReturn(false, 'muted');
            this.setReturnStats(null);
            this.owner._character?.conversation?.quiet();
            this.badge = null;
            this.activityItem.label.text = 'Current activity';
            this.scheduleSuggestions();
        }));
        this.settingIds.push(this.settings.connect('changed::suggest-activities', () => {
            this.owner._character?.conversation?.quiet();
            this.scheduleSuggestions();
        }));
        menu.addAction('Settings…', () => this.open());
    }

    canMatch(app) {
        return Boolean(app && ceiling(app) === 'titles' && !this.permissions.all &&
            !this.permissions.entries.has(app.id) && this.matches.filter(m => m.win).length < 16);
    }

    matchPolicy() {
        return this.matches.filter(m => {
            const app = !m.anonymous && m.win && identify(m.win, tracker());
            return app && app.id === m.app_id && ceiling(app) === 'titles' &&
                !this.permissions.all && !this.permissions.entries.has(app.id);
        }).map(m => {
            m.window_ref = this.windows.ref(m.win);
            return {app_id: m.app_id, title: m.title, window_ref: m.window_ref};
        });
    }

    startContext() {
        if (this.owner._canStart() && !this.permissions.contextAll)
            this.owner._setMode('titles', false, [], true, true, true);
    }

    get broad() {
        return Boolean(this.permissions?.broad && this.permissions.sessionAll);
    }

    status(mode) {
        const count = [...this.permissions.entries.values()].filter(v => v !== 'ignore').length;
        const active = this.matches.filter(m => m.win).length;
        if (this.matches.some(m => m.anonymous))
            return 'Temporary window identity only';
        if (this.permissions.contextAll)
            return 'Context across apps · live titles · review before sharing online';
        if (this.broad)
            return 'Broader observation · window reminders allowed';
        if (this.permissions.sessionAll)
            return 'All apps this session · permitted titles · exclusions apply';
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
            const app = identify(win, tracker(), this.permissions.contextAll);
            if (app)
                apps.set(app.id, app.name);
            if (apps.size >= 128)
                break;
        }
        return Object.fromEntries(apps);
    }

    // GNOME can finish identifying a newly focused window after the initial sample.
    // Keep the inventory separate from observation. It never reads window titles.
    windowsChanged() {
        const o = this.owner;
        if (!o._view || !o._canStart())
            return;
        const win = o._window;
        if (win && win === focused() && !o._timer && !o._idle && !Main.overview.visible) {
            const app = identify(win, tracker(), this.permissions.contextAll);
            if (!this.matches.some(m => m.win === win) && (app?.id ?? null) !== this.sampledApp)
                o._schedule(win);
        }
        this.refreshApps();
    }

    refreshApps() {
        if (!this.child || !this.appPage || !this.windowTracker || this.appsTimer)
            return;
        this.appsTimer = GLib.timeout_add(GLib.PRIORITY_LOW, 250, () => {
            this.appsTimer = 0;
            const o = this.owner;
            if (this.child && this.appPage && this.windowTracker && o._view && o._canStart())
                this.publish(o._view, false, this.openApps());
            return GLib.SOURCE_REMOVE;
        });
    }

    askDoodle() {
        const pet = this.owner._character;
        if (pet?.active && pet.settings.get_boolean('bubbles') && !pet.fullscreen && pet.conversation) {
            if (pet.menu.isOpen)
                pet.menu.close();
            pet.conversation.openAsk(true);
            return;
        }
        pet?.conversation?.clear(true);
        this.focusQuestion = true;
        this.open();
    }

    openHistory() {
        this.owner._character?.conversation?.clear(true);
        this.focusHistory = true;
        this.open();
    }

    closeQuestion() {
        if (this.settingsOnly)
            this.stopQuestion();
        else
            this.owner._character?.conversation?.clear(true);
    }

    questionFocusChanged() {
        const result = this.questionResult;
        if (this.questionPending || result?.independent)
            return;
        if (!result?.frozenActivity) {
            if (this.settingsOnly)
                this.stopQuestion();
            return;
        }
        if (!result.ticket)
            return;
        // Keep the exact preview and original timeout. Neither renderer may
        // approve this generation's ticket after focus has moved.
        const message = 'Focus changed. Refresh the review before sending.';
        this.questionResult = {...result, ticket: null, refreshReview: true,
            reply: {...result.reply, message}};
        this.hybridStatus = message;
        this.publish(this.owner._view);
        if (!this.settingsOnly)
            this.owner._character?.conversation?.showQuestion(this.questionResult);
    }

    stopQuestion() {
        this.questionPending = false;
        this.sending = false;
        this.settingsOnly = false;
        this.questionResult = null;
        this.questionSerial = (this.questionSerial ?? 0) + 1;
        if (this.questionTimer)
            GLib.Source.remove(this.questionTimer);
        if (this.questionSignal)
            this.questionBus.signal_unsubscribe(this.questionSignal);
        this.questionTimer = this.questionSignal = 0;
        this.questionBus = null;
        if (this.questionOpen) {
            this.questionOpen = false;
            this.history({op: 'hybrid', action: 'dismiss'}, () => {});
            this.hybridStatus = 'Ready for local search';
            this.publish(this.owner._view);
        }
    }

    question(data, fromSettings = false) {
        const o = this.owner, pet = o._character, chat = pet?.conversation;
        // Only direct composer submissions may request a local control.
        if (data.action === 'search' && (fromSettings || data.fromBubble) && !data.reminderRef) {
            const typed = data.question?.trim().toLowerCase();
            if (['/screen', 'ask about my screen', "what's on my screen", 'what is on my screen']
                .includes(typed?.replace(/\?$/, ''))) {
                this.focusQuestion = true;
                this.focusScreen = true;
                return this.open();
            }
            if (['pause', 'pause observation'].includes(typed)) {
                if (o._mode !== 'off')
                    return this.pause();
                this.hybridStatus = 'Observation is already paused.';
                this.publish(o._view);
                return chat?.showQuestion({status: this.hybridStatus});
            }
            if (['mark as done', 'finish this activity'].includes(typed)) {
                this.focusGoals = true;
                return this.open();
            }
        }
        if (data.action === 'focus-review') {
            if (this.questionOpen && data.ticket && chat?.question?.ticket === data.ticket)
                (pet.bubble.buttons?.get('stop-question') ??
                    pet.bubble.buttons?.get('review-question'))?.grab_key_focus();
            return;
        }
        if (data.action === 'clear-thread') {
            chat?.clear(true);
            this.stopQuestion();
            this.history({op: 'hybrid', action: 'clear-thread'}, reply => {
                this.hybridStatus = reply.status || 'Conversation cleared · history unchanged';
                this.publish(o._view);
            });
            return;
        }
        if (data.action === 'stop') {
            if (!this.questionOpen)
                return;
            const stopSerial = ++this.questionSerial;
            this.history({op: 'hybrid', action: 'stop', session: o._view?.session ?? null,
                generation: o._generation}, state => {
                if (!this.questionOpen || stopSerial !== this.questionSerial)
                    return;
                this.sending = this.questionPending = false;
                if (state.expires && state.expires * 1000 <= Date.now())
                    return this.closeQuestion();
                this.armQuestion(state);
                this.questionResult = state;
                this.hybridStatus = state.reply ? 'Stopped' : state.status || 'Stopped';
                this.publish(o._view);
                if (!this.settingsOnly)
                    chat?.showQuestion(state);
            });
            return;
        }
        if (data.action === 'abort' && this.sending && this.questionOpen) {
            this.sending = false;
            this.history({op: 'hybrid', action: 'abort', session: o._view?.session ?? null,
                generation: o._generation}, () => {});
            return;
        }
        if (data.action === 'cancel' || data.action === 'abort') {
            if (this.questionOpen)
                this.closeQuestion();
            return;
        }
        if (!fromSettings && (data.action === 'screen' || this.questionResult?.imageHash))
            return;
        const hidden = data.action === 'screen' || !chat || !pet.active || !pet.settings.get_boolean('bubbles');
        if (!o._canStart() || (hidden && !(fromSettings && this.child)) || pet?.fullscreen) {
            this.hybridStatus = 'Enable Doodle and speech bubbles outside fullscreen first.';
            this.publish(o._view);
            return;
        }
        const {fromBubble, ...payload} = data;
        if (this.questionPending)
            return;
        const retry = payload.action === 'retry';
        if (retry && (!this.questionResult?.reply?.retry_allowed ||
            this.questionResult.turnId !== payload.turnId || this.questionResult.attemptId !== payload.attemptId))
            return;
        const adjusting = ['adjust', 'undo-adjust'].includes(payload.action);
        const continuation = retry || adjusting || ['confirm', 'exclude', 'confirm-gen'].includes(payload.action);
        const independent = ['policy-status', 'note-list', 'note-save-session', 'note-delete-session',
            'note-save-saved', 'screen', 'general', 'draft', 'retry', 'stop', 'confirm-gen'].includes(payload.action);
        if (continuation) {
            const field = retry ? 'attemptId' : adjusting ? 'revision' : 'ticket';
            if (!this.questionOpen || !payload[field] || this.questionResult?.[field] !== payload[field])
                return;
        } else {
            // Clean up any previous subscription and timer before subscribing again.
            if (this.questionTimer)
                GLib.Source.remove(this.questionTimer);
            if (this.questionSignal && this.questionBus)
                this.questionBus.signal_unsubscribe(this.questionSignal);
            this.questionTimer = this.questionSignal = 0;
            this.questionBus = null;
            if (this.settingsOnly)
                this.stopQuestion();
            else if (fromBubble && chat?.beginQuestion) {
                if (this.questionOpen)
                    this.history({op: 'hybrid', action: 'dismiss'}, () => {});
            } else {
                chat?.clear(true);
            }
            this.settingsOnly = hidden;
            if (this.returning?.away)
                this.cancelReturn(false,'busy');
            this.questionOpen = true;
            this.questionBus = o._bus;
            this.questionSignal = o._bus.signal_subscribe(o._owner, 'local.wherewasi.Companion2',
                'Ready', '/local/wherewasi/Companion', null, Gio.DBusSignalFlags.NONE,
                (_bus, _name, _path, _iface, _signal, args) => {
                    if (this.questionOpen && JSON.parse(args.deepUnpack()[0])[2] === 'hybrid')
                        this.closeQuestion();
                });
        }
        if (this.questionTimer)
            GLib.Source.remove(this.questionTimer);
        this.questionTimer = 0;
        const serial = ++this.questionSerial;
        const generation = o._generation;
        const earlier = continuation && this.questionResult?.reply;
        const previous = earlier?.earlier_answer || (retry && earlier?.state === 'answered' ? earlier.message : '');
        this.questionResult = previous ? {reply: {state: 'running', earlier_answer: previous}} : null;
        this.questionPending = true;
        this.sending = ['confirm', 'confirm-gen'].includes(payload.action);
        this.hybridStatus = 'Working…';
        this.publish(o._view);
        if (!this.settingsOnly) {
            const pendingState = {pending: true, earlier: previous, sending: this.sending, status: this.sending ?
                'Waiting for the provider…' : independent ? 'Preparing your request…' : 'Checking your question…'};
            if (fromBubble && chat?.beginQuestion)
                chat.beginQuestion(pendingState);
            else
                chat.showQuestion(pendingState);
        }
        const outbound = continuation ? payload : {...payload, englishVersion: 1};
        this.history({...outbound, op: 'hybrid', generation, session: o._view?.session ?? null}, state => {
            if (serial !== this.questionSerial || !this.questionOpen)
                return;
            this.questionPending = false;
            if (!o._canStart() || (!this.settingsOnly && !pet?.active) || pet?.fullscreen ||
                (state.expires && state.expires * 1000 <= Date.now()))
                return this.closeQuestion();
            if (generation !== o._generation && !state.independent) {
                // Drop stale evidence even if a worker completed during the switch.
                const caution = this.sending ? ' The request may already have been sent.' : '';
                state = {status: 'Focus changed. Activity question cancelled.' + caution + ' Ask again when ready.'};
            }
            this.armQuestion(state);
            this.sending = false;
            this.questionResult = state;
            if (state.reply?.source === 'screen' && state.reply.state === 'answered' &&
                pet?.active && chat && pet.settings.get_boolean('bubbles'))
                this.settingsOnly = false;
            this.hybridStatus = state.ticket ? 'Review before sending' :
                state.reply ? (state.reply.state === 'answered' ? 'Answer ready' : 'Ask Doodle') : state.status;
            this.publish(o._view);
            if (!this.settingsOnly)
                chat.showQuestion(state);
        });
    }

    armQuestion(state) {
        if (this.questionTimer)
            GLib.Source.remove(this.questionTimer);
        const answered = !state.ticket && !state.refreshReview &&
            (state.reply?.state === 'answered' || state.reply?.earlier_answer);
        const limit = answered ? 600000 : 90000;
        const remaining = state.expires ? state.expires * 1000 - Date.now() : 15000;
        this.questionTimer = GLib.timeout_add(GLib.PRIORITY_DEFAULT,
            Math.max(1, Math.min(limit, Math.floor(remaining))), () => {
                this.questionTimer = 0;
                this.closeQuestion();
                return GLib.SOURCE_REMOVE;
            });
    }

    activity(data, callback = null) {
        const owner = this.owner;
        if (!['check','list'].includes(data.action))
            this.cancelReturn();
        const generation = owner._generation;
        const request = ++this.activityRequest;
        const timingRevision = this.timingRevision;
        const session = owner._view?.session ?? null;
        this.history({...data, op: 'activities', session, generation}, state => {
            const silenced = data.automatic && (timingRevision !== this.timingRevision || this.quietHours());
            if (state.reservation && (silenced || request !== this.activityRequest || generation !== owner._generation ||
                session !== (owner._view?.session ?? null)))
                this.history({op:'presentation', action:'abort-prompt', generation, session,
                    candidate:state.reservation}, () => {});
            if (silenced || request !== this.activityRequest || generation !== owner._generation ||
                session !== (owner._view?.session ?? null))
                return;
            if (!state.revision) {
                if (state.status && this.child)
                    this.publish(owner._view, false, undefined, undefined, state);
                return;
            }
            const current = state.goals.find(g => g.state === 'current');
            this.goal = current ?? state.goals.find(g => g.state === 'paused');
            this.badge = data.action === 'check' && state.candidate;
            this.activityItem.label.text = this.badge ? 'Review activity suggestion' : 'Current activity';
            if (this.expiry)
                GLib.Source.remove(this.expiry);
            this.expiry = GLib.timeout_add(GLib.PRIORITY_DEFAULT,
                Math.max(1, Math.floor(state.expires * 1000 - Date.now())), () => {
                    this.expiry = 0;
                    this.clearActivities();
                    owner._character?.conversation?.expire();
                    return GLib.SOURCE_REMOVE;
                });
            if (this.child) {
                const {reservation, ...publicState} = state;
                this.publish(owner._view, false, undefined, undefined, publicState);
            }
            if (data.action && !['list', 'later', 'check', 'separate'].includes(data.action))
                owner._character?.play('celebrate');
            callback?.(state);
            owner._character?.conversation?.refresh();
        });
    }

    clearActivities(reset = false) {
        this.activityRequest++;
        this.badge = this.goal = null;
        this.activityItem.label.text = 'Current activity';
        if (this.expiry)
            GLib.Source.remove(this.expiry);
        this.expiry = 0;
        this.publish(reset ? null : this.owner._view, false, undefined, undefined, {});
    }

    showActivities(page) {
        const pet = this.owner._character;
        if (pet?.active && pet.settings.get_boolean('bubbles')) {
            if (pet.menu.isOpen)
                pet.menu.close();
            pet.conversation.activities(page);
        } else {
            this.manageGoals();
        }
    }

    manageGoals() {
        this.owner._character?.conversation?.clear(true);
        this.focusGoals = true;
        this.open();
        this.activity({action: 'list'});
    }

    hideReturn() {
        const pet = this.owner._character;
        this.returnItem.visible = false;
        if (pet?.dot)
            pet.dot.visible = false;
        if (pet?.conversation?.page === 'resume')
            pet.conversation.clear();
    }

    // Render only a bounded estimate between accepted events. The service
    // alone measures time and authorizes a return. Never poll the desktop.
    setReturnStats(stats) {
        if (this.progressTimer)
            GLib.Source.remove(this.progressTimer);
        this.progressTimer = 0;
        this.reminderStats = stats;
        this.progressText = null;
        const o = this.owner;
        const draw = () => {
            if (o._face && o._view)
                o._face.text = this.progressText || (o._view.mark ? '(•ᴗ•)★' : '(•ᴗ•)');
        };
        if (!stats?.quick || !this.enabled())
            return draw();
        const labels = {would_show:'Passed', shown:'Dot ready', reviewed:'Reviewed',
            at_anchor:'Marked', note_saved:'Marked', too_short:'Too soon', pending:'Checking',
            cooldown:'Cooldown', session_limit:'Limit reached', muted:'Muted', idle:'Idle',
            work_muted:'Work muted', quiet_hours:'Quiet hours', invalid_timing:'Reset timing',
            quiet_ended:'Quiet hours ended', timing_changed:'Timing saved', related:'Related', snoozed:'Snoozed', gap:'Check access', cue_expired:'Expired'};
        const support = {verified:'Tab ready', window_ready:'Window ready', pending:'Checking', permission:'Check access',
            app_only:'App only', no_focus:'Waiting', inaccessible:'No access'};
        const checking = stats.away?.reason === 'separate_confirmed' && stats.active;
        const away = !checking && stats.reason === 'away';
        const timed = stats.active && (checking || (stats.away?.reason !== 'would_show' &&
            (away || stats.reason === 'returning')));
        const target = checking ? stats.away.threshold : away ? stats.awayTarget : stats.stableTarget;
        const elapsed = checking ? stats.away.eligibleMs : away ? stats.awayMs : stats.stableMs;
        const start = GLib.get_monotonic_time();
        const tick = () => {
            this.progressTimer = 0;
            let text = labels[stats.reason] ?? 'See Settings';
            if (stats.quiet || stats.workMute) {
                text = labels[stats.quiet || 'work_muted'];
            } else if (timed) {
                const ms = elapsed + (GLib.get_monotonic_time() - start) / 1000;
                text = checking ? 'Pause input' : away ? 'Return now' : 'Checking';
                if (ms < target) {
                    text = (checking ? 'Separate ' : away ? 'Away ' : 'Back ') + Math.floor(ms / 1000) + '/' + target / 1000 + 's';
                    this.progressTimer = GLib.timeout_add(GLib.PRIORITY_DEFAULT,
                        Math.min(1000, Math.ceil(target - ms)), tick);
                }
            } else if (stats.away?.reason === 'would_show') {
                text = 'Check-in passed';
            } else if (stats.away?.onBreak) {
                text = 'On break';
            } else if (stats.away?.reason === 'shown') {
                text = 'Check-in';
            } else if (stats.away?.reason === 'at_anchor') {
                text = 'Marked';
            } else if (stats.away?.selectable && !checking) {
                text = stats.away.relationship === 'related' ? 'Related' : 'Choose in menu';
            } else if (!stats.anchor && stats.active && stats.reason !== 'muted') {
                text = support[stats.identity] ?? 'No tab ID';
            }
            this.progressText = 'Test · ' + text;
            draw();
            return GLib.SOURCE_REMOVE;
        };
        tick();
    }

    displayReturn(r, lifetime = 60000) {
        const pet = this.owner._character;
        if (!pet?.stage?.mapped || !pet.dot)
            return this.cancelReturn(false, 'hidden');
        if (!this.safeReturn(r))
            return this.cancelReturn();
        pet.dot.visible = true;
        if (!pet.dot.mapped)
            return this.cancelReturn(false, 'hidden');
        if (this.returnItem.label)
            this.returnItem.label.text = r.away ? 'Review check-in' : 'Review return reminder';
        pet.dot.accessible_name = r.away ? 'Review check-in' : 'Review return reminder';
        this.returnItem.visible = true;
        r.shown = true;
        this.lastDisplay = GLib.get_monotonic_time();
        this.lastTestDisplay = r.quick;
        if (r.quick) {
            const stats = {...this.reminderStats,reason:'shown',stableMs:this.reminderStats.stableTarget};
            if (r.away)
                stats.away = {...stats.away,reason:'shown',selectable:false};
            this.setReturnStats(stats);
        }
        this.returnTimer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, lifetime, () => {
            this.returnTimer = 0;
            this.cancelReturn(false, 'cue_expired');
            return GLib.SOURCE_REMOVE;
        });
        this.history({...r.request,action:'shown'}, reply => {
            if (this.returning === r && !reply.ok)
                this.cancelReturn();
        });
    }

    returnAction(action) {
        const r = this.returning;
        if (!r?.shown || !this.safeReturn(r,true))
            return this.cancelReturn();
        const chat = this.owner._character.conversation;
        if (action === 'open' && chat.page)
            return this.cancelReturn();
        if (action !== 'open' && chat.page !== 'resume')
            return;
        if (action === 'disable') {
            this.settings.set_string(r.away ? 'away-assistance' : 'return-assistance','off');
            return this.cancelReturn();
        }
        if (['mute-work','longer'].includes(action) ||
            (r.away && ['working','break','dismiss'].includes(action))) {
            this.history({...r.request,action}, reply => {
                if (reply.error === 'timing_unwritable' && this.owner._generation === r.request.generation &&
                    this.owner._view?.session === r.request.session)
                    this.owner._answer.text = 'Could not save reminder timing. Check Settings.';
                if (reply.stats && this.owner._generation === r.request.generation &&
                    this.owner._view?.session === r.request.session) {
                    this.setReturnStats(reply.stats);
                    this.publish(this.owner._view);
                }
            });
            return this.cancelReturn();
        }
        const revision = chat.revision;
        if (!['open','why','review','later','dismiss'].includes(action))
            return this.cancelReturn();
        this.history({...r.request,action:action === 'why' ? 'review' : action}, reply => {
            if (this.returning !== r)
                return;
            if (revision !== chat.revision || !this.safeReturn(r,true) ||
                !(reply.ok || typeof reply.marked === 'boolean'))
                return this.cancelReturn();
            this.owner._character.dot.visible = this.returnItem.visible = false;
            if (r.quick && typeof reply.marked === 'boolean')
                this.setReturnStats({...this.reminderStats, reason:'reviewed'});
            chat.resumeCard(reply, action === 'why');
        });
        if (['later','dismiss'].includes(action))
            this.cancelReturn();
    }

    watchReturn(r) {
        const area = Main.panel?.statusArea;
        const indicators = [area?.screenSharing, area?.screenRecording,
            area?.quickSettings?._remoteAccess?._indicator];
        if (indicators.some(i => !i || i.visible)) {
            r.veto = indicators.some(i => !i) ? 'no_indicator' : 'sharing';
            return false;
        }
        r.links = [];
        const watch = (obj, signal, stop, reason) => {
            r.links.push([obj, obj.connect(signal, () => {
                if (r === this.returning && stop())
                    this.cancelReturn(false, reason);
            })]);
        };
        for (const icon of indicators)
            watch(icon,'notify::visible', () => icon.visible, 'sharing');
        watch(this.notifications,'changed::show-banners', () => !this.notifications.get_boolean('show-banners'), 'dnd');
        watch(this.owner._character.menu,'open-state-changed', () => !r.shown, 'menu');
        return true;
    }

    captureChoice() {
        const v = this.owner._view, stats = this.reminderStats;
        const active = v?.build === '6.7.6' && v.active && stats?.away?.selectable && stats.choice;
        this.choiceScope = v ? {session:v.session,generation:v.generation,
            event:v.current?.event_id, candidate:stats?.choice, window:this.owner._window} : null;
        this.relationHelp.visible = Boolean(active || stats?.away?.onBreak);
        this.relationHelp.text = stats?.away?.onBreak ? 'On break · observation unchanged' :
            stats?.away?.relationship === 'unknown' ? 'Choose Different task to enable a check-in here.' :
            'This activity is ' + stats?.away?.relationship;
        for (const [key,item] of this.relationshipItems) {
            item.visible = key === 'end-break' ? Boolean(stats?.away?.onBreak) :
                Boolean(active && (key !== 'undo' || stats.undo));
            if (['separate','related'].includes(key) && item.label)
                item.label.text = (key === 'separate' ? 'Different task · ' : 'Part of this task · ') +
                    (stats?.away?.paired ? 'linked activities' : 'this visit');
        }
    }

    declare(action) {
        const scope = this.choiceScope, o = this.owner;
        if (!scope)
            return;
        const {session,generation,event,candidate,window} = scope;
        const end = action === 'end-break';
        const valid = () => o._live && o._view?.session === session && generation === o._generation &&
            (end || (candidate && this.reminderStats?.choice === candidate && o._view.active &&
            o._view.current?.event_id === event && window && window === focused() &&
            window === o._window && !o._pending && !o._ready && !o._timer));
        if (this.choiceSource)
            GLib.Source.remove(this.choiceSource);
        this.choiceSource = GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, () => {
            this.choiceSource = 0;
            if (valid() && !o._button.menu.isOpen) {
                this.cancelReturn();
                this.history({op:'reminder',kind:'away',action,session,generation,
                    ...(end ? {} : {event,candidate})}, reply => {
                    if (!valid() || !reply.stats)
                        return;
                    this.acceptedReturn('choice',{...o._view,returnStats:reply.stats,reminder:reply.reminder});
                    this.publish(o._view);
                });
            }
            return GLib.SOURCE_REMOVE;
        });
    }

    quietMoment(r, final = false) {
        try {
            const monitor = this.owner._idleMonitor;
            const idle = monitor.get_idletime();
            const left = Math.floor(r.expires - GLib.get_monotonic_time()/1000);
            if (!r.links && !this.watchReturn(r))
                return this.cancelReturn();
            if (left <= 0 || !(idle >= 0 && idle < 60000))
                return this.cancelReturn(false,'idle_unknown');
            if (idle >= 3000)
                return true;
            if (final || r.waited)
                return this.cancelReturn(false,'waiting_pause');
            r.waited = true;
            r.monitor = monitor;
            r.idleWatch = monitor.add_idle_watch(3000, () => {
                if (this.returning !== r)
                    return;
                monitor.remove_watch(r.idleWatch);
                r.idleWatch = 0;
                GLib.Source.remove(this.returnTimer);
                this.scheduleReturn(r,1);
            });
            if (this.reminderStats?.quick) {
                this.progressText = 'Test · Pause input';
                if (this.owner._face)
                    this.owner._face.text = this.progressText;
            }
            if (!r.idleWatch)
                return this.cancelReturn(false,'no_monitor');
            this.returnTimer = GLib.timeout_add(GLib.PRIORITY_DEFAULT,left,() => {
                this.returnTimer = 0;
                this.cancelReturn(false,'waiting_pause');
                return GLib.SOURCE_REMOVE;
            });
        } catch {
            this.cancelReturn(false,'idle_unknown');
        }
        return false;
    }

    readReminderTiming(changed) {
        // Match the service's closed set. An invalid schedule must never authorize a cue.
        this.quietRange = null;
        try {
            const [back, away, enabled, start, end] =
                this.settings.get_value('reminder-preferences').deepUnpack();
            const delays = [10, 15, 20, 30, 45, 60];
            if (delays.includes(back) && delays.includes(away) && typeof enabled === 'boolean' &&
                [start, end].every(t => Number.isInteger(t) && t >= 0 && t < 1440) &&
                (!enabled || start !== end))
                this.quietRange = enabled ? [start, end] : false;
        } catch {
            // Keep automatic prompts off until valid settings arrive.
        }
        this.syncQuiet(changed);
    }

    quietHours(now = new Date()) {
        if (!this.quietRange)
            return this.quietRange === null;
        const [start, end] = this.quietRange;
        const minute = now.getHours() * 60 + now.getMinutes();
        return start < end ? minute >= start && minute < end : minute >= start || minute < end;
    }

    syncQuiet(changed = false, now = new Date()) {
        const quiet = this.quietHours(now);
        const switched = this.wasQuiet !== quiet;
        const offset = now.getTimezoneOffset();
        if (!changed && !switched && this.quietOffset === offset && this.quietTimer)
            return;
        this.wasQuiet = quiet;
        this.quietOffset = offset;
        if (this.quietTimer)
            GLib.Source.remove(this.quietTimer);
        this.quietTimer = 0;
        if (changed || switched)
            this.timingRevision = (this.timingRevision ?? 0) + 1;
        if (changed || (quiet && switched)) {
            this.cancelReturn(false, 'muted');
            this.setReturnStats(null);
            this.owner._character?.conversation?.quiet();
            this.badge = null;
            this.activityItem.label.text = 'Current activity';
        }
        // Drop pending time even when no window changed at the quiet boundary.
        if ((switched || changed) && this.owner._view?.build === '6.7.6')
            this.command({op:'reminder-stats', session:this.owner._view.session});
        if (this.quietRange) {
            const minute = this.quietRange[quiet ? 1 : 0];
            const next = new Date(now.getTime());
            next.setHours(Math.floor(minute / 60), minute % 60, 0, 0);
            if (next <= now)
                next.setDate(next.getDate() + 1);
            this.quietTimer = GLib.timeout_add(GLib.PRIORITY_DEFAULT,
                Math.max(1, next.getTime() - now.getTime()), () => {
                    this.quietTimer = 0;
                    this.syncQuiet();
                    return GLib.SOURCE_REMOVE;
                });
        }
    }

    enabled() {
        return this.assistance() !== 'off' || this.assistance(true) !== 'off';
    }

    assistance(away = false) {
        if (away) {
            if (!this.settings.settings_schema?.has_key?.('away-assistance'))
                return 'off';
            const value = this.settings.get_string('away-assistance');
            return ['cue','evaluate'].includes(value) ? value : 'off';
        }
        if (this.settings.settings_schema?.has_key?.('return-assistance') === false)
            return 'off';
        const mode = this.settings.get_string('return-assistance');
        return ['evaluate','cue'].includes(mode) ? mode : 'off';
    }

    cancelReturn(hard = false, reason = null) {
        const o = this.owner, r = this.returning;
        reason ??= r?.veto ?? (r?.shown ? 'closed' : 'focus_changed');
        if (this.reminderStats?.quick && (hard || r || this.progressTimer)) {
            const stats = {...this.reminderStats, active:false, reason};
            if (stats.away)
                stats.away = {...stats.away,reason,selectable:false};
            this.setReturnStats(stats);
        }
        if (r?.idleWatch)
            r.monitor.remove_watch(r.idleWatch);
        this.returning = null;
        for (const [obj,id] of r?.links ?? [])
            obj.disconnect(id);
        if (this.returnTimer)
            GLib.Source.remove(this.returnTimer);
        this.returnTimer = 0;
        if (hard && o._view?.build === '6.7.6' && this.enabled())
            this.history({op:'reminder',action:'cancel',reason,session:o._view.session,
                generation:o._generation}, () => {});
        else if (r)
            this.history({...r.request, action:'abort',reason}, () => {});
        if (r)
            this.hideReturn();
    }

    safeReturn(r, owned = false) {
        const o = this.owner, v = o._view, pet = o._character;
        if (!r || r !== this.returning)
            return false;
        const veto = reason => {
            r.veto = reason;
            return false;
        };
        if (!o._live || o._sleeping || o._locked || o._blank || !v?.active ||
            v.build !== '6.7.6' || v.session !== r.request.session ||
            o._generation !== r.request.generation || v.current?.event_id !== r.request.event ||
            !o._window || o._window !== focused() || this.assistance(r.away) !== r.mode)
            return veto('focus_changed');
        if (!o._idleWatch)
            return veto('no_monitor');
        if (o._idle)
            return veto('idle');
        if (Main.overview.visible)
            return veto('overview');
        if (!pet?.active || !pet.settings.get_boolean('bubbles'))
            return veto('hidden');
        if (pet.fullscreen)
            return veto('fullscreen');
        if (this.quietHours() || this.settings.get_boolean('mute-suggestions'))
            return veto('muted');
        if (o._pending || o._busy || o._timer || o._ready || pet.held || this.questionOpen ||
            v.model?.pending || v.model?.ticket || (!owned &&
            (pet.conversation.revision !== r.revision || pet.path || pet.bubble.visible)))
            return veto('busy');
        if (!owned && pet.menu.isOpen)
            return veto('menu');
        try {
            this.notifications ??= new Gio.Settings({schema_id:'org.gnome.desktop.notifications'});
            const idle = o._idleMonitor.get_idletime();
            if (!(idle >= 0 && idle < 60000))
                return veto('idle');
            if (o._window.is_fullscreen())
                return veto('fullscreen');
            if (!this.notifications.get_boolean('show-banners') || Main.messageTray?.busy)
                return veto('dnd');
            const remote = Main.panel?.statusArea?.quickSettings?._remoteAccess;
            if (remote?._indicator?.visible || remote?._recordingIndicator?.visible)
                return veto('sharing');
            if (!owned && this.cooldown(r.quick))
                return veto('cooldown');
            if (!owned && !this.available(r.quick))
                return veto('busy');
            const fresh = this.sample(o._window);
            // Title-only permissions deliberately omit PID. Require the
            // original live Mutter window and an explicit window decision.
            if (!fresh || (!fresh.pid && !((r.away || this.broad) && r.window && fresh.pid === undefined)) ||
                fresh.pid !== o._pid || fresh.app_id !== v.current.app_id ||
                fresh.window_ref !== v.current.window_ref || fresh.title !== v.current.title)
                return veto('selection_changed');
            return true;
        } catch {
            return veto('check_failed');
        }
    }

    acceptedReturn(action, view) {
        if (action === 'recall')
            return;
        const stats = view.returnStats;
        delete view.returnStats;
        const hint = view.reminder;
        delete view.reminder;
        const active = view.returnActive;
        delete view.returnActive;
        if (hint && hint.candidate === this.returning?.request.candidate)
            return;
        if (this.returning && action === 'enrich' && active === this.returning.request.candidate)
            return;
        this.cancelReturn();
        const away = hint?.kind === 'away';
        const mode = this.assistance(away);
        if (stats && stats.mode === this.assistance() && view.build === '6.7.6')
            this.setReturnStats(stats);
        if (!hint || this.quietHours() || !this.owner._character || mode === 'off' || view.build !== '6.7.6')
            return;
        const r = this.returning = {mode, away, limit:hint.limit, window:hint.window === true, quick:Boolean(stats?.quick), revision:this.owner._character.conversation.revision,
            request:{op:'reminder', ...(away ? {kind:'away'} : {}), session:view.session, generation:view.generation,
                event:view.current.event_id, candidate:hint.candidate}};
        if (away) {
            r.expires = GLib.get_monotonic_time()/1000 + hint.delay + hint.limit;
            return this.scheduleReturn(r,hint.delay);
        }
        if (!this.safeReturn(r))
            return this.cancelReturn();
        try {
            if (this.watchReturn(r))
                return this.scheduleReturn(r, hint.delay);
        } catch {
            r.veto = 'no_indicator';
        }
        this.cancelReturn();
    }

    scheduleReturn(r, delay) {
        this.returnTimer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, Math.max(1,delay), () => {
            this.returnTimer = 0;
            if (this.safeReturn(r)) {
                if (r.away && !this.quietMoment(r))
                    return GLib.SOURCE_REMOVE;
                this.history({...r.request,action:'check'}, reply => {
                    if (r !== this.returning)
                        return;
                    if (this.safeReturn(r)) {
                        if (reply.delay)
                            return this.scheduleReturn(r, reply.delay);
                        if (reply.offer && r.away && !this.quietMoment(r,true))
                            return;
                        if (reply.offer && r.mode === 'cue')
                            return this.displayReturn(r, reply.lifetime);
                        if (reply.stats) {
                            this.cancelReturn();
                            this.setReturnStats(reply.stats);
                            this.publish(this.owner._view);
                            return;
                        }
                    }
                    this.cancelReturn();
                });
            } else
                this.cancelReturn();
            return GLib.SOURCE_REMOVE;
        });
    }

    automatic(page, state, revision, date = null) {
        const pet = this.owner._character;
        let shown = false;
        try {
            if (revision === pet.conversation.revision && this.available() && !this.returning?.shown &&
                (date ? this.settings.get_boolean('daily-check-in') &&
                    this.settings.get_string('last-check-in') !== date :
                    this.settings.get_boolean('suggest-activities'))) {
                if (this.returning)
                    this.cancelReturn();
                pet.conversation.presentActivity(page, state, true);
                shown = pet.bubble?.visible !== false;
                if (shown) {
                    this.lastDisplay = GLib.get_monotonic_time?.();
                    this.lastTestDisplay = false;
                }
                if (shown && date)
                    this.settings.set_string('last-check-in', date);
            }
        } finally {
            if (state.reservation)
                this.history({op:'presentation',action:shown ? 'commit-prompt' : 'abort-prompt',
                    session:this.owner._view?.session ?? null, generation:this.owner._generation,
                    candidate:state.reservation}, () => {});
        }
    }

    cooldown(quick) {
        return this.enabled() && this.lastDisplay &&
            GLib.get_monotonic_time() - this.lastDisplay < (quick && this.lastTestDisplay ? 30000000 : 1800000000);
    }

    available(quick = false) {
        const o = this.owner;
        const pet = o._character;
        if (this.quietHours() || this.cooldown(quick))
            return false;
        if (!o._canStart() || Main.overview.visible || o._busy || o._pending || o._idle || o._locked || pet?.held ||
            !pet?.active || pet.fullscreen || pet.menu.isOpen || pet.bubble.visible ||
            !pet.settings.get_boolean('bubbles') || this.settings.get_boolean('mute-suggestions'))
            return false;
        try {
            this.notifications ??= new Gio.Settings({schema_id: 'org.gnome.desktop.notifications'});
            return this.notifications.get_boolean('show-banners') &&
                global.backend.get_core_idle_monitor().get_idletime() < 60000 &&
                !focused()?.is_fullscreen?.() && !Main.messageTray?.busy;
        } catch {
            return false;
        }
    }

    login() {
        if (!this.settings.get_boolean('daily-check-in') || this.loginTimer)
            return;
        let retries = 60;
        this.loginTimer = GLib.timeout_add(GLib.PRIORITY_LOW, 1500, () => {
            const date = GLib.DateTime.new_now_local().format('%F');
            if (this.settings.get_string('last-check-in') !== date &&
                this.settings.get_boolean('daily-check-in') && !this.settings.get_boolean('mute-suggestions')) {
                if (!this.available() && --retries)
                    return GLib.SOURCE_CONTINUE;
                if (this.available()) {
                    const conversation = this.owner._character.conversation;
                    const revision = conversation.revision;
                    this.activity({action: 'list', automatic:'login'}, state => {
                        this.automatic('checkin', state, revision, date);
                    });
                }
            }
            this.loginTimer = 0;
            return GLib.SOURCE_REMOVE;
        });
    }

    suggest() {
        const o = this.owner;
        if (!this.settings.get_boolean('suggest-activities') || !this.available() ||
            !o._view?.active || !o._view.current || o._window !== focused() ||
            o._view.current.selection === 'pending' || this.owns(focused()))
            return;
        const revision = o._character.conversation.revision;
        this.activity({action: 'check', automatic:'guess', event:o._view.current.event_id}, state => {
            this.automatic('guess', state, revision);
        });
    }

    recording() {
        return this.settings.get_boolean('history');
    }

    scheduleSuggestions() {
        if (this.suggestionTimer)
            GLib.Source.remove(this.suggestionTimer);
        this.suggestionTimer = 0;
        if (this.owner._view && this.settings.get_boolean('suggest-activities') &&
            !this.settings.get_boolean('mute-suggestions'))
            this.suggestionTimer = GLib.timeout_add(GLib.PRIORITY_LOW, 30000, () => {
                this.suggest();
                return GLib.SOURCE_CONTINUE;
            });
    }

    watch() {
        this.scheduleSuggestions();
        // Reuse the history heartbeat. With history disabled only check the
        // connection and focus identity, never resample a healthy title.
        this.watchId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, this.recording() ? 3000 : 15000, () => {
            if (this.quietRange)
                this.syncQuiet();
            this.owner._recoverFocus();
            if (this.recording())
                this.pulse();
            return GLib.SOURCE_CONTINUE;
        });
        // App identity may arrive after first focus even with individual
        // grants. Retrying identification does not grant title access.
        if (!this.matches.some(m => m.anonymous)) {
            try {
                this.windowTracker = tracker();
                this.trackerSignal = this.windowTracker.connect('tracked-windows-changed',
                    () => this.windowsChanged());
                this.refreshApps();
            } catch {
                this.windowTracker = null;
            }
        }
    }

    observationHealth(view) {
        const o = this.owner;
        const running = Boolean(view?.session && o._mode !== 'off');
        const connected = running && o._focusConnected();
        const overview = Boolean(Main.overview?.visible);
        let state;
        if (!o._owner || o._failed)
            state = 'Service unavailable';
        else if (o._starting)
            state = 'Connecting';
        else if (o._locked || o._sleeping || o._blank)
            state = 'Locked or asleep';
        else if (!running)
            state = 'Paused';
        else if (overview)
            state = 'Waiting for you to leave Overview';
        else if (o._idle)
            state = 'Idle';
        else if (!connected)
            state = 'Reconnecting focus listener';
        else if (!o._window)
            state = 'No focused window';
        else if (o._pending || o._timer)
            state = 'Stabilizing';
        else if (!view.active)
            state = this.counts?.filtered ? 'Privacy restriction' : 'App approval needed';
        else
            state = view.mode === 'titles' ? 'Observing · titles allowed' : 'Observing · app names only';
        const historyState = this.storage || (this.recording() ? 'History paused' : 'History off');
        const ready = !view && o._mode === 'off' && !o._needsReset && o._canStart();
        const hideIdentity = Boolean(overview || o._locked || o._sleeping || o._blank || !running || !view?.active);
        return {state, connected, running, overview, historyState, ...this.counts, ...this.backendHealth,
            startRevision: ready ? this.accessRevision : null,
            hint: hideIdentity ? (overview ? 'Leave Overview to resume observation.' : (o._pauseReason || 'Start fresh from the panel')) :
                this.status(view.mode),
            historyEnabled: this.recording(), saveTitles: this.settings.get_boolean('history-titles')};
    }

    refreshHealth() {
        const child = this.child;
        const session = this.owner._view?.session ?? null;
        if (!child)
            return;
        if (!session || !this.owner._canStart()) {
            this.publish(this.owner._view);
            return;
        }
        this.history({op: 'observation-health', session}, value => {
            if (child !== this.child || session !== this.owner._view?.session)
                return;
            this.backendHealth = value.health ?? {storage: 'Service diagnostics unavailable'};
            this.publish(this.owner._view);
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
        if (['gap','idle','unknown'].includes(activity) && this.returning)
            this.cancelReturn();
        this.history({op: 'pulse', session: owner._view.session, generation: owner._generation,
            event: row.event_id, activity, challenge, stamp: GLib.get_monotonic_time()});
    }

    hideHistory() {
        const hadTicket = Boolean(this.eraseTicket);
        this.historyGeneration++;
        this.storage = '';
        this.eraseTicket = null;
        if (hadTicket)
            this.history({op: 'cancel-forget'}, () => {});
        this.publish(null, false, undefined, {});
    }

    forget() {
        // One-click deletion was removed in 6.6.1. Route to Settings → History confirmation.
        this.openHistory();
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
            Gio.DBusCallFlags.NO_AUTO_START, data.op === 'hybrid' ? (['search','summary','compare'].includes(data.action) ? 106000 : 76000) : data.op === 'confirm' ? 19000 : 4000, null, (bus, result) => {
                if (owner._locked || owner._blank || owner._sleeping || !owner._live ||
                    (generation !== this.historyGeneration && data.op !== 'confirm-forget') ||
                    (!pulse && !deliver && serial !== this.historyCall))
                    return;
                let value;
                try {
                    value = JSON.parse(bus.call_finish(result).deepUnpack()[0]);
                } catch {
                    value = {status: data.op === 'confirm-forget'
                        ? 'I couldn’t confirm whether the deletion finished. Check saved history when the service reconnects.'
                        : data.op === 'hybrid' ? 'Doodle lost the connection. A request may have gone out. Check before retrying.' : 'History unavailable'};
                }
                if (deliver) {
                    deliver(value);
                    return;
                }
                if (pulse) {
                    if (value.health)
                        this.backendHealth = value.health;
                    if (this.storage !== value.status && owner._view) {
                        this.storage = value.status;
                        owner._render();
                    } else if (this.appPage && this.child)
                        this.publish(owner._view);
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
        this.focusHome = !(summary || this.focusQuestion || this.focusAnswers || this.focusNotes || this.focusReminders ||
            this.focusMemory || this.focusGoals || this.focusHistory);
        this.showSummary = summary;
        if (summary)
            this.focusQuestion = true;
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
                if (this.questionOpen)
                    this.closeQuestion();
                this.appPage = false;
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
        if (op === 'hybrid') {
            const phase6Ops = ['policy-status', 'note-list', 'note-save-session', 'note-delete-session',
                'note-save-saved', 'screen', 'general', 'draft', 'retry', 'stop', 'confirm-gen'];
            const allowed = ['adjust', 'undo-adjust', 'abort', 'focus-review', 'confirm', 'exclude',
                'cancel', 'clear-thread', 'summary', 'search', 'demo', 'last', 'mark', 'object',
                'duration', 'compare', ...phase6Ops];
            if (allowed.includes(data?.action) &&
                (data.action === 'cancel' ||
                    session === (this.owner._view?.session ?? null)))
                this.question(data, true);
            return;
        }
        if (op === 'app-page') {
            this.appPage = data?.visible === true;
            this.refreshApps();
            if (this.appPage && session === (this.owner._view?.session ?? null))
                this.refreshHealth();
            return;
        }
        if (op === 'context-all') {
            const o = this.owner;
            if (this.appPage && session === (o._view?.session ?? null) &&
                o._live && data?.revision === this.accessRevision) {
                if (data.enabled === true)
                    this.startContext();
                else if (data.enabled === false && this.permissions.contextAll)
                    this.pause();
            }
            this.publish(o._view);
            return;
        }
        if (op === 'broad') {
            const o = this.owner;
            if (data?.enabled === false && this.broad) {
                this.pause();
            } else if (data?.enabled === true && this.appPage && !this.broad &&
                session === (o._view?.session ?? null) && o._live && o._canStart() &&
                data.revision === this.accessRevision) {
                o._setMode('titles', false, [], true, true);
            } else {
                this.publish(o._view);
            }
            return;
        }
        if (op === 'start-saved') {
            const o = this.owner;
            if (this.appPage && session === null && o._live && !o._view && o._mode === 'off' &&
                !o._needsReset && o._canStart() && data?.revision === this.accessRevision &&
                ['apps', 'titles'].includes(data.mode)) {
                // The panel can contain unsaved grants from an earlier session.
                // A Settings start can only use the scope shown in Settings.
                this.permissions = new Permissions(this.saved(), this.settings.get_boolean('all-apps'));
                o._setMode(data.mode);
            }
            return;
        }
        if (['reminder-stats','quick-start','quick-stop','unmute-work'].includes(op)) {
            const o = this.owner, v = o._view;
            if (session !== (v?.session ?? null))
                return;
            const generation = o._generation;
            const timingRevision = this.timingRevision;
            const show = result => {
                if (timingRevision !== this.timingRevision || generation !== o._generation || session !== (o._view?.session ?? null))
                    return;
                if (result?.mode && result.mode !== this.assistance())
                    return;
                this.setReturnStats(result?.reason ? result : {reason:'unavailable'});
                this.publish(o._view);
            };
            if (!v || v.build !== '6.7.6' || v.mode !== 'titles' ||
                (!this.enabled() && op.startsWith('quick-')))
                return show({reason:!v ? 'paused' : v.build !== '6.7.6' ? 'unavailable' :
                    v.mode !== 'titles' ? 'titles_required' : 'off'});
            if (op === 'unmute-work') {
                if (data?.revision && data.revision === this.reminderStats?.muteRevision)
                    this.history({op:'reminder',action:op,session,generation,revision:data.revision}, show);
                return;
            }
            if (op === 'reminder-stats')
                return this.history({op:'reminder',action:'stats'}, show);
            this.cancelReturn();
            this.history({op:'reminder',action:op,session,generation}, show);
            return;
        }
        if (op === 'observation-health') {
            this.refreshHealth();
            return;
        }
        if (op === 'activities') {
            delete data.automatic;
            if (session === (this.owner._view?.session ?? null))
                this.activity(data);
            return;
        }
        if (op === 'history') {
            if (this.owner._sleeping || this.owner._locked || this.owner._blank || !this.owner._live)
                return;
            if (data.op === 'prepare-forget') {
                this.eraseTicket = null;
                this.history({op: 'prepare-forget', scope: data.scope}, value => {
                    if (value.ticket && this.child && this.owner._live &&
                        !this.owner._locked && !this.owner._blank && !this.owner._sleeping)
                        this.eraseTicket = value.ticket;
                    if (this.child)
                        this.publish(this.owner._view, false, undefined, {erasePrepare: value});
                });
            } else if (data.op === 'confirm-forget') {
                if (!this.eraseTicket || data.ticket !== this.eraseTicket) {
                    this.eraseTicket = null;
                    if (this.child)
                        this.publish(this.owner._view, false, undefined,
                            {status: 'Deletion confirmation required in Settings'});
                    return;
                }
                const ticket = this.eraseTicket;
                this.eraseTicket = null;
                this.owner._answer.text = 'Checking deletion…';
                this.history({op: 'confirm-forget', ticket}, value => {
                    const status = value.status || '';
                    const msg = status === 'Deletion unconfirmed'
                        ? (value.detail || 'I couldn’t confirm whether the deletion finished. Check saved history when the service reconnects.')
                        : (status || 'I couldn’t confirm whether the deletion finished. Check saved history when the service reconnects.');
                    if (status.startsWith('Deletion confirmed') || status.startsWith('Deletion unconfirmed') || !status)
                        this.owner._setMode('off');
                    this.owner._answer.text = msg;
                    this.owner._status.text = msg;
                    if (this.child)
                        this.publish(this.owner._view, false, undefined, {...value, status: msg});
                });
            } else if (data.op === 'cancel-forget') {
                this.eraseTicket = null;
                this.history({op: 'cancel-forget'}, () => {});
            } else if (data.op === 'clear-quarantine') {
                this.history({op: 'clear-quarantine'});
            } else if (data.op === 'forget') {
                // Reject legacy bare confirm:true deletion over the Settings bridge.
                if (this.child)
                    this.publish(this.owner._view, false, undefined,
                        {status: 'Open Settings → History to confirm deletion'});
            } else if (['resume', 'page', 'context', 'status', 'preview', 'confirm'].includes(data.op)) {
                this.history(data);
            }
            return;
        }
        if (op === 'refresh-signals' && session === this.owner._view?.session) {
            this.act('recall', {});
            return;
        }
        if (op === 'list-apps') {
            if (!this.owner._locked && !this.owner._blank && !this.owner._sleeping)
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
    publish(view, present = false, apps = undefined, history = undefined, activities = undefined) {
        const child = this.child;
        if (!child)
            return;
        const result = this.questionOpen ? this.questionResult : null;
        this.next = {view, hybridStatus: this.hybridStatus,
            reminderStats: this.reminderStats ? {...this.reminderStats,choice:undefined} : null,
            shellBuild: '6.7.6',
            observationHealth: this.owner ? this.observationHealth(view) : undefined,
            hybridAnswer: result?.answer ?? null,
            hybridReply: result?.reply ?? null, hybridPending: Boolean(this.questionPending),
            noteDraft: result?.noteDraft, sessionNoteId: result?.sessionNoteId, hybridChoices: result?.choices,
            focusHome: this.focusHome || this.next?.focusHome,
            focusNotes: this.focusNotes || this.next?.focusNotes,
            focusReminders: this.focusReminders || this.next?.focusReminders,
            focusAnswers: this.focusAnswers || this.next?.focusAnswers,
            focusMemory: this.focusMemory || this.next?.focusMemory,
            hybridWhy: result?.answer ? {revision: result.revision, members: result.members,
                undo: result.canUndo, details: result.details, expires: result.expires} : null,
            hybridReview: result?.ticket || result?.refreshReview ? {
                ticket: result.ticket, imageHash: result.imageHash, refreshReview: result.refreshReview, preview: result.preview,
                provider: result.provider, model: result.model, endpoint: result.endpoint,
                direct: !result.demo, confirmAction: result.confirmAction, review: result.review, expires: result.expires, bubble: !this.settingsOnly} : null,
            clearQuestion: this.clearQuestion || this.next?.clearQuestion,
            focusScreen: this.focusScreen || this.next?.focusScreen,
            focusQuestion: this.focusQuestion || this.next?.focusQuestion,
            focusHistory: this.focusHistory || this.next?.focusHistory,
            contextAll: Boolean(view && this.permissions?.contextAll),
            broad: Boolean(view && this.broad), accessRevision:this.accessRevision,
            sessionAll: Boolean(view && this.permissions?.sessionAll),
            activities: activities ?? this.next?.activities,
            focusGoals: this.focusGoals || this.next?.focusGoals, summary: this.showSummary || this.next?.summary, history: history ?? this.next?.history, apps: apps ?? this.next?.apps, present: present || Boolean(this.next?.present)};
        this.focusNotes = this.focusReminders = this.focusHome = this.focusAnswers = this.focusMemory = false;
        this.clearQuestion = this.focusScreen = this.focusQuestion = this.focusHistory = this.showSummary = this.focusGoals = false;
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
        // The service stops its writer whenever saved permissions change.
        // Mirror that boundary even when our own settings callback is muted.
        this.accessRevision++;
        this.owner._pauseReason = 'Saved app access changed';
        this.pause();
        this.writing = true;
        const saved = Object.keys(values).length <= 128 &&
            this.settings.set_value('permissions', new GLib.Variant('a{ss}', values));
        this.writing = false;
        this.hideHistory();
        if (!saved)
            this.owner._answer.text = 'Could not save preferences. Check permissions before restarting.';
    }

    requested() {
        const app = identify(focused(), tracker(), this.permissions.contextAll);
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

    watchesTitle(win, app) {
        if (!this.broad && ceiling(app) !== 'titles')
            return false;
        return this.matches.some(m => m.win === win && m.app_id === app.id && !m.anonymous) ||
            ['titles', 'labels'].includes(this.permissions.effective(app, 'titles'));
    }

    sample(win) {
        const mode = this.owner._mode;
        const grants = this.matches.filter(m => m.win === win);
        if (grants.length) {
            const app = identify(win, tracker(), this.permissions.contextAll);
            if (grants[0].anonymous)
                return app || !unregistered(win, tracker()) || win.minimized || mode !== 'apps' ? null : {
                    app_id: grants[0].app_id, app: 'Unregistered window', title: '', category: 'Other',
                    monitor: Math.max(0, win.get_monitor() + 1),
                    workspace: Math.max(0, (win.get_workspace()?.index() ?? -1) + 1),
                    window_ref: grants[0].window_ref ??= this.windows.ref(win)};
            if (ceiling(app) !== 'titles' || mode !== 'titles' ||
                !grants.some(m => m.app_id === app.id))
                return null;
            const permissions = new Permissions({[app.id]: 'titles'});
            const event = sample(win, tracker(), permissions, mode, true);
            const match = event?.title && grants.find(m => m.title === event.title);
            return match ? {...event, window_ref: match.window_ref} : null;
        }
        if (this.matches.some(m => m.anonymous))
            return null;
        const event = sample(win, tracker(), this.permissions, mode);
        this.sampledApp = event?.app_id ?? identify(win, this.windowTracker ?? tracker(), this.permissions.contextAll)?.id ?? null;
        if (event)
            event.window_ref = this.windows.ref(win);
        return event;
    }

    valid(place, mode) {
        if (!place)
            return true;
        if (this.matches.some(m => m.anonymous && m.app_id === place.app_id && m.window_ref === place.window_ref))
            return mode === 'apps' && !place.title && !place.tab_label && !place.filename && !place.project;
        const matched = ceiling({id: place.app_id, name: place.app, category: place.category}) === 'titles' && mode === 'titles' && this.matches.some(m => m.app_id === place.app_id &&
            m.window_ref === place.window_ref && m.title === place.title);
        const level = matched ? 'titles' :
            this.permissions.effective({id: place.app_id, name: place.app, category: place.category}, mode);
        if (ceiling({id:place.app_id, name:place.app, category:place.category}, this.permissions.contextAll) === 'apps' &&
            (place.tab_ref || place.tab_label || place.filename || place.project))
            return false;
        return level !== 'ignore' && typeof place.app === 'string' && place.app.length <= 100 &&
            filterTitle(place.app) === place.app && filterTitle(place.title) === place.title &&
            (level !== 'apps' || (!place.title && !place.filename && !place.project && !place.tab_ref && !place.tab_label)) &&
            (!place.filename || (typeof place.filename === 'string' && place.title.includes(place.filename))) &&
            (!place.project || (typeof place.project === 'string' && place.title.includes(place.project))) &&
            (place.tab_label === null || (level === 'labels' && typeof place.tab_label === 'string' &&
                filterTitle(place.tab_label) === place.tab_label)) &&
            typeof place.event_id === 'string' && typeof place.window_ref === 'string';
    }

    clear() {
        this.cancelReturn();
        this.setReturnStats(null);
        this.accessRevision++;
        this.counts = {focus: 0, stable: 0, approved: 0, dispatched: 0,
            acknowledged: 0, filtered: 0, recovered: 0};
        this.backendHealth = null;
        this.stopQuestion();
        this.clearQuestion = true;
        this.hybridStatus = 'Ready for local search';
        if (this.trackerSignal)
            this.windowTracker.disconnect(this.trackerSignal);
        if (this.appsTimer)
            GLib.Source.remove(this.appsTimer);
        this.trackerSignal = this.appsTimer = 0;
        this.windowTracker = this.sampledApp = null;
        if (this.choiceSource)
            GLib.Source.remove(this.choiceSource);
        this.choiceSource = 0;
        this.choiceScope = null;
        this.permissions.broad = this.permissions.contextAll = false;
        this.permissions.sessionAll = false;
        for (const timer of [this.suggestionTimer, this.loginTimer])
            if (timer)
                GLib.Source.remove(timer);
        this.suggestionTimer = this.loginTimer = 0;
        this.clearActivities(true);
        if (this.watchId)
            GLib.Source.remove(this.watchId);
        this.watchId = 0;
        this.historyGeneration++;
        this.storage = '';
        this.publish(null, false, {}, {});
        this.matches = [];
        this.requestWindow = null;
        this.windows.clear();
        this.requestId = null;
        this.identity.text = '';
        this.render(null);
    }

    destroy() {
        if (this.quietTimer)
            GLib.Source.remove(this.quietTimer);
        this.quietTimer = 0;
        this.child?.force_exit();
        this.child = this.next = null;
        for (const id of this.settingIds)
            this.settings.disconnect(id);
        this.clear();
    }
}
