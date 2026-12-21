"""A single bounded worker for the service. One producer on the main event loop."""
import secrets
import time
from concurrent.futures import Future
from itertools import groupby
from queue import Empty, Full, Queue
from threading import Thread

from .store import History, prepare


def _finish(future, value=None, error=None):
    """Cancellation only discards the response. A queued deletion still executes."""
    if future is None or future.done() or not future.set_running_or_notify_cancel():
        return
    if error is not None:
        future.set_exception(error)
    else:
        future.set_result(value)


class Writer:
    """Construct after opt-in. All SQLite work stays on a background thread.

    Lifecycle operations and reads return Futures. Never wait for them on a UI loop.
    A failed database operation stops ingestion. Reopen after resolving the failure.
    """

    def __init__(self, root=None, *, clock=time.time, batch_seconds=5, zone=None, registry=None):
        self.registry = registry
        self._root, self._clock, self._zone = root, clock, zone
        self._interval = max(.05, min(batch_seconds, 15))
        self._jobs = Queue(maxsize=128)
        self._session = None
        # Published atomically by the writer only after SQLite commits.
        self.commits = (None, 0, None)
        self._closed = False
        self.ready = Future()
        self.done = Future()
        self._thread = Thread(target=self._run, name='DoodleHistory', daemon=True)
        self._thread.start()

    def begin(self):
        if self._closed or self.done.done():
            raise RuntimeError('Writer unavailable')
        self._session = secrets.token_hex(16)
        return self._session

    def stop_capture(self):
        self._session = None

    def submit(self, token, event, *, permission, save_titles=False, save_notes=False,
               terminal=False):
        if not token or token != self._session or self.done.done() or self._closed:
            return False
        if self.registry:
            cap = self.registry(event.get('app_id'), event.get('app'))
            if cap == 'ignore':
                return False
            if cap == 'apps':
                permission = 'app'
        rows = prepare(event, session=token, permission=permission, save_titles=save_titles,
                       save_notes=save_notes, terminal=terminal, zone=self._zone)
        if not rows:
            return False
        # Leave headroom for cleanup commands under load.
        if self._jobs.qsize() >= 112:
            return False
        try:
            self._jobs.put_nowait(('write', (token, rows), None))
        except Full:
            return False
        return True  # Accepted for batching. A flush confirms the transaction.

    def request(self, action, **args):
        allowed = ('flush', 'next_expiry', 'resume', 'summary', 'breakdown', 'recent', 'context', 'forget',
                   'hybrid_rows', 'purge', 'close', 'reconcile', 'annotate', 'load_goals', 'save_goals')
        if action not in allowed:
            raise ValueError('Unknown history operation')
        if action in ('forget', 'close'):
            self.stop_capture()
        f = Future()
        if self._closed or self.done.done():
            _finish(f, error=RuntimeError('Writer unavailable'))
            return f
        try:
            self._jobs.put_nowait((action, args, f))
        except Full:
            _finish(f, error=RuntimeError('History queue busy, retry'))
            return f
        if action == 'close':
            self._closed = True
        if self.done.done():
            _finish(f, error=RuntimeError('History worker ended'))
        return f

    def _wait(self, expiry, deadline):
        timeout = None
        if expiry is not None:
            timeout = max(.02, min(3600, expiry - self._clock() + .01))
        if deadline is not None:
            wait = deadline - time.monotonic()
            timeout = max(0, min(timeout, wait) if timeout is not None else wait)
        try:
            return self._jobs.get(timeout=timeout)
        except Empty:
            return 'purge', {}, None

    def _run(self):
        current = None
        batch = []
        try:
            with History(self._root, clock=self._clock, registry=self.registry) as db:
                expiry = db.next_expiry()
                _finish(self.ready, True)
                deadline = None
                while True:
                    action, args, current = self._wait(expiry, deadline)
                    if action == 'write':
                        if not batch:
                            deadline = time.monotonic() + self._interval
                        token, rows = args
                        batch.extend((token, row) for row in rows)
                        rows = None
                        args = None
                        if len(batch) < 32 and time.monotonic() < deadline:
                            continue
                    if batch:
                        for token, entries in groupby(batch, key=lambda pair: pair[0]):
                            changed, inserted = db.write((r for _,r in entries), count_intervals=True)
                            if changed:
                                previous, total, _ = self.commits
                                self.commits = (token, (total if previous == token else 0) + inserted,
                                                time.monotonic())
                        batch.clear()
                        deadline = None
                    if action == 'close':
                        break
                    if action in ('write', 'flush'):
                        _finish(current, True)
                    else:
                        try:
                            _finish(current, getattr(db, action)(**args))
                        except (ValueError, TypeError):
                            _finish(current, error=ValueError('Invalid history request'))
                    expiry = db.next_expiry()
                    # Drop the last request and its result before sleeping.
                    current = args = None
            _finish(current, True)
            _finish(self.done, True)
        except Exception:
            batch.clear()
            for f in (self.ready, current, self.done):
                _finish(f, error=RuntimeError('History unavailable, operation unconfirmed'))
            while True:
                try:
                    _, _, f = self._jobs.get_nowait()
                except Empty:
                    break
                _finish(f, error=RuntimeError('History worker ended'))
