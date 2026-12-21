"""Synthetic latency and resource samples. No desktop, provider or Ollama access."""
from collections import defaultdict
from dataclasses import asdict
import json
from math import ceil
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter, process_time, sleep, time

from doodle_hybrid import Evidence


def queries():
    from tests.test_phase57 import Queries, question
    times, requests = defaultdict(list), defaultdict(int)

    def sample(name, q):
        count = len(case.batches)
        start = perf_counter()
        reply = case.ask(q)
        times[name].append((perf_counter()-start)*1000)
        requests[name] += len(case.batches)-count
        return reply

    for _ in range(20):
        case = Queries()
        try:
            case.setUp()
            case.load()
            for mode in ['first mock', 'repeat mock']:
                case.c.ask('cancel')
                assert sample(mode,question(2))['answer']['retrieval']=='Local MiniLM'
                assert '09:00' in sample('first seen',question(12))['answer']['fact']
                assert sample('duration',question(13))['measurement']['seconds']==270
            case.c.ask('cancel')
            case.c.options['hybrid-minilm'] = False
            assert sample('keywords',question(2))['answer']['retrieval']=='Keyword search'
            case.c.http.assert_not_called()
            case.c.keys.assert_not_called()
        finally:
            case.doCleanups()
    for name, values in times.items():
        print(name, 'n',len(values),'median/p95 ms',round(median(values),2),
              round(sorted(values)[ceil(.95*len(values))-1],2),'mock batches',requests[name])


def worker():
    rows = [asdict(Evidence(str(i), int(time())-i-1, f'Invented label {i}',True)) for i in range(100)]
    packet = json.dumps(dict(action='rank',rows=rows,question='Invented',semantic=False))
    import resource
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    response = subprocess.run([sys.executable,'-B','-m','companion.hybrid_worker'],
                              input=packet+'\n', text=True, capture_output=True,check=True,timeout=10)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    assert json.loads(response.stdout)['retrieval']=='lexical'
    print('Ranking child peak MiB',round(after.ru_maxrss/1024,2),'CPU s',
          round(after.ru_utime+after.ru_stime-before.ru_stime-before.ru_utime,3))


def idle():
    # Invoked with a new session bus and disposable XDG directories by main.
    proc = subprocess.Popen([sys.executable,'-B','-m','companion.service'])
    try:
        root = Path('/proc',str(proc.pid))
        def ticks():
            return sum(map(int,(root/'stat').read_text().rsplit(')',1)[1].split()[11:13]))
        sleep(1)
        start, cpu = perf_counter(), ticks()
        sleep(5)
        assert proc.poll() is None
        load = (ticks()-cpu)/os.sysconf('SC_CLK_TCK')/(perf_counter()-start)
        status = (root/'status').read_text().splitlines()
        rss = next(int(s.split()[1]) for s in status if s.startswith('VmRSS:'))
        print('Idle backend 5s CPU %',round(100*load,2),'RSS MiB',round(rss/1024,2))
    finally:
        proc.terminate()
        proc.wait(timeout=6)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(HOME=tmp, XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_CACHE_HOME=tmp,
                          XDG_STATE_HOME=tmp, XDG_RUNTIME_DIR=tmp, GSETTINGS_BACKEND='memory',
                          DBUS_SESSION_BUS_ADDRESS='unix:path=/dev/null')
        for name in ['DISPLAY','WAYLAND_DISPLAY']:
            os.environ.pop(name,None)
        worker()  # first child so ru_maxrss belongs to this worker
        subprocess.run(['dbus-run-session','--',sys.executable,'-B','-c',
                        'from tools.benchmark_phase57 import idle; idle()'],check=True,timeout=15)
        start = process_time()
        queries()
        print('In-process suite CPU s',round(process_time()-start,3))
