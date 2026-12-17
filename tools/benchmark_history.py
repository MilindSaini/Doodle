"""Reproducible synthetic storage sample. No desktop interaction."""
import json
import resource
import time
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from doodle_memory import History
from doodle_memory.store import prepare

now = int(datetime(2026, 12, 17, 12, tzinfo=timezone.utc).timestamp())
count = 10000
with TemporaryDirectory() as tmp:
    with History(Path(tmp)/"history", clock=lambda: now) as db:
        wall = time.perf_counter()
        cpu = time.process_time()
        pending = []
        for i in range(count):
            stamp = now-60*(count-i)
            event = dict(app_id="code.desktop", app="VS Code", category="Development",
                         event_id=str(i), filename=f"Filter{i}.java", project="Demo",
                         title=f"Filter{i}.java — Demo", workspace=1, monitor=1,
                         marked=i%30 == 0, goal="Test JWT", next_step="Check expiry",
                         at=datetime.fromtimestamp(stamp, timezone.utc).isoformat(),
                         seconds=45)
            pending.extend(prepare(event, session="synthetic", permission="title",
                                   save_titles=True, save_notes=True, zone=timezone.utc))
            if len(pending) >= 32:
                db.write(pending)
                pending.clear()
        if pending:
            db.write(pending)
        elapsed = time.perf_counter()-wall
        used = time.process_time()-cpu
        start = time.perf_counter()
        summary = db.summary()
        summary_ms = (time.perf_counter()-start)*1000
        assert sum(x["spans"] for x in summary) == count
        assert sum(x["focus_seconds"] for x in summary) == count*45
        size = db.path.stat().st_size
        print(json.dumps(dict(synthetic_records=count, database_bytes=size,
                              database_MiB=round(size/2**20, 2), wall_s=round(elapsed, 3),
                              insert_cpu_s=round(used, 3), summary_ms=round(summary_ms, 2),
                              linux_whole_process_peak_RSS_MiB=round(
                                  resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024, 2)),
                         indent=2))
