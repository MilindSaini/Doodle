import fs from 'node:fs';
import assert from 'node:assert/strict';
const api = await import('data:text/javascript;base64,' +
    fs.readFileSync('gnome/observer.js').toString('base64'));
const tracker = {get_window_app: w => w.app};
const windowFor = (id, entryId = id) => ({
    app: {get_id: () => id, get_app_info: () => ({
        get_id: () => entryId, get_display_name: () => 'Éditeur',
        get_categories: () => 'Utility;TextEditor;', get_generic_name: () => 'Texte',
    })},
    get_title() { throw Error('unexpected read'); },
});
for (const id of ['firefox_firefox.desktop', 'org.mozilla.firefox.desktop', 'New.desktop']) {
    assert.deepEqual(api.identify(windowFor(id), tracker),
        {id, name: 'Éditeur', category: 'TextEditor', generic: 'Texte'});
}
for (const w of [null, windowFor('window:1'), windowFor('foo.desktop', 'bar.desktop'),
    windowFor('/foo.desktop'), {app: {get_id: () => 'foo.desktop'}}])
    assert.equal(api.identify(w, tracker), null);
console.log('PASS  Focused desktop entry verification and localized category hints');
const policy = new api.Permissions();
const id = 'firefox.desktop', w = windowFor(id);
w.get_monitor = () => 0;
w.get_workspace = () => null;
let reads = 0;
w.get_title = () => { reads++; return 'Private canary'; };
w.get_pid = () => { throw Error('unexpected correlation'); };
const take = (mode = 'titles', win = w) => api.sample(win, tracker, policy, mode);
assert.equal(take(), null);
assert(policy.set(id, 'apps'));
assert.equal(take().title, '');
policy.set(id, 'labels');
assert.equal(take('apps').title, '');
assert.equal(take('off'), null);
assert.equal(take('titles', windowFor('org.mozilla.firefox.desktop')), null);
assert.equal(reads, 0);
w.get_title = () => 'Private browsing canary';
assert.equal(take(), null);
for (const prefix of ['nvapi-', 'sk-or-v1-']) {
    w.get_title = () => 'Example ' + prefix + 'x'.repeat(24);
    assert.equal(take(), null);
}
assert.equal(api.filterTitle('x'.repeat(119) + ' tail'), 'x'.repeat(119));
assert.equal(api.filterTitle('task-authentication-tests'), 'task-authentication-tests');
assert.equal(api.filterTitle('Hello\ue000World'), 'Hello World');
w.get_title = () => 'Doc https://example.org/q?key=test /home/test';
assert.equal(take().title, 'Doc [link] [link]');
policy.set(id, 'titles');
assert.equal(take().pid, undefined);
policy.set(id, 'ignore');
assert.deepEqual(policy.snapshot(), {[id]: 'ignore'});
assert.equal(new api.Permissions(policy.snapshot(), true).effective({id}, 'titles'), 'ignore');
assert.equal(new api.Permissions({}, true).effective({id}, 'apps'), 'apps');
console.log('PASS  Default deny, exact permissions, app-only spies and private gaps');
let serial = 0;
const windows = new api.Windows(() => 'uuid-' + ++serial);
function windowWith(sequence) {
    return {title: 'Identical', get_stable_sequence: () => sequence,
        connect(name, fn) { this.destroy = fn; return 1; },
        disconnect() { this.destroy = null; }};
}
const first = windowWith(23), second = windowWith(26);
const a = windows.ref(first);
assert.notEqual(windows.ref(second), a);
first.workspace = 4;
assert.equal(windows.ref(first), a);
first.destroy();
assert.notEqual(windows.ref(windowWith(23)), a);
const fallback = windowWith(undefined);
const b = windows.ref(fallback);
assert.equal(windows.ref(fallback), b);
windows.clear();
assert(!second.destroy);
assert.notEqual(windows.ref(fallback), b);
console.log('PASS  Duplicate titles, stable sequence, movement, destruction and session isolation');
const terminal = windowFor(id);
const info = terminal.app.get_app_info();
terminal.app.get_app_info = () => ({...info, get_categories: () => 'TextEditor;TerminalEmulator;'});
terminal.get_monitor = () => 1;
terminal.get_workspace = () => null;
policy.set(id, 'labels');
assert.equal(take('titles', terminal).title, '');
const many = new api.Permissions();
for (let i = 0; i < 128; i++)
    assert(many.set('sample' + i + '.desktop', 'apps'));
assert(!many.set('extra.desktop', 'apps'));
assert.equal(new api.Permissions(many.snapshot()).entries.size, 128);
console.log('PASS  Terminal title guard, bounded grants and saved preference reload');
