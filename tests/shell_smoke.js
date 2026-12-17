// Installed only in the temporary test profile by tests.shell_smoke.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import WhereWasI from './production.js';

async function waitFor(description, ready) {
    for (let attempt = 0; attempt < 50; attempt++) {
        if (ready())
            return;
        await new Promise(resolve => GLib.timeout_add(GLib.PRIORITY_DEFAULT, 100, () => {
            resolve();
            return GLib.SOURCE_REMOVE;
        }));
    }
    throw new Error('Timed out waiting for ' + description);
}

export default class SmokeTest extends WhereWasI {
    enable() {
        super.enable();
        this.runTest().catch(error => {
            console.error('Doodle smoke test', error);
            GLib.file_set_contents(GLib.get_home_dir() + '/failed', 'failed');
        });
    }

    async runTest() {
        await waitFor('paused startup', () => !Main.layoutManager._startingUp && this._canStart());
        Main.overview.hide();
        const pet = this._character;
        await waitFor('visible character', () => pet.stage.mapped && pet.sprites.frame?.content);
        pet.recall();
        await waitFor('paused answer', () => pet.bubble.actor.mapped && pet.bubble.card.body.includes('paused'));
        pet.bubble.buttons.get('close').emit('clicked', 1);

        const id = 'local.doodle.Fixture.desktop';
        const launcher = new Gio.SubprocessLauncher({flags: Gio.SubprocessFlags.NONE});
        launcher.set_cwd(GLib.getenv('DOODLE_TEST_ROOT'));
        const editor = launcher.spawnv(['/usr/bin/python3', '-B', '-m', 'tests.shell_smoke', 'editor']);
        try {
            await waitFor('test editor', () => this._phase.openApps()[id]);
            const window = global.get_window_actors().map(actor => actor.meta_window)
                .find(win => win.get_title() === 'Synthetic document');
            Main.activateWindow(window);
            this._phase.permissions.set(id, 'titles');
            this._setMode('apps');
            await waitFor('app only', () => this._view?.current?.app_id === id && !this._view.current.title);
            this._setMode('titles');
            await waitFor('title', () => this._view?.current?.title === 'Synthetic document');
            pet.recall();
            pet.bubble.buttons.get('more').emit('clicked', 1);
            pet.bubble.buttons.get('mark').emit('clicked', 1);
            await waitFor('mark confirmation', () => this._view?.mark && pet.conversation.page === 'saved');
            this._setMode('off');
            await waitFor('pause', () => this._canStart() && !this._view && !pet.bubble.visible);
            GLib.file_set_contents(GLib.get_home_dir() + '/passed', 'ok');
        } finally {
            editor.force_exit();
        }
    }
}
