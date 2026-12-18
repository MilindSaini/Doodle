"""Fictional replays only. Deterministic stand-in vectors test ranking, not MiniLM quality."""
import json
import resource
import statistics
import subprocess
import sys
import time
from uuid import uuid4

from doodle_hybrid import Engine, Evidence
from doodle_hybrid.engine import EMBED


def comparison():
    word = uuid4().hex.translate(str.maketrans("0123456789","ghijklmnop"))
    # Each row supplies a query, expected label, distractor and synthetic similarities.
    cases = [
        (word, word+' 指南', 'intro', (.9, .1)),
        ('संगीत', 'संगीत अभ्यास', 'कहानी', (.94, .16)),
        ('bicycle', 'cycle repairs', 'other', (.90, .1)),
        ('night sky', 'astronomy', 'night shift', (.96, .06)),
        ('python habitat', 'python habitat', 'python tools', (.81, .58)),
        ('drawing', 'sketch', 'paint', (.48, .85)),
        ('garden', 'garden plan', 'unrelated', (.8, .1)),
        ('नमस्ते', 'greeting', 'menu', (.14, .13)),
    ]
    results = [0, 0]
    for question, expected, other, sims in cases:
        def mock(url, data):
            assert url == EMBED
            values = json.loads(data)['input']
            vectors = {label: [s, (1-s*s)**.5] for label, s in zip((expected, other), sims)}
            return {'embeddings': [[1., 0.]] + [vectors[x] for x in values[1:]]}
        engine = Engine(transport=mock)
        rows = [Evidence(str(i), int(time.time())-i, label, allowed=True)
                for i, label in enumerate((other, expected))]
        for i in (0, 1):
            result = engine.retrieve(question, rows, semantic=bool(i))
            assert result.retrieval == ('lexical', 'local-minilm')[i]
            results[i] += int(bool(result.hits) and result.hits[0].label == expected)
    return (*results, len(cases))


def benchmark():
    print('Top-1 keyword / simulated hybrid / cases', comparison())
    rows = [Evidence(str(i), int(time.time())-i, 'synthetic label '+str(i), True) for i in range(100)]
    engine = Engine()
    times = []
    cpu = time.process_time()
    for _ in range(200):
        start = time.perf_counter()
        result = engine.retrieve('synthetic', rows)
        times.append((time.perf_counter()-start)*1000)
        assert len(result.hits) == 4
    print('100 rows x 200. CPU ms/query, elapsed median ms, p95 ms, peak process MiB',
          round((time.process_time()-cpu)*5, 3), round(statistics.median(times), 3),
          round(sorted(times)[189], 3), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)
    payload = json.dumps(dict(action='rank',rows=[vars(r) for r in rows],question='synthetic',semantic=False))
    cold = []
    for _ in range(10):
        start = time.perf_counter()
        reply = subprocess.check_output([sys.executable, '-Bs', '-m', 'companion.hybrid_worker'],
                                        input=payload, text=True, timeout=5)
        cold.append((time.perf_counter()-start)*1000)
        assert len(json.loads(reply)['refs']) == 4
    print('10 single-use children. Median elapsed ms, max child peak MiB',
          round(statistics.median(cold), 2), resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss/1024)


if __name__ == '__main__':
    benchmark()
