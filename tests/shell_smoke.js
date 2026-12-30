// Installed only in the temporary test profile by tests.shell_smoke.
import Clutter from 'gi://Clutter';
import St from 'gi://St';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import WhereWasI from './production.js';

async function waitFor(description, ready, attempts = 50) {
    GLib.file_set_contents(GLib.get_home_dir() + '/stage', description);
    for (let attempt = 0; attempt < attempts; attempt++) {
        if (ready())
            return;
        await new Promise(resolve => GLib.timeout_add(GLib.PRIORITY_DEFAULT, 100, () => {
            resolve();
            return GLib.SOURCE_REMOVE;
        }));
    }
    throw new Error('Timed out waiting for ' + description);
}

async function ensureReadyForInput(mouse, targetWindow = null) {
    if (GLib.getenv('DOODLE_TEST_DISPLAY') !== '1' || !GLib.getenv('DOODLE_TEST_ROOT'))
        throw Error('Expected private test compositor');
    const move = async (x, y) => {
        await waitFor('pointer at interior', () => {
            const [px, py] = global.get_pointer();
            if (Math.abs(px - x) < 1 && Math.abs(py - y) < 1)
                return true;
            mouse.notify_absolute_motion(GLib.get_monotonic_time(), x, y);
            return false;
        });
    };
    await move(640, 400);
    if (Main.overview.visible)
        Main.overview.hide();
    await waitFor('overview hidden and grab clear', () =>
        !Main.overview.visible && !global.stage.get_grab_actor());
    if (targetWindow) {
        targetWindow.activate(global.get_current_time());
        await waitFor('target window focused', () =>
            !Main.overview.visible && !global.stage.get_grab_actor() &&
            global.display.get_focus_window() === targetWindow);
    }
    return move;
}

    async function waitWithDiag(phase, description, ready, attempts = 70) {
        GLib.file_set_contents(GLib.get_home_dir() + '/stage', description);
        for (let attempt = 0; attempt < attempts; attempt++) {
            if (ready())
                return;
            await new Promise(resolve => GLib.timeout_add(GLib.PRIORITY_DEFAULT, 100, () => {
                resolve();
                return GLib.SOURCE_REMOVE;
            }));
        }
        const h = phase?.observationHealth?.(phase.owner?._view) ?? {};
        const focus = global.display.get_focus_window();
        throw new Error(`Timed out waiting for ${description} | overview=${Main.overview.visible} ` +
            `grab=${Boolean(global.stage.get_grab_actor())} focus=${focus?.get_title?.() ?? 'none'} ` +
            `state=${h.state} connected=${h.connected} stable=${h.stable} dispatched=${h.dispatched} ` +
            `accepted=${h.accepted} storage=${h.storage}`);
    }
async function exercisePointer(pet) {
    if (GLib.getenv('DOODLE_TEST_DISPLAY') !== '1' || !GLib.getenv('DOODLE_TEST_ROOT'))
        throw Error('Expected private test compositor');
    const seat = global.backend.get_default_seat?.() ?? Clutter.get_default_backend().get_default_seat();
    const mouse = seat.create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE);
    const move = async (x, y) => {
        await waitFor('pointer at target', () => {
            const [px, py] = global.get_pointer();
            if (Math.abs(px - x) < 1 && Math.abs(py - y) < 1)
                return true;
            mouse.notify_absolute_motion(GLib.get_monotonic_time(), x, y);
            return false;
        });
    };
    const button = state => mouse.notify_button(GLib.get_monotonic_time(), Clutter.BUTTON_PRIMARY, state);
    // The first virtual motion can hit the top-edge barrier and open Activities.
    await move(640, 400);
    Main.overview.hide();
    await waitFor('ready for input', () => pet.stage.mapped && !global.stage.get_grab_actor() && !Main.overview.visible);
    const press = async () => {
        const x = pet.point.x + pet.box.width / 2;
        const y = pet.point.y + pet.box.height / 2;
        await move(x, y);
        await waitFor('character under pointer', () =>
            global.stage.get_actor_at_pos(Clutter.PickMode.REACTIVE, x, y) === pet.input.hit);
        button(Clutter.ButtonState.PRESSED);
        await waitFor('character press', () => pet.held);
        if (global.stage.get_grab_actor())
            throw Error('Character captured the entire stage');
    };
    // Swallow one release at the Doodle handler, after Clutter processed it.
    // Another actor must still get input before Doodle's own idle timeout.
    const probe = new St.Widget({x: 120, y: 100, width: 100, height: 100,
        reactive: true, can_focus: true});
    let clicked = false, typed = false, dropped = false;
    probe.connect('button-press-event', () => {
        clicked = true;
        probe.grab_key_focus();
        return Clutter.EVENT_STOP;
    });
    probe.connect('key-press-event', (_widget, event) => {
        typed = event.get_key_symbol() === Clutter.KEY_x;
        return Clutter.EVENT_STOP;
    });
    Main.layoutManager.addChrome(probe);
    const release = pet.input._release;
    try {
        await press();
        pet.input._release = () => {
            dropped = true;
            return Clutter.EVENT_STOP;
        };
        button(Clutter.ButtonState.RELEASED);
        await waitFor('lost release simulation', () => dropped);
        await move(170, 150);
        button(Clutter.ButtonState.PRESSED);
        button(Clutter.ButtonState.RELEASED);
        await waitFor('independent click', () => clicked);
        const keyboard = seat.create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE);
        keyboard.notify_keyval(GLib.get_monotonic_time(), Clutter.KEY_x, Clutter.KeyState.PRESSED);
        keyboard.notify_keyval(GLib.get_monotonic_time(), Clutter.KEY_x, Clutter.KeyState.RELEASED);
        await waitFor('independent typing', () => typed);
        if (!pet.held || global.stage.get_grab_actor())
            throw Error('Expected independent input during a stranded gesture');
        await waitFor('automatic gesture cleanup', () => !pet.held, 70);
    } finally {
        pet.input._release = release;
        Main.layoutManager.removeChrome(probe);
        probe.destroy();
    }
    try {
        await press();
        await move(350, 300);
        await waitFor('drag outside initial bounds', () => pet.point.x < 400 && pet.point.y < 350);
        const pauseUntil = GLib.get_monotonic_time() + 5500000;
        await waitFor('pause during drag', () => GLib.get_monotonic_time() >= pauseUntil, 70);
        await move(490, 400);
        await waitFor('continued drag', () => pet.held && pet.point.x > 400);
        button(Clutter.ButtonState.RELEASED);
        await waitFor('drag release', () => !pet.held && !global.stage.get_grab_actor());
        if (pet.bubble.visible)
            throw Error('Unexpected click after drag');
        await press();
    } finally {
        button(Clutter.ButtonState.RELEASED);
    }
}

export default class SmokeTest extends WhereWasI {
    enable() {
        super.enable();
        this.runTest().catch(error => {
            console.error('Doodle smoke test', error);
            GLib.file_set_contents(GLib.get_home_dir() + '/failed', 'failed');
        });
    }

    async capture(labels) {
        // Only the staged extension inside our disposable Wayland compositor.
        const root = GLib.get_home_dir();
        const settings = this._phase.settings;
        const id = 'local.doodle.Fixture.desktop';
        settings.set_value('permissions', new GLib.Variant('a{ss}', {[id]: 'titles'}));
        settings.set_boolean('history-titles', true);
        settings.set_boolean('history', true);
        Gio.Settings.sync();
        const delay = ms => new Promise(resolve => GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => {
            resolve();
            return GLib.SOURCE_REMOVE;
        }));
        const seat = global.backend.get_default_seat?.() ?? Clutter.get_default_backend().get_default_seat();
        const mouse = seat.create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE);
        const launcher = new Gio.SubprocessLauncher({flags: Gio.SubprocessFlags.NONE});
        launcher.set_cwd(GLib.getenv('DOODLE_TEST_ROOT'));
        const editor = launcher.spawnv(['/usr/bin/python3', '-B', '-m', 'tests.shell_smoke', 'editor']);
        try {
            await waitFor('capture editor', () => this._phase.openApps()[id]);
            const find = label => global.get_window_actors().map(a => a.meta_window)
                .find(w => w.get_title() === label);
            const switching = labels.length === 2;
            if (switching)
                await waitFor('both documents', () => labels.every(name => find(name)?.get_compositor_private()?.mapped));
            else
                await waitFor('single document', () => find('Synthetic document')?.get_compositor_private()?.mapped);
            await ensureReadyForInput(mouse, switching ? find(labels[0]) : find('Synthetic document'));
            // O01 negative check (guarded): verify Overview blocks title observation on the first run.
            if (!switching) {
                Main.overview.show();
                await waitFor('overview shown', () => Main.overview.visible);
                const beforeDispatched = this._phase.counts.dispatched;
                GLib.file_set_contents(root + '/fixture-title', 'OVERVIEW_BLOCKED_CANARY');
                await delay(900);
                const healthInOverview = this._phase.observationHealth(this._view);
                if (this._phase.counts.dispatched !== beforeDispatched || !healthInOverview.overview ||
                    this._view?.current?.title === 'OVERVIEW_BLOCKED_CANARY')
                    throw Error('Overview did not suppress title observation');
                GLib.file_set_contents(root + '/fixture-title', 'Synthetic document');
                await ensureReadyForInput(mouse, find('Synthetic document'));
                if (this._view?.current?.title === 'OVERVIEW_BLOCKED_CANARY')
                    throw Error('Overview canary leaked after leaving Overview');
            }
            for (const [index, label] of labels.entries()) {
                const move = await ensureReadyForInput(mouse, switching ? find(label) : find('Synthetic document'));
                // Simulate active user presence on each visit so Mutter's 60 s idle timer
                // does not classify active multi-minute reading as idle.
                await move(640 + (index % 2 ? 10 : -10), 400);
                if (switching) {
                    const target = find(label);
                    await waitWithDiag(this._phase, 'fixture focus ' + index,
                        () => global.display.get_focus_window() === target);
                } else
                    GLib.file_set_contents(root + '/fixture-title', label);
                if (!index) {
                    this._phase.appPage = true;
                    const revision = this._phase.observationHealth(null).startRevision;
                    this._phase.command({op:'start-saved', data:{revision, mode:'titles'}, session:null});
                    this._phase.appPage = false;
                }
                await waitWithDiag(this._phase, 'approved title ' + index,
                    () => this._view?.current?.title === label, 80);
                await delay(4400);
            }
            const result = await new Promise(resolve => this._phase.history(
                {op: 'observation-health', session: this._view.session}, resolve));
            GLib.file_set_contents(root + '/health.json', JSON.stringify(result.health));
            this._keep.activate(null);
            await waitFor('pause', () => this._canStart() && !this._view);
            GLib.file_set_contents(root + '/passed', 'ok');
        } finally {
            editor.force_exit();
        }
    }

    async runTest() {
        await waitFor('paused startup', () => !Main.layoutManager._startingUp && this._canStart());
        Main.overview.hide();
        const pet = this._character;
        await waitFor('visible character', () => pet.stage.mapped && pet.sprites.frame?.content);
        const manifest = GLib.get_home_dir() + '/capture.json';
        if (GLib.file_test(manifest, GLib.FileTest.EXISTS)) {
            const labels = JSON.parse(new TextDecoder().decode(GLib.file_get_contents(manifest)[1]));
            return this.capture(labels);
        }
        await exercisePointer(pet);
        await waitFor('paused answer', () => pet.bubble.actor.mapped && pet.bubble.card.privacy === 'Paused' &&
            /Hi, I’m Doodle|paused/i.test(pet.bubble.card.body));
        const snapshots = [];
        const calls = () => {
            const path = GLib.get_home_dir() + '/fixture-calls';
            return GLib.file_test(path, GLib.FileTest.EXISTS) ?
                new TextDecoder().decode(GLib.file_get_contents(path)[1]).trim().split('\n').map(line => JSON.parse(line)[0]) : [];
        };
        const approved = [];
        const send = key => {
            const review = this._phase.questionResult;
            if (calls().length !== approved.length || review.provider !== 'ollama' ||
                review.model !== 'fixture:1b' || review.preview !== pet.bubble.card.preview)
                throw Error('Unexpected dispatch before review');
            approved.push(review.preview);
            pet.bubble.buttons.get(key).emit('clicked',1);
        };
        const invalidRetry = async key => {
            const result = this._phase.questionResult;
            pet.bubble.buttons.get('retry-question').emit('clicked',1);
            await waitFor('new preview', () => pet.bubble.buttons?.has(key));
            const next = this._phase.questionResult;
            if (next.turnId !== result.turnId || next.attemptId === result.attemptId ||
                next.preview !== approved.at(-1))
                throw Error('Retry changed the original question or scope');
            send(key);
            await waitFor('unverified attempt', () => this._phase.questionResult?.reply?.state === 'failed');
            if (!pet.bubble.card.body.includes('Earlier answer') || /booking|submitted/.test(pet.bubble.card.body) ||
                JSON.stringify(calls()) !== JSON.stringify(approved) ||
                this._phase.settings.get_string('hybrid-reasoning') !== 'ollama')
                throw Error('Attempt, disclosure or retained answer mismatch');
        };
        const record = expected => {
            const result = this._phase.questionResult;
            if (JSON.stringify(calls()) !== JSON.stringify(approved) ||
                result.reply.provenance.requested_writer !== 'ollama' ||
                result.reply.provenance.actual_writer !== 'ollama' ||
                pet.bubble.label.text.split(expected).length !== 2 ||
                !pet.bubble.card.meta.includes('fixture:1b'))
                throw Error('A validated answer or source was lost');
            snapshots.push({hybridReply: result.reply, expected});
        };
        pet.conversation.submitQuestion('Ask the venue whether tables are included.');
        await waitFor('paused note offer', () => pet.bubble.buttons?.has('save-session-note'));
        pet.bubble.buttons.get('save-session-note').emit('clicked', 1);
        await waitFor('paused note saved', () => this._phase.questionResult?.ok);
        pet.conversation.submitQuestion('Show my notes');
        await waitFor('paused note recall', () => pet.bubble.card?.body?.includes('tables'));
        this._phase.settings.set_string('hybrid-reasoning', 'ollama');
        Gio.Settings.sync();
        await new Promise(resolve => GLib.timeout_add(GLib.PRIORITY_DEFAULT,200,() => {
            resolve();
            return GLib.SOURCE_REMOVE;
        }));
        pet.conversation.openAsk(true);
        const start = GLib.get_monotonic_time();
        pet.conversation.submitQuestion('What is a terrarium?');
        if (!pet.bubble.card.pending)
            throw Error('Missing pending state');
        GLib.file_set_contents(GLib.get_home_dir() + '/ack', String((GLib.get_monotonic_time()-start)/1000));
        await waitFor('general preview', () => pet.bubble.buttons?.has('send-gen'));
        if (pet.bubble.card.preview.includes('tables'))
            throw Error('Independent question included a note');
        send('send-gen');
        await waitFor('general answer', () => pet.bubble.buttons?.has('retry-question'));
        record('miniature garden');
        await invalidRetry('send-gen');
        const turn = this._phase.questionResult.turnId;
        pet.bubble.buttons.get('retry-question').emit('clicked',1);
        await waitFor('retry preview', () => pet.bubble.buttons?.has('send-gen'));
        if (this._phase.questionResult.turnId !== turn)
            throw Error('Retry lost turn');
        pet.bubble.buttons.get('stop-question').emit('clicked',1);
        await waitFor('review cancelled', () => this._phase.questionResult?.reply?.state === 'stopped' && pet.bubble.card?.body?.includes('Earlier answer'));
        pet.bubble.buttons.get('cancel').emit('clicked',1);
        this._phase.settings.set_string('hybrid-reasoning', 'off');
        Gio.Settings.sync();
        this._phase.showActivities('checkin');
        await waitFor('manual check-in', () => pet.conversation.page === 'checkin');
        pet.bubble.buttons.get('skip').emit('clicked', 1);
        if (this._view || this._mode !== 'off')
            throw Error('Unexpected observation');
        const activity = async data => {
            let reply;
            this._phase.activity(data, value => { reply = value; });
            await waitFor('activity ' + data.action, () => reply);
            return reply;
        };
        const empty = await activity({action: 'list'});
        await activity({action: 'create', revision: empty.revision, name: 'Synthetic offline goal'});
        this._phase.showActivities('activity');
        await waitFor('confirmed goal', () => pet.bubble.card?.intro === 'Synthetic offline goal');
        pet.bubble.buttons.get('close').emit('clicked', 1);
        const id = 'local.doodle.Fixture.desktop';
        this._phase.monitorAll.activate(null);
        await waitFor('all apps session', () => this._view?.mode === 'titles' && this._phase.trackerSignal);
        const launcher = new Gio.SubprocessLauncher({flags: Gio.SubprocessFlags.NONE});
        launcher.set_cwd(GLib.getenv('DOODLE_TEST_ROOT'));
        const editor = launcher.spawnv(['/usr/bin/python3', '-B', '-m', 'tests.shell_smoke', 'editor']);
        try {
            await waitFor('test editor', () => this._phase.openApps()[id]);
            const window = global.get_window_actors().map(actor => actor.meta_window)
                .find(win => win.get_title() === 'Synthetic document');
            Main.activateWindow(window);
            await waitFor('newly launched app', () => this._view?.current?.app_id === id &&
                this._view.current.title === 'Synthetic document');
            if (this._phase.settings.get_boolean('all-apps'))
                throw Error('One-click mode changed the saved scope');
            this._setMode('off');
            await waitFor('session scope cleared', () => this._canStart() && !this._view &&
                !this._phase.permissions.all && !this._phase.trackerSignal);
            this._phase.contextItem.activate(null);
            await waitFor('live cross-app title', () => this._phase.permissions.contextAll &&
                this._view?.current?.title === 'Synthetic document');
            this._phase.askDoodle();
            await waitFor('cross-app composer', () => pet.bubble.composerSlot.visible && pet.bubble.entry?.mapped);
            pet.bubble.entry.set_text('What is my current context?');
            pet.bubble.entry.clutter_text.emit('activate');
            await waitFor('cross-app bubble answer', () => pet.bubble.card?.page === 'question' &&
                pet.bubble.card?.body?.includes('Synthetic document'));
            if (calls().length !== approved.length)
                throw Error('Local context sent a request');
            pet.bubble.buttons.get('close').emit('clicked', 1);
            this._setMode('off');
            await waitFor('cross-app scope cleared', () => this._canStart() && !this._view &&
                !this._phase.permissions.contextAll && !this._phase.permissions.all);
            this._phase.permissions.set(id, 'titles');
            this._setMode('apps');
            await waitFor('app only', () => this._view?.current?.app_id === id && !this._view.current.title);
            this._setMode('titles');
            await waitFor('title', () => this._view?.current?.title === 'Synthetic document');
            this._phase.askDoodle();
            await waitFor('inline St.Entry composer', () => pet.bubble.composerSlot.visible && pet.bubble.entry?.mapped);
            pet.bubble.entry.set_text('Synthetic');
            pet.bubble.entry.clutter_text.emit('activate');
            await waitFor('offline question', () => pet.bubble.card?.page === 'question' &&
                pet.bubble.card?.body?.includes('Synthetic document'));
            pet.bubble.buttons.get('why-question').emit('clicked', 1);
            if (!pet.bubble.card.body.includes('Synthetic document'))
                throw Error('Missing question evidence');
            const adjust = pet.bubble.buttons.get('adjust-0');
            if (!adjust?.can_focus || !adjust.accessible_name.includes('Exclude Synthetic document'))
                throw Error('Missing local membership action');
            adjust.emit('clicked', 1);
            await waitFor('local exclusion', () => pet.bubble.buttons?.has('why-question'));
            pet.bubble.buttons.get('why-question').emit('clicked', 1);
            if (!pet.bubble.buttons.get('adjust-0')?.accessible_name.includes('Include Synthetic document'))
                throw Error('Missing undo for local exclusion');
            pet.bubble.buttons.get('undo-adjust').emit('clicked', 1);
            await waitFor('local undo', () => pet.bubble.card?.body?.includes('Synthetic document'));
            pet.bubble.buttons.get('why-question').emit('clicked', 1);
            pet.bubble.buttons.get('details-question').emit('clicked', 1);
            if (!pet.bubble.card.body.includes('Keyword search'))
                throw Error('Missing question details');
            pet.bubble.buttons.get('cancel').emit('clicked', 1);
            if (this._phase.questionOpen || this._phase.questionSignal)
                throw Error('Question remained active');
            const pathTitle = 'Postcard.txt (~/Canary Folder) - Doodle Fixture';
            GLib.file_set_contents(GLib.get_home_dir() + '/fixture-title', pathTitle);
            await waitFor('masked editor folder', () =>
                this._view?.current?.title === 'Postcard.txt [link] - Doodle Fixture');
            this._phase.question({action: 'search', question: 'Postcard', englishVersion: 1});
            await waitFor('local filename in Ask Doodle', () => pet.bubble.card?.page === 'question' &&
                pet.bubble.card.body?.includes('Postcard'));
            if (/\[link\]|Canary Folder/.test(pet.bubble.card.body))
                throw Error('Unexpected folder data in local search');
            pet.bubble.buttons.get('why-question').emit('clicked', 1);
            pet.bubble.buttons.get('details-question').emit('clicked', 1);
            pet.bubble.buttons.get('cancel').emit('clicked', 1);
            for (const title of ['Rainwater design handbook', 'Rainwater collection tank sizes']) {
                GLib.file_set_contents(GLib.get_home_dir() + '/fixture-title', title);
                await waitFor('fixture title', () => this._view?.current?.title === title);
            }
            this._phase.settings.set_string('hybrid-reasoning', 'ollama');
            Gio.Settings.sync();
            await new Promise(resolve => GLib.timeout_add(GLib.PRIORITY_DEFAULT, 200, () => {
                resolve();
                return GLib.SOURCE_REMOVE;
            }));
            pet.recall();
            pet.bubble.buttons.get('more').emit('clicked', 1);
            pet.bubble.buttons.get('ai').emit('clicked', 1);
            await waitFor('direct review', () => pet.bubble.buttons?.has('send-question'));
            const ticket = this._phase.questionResult.ticket;
            if (!ticket || this._view.build !== '6.7.6' ||
                global.stage.get_key_focus() === pet.bubble.buttons.get('send-question'))
                throw Error('Review must require a separate send');
            const seat = global.backend.get_default_seat?.() ?? Clutter.get_default_backend().get_default_seat();
            const keyboard = seat.create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE);
            if (!pet.bubble.card.preview.includes('Rainwater design handbook'))
                throw Error('Summary did not review real observations');
            if (/Postcard|Canary Folder|\[link\]/.test(pet.bubble.card.preview))
                throw Error('Local-only evidence reached a provider preview');
            const continuity = GLib.file_test(GLib.get_home_dir() + '/continuity-test', GLib.FileTest.EXISTS);
            if (continuity) {
                const preview = pet.bubble.card.preview;
                GLib.file_set_contents(GLib.get_home_dir() + '/second-window', '1');
                const second = () => global.get_window_actors().find(a =>
                    a.meta_window.get_title() === 'Second window')?.meta_window;
                await waitFor('second test window', second);
                Main.activateWindow(second());
                await waitFor('review retained across focus', () => this._view?.current?.title === 'Second window'
                    && this._phase.questionResult?.refreshReview);
                if (pet.bubble.card.preview !== preview || pet.bubble.buttons.has('send-question'))
                    throw Error('Stale approval or changed preview');
                this._phase.question({action:'confirm', ticket});
                pet.bubble.buttons.get('retry-question').emit('clicked', 1);
                await waitFor('refreshed approval', () => pet.bubble.buttons?.has('send-question'));
                if (this._phase.questionResult.ticket === ticket || pet.bubble.card.preview !== preview)
                    throw Error('Approval was reused or evidence drifted');
            }
            send('send-question');
            const prose = 'The titles suggest a likely interest in collecting rainwater.';
            await waitFor('reviewed model prose', () => pet.bubble.label?.text.includes(prose));
            record(prose);
            if (continuity) {
                const started = GLib.get_monotonic_time();
                const attempt = this._phase.questionResult.attemptId;
                // Return to a different document so the duration test still has two matching visits.
                GLib.file_set_contents(GLib.get_home_dir() + '/fixture-title', 'Community calendar');
                await waitFor('background fixture renamed', () => window.get_title() === 'Community calendar');
                Main.activateWindow(window);
                await waitFor('answer after focus switch', () =>
                    this._view?.current?.title === 'Community calendar');
                await waitFor('answer visible past approval timeout', () => {
                    if (!pet.bubble.visible || !pet.bubble.label?.text.includes(prose) ||
                        this._phase.questionResult?.attemptId !== attempt || !pet.bubble.buttons?.has('retry-question'))
                        throw Error('Lost answer or Retry after ' + (GLib.get_monotonic_time() - started)/1000000 + ' s');
                    return GLib.get_monotonic_time() - started >= 100000000;
                }, 1200);
                GLib.file_set_contents(GLib.get_home_dir() + '/continuity-ms',
                    String(Math.floor((GLib.get_monotonic_time() - started) / 1000)));
                // The 100 s wait crosses Mutter's idle threshold. Resume with
                // real compositor input before testing Retry and the live mark.
                const pointer = seat.create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE);
                const move = await ensureReadyForInput(pointer, window);
                await move(651, 401);
                await waitFor('active after reading', () => !this._idle && !this._pending &&
                    this._view?.active && this._view.current?.title === 'Community calendar');
            }
            if (/Local evidence|local-bge/i.test(pet.bubble.label.text))
                throw Error('Internal label leaked onto main answer card');
            pet.bubble.buttons.get('why-question').emit('clicked', 1);
            if (!pet.bubble.label.text.includes('Rainwater collection tank sizes'))
                throw Error('Missing support');
            pet.bubble.buttons.get('answer-question').emit('clicked',1);
            await invalidRetry('send-question');
            pet.bubble.buttons.get('cancel').emit('clicked', 1);
            this._phase.question({action:'search', question:'How long on rainwater?'});
            await waitFor('typed duration review', () => pet.bubble.buttons?.has('send-question'));
            const seconds = this._phase.questionResult.measurement.seconds;
            send('send-question');
            await waitFor('duration explanation', () => !this._phase.questionPending && !this._phase.questionResult?.ticket);
            if (!pet.bubble.label?.text.includes(prose))
                throw Error('Duration failed ' + this._phase.questionResult?.status + JSON.stringify(JSON.parse(approved.at(-1)).messages[1]));
            record(prose);
            if (seconds !== this._phase.questionResult.measurement.seconds)
                throw Error('Model changed duration');
            await invalidRetry('send-question');
            GLib.file_set_contents(GLib.get_home_dir() + '/verified-replies.json', JSON.stringify(snapshots));
            pet.bubble.buttons.get('cancel').emit('clicked',1);
            pet.recall();
            pet.bubble.buttons.get('more').emit('clicked', 1);
            pet.bubble.buttons.get('mark').emit('clicked', 1);
            await waitFor('mark confirmation', () => this._view?.mark && pet.conversation.page === 'saved');
            this._setMode('off');
            await waitFor('pause', () => this._canStart() && !this._view && !pet.bubble.visible);
            const settings = this._phase.settings;
            if (settings.get_string('return-assistance') !== 'off')
                throw Error('Unexpected return opt-in');
            this._phase.appPage = true;
            this._phase.permissions.set(id,'titles');
            settings.set_string('return-assistance','evaluate');
            Gio.Settings.sync();
            this._phase.command({op:'broad',session:null,
                data:{enabled:true,revision:this._phase.accessRevision}});
            await waitFor('broad window', () => this._phase.broad &&
                this._phase.reminderStats?.identity === 'window_ready');
            this._phase.command({op:'quick-start', data:{}, session:this._view.session});
            await waitFor('window capability', () => this._face.text.includes('Window ready'));
            this._workAction('mark',this._view.current.event_id);
            await waitFor('window mark', () => this._phase.reminderStats?.anchor);
            if (!continuity)
                GLib.file_set_contents(GLib.get_home_dir() + '/second-window','1');
            await waitFor('second window', () => global.get_window_actors().some(a =>
                a.meta_window.get_title() === 'Second window'));
            Main.activateWindow(global.get_window_actors().find(a =>
                a.meta_window.get_title() === 'Second window').meta_window);
            await waitFor('window away', () => this._face.text.includes('Return now'), 200);
            Main.activateWindow(window);
            await waitFor('window return', () => this._face.text.includes('Passed'), 70);
            if (pet.dot.visible)
                throw Error('Unexpected dot during evaluation');
            this._phase.command({op:'broad',session:this._view.session,data:{enabled:false}});
            await waitFor('broad stopped', () => this._canStart() && !this._view &&
                !this._phase.broad && !this._phase.permissions.sessionAll);
            this._phase.appPage = false;
            const awayCheck = GLib.file_test(GLib.get_home_dir() + '/away-test', GLib.FileTest.EXISTS);
            if (settings.get_string('away-assistance') !== 'off')
                throw Error('Unexpected check-in opt-in');
            if (awayCheck)
                settings.set_string('away-assistance','cue');
            settings.set_string('return-assistance','cue');
            Gio.Settings.sync();
            const fixture = name => GLib.file_set_contents(GLib.get_home_dir() + '/fixture-title', name);
            fixture('Community poster');
            await waitFor('fixture ready', () => window.get_title() === 'Community poster');
            this._phase.permissions.set(id,'labels');
            this._setMode('titles');
            await waitFor('strong anchor', () => this._view?.current?.tab_label === 'Community poster');
            this._phase.command({op:'quick-start', data:{}, session:this._view.session});
            await waitFor('quick timing', () => this._phase.reminderStats?.quick);
            await waitFor('verified tab', () => this._face.text.includes('Tab ready'));
            this._workAction('mark',this._view.current.event_id);
            await waitFor('anchor marked', () => this._view?.mark);
            fixture('Away item');
            await waitFor('away tab', () => this._view?.current?.tab_label === 'Away item');
            if (awayCheck) {
                this._button.menu.open();
                await waitFor('visit action', () => this._phase.relationshipItems.get('separate').visible);
                this._phase.relationshipItems.get('separate').activate(null);
                await waitFor('confirmed separation', () => this._phase.returning?.away);
                await waitFor('automatic away check-in', () => pet.dot.mapped, 200);
                if (this._view.current.tab_label !== 'Away item')
                    throw Error('Unexpected return');
            } else {
                await waitFor('away progress', () => this._face.text.includes('Return now'), 190);
                fixture('Community poster');
                await waitFor('returned tab', () => this._view?.current?.tab_label === 'Community poster');
            }
            await waitFor('passive return dot', () => pet.dot.mapped, 80);
            if (pet.bubble.visible || global.display.get_focus_window() !== window)
                throw Error('Return cue interrupted work');
            this._phase.returnItem.activate(null);
            await waitFor('local offer', () => pet.bubble.buttons?.has('review'));
            if (awayCheck && !['working','break','dismiss','disable'].every(k => pet.bubble.buttons.has(k)))
                throw Error('Incomplete away actions');
            const reminderReview = pet.bubble.buttons.get('review');
            reminderReview.grab_key_focus();
            await waitFor('reminder keyboard focus', () => global.stage.get_key_focus() === reminderReview);
            for (const key of [Clutter.KeyState.PRESSED, Clutter.KeyState.RELEASED])
                keyboard.notify_keyval(GLib.get_monotonic_time(), Clutter.KEY_Return, key);
            await waitFor('local evidence', () => pet.bubble.card?.intro === 'You marked Community poster.');
            pet.bubble.buttons.get('why').emit('clicked', 1);
            await waitFor('quick explanation', () => pet.bubble.card?.meta?.includes('15 active seconds'));
            if (!awayCheck) {
                pet.bubble.buttons.get('ask-about-reminder').emit('clicked',1);
                await waitFor('anchored composer', () => pet.bubble.entry?.mapped && pet.conversation.reminderRef);
                pet.conversation.submitQuestion('What should I pick up next?');
                await waitFor('anchored result', () => !this._phase.questionPending && this._phase.questionResult?.answer);
                if (!JSON.stringify(this._phase.questionResult.facts).includes('Community poster') ||
                    JSON.stringify(this._phase.questionResult.facts).includes('Away item'))
                    throw Error('Reminder ask lost the reviewed activity');
                if (this._phase.questionResult.ticket) {
                    await waitFor('bound review', () => pet.bubble.buttons?.has('stop-question'));
                    if (pet.bubble.card.preview.includes('Away item') || !pet.bubble.card.preview.includes('Community poster'))
                        throw Error('Reminder preview changed subject');
                    pet.bubble.buttons.get('stop-question').emit('clicked',1);
                    await waitFor('cancelled anchored review', () => this._phase.questionResult?.reply?.state === 'stopped');
                }
                if (calls().length !== approved.length)
                    throw Error('Unexpected generation from a reminder');
                pet.bubble.buttons.get('cancel').emit('clicked',1);
            }
            if (awayCheck) {
                fixture('Community poster');
                await waitFor('returned without duplicate', () => this._view?.current?.tab_label === 'Community poster'
                    && !pet.dot.visible && !this._phase.returning && !pet.bubble.visible);
                settings.set_string('away-assistance','off');
            }
            settings.set_string('return-assistance','off');
            await waitFor('cancelled review', () => !pet.dot.visible && !pet.bubble.visible);
            this._setMode('off');
            await waitFor('final pause', () => this._canStart() && !this._view);
            GLib.file_set_contents(GLib.get_home_dir() + '/passed', 'ok');
        } finally {
            editor.force_exit();
        }
    }
}
