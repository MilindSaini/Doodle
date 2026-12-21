"""Service contract tests with synthetic clocks and a disposable local database."""
import json
import sqlite3
import subprocess
import sys
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from doodle_memory import FocusTracker, GLibHeartbeat, History, RETENTION, Writer
from doodle_memory.store import APP_ID

UTC = timezone.utc
T = int(datetime(2026, 12, 17, 12, tzinfo=UTC).timestamp())
EDITOR = dict(category="Development", app_id="code.desktop", app="VS Code", title="Demo.java", marked=True,
              filename="Demo.java", project="Example", goal="Fix login", next_step="Test")
POLICY = dict(permission="title", save_titles=True, save_notes=True)


class FakeLoop:
    def timeout_add_seconds(self, seconds, callback):
        self.interval, self.callback = seconds, callback
        return 45

    def source_remove(self, sid):
        self.removed = sid

    def idle_add(self, callback, *args):
        callback(*args)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.wall = T
        self.mono = 0
        self.boot()

    def boot(self):
        w = self.w = Writer(self.root, clock=lambda: self.wall, zone=UTC)
        w.ready.result(3)
        self.addCleanup(lambda: None if w.done.done() else w.request("close").result(3))

    def start(self, activity="foreground", **policy):
        self.token = self.w.begin()
        self.tracker = FocusTracker(self.w, self.token, monotonic=lambda: self.mono)
        self.assertTrue(self.tracker.start("editor", EDITOR, activity=activity,
                                          **(policy or POLICY)))

    def advance(self, seconds):
        self.wall += seconds
        self.mono += seconds

    def heartbeat(self, times=1, state="foreground"):
        for _ in range(times):
            self.advance(30)
            self.tracker.checkpoint("editor", state).result(3)

    def read(self, name="recent", **args):
        return self.w.request(name, **args).result(3)

    def test_10_minutes_single_row_clean_shutdown_reboot_and_expiry(self):
        self.start()
        self.heartbeat(20)
        self.assertEqual(len(self.read()), 1)
        self.assertEqual(self.read()[0]["seconds"], 600)
        self.advance(13)
        self.tracker.shutdown(confirmed=True).result(3)
        self.advance(12*3600)
        self.boot()
        info = self.read("resume")
        self.assertEqual(info["last"]["seconds"], 613)
        self.assertEqual(info["marked"]["next_step"], "Test")
        self.assertEqual(info["marked"]["project"], "Example")
        self.assertEqual(info["last"]["end_s"], T+613)
        self.assertEqual(self.read("summary")[0]["screen_seconds"], 613)
        self.assertFalse(self.w.submit(self.token, EDITOR, permission="title"))
        self.advance(RETENTION)
        self.assertEqual(self.read("resume"), dict(last=None, marked=None))

    def test_idle_and_unknown_do_not_count_as_work(self):
        self.start()
        self.heartbeat(4)
        for state, ticks in (("idle", 15), ("unknown", 1)):
            self.tracker.transition("editor", EDITOR, activity=state, **POLICY)
            self.heartbeat(ticks, state)
        for row in (self.read("summary")[0], self.read("breakdown", day="2026-12-17")[0]):
            self.assertEqual(row["screen_seconds"], 600)
            self.assertEqual(row["focus_seconds"], 120)
            self.assertEqual(row["idle_seconds"], 450)
            self.assertEqual(row["unknown_seconds"], 30)
        self.assertEqual(self.read("resume")["last"]["seconds"], 120)
        evidence = json.loads(self.read("context", day="2026-12-17"))["evidence"]
        self.assertEqual([r["activity"] for r in evidence], ["unknown", "idle", "foreground"])
        self.assertNotIn("goal", evidence[0])

    def test_fail_closed_without_idle_monitor(self):
        self.start(activity="unknown")
        self.heartbeat(2, "unknown")
        self.assertEqual(self.read("summary")[0]["focus_seconds"], 0)
        self.assertIsNone(self.read("resume")["last"])

    def test_unknown_shutdown_time_never_added(self):
        self.start()
        self.heartbeat()
        self.advance(24)
        self.tracker.shutdown().result(3)
        self.boot()
        self.assertEqual(self.read()[0]["seconds"], 30)

    def test_tab_switch_and_switch_back_create_distinct_spans(self):
        self.start()
        self.advance(9)
        self.tracker.transition("b", dict(EDITOR, title="Other.java", marked=False),
                                activity="foreground", **POLICY)
        self.advance(5)
        self.tracker.transition("c", EDITOR, activity="foreground", **POLICY)
        self.advance(6)
        self.tracker.finish().result(3)
        self.assertEqual([r["seconds"] for r in self.read()], [6, 5, 9])

    def test_true_gap_and_suspension(self):
        self.start()
        self.heartbeat()
        self.advance(3600)
        self.assertIsNone(self.tracker.checkpoint("editor", "foreground"))
        self.assertEqual(self.read()[0]["seconds"], 30)
        self.start()
        self.wall += 100
        self.assertIsNone(self.tracker.checkpoint("editor", "foreground"))
        self.assertEqual(len(self.read()), 1)

    def test_explicit_privacy_reset_and_stale_checkpoint(self):
        self.start()
        self.heartbeat()
        self.advance(20)
        self.read("forget", everything=True)
        self.assertIsNone(self.tracker.checkpoint("editor", "foreground"))
        self.assertEqual(self.read(), [])
        self.w.begin()
        with self.assertRaises(RuntimeError):
            self.tracker.shutdown(confirmed=True)
        self.assertEqual(self.read(), [])

    def test_recheck_failure_and_privacy_filter(self):
        self.start(permission="app", save_titles=True, save_notes=True)
        self.heartbeat()
        self.assertIsNone(self.read()[0]["title"])
        self.advance(15)
        self.assertIsNone(self.tracker.checkpoint("unverified", "foreground"))
        self.assertFalse(self.tracker.start("private", dict(EDITOR, private=True),
                                            activity="foreground", **POLICY))
        self.assertEqual(self.read()[0]["seconds"], 30)

    def test_local_midnight_updates_both_rows_correctly(self):
        self.advance(43200-35)
        self.start()
        self.heartbeat(4)
        rows = self.read()
        self.assertEqual([r["seconds"] for r in rows], [85, 35])
        self.assertIsNone(rows[0]["next_step"])
        self.assertEqual(self.read("summary")[0]["focus_seconds"], 85)

    def test_heartbeat_stops_on_gap(self):
        self.start()
        loop = FakeLoop()
        gaps, errors = [], []
        observed = [("editor", "foreground")]
        h = GLibHeartbeat(self.tracker, lambda: observed[0], lambda: gaps.append(1),
                          lambda: errors.append(1), glib=loop)
        h.arm()
        self.assertEqual(loop.interval, 30)
        self.advance(30)
        self.assertTrue(loop.callback())
        observed[0] = None
        self.advance(30)
        self.assertFalse(loop.callback())
        self.assertEqual((gaps, errors), ([1], []))
        self.assertEqual(self.read()[0]["seconds"], 30)

    def test_process_kill_only_keeps_last_commit(self):
        root = self.root / "subprocess"
        code = """
import sys, time
from doodle_memory import Writer, FocusTracker
now = [100000]
w = Writer(sys.argv[1], clock=lambda: now[0])
w.ready.result(3)
t = FocusTracker(w, w.begin(), monotonic=lambda: now[0])
t.start('x', {'app_id': 'code.desktop', 'app': 'Code', 'category': 'Development'},
        permission='app', activity='foreground')
now[0] += 30
t.checkpoint('x','foreground').result(3)
now[0] += 19
print('committed', flush=True)
time.sleep(10)
"""
        with subprocess.Popen([sys.executable, "-B", "-c", code, str(root)],
                              stdout=subprocess.PIPE, text=True) as proc:
            try:
                import select
                self.assertTrue(select.select([proc.stdout], [], [], 5)[0])
                self.assertEqual(proc.stdout.readline().strip(), "committed")
            finally:
                proc.kill()
                proc.wait(3)
        with History(root, clock=lambda: 120000) as db:
            self.assertEqual(db.resume()["last"]["seconds"], 30)
            self.assertEqual(db.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_first_version_migrates_in_place(self):
        root = self.root / "schema"
        root.mkdir(mode=0o700)
        path = root / "history.sqlite3"
        path.touch(mode=0o600)
        db = sqlite3.connect(path)
        db.executescript("""
        CREATE TABLE spans(id TEXT PRIMARY KEY, session TEXT, start_s INTEGER, end_s INTEGER,
        day TEXT, local_time TEXT, app_id TEXT, app TEXT, category TEXT, title TEXT,
        tab_label TEXT, project TEXT, filename TEXT, workspace INTEGER, monitor INTEGER,
        source TEXT, marked INTEGER, goal TEXT, next_step TEXT);
        PRAGMA user_version=1;
        """)
        db.execute(f"PRAGMA application_id={APP_ID}")
        db.execute("INSERT INTO spans(id,start_s,end_s,app,marked,app_id,category) VALUES('1',?,?,?,1,'code.desktop','Development')",
                   (T-60, T-20, "Code"))
        db.commit()
        db.close()
        with History(root, clock=lambda: T) as store:
            self.assertEqual(store.resume()["marked"]["seconds"], 40)
            self.assertEqual(store.db.execute("PRAGMA user_version").fetchone()[0], 3)
