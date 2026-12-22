"""Clock-driven Doodle service adapter. All public calls belong to one event loop."""
import secrets
import math
import time
from datetime import datetime, timezone

from .store import prepare

INTERVAL = 30
MAX_DELAY = 45


class FocusTracker:
    """Accumulate approved, continuous foreground time without storing raw events.

    Use transition() on a known boundary. Call checkpoint() every 30 seconds from
    the app's existing loop with a fresh identity and state check. An unconfirmed
    interval is never extended. The owner invalidates this tracker at every reset.
    """

    def __init__(self, writer, token, *, monotonic=time.monotonic):
        self.writer = writer
        self.token = token
        self.clock = writer._clock
        self.monotonic = monotonic
        self.discard()

    def discard(self):
        """Drop unconfirmed time immediately. Already queued rows are unaffected."""
        self._event = None
        self._identity = None
        self._activity = None
        self._last = None
        self._saved = 0

    @property
    def tracking(self):
        return self._event is not None and self.token == self.writer._session

    def confirm_first(self, identity, activity):
        """Queue confirmed milliseconds on a second fresh Shell observation.

        This is an early checkpoint only. The regular heartbeat and boundary
        extend the same row. Never finalize through an unconfirmed gap.
        """
        if not self.tracking or self._saved or self.monotonic() - self._origin < 1:
            return
        if identity == self._identity and activity == self._activity:
            self._advance()

    def start(self, identity, event, *, permission, activity, save_titles=False,
              save_notes=False, terminal=False):
        """identity is an opaque observation generation, never a title or URL."""
        self.discard()
        if (not self.token or self.token != self.writer._session or
                not isinstance(identity, str) or not 0 < len(identity) <= 256):
            return False
        self._wall = self.clock()
        self._origin = self.monotonic()
        # Start on the first millisecond inside both clock domains.
        self._start_ms = math.ceil(self._wall * 1000)
        start = self._start_ms // 1000
        # Run the existing policy before retaining any metadata between ticks.
        sample = dict(event, event_id=secrets.token_hex(16), seconds=1,
                      at=datetime.fromtimestamp(start, timezone.utc).isoformat(),
                      activity=activity)
        self._policy = dict(permission=permission, save_titles=save_titles is True,
                            save_notes=save_notes is True, terminal=bool(terminal))
        rows = prepare(sample, session=self.token, zone=self.writer._zone, **self._policy)
        if not rows:
            return False
        row = rows[0]
        self._event = dict(segment=event.get('segment', 0), event_id=sample['event_id'], at=sample['at'], activity=activity,
                           app_id=row[6], app=row[7], category=row[8], title=row[9],
                           tab_label=row[10], project=row[11], filename=row[12],
                           workspace=row[13], monitor=row[14], marked=bool(row[16]),
                           goal=row[17], next_step=row[18],
                           selection='observed' if row[10] else 'denied')
        self._identity = identity
        self._activity = activity
        self._last = self._origin
        return True

    def reference(self):
        return self._event['event_id'], self._start_ms // 1000

    def _advance(self, transport_ms=0):
        if not self.tracking:
            self.discard()
            return False
        now, mono = self.clock(), self.monotonic()
        elapsed = mono - self._origin
        # Suspended clocks, missing heartbeats and clock jumps are boundaries.
        if (not 0 <= mono - self._last <= MAX_DELAY or
                abs((now - self._wall) - elapsed) > 2 or elapsed > 86400):
            self.discard()
            return False
        end_ms = math.floor(min(now, self._wall + elapsed) * 1000) - transport_ms
        confirmed = max(0, end_ms - self._start_ms)
        if confirmed < self._saved:
            self.discard()
            return False
        self._last = mono
        if confirmed > self._saved:
            event = dict(self._event, confirmed_ms=confirmed, offset_ms=self._start_ms % 1000,
                         seconds=(confirmed + 999) // 1000)
            if not self.writer.submit(self.token, event, **self._policy):
                self.discard()
                raise RuntimeError('History submission rejected')
            self._saved = confirmed
        return True

    def checkpoint(self, identity, activity):
        """Confirm a continuous interval through now. Return a commit Future or None."""
        if identity != self._identity or activity != self._activity:
            self.discard()
            return None
        if not self._advance():
            return None
        return self.writer.request('flush')

    def transition(self, identity, event, **policy):
        """Call on an authoritative, immediate transition to another approved state."""
        if self.tracking:
            self._advance()
        return self.start(identity, event, **policy)

    def finish(self, *, transport_ms=0):
        """Confirmed normal boundary. Call discard() instead for an uncertain gap."""
        if self.tracking:
            self._advance(transport_ms)
        self.discard()
        return self.writer.request('flush')

    def shutdown(self, *, confirmed=False):
        """Flush before a clean exit. Never extend time past the last known state."""
        if self.writer._session not in (None, self.token):
            self.discard()
            raise RuntimeError("Cannot close a newer capture session")
        try:
            if confirmed and self.tracking:
                self._advance()
        finally:
            self.discard()
            self.writer.stop_capture()
            closing = self.writer.request('close')
        return closing


class GLibHeartbeat:
    """Optional adapter for the existing Python GLib loop. No additional thread.

    probe returns (identity, activity) for a still-approved, continuous observation,
    or None for a gap. It must be fast and must not perform synchronous remote I/O.
    on_gap and on_error are main-loop callbacks. Neither receives sensitive text.
    """

    def __init__(self, tracker, probe, on_gap, on_error, *, glib=None):
        if glib is None:
            from gi.repository import GLib as glib
        self.loop = glib
        self.tracker = tracker
        self.probe = probe
        self.on_gap = on_gap
        self.on_error = on_error
        self._source = None
        self._generation = 0

    def arm(self):
        self.cancel()
        if self.tracker.tracking:
            self._source = self.loop.timeout_add_seconds(INTERVAL, self._tick)

    def cancel(self):
        self._generation += 1
        if self._source is not None:
            self.loop.source_remove(self._source)
            self._source = None

    def _failed(self, generation):
        if generation == self._generation:
            self.cancel()
            self.tracker.discard()
            self.on_error()
        return False

    def _tick(self):
        try:
            fresh = self.probe() if self.tracker.tracking else None
            future = self.tracker.checkpoint(*fresh) if fresh else None
            if future is not None:
                generation = self._generation

                def completed(f):
                    if f.cancelled() or f.exception() is not None:
                        self.loop.idle_add(self._failed, generation)

                future.add_done_callback(completed)
                return True
        except Exception:
            self._source = None
            return self._failed(self._generation)
        self._source = None
        self.tracker.discard()
        self.on_gap()
        return False
