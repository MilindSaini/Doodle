"""Simulate minutes of continuous use and an overnight restart in a temp folder."""
from datetime import datetime, timedelta, timezone
from tempfile import TemporaryDirectory
from .tracker import FocusTracker
from .worker import Writer


def demo():
    zone = timezone(timedelta(hours=5, minutes=30))
    epoch = datetime(2026, 12, 16, 20, 0, tzinfo=zone).timestamp()
    ticks = [0]
    sample = dict(app_id="code.desktop", app="VS Code", category="Development", project="DemoStore",
                  title="JWTAuthFilter.java — DemoStore", filename="JWTAuthFilter.java",
                  workspace=2, monitor=1, marked=True, goal="Check JWT expiry",
                  next_step="Run the expiry test")
    policy = dict(permission="title", save_titles=True, save_notes=True)
    with TemporaryDirectory() as root:
        def boot():
            w = Writer(root, clock=lambda: epoch + ticks[0], zone=zone)
            w.ready.result(3)
            return w

        w = boot()
        tracker = FocusTracker(w, w.begin(), monotonic=lambda: ticks[0])
        tracker.start("editor", sample, activity="foreground", **policy)
        for _ in range(20):
            ticks[0] += 30
            tracker.checkpoint("editor", "foreground").result(3)
        rows = w.request("recent").result(3)
        assert len(rows) == 1 and rows[0]["seconds"] == 600
        print("20:00–20:10   VS Code     10 min foreground, 1 history entry")
        browser = dict(app_id="browser.desktop", app="Browser", title="JWT docs")
        tracker.transition("docs", browser, activity="foreground", **policy)
        for activity, count in [("foreground", 4), ("idle", 16)]:
            if activity == "idle":
                tracker.transition("docs", browser, activity=activity, **policy)
            for _ in range(count):
                ticks[0] += 30
                tracker.checkpoint("docs", activity).result(3)
        tracker.shutdown(confirmed=True).result(3)
        print("20:10–20:20   Browser     2 min foreground, 8 min idle")
        ticks[0] += 12*3600
        w = boot()
        previous = w.request("resume").result(3)
        totals = w.request("summary").result(3)[0]
        w.request("close").result(3)
        assert totals["focus_seconds"] == 720 and totals["screen_seconds"] == 1200
        print("08:20 next day   Reopened history, capture still paused")
        print("Last foreground:", previous["last"]["title"])
        print("Last marked:", previous["marked"]["title"])
        print("Next step:", previous["marked"]["next_step"])
        print("Yesterday: 20 min visible, 12 min foreground, 8 min idle.")
        print("Time counted while shut down: 0 seconds.")
