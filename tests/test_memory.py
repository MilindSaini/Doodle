"""Offline synthetic tests. No connection to a real desktop, model or history."""
import json
import os
import sqlite3
import subprocess
import sys
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zoneinfo import ZoneInfo

from doodle_memory import History, Writer, RETENTION, default_root

UTC = timezone.utc
T = int(datetime(2026, 12, 17, 12, tzinfo=UTC).timestamp())
DAY = "2026-12-17"


def example(start=T-60, duration=20, **fields):
    return dict(dict(event_id="test-event", app="Code", app_id="code.desktop",
                     at=datetime.fromtimestamp(start, UTC).isoformat(), seconds=duration,
                     category="Development", title="JWT — Doodle", project="Doodle",
                     filename="Login.java", marked=True, goal="Check login",
                     next_step="Add test", workspace=2, monitor=1, selection="observed",
                     tab_label="Selected test", window_ref="DO-NOT-COPY"), **fields)


class Sandbox(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "history"
        self.now = T

    def clock(self):
        return self.now

    def open(self):
        return History(self.root, clock=self.clock)


class StorageTests(Sandbox):
    def setUp(self):
        super().setUp()
        self.db = self.open()
        self.addCleanup(self.db.close)

    def add(self, e=None, **options):
        policy = dict(session="token", permission="title", save_titles=True,
                      save_notes=True, zone=UTC)
        policy.update(options)
        return self.db.record(e or example(), **policy)

    def test_provider_key_filter(self):
        secret = 'nvapi-' + 'x' * 24
        self.add(example(title=secret))
        self.assertFalse(self.db.recent())
        self.add(example(next_step=secret))
        self.assertIsNone(self.db.recent()[0]['next_step'])

    def test_persistence_and_permissions(self):
        self.add()
        path = self.db.path
        self.db.close()
        with self.open() as db:
            self.assertEqual(db.recent()[0]["next_step"], "Add test")
            self.assertEqual(list(self.root.iterdir()), [path])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(self.root.stat().st_mode & 0o777, 0o700)
            self.assertNotIn(b"DO-NOT-COPY", path.read_bytes())
            self.assertEqual(db.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_location(self):
        with patch.dict(os.environ, XDG_DATA_HOME=str(self.root)):
            self.assertEqual(default_root(), self.root / "doodle" / "history")
        with patch.dict(os.environ, XDG_DATA_HOME="relative"):
            self.assertEqual(default_root(), Path.home() / ".local/share/doodle/history")

    def test_reject_untrusted_path_and_foreign_schema(self):
        other = self.root / "other"
        other.mkdir(mode=0o700)
        path = other / "history.sqlite3"
        path.symlink_to(self.db.path)
        with self.assertRaises(OSError):
            History(other)
        path.unlink()
        path.touch(mode=0o600)
        con = sqlite3.connect(path)
        con.execute("CREATE TABLE unrelated(n INTEGER)")
        con.close()
        with self.assertRaises(ValueError):
            History(other)
        other.chmod(0o755)
        with self.assertRaises(PermissionError):
            History(other)

    def test_privacy_and_validation(self):
        for mode in ("ignore", "default", None, "unrecognized"):
            self.assertEqual(self.add(permission=mode), 0)
        for patch_fields in (dict(private=True), dict(blocked=True), dict(gap=True),
                             dict(at="2026-12-17T11:59:00"), dict(at="bad"), dict(app_id=""),
                             dict(app_id="x"*200), dict(seconds=0), dict(seconds=True),
                             dict(seconds=86401), dict(event_id=None)):
            self.assertEqual(self.add(example(**patch_fields)), 0)
        for text in ("https://test.invalid", "Incognito", "Private Window", "/home/test",
                     "api_key", "someone@example.com", "Password entry"):
            self.assertEqual(self.add(example(title=text)), 0)
        self.assertEqual(self.db.recent(), [])

    def test_app_only_and_terminal(self):
        self.add(permission="app")
        self.add(example(category="Terminal"), session="b", permission="label")
        self.add(example(adapter="terminal"), session="c", permission="label")
        self.add(session="d", terminal=True)
        self.assertEqual(len(self.db.recent()), 4)
        for row in self.db.recent():
            self.assertEqual(row["source"], "app_only")
            for name in ("title", "tab_label", "goal", "next_step", "project", "filename"):
                self.assertIsNone(row[name])
        self.assertNotIn(b"Login.java", self.db.path.read_bytes())

    def test_opt_ins_and_notes(self):
        self.db.record(example(), session="x", permission="label")
        row = self.db.recent()[0]
        self.assertIsNone(row["title"])
        self.assertIsNone(row["goal"])
        self.add(example(T-40, marked=False))
        self.assertIsNone(self.db.recent()[0]["goal"])
        self.add(example(T-20), save_notes=False)
        self.assertIsNone(self.db.recent()[0]["next_step"])
        self.assertIsNone(self.db.recent()[0]["tab_label"])

    def test_selected_label_is_explicit(self):
        for i, status in enumerate(("pending", "denied", "unknown", "observed")):
            self.add(example(T-100+i*20, selection=status), permission="label")
        rows = self.db.recent()
        self.assertEqual([r["tab_label"] for r in rows], ["Selected test", None, None, None])
        self.assertEqual(rows[0]["source"], "selected_label")

    def test_midnight_split_and_deletion(self):
        zone = ZoneInfo("Asia/Kolkata")
        midnight = int(datetime(2026, 12, 17, tzinfo=zone).timestamp())
        self.assertEqual(self.add(example(midnight-12, 35), zone=zone), 2)
        self.assertEqual([r["focus_seconds"] for r in self.db.summary()], [23, 12])
        self.assertEqual(self.db.breakdown(day=DAY)[0]["focus_seconds"], 23)
        self.assertEqual(self.db.forget(day="2026-12-16"), 1)
        row = self.db.recent()[0]
        self.assertEqual(row["local_time"], DAY+"T00:00:00+05:30")
        self.assertIsNone(row["goal"])

    def test_cutoff_and_future(self):
        edge = T-RETENTION
        self.assertEqual(self.add(example(edge-1)), 0)
        self.assertEqual(self.add(example(edge)), 0)
        self.assertEqual(self.add(example(edge+1)), 1)
        self.assertEqual(self.add(example(T-4, 10)), 0)
        self.assertEqual(self.db.next_expiry(), T+1)
        self.now += 1
        self.assertEqual(self.db.summary(), [])
        self.assertIsNone(self.db.next_expiry())

    def test_restart_purges_before_first_read(self):
        self.add()
        self.db.close()
        self.now += RETENTION
        with self.open() as db:
            self.assertEqual(db.db.execute("SELECT count(*) FROM spans").fetchone()[0], 0)
            self.assertNotIn(b"Login.java", db.path.read_bytes())

    def test_replay_and_scoped_deletion(self):
        self.assertEqual(self.add(), 1)
        self.assertEqual(self.add(), 0)
        self.add(example(T-120), session="b")
        self.add(example(T-180, app_id="other.desktop"), session="c")
        with self.assertRaises(ValueError):
            self.db.forget()
        with self.assertRaises(ValueError):
            self.db.forget(everything=True, day=DAY)
        self.assertEqual(self.db.forget(session="b"), 1)
        self.assertEqual(self.db.forget(app_id="code.desktop"), 1)
        self.assertEqual(self.db.forget(everything=True), 1)
        self.assertFalse(self.db.summary())

    def test_search_and_pagination(self):
        for i in range(4):
            self.add(example(T-100+20*i, title="Straße 100%_" if i==0 else "plain"))
        self.assertEqual(len(self.db.recent(query="STRASSE")), 1)
        self.assertEqual(len(self.db.recent(query="%_")), 1)
        self.assertFalse(self.db.recent(query="' OR 1=1"))
        page = self.db.recent(limit=2)
        rest = self.db.recent(before=(page[-1]["start_s"], page[-1]["id"]))
        self.assertEqual(page+rest, self.db.recent())
        with self.assertRaises(ValueError):
            self.db.recent(limit=101)

    def test_retrieve_prior_marker_after_many_other_events(self):
        self.add(example(T-600))
        for i in range(12):
            self.add(example(T-240+20*i, marked=False))
        data = json.loads(self.db.context(day=DAY, marked_only=True))
        self.assertEqual(len(data["evidence"]), 1)
        self.assertEqual(data["evidence"][0]["next_step"], "Add test")
        self.assertFalse(data["truncated"])

    def test_bounded_ai_evidence(self):
        for i in range(12):
            self.add(example(T-240+20*i, title="語"*180))
        for size in (512, 4096):
            raw = self.db.context(day=DAY, budget=size)
            self.assertLessEqual(len(raw.encode()), size)
            data = json.loads(raw)
            self.assertTrue(data["truncated"])
            self.assertTrue(0 < len(data["evidence"]) <= 8)
            self.assertNotIn("session", data["evidence"][0])
        self.now += RETENTION
        self.assertFalse(json.loads(self.db.context(day=DAY))["evidence"])

    def test_cli_requires_explicit_deletion(self):
        self.add()
        result = subprocess.run([sys.executable, "-B", "-m", "doodle_memory", "forget",
                                 "--root", str(self.root), "--all"], capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertTrue(self.db.recent())


class WorkerTests(Sandbox):
    def worker(self):
        w = Writer(self.root, clock=self.clock, zone=UTC)
        w.ready.result(3)
        self.addCleanup(lambda: None if w.done.done() else w.request("close").result(3))
        return w

    def test_ordering_and_invalidation(self):
        w = self.worker()
        old = w.begin()
        self.assertTrue(w.submit(old, example(), permission="app"))
        w.stop_capture()
        self.assertFalse(w.submit(old, example(), permission="title"))
        token = w.begin()
        self.assertFalse(w.submit(old, example(), permission="app"))
        self.assertTrue(w.submit(token, example(T-120), permission="app"))
        deleted = w.request("forget", session=old)
        self.assertFalse(w.submit(token, example(), permission="app"))
        self.assertEqual(deleted.result(3), 1)
        self.assertEqual(w.request("summary").result(3)[0]["spans"], 1)
        self.assertEqual(w.request("forget", everything=True).result(3), 1)
        self.assertEqual(w.request("recent").result(3), [])

    def test_worker_expires_while_idle(self):
        self.now = T+0.92
        w = self.worker()
        self.assertTrue(w.submit(w.begin(), example(T-RETENTION+1), permission="app"))
        w.request("flush").result(3)
        db = sqlite3.connect(self.root/"history.sqlite3")
        self.addCleanup(db.close)
        count = lambda: db.execute("SELECT count(*) FROM spans").fetchone()[0]
        self.assertEqual(count(), 1)
        self.now = T+1
        deadline = time.monotonic()+2
        while count() and time.monotonic() < deadline:
            time.sleep(.02)
        self.assertEqual(count(), 0)

    def test_batched_write_completes_without_flush(self):
        w = Writer(self.root, clock=self.clock, zone=UTC, batch_seconds=.05)
        self.addCleanup(lambda: w.request("close").result(3))
        w.ready.result(3)
        self.assertTrue(w.submit(w.begin(), example(), permission="title"))
        deadline = time.monotonic()+2
        db = sqlite3.connect(self.root/"history.sqlite3")
        self.addCleanup(db.close)
        while time.monotonic() < deadline:
            if db.execute("SELECT count(*) FROM spans").fetchone()[0]:
                break
            time.sleep(.02)
        self.assertEqual(db.execute("SELECT count(*) FROM spans").fetchone()[0], 1)

    def test_failed_open(self):
        self.root.mkdir(mode=0o700)
        self.root.chmod(0o755)
        w = Writer(self.root)
        for f in (w.ready, w.done, w.request("summary")):
            with self.assertRaises(RuntimeError):
                f.result(3)

    def test_close_flushes_and_bad_request_does_not_kill_worker(self):
        w = self.worker()
        with self.assertRaises(ValueError):
            w.request("forget").result(3)
        token = w.begin()
        w.submit(token, example(), permission="app")
        w.request("close").result(3)
        w.done.result(3)
        self.assertFalse(w.submit(token, example(), permission="app"))
        with self.open() as db:
            self.assertEqual(len(db.recent()), 1)


if __name__ == "__main__":
    unittest.main()
