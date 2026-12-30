import fs from 'node:fs';
import assert from 'node:assert/strict';
const api = await import('data:text/javascript;base64,' +
    fs.readFileSync('gnome/observer.js').toString('base64'));
const tracker = {get_window_app: w => w.app};
const windowFor = (id, entryId = id) => ({
    app: {get_id: () => id, get_app_info: () => ({
        get_id: () => entryId, get_display_name: () => 'Éditeur',
        get_executable: () => 'fixture', get_categories: () => 'Utility;TextEditor;', get_generic_name: () => 'Texte',
    })},
    get_title() { throw Error('unexpected read'); },
});
for (const id of ['firefox_firefox.desktop', 'org.mozilla.firefox.desktop', 'New.desktop']) {
    assert.deepEqual(api.identify(windowFor(id), tracker),
        {id, name: 'Éditeur', category: id === 'New.desktop' ? 'TextEditor' : 'WebBrowser', generic: 'Texte'});
}
for (const w of [null, windowFor('window:1'), windowFor('foo.desktop', 'bar.desktop'),
    windowFor('/foo.desktop'), {app: {get_id: () => 'foo.desktop'}}])
    assert.equal(api.identify(w, tracker), null);
console.log('PASS  Focused desktop entry verification and localized category hints');
const policy = new api.Permissions();
const id = 'viewer.desktop', w = windowFor(id);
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
w.get_title = () => 'River postcard.txt (~/Sample Folder) - Éditeur';
assert.equal(take().title, 'River postcard.txt [link] - Éditeur');
assert.equal(take().pid, undefined);
assert.equal(api.filterTitle('River postcard.txt (~/Private browsing) - Éditeur'), null);
policy.set(id, 'titles');
assert.equal(take().pid, undefined);
policy.set(id, 'ignore');
assert.deepEqual(policy.snapshot(), {[id]: 'ignore'});
assert.equal(new api.Permissions(policy.snapshot(), true).effective({id}, 'titles'), 'ignore');
assert.equal(new api.Permissions({}, true).effective({id, category: 'TextEditor'}, 'apps'), 'apps');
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

for (const [id, category, ceiling] of JSON.parse(fs.readFileSync('tests/privacy-cases.json'))) {
    for (const grants of [new api.Permissions({}, true), new api.Permissions({[id]: 'labels'})]) {
        const surface = windowFor(id);
        const entry = surface.app.get_app_info();
        surface.app.get_app_info = () => ({...entry, get_categories: () => category,
            get_executable: () => 'fixture', get_commandline: () => 'fixture %F'});
        surface.get_workspace = () => null;
        surface.get_monitor = () => 1;
        surface.get_pid = () => 444;
        if (ceiling === 'titles')
            surface.get_title = () => '許可';
        for (const privateState of [false, true]) {
            surface.is_private = () => privateState;
            const event = api.sample(surface, tracker, grants, 'titles');
            if (privateState || ceiling === 'ignore')
                assert.equal(event, null);
            else if (ceiling === 'titles')
                assert.equal(event.title, '許可');
            else
                assert.equal(event.title, '');
        }
    }
}

for (const hints of [{get_commandline: () => 'wrapper --app=https://example.invalid'},
    {get_executable: () => null}, {get_categories: () => ''},
    {get_supported_types: () => ['x-scheme-handler/https']}]) {
    const custom = windowFor('custom.desktop');
    const info = custom.app.get_app_info();
    custom.app.get_app_info = () => ({...info, ...hints});
    custom.get_monitor = () => 0;
    custom.get_workspace = () => null;
    assert(!api.sample(custom, tracker, new api.Permissions({}, true), 'titles')?.title);
    assert(!api.unregistered(custom, tracker));
}
const secret = 'レポート ' + (await import('node:crypto')).randomUUID();
let deniedReads = 0;
for (const privateFlag of [true, false, undefined]) {
    const browser = windowFor('org.mozilla.firefox.desktop');
    browser.is_private = () => privateFlag;
    browser.get_title = () => { deniedReads++; return secret; };
    browser.get_pid = () => 321;
    browser.get_monitor = () => privateFlag ? 0 : 1;
    browser.get_workspace = () => null;
    const event = api.sample(browser, tracker, new api.Permissions({}, true), 'titles');
    assert(!JSON.stringify(event).includes(secret));
    assert(privateFlag ? event === null : event.title === '');
}
assert.equal(deniedReads, 0);
console.log('PASS  Browser identity, unknown metadata, custom launchers and localized canary');

{
    const grants = new api.Permissions();
    grants.sessionAll = true;
    const win = windowFor('test-browser.desktop');
    win.get_workspace = () => null;
    win.get_monitor = () => 0;
    const read = () => api.sample(win,tracker,grants,'titles');
    assert.equal(read().title,'');
    grants.broad = true;
    win.get_title = () => 'Visible page';
    assert.equal(read().title,'Visible page');
    assert(!('pid' in read()));
    win.is_private = () => true;
    assert.equal(read(),null);
    win.is_private = () => false;
    win.get_title = () => 'Incognito';
    assert.equal(read(),null);
    grants.set('test-browser.desktop','apps');
    assert.equal(read().title,'');
    grants.set('test-browser.desktop','ignore');
    assert.equal(read(),null);
    console.log('PASS  Broader observation respects protected and explicitly restricted windows');
}

{
    const grants = new api.Permissions();
    grants.sessionAll = grants.broad = true;
    const win = windowFor('unseen-utility.desktop');
    const info = win.app.get_app_info();
    win.app.get_app_info = () => ({...info, get_categories: () => 'Utility;NewType;'});
    win.get_monitor = () => 0;
    win.get_workspace = () => null;
    const read = () => api.sample(win, tracker, grants, 'titles');
    assert.equal(read(), null);
    grants.contextAll = true;
    win.get_title = () => 'Marine atlas';
    assert.equal(read().title, 'Marine atlas');
    win.is_private = () => true;
    assert.equal(read(), null);
    win.is_private = () => false;
    win.get_title = () => 'Password';
    assert.equal(read(), null);
    grants.set('unseen-utility.desktop', 'apps');
    win.get_title = () => { throw Error('No title access'); };
    assert.equal(read().title, '');
    grants.set('unseen-utility.desktop', 'ignore');
    assert.equal(read(), null);
    console.log('PASS  Context across apps includes new registered categories and preserves overrides');
}
