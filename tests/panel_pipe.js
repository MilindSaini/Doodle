// Run only with a synthetic child. No desktop or credentials.
const {Gio, GLib} = imports.gi;
const source = new TextDecoder().decode(GLib.file_get_contents('gnome/panel.js')[1])
    .replace(/^import .*$/gm, '').replace('export function', 'function');
const Panel = new Function('Gio', 'GLib', source + '\nreturn Panel;')(Gio, GLib);
const panel = Object.create(Panel.prototype);
const flags = Gio.SubprocessFlags;
const child = Gio.Subprocess.new(['/usr/bin/python3', '-B', '-c',
    'import json,sys; assert json.loads(sys.stdin.readline())["view"]["session"]=="fixture"; assert json.loads(sys.stdin.readline())["view"] is None'],
    flags.STDIN_PIPE | flags.STDOUT_PIPE);
panel.child = child;
const loop = new GLib.MainLoop(null, false);
let passed = false;
child.wait_check_async(null, (proc, result) => {
    passed = proc.wait_check_finish(result);
    loop.quit();
});
GLib.timeout_add(0, 3000, () => { child.force_exit(); loop.quit(); return false; });
panel.publish({session: 'fixture'});
panel.publish(null);
loop.run();
if (!passed)
    throw Error('Settings pipe failed');
print('PASS  GJS settings pipe snapshot and purge');
