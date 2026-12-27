"""One cancellable child per capability. Keep native blocking I/O off dispatch."""
import json
import sys
from gi.repository import Gio, GLib


class Worker:
    def __init__(self):
        self.proc = None
        self.authorize = None
        self.timer = 0

    def cancel(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        proc, self.proc = self.proc, None
        if proc:
            proc.force_exit()

    def start(self, module, payload, callback, timeout, watch=False):
        self.cancel()
        flags = Gio.SubprocessFlags
        proc = self.proc = Gio.Subprocess.new(
            [sys.executable, '-Bs', '-m', module],
            flags.STDIN_PIPE | flags.STDOUT_PIPE | flags.STDERR_SILENCE)
        stream = Gio.DataInputStream.new(proc.get_stdout_pipe())
        authorize = None
        if module == 'companion.hybrid_worker' and payload.get('action') in ('confirm', 'generate'):
            authorize, self.authorize = self.authorize, None
            payload = dict(payload, dispatch_gate=True)

        def fail(timed_out=False):
            if self.proc is proc and timed_out:
                self.timer = 0
            if self.proc is proc:
                self.cancel()
                callback({'status': 'Provider timed out' if timed_out and module in ('companion.inference','companion.hybrid_worker')
                          else 'inaccessible'})
            return False

        def read(source, result):
            nonlocal authorize
            if self.proc is not proc:
                return
            try:
                line, length = source.read_line_finish_utf8(result)
                if not line or length > 16384:
                    return fail()
                data = json.loads(line)
                if data == {'dispatch': True}:
                    check, authorize = authorize, None
                    # One final grant on the private worker pipe, retaining the original timeout.
                    permit = b'yes\n' if check and check() else b'no\n'
                    proc.get_stdin_pipe().write_all_async(permit, 0, None, sent)
                    source.read_line_async(0, None, read)
                    return
                if self.timer:
                    GLib.source_remove(self.timer)
                    self.timer = 0
                if watch and data.get('busy'):
                    self.timer = GLib.timeout_add(250, fail)
                else:
                    if not watch or data.get('status') == 'inaccessible':
                        self.cancel()
                    callback(data)
                if self.proc is proc:
                    source.read_line_async(0, None, read)
            except Exception:
                fail()

        def sent(source, result):
            try:
                source.write_all_finish(result)
            except Exception:
                if self.proc is proc:
                    self.cancel()
                    callback({'status': 'inaccessible'})

        self.timer = GLib.timeout_add(timeout, fail, True)
        stream.read_line_async(0, None, read)
        raw = (json.dumps(payload, ensure_ascii=False) + '\n').encode()
        proc.get_stdin_pipe().write_all_async(raw, 0, None, sent)
