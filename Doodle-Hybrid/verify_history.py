"""Optional integration test. Requires the earlier doodle_memory module on PYTHONPATH."""
from datetime import datetime, timezone
from tempfile import TemporaryDirectory
from doodle_memory import Writer
from doodle_hybrid import Engine
from doodle_hybrid.history import Permission, project

now = 1800000000
with TemporaryDirectory() as root:
    w = Writer(root, clock=lambda: now, zone=timezone.utc)
    w.ready.result(5)
    try:
        token = w.begin()
        for i, name in enumerate(("Basket weaving", "Basket materials", "Book review")):
            event = dict(app_id="sample.desktop", app="Reader", title=name,
                         at=datetime.fromtimestamp(now-60*(i+1), timezone.utc).isoformat(),
                         seconds=35, event_id=str(i))
            assert w.submit(token, event, permission="title", save_titles=True)
        e = Engine(clock=lambda: now)
        def recall():
            rows = w.request("recent", limit=100).result(5)
            return e.retrieve("basket", project(rows, lambda _: Permission(local=True,title=True)))
        assert len(recall().hits) == 2
        e.invalidate()
        w.request("forget", everything=True).result(5)
        assert not recall().hits
    finally:
        w.request("close").result(5)
print("PASS: temporary Phase 4.1 storage, local retrieval and deletion.")
