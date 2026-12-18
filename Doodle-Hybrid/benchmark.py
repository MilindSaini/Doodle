"""Local ranking benchmark. All inputs are fictional. Linux ru_maxrss uses KiB."""
import resource
import statistics
import time
from doodle_hybrid import Engine, Evidence

now = int(time.time())
sample = [Evidence(str(i), now-60*i,
                   ("Ceramics workshop " if i % 5 == 0 else "Nature photos ") + str(i),
                   allowed=True) for i in range(100)]
engine = Engine()
times = []
cpu = time.process_time()
for _ in range(200):
    start = time.perf_counter()
    result = engine.retrieve("ceramics", sample)
    times.append((time.perf_counter()-start)*1000)
    assert len(result.hits) == 4 and all("Ceramics" in item.label for item in result.hits)
print("Keyword-only retrieval, 100 synthetic rows per query, 200 runs")
print(f"Average CPU per query: {(time.process_time()-cpu)*5:.2f} ms")
print(f"Median elapsed: {statistics.median(times):.2f} ms")
print(f"Python process peak RSS: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.1f} MiB")
