"""Synthetic return decisions and optional private-bus idle comparison."""
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

from companion.proactive import Returns
from tests.test_timeline import Session
from tests.test_events import sample


def decisions():
    fixture = Session()
    fixture.setUp()
    t = fixture.t
    from collections import deque
    t.spans = deque(maxlen=100)
    for i in range(98):
        fixture.visit(sample('reference',str(i)))
    poster = sample(pid=111)
    fixture.visit(poster)
    t.enrich(t.key(),dict(label='Fixture',ref='a'*32))
    fixture.mark()
    now = 0
    r = Returns(lambda:now)
    samples = []
    for i in range(1000):
        r.mode('evaluate')
        r.accept(t,'mark')
        # Hold the fixture at capacity, preserving the original marked row.
        t.spans.popleft()
        if len(t.spans) == 99:
            t.spans.popleft()
        fixture.do('invalidate')
        r.accept(t,'invalidate')
        fixture.do('focus',**sample('reference'))
        r.accept(t,'focus')
        now += 600000
        fixture.do('invalidate')
        r.accept(t,'invalidate')
        fixture.do('focus',**poster)
        r.accept(t,'focus')
        t.enrich(t.key(),dict(label='Fixture',ref='a'*32))
        started = time.perf_counter_ns()
        r.accept(t,'enrich')
        now += 5000
        r.check()
        samples.append((time.perf_counter_ns()-started)/1e6)
        assert r.stats['would_show'] == 1 and len(t.spans)==100
        r.mode('off')
        fixture.mark()
    print('1000 decisions, p95 ms',statistics.quantiles(samples,n=100)[94])


def away_decisions():
    from companion.proactive import Away
    from companion.activities import Activities
    from collections import deque
    s = Session()
    s.setUp()
    t = s.t
    t.spans = deque(maxlen=100)
    for i in range(98):
        s.visit(sample('reference',str(i)))
    s.visit(sample(pid=1))
    t.enrich(t.key(),dict(label='Synthetic',ref='a'*32))
    s.mark()
    now = 0
    r = Returns(lambda:now)
    a = Away(r)
    b = Activities()
    a.mode('cue')
    a.accept(t,'mark',b)
    s.visit(sample('reference'))
    a.accept(t,'focus',b)
    timings = []
    for _ in range(1000):
        a.choose(t,b,'separate')
        now += 600000
        start = time.perf_counter_ns()
        a.accept(t,'enrich',b)
        assert a.check()
        timings.append((time.perf_counter_ns()-start)/1e6)
    print('1000 away decisions, p95 ms',statistics.quantiles(timings,n=100)[94])


def idle(root):
    with tempfile.TemporaryDirectory() as d:
        (Path(d)/'run').mkdir(mode=0o700)
        env = dict(PATH='/usr/bin:/bin',HOME=d,XDG_DATA_HOME=d+'/data',
                   XDG_STATE_HOME=d+'/state',XDG_RUNTIME_DIR=d+'/run',XDG_CACHE_HOME=d+'/cache',
                   DOODLE_ISOLATED='1',DOODLE_TEST_ROOT_DIR=d,
                   XDG_CONFIG_HOME=d+'/config',GSETTINGS_BACKEND='memory')
        script = '''
import subprocess,time,os
from pathlib import Path
with subprocess.Popen(['/usr/bin/python3','-B','-m','companion.service']) as p:
    try:
        proc=Path('/proc',str(p.pid))
        def cpu():
            return sum(map(int,(proc/'stat').read_text().split()[13:15]))/os.sysconf('SC_CLK_TCK')
        time.sleep(2)
        start=cpu()
        time.sleep(60)
        assert p.poll() is None
        print('idle CPU %',100*(cpu()-start)/60,'RSS KiB',int((proc/'status').read_text().split('VmRSS:')[1].split()[0]))
    finally:
        p.terminate()
'''
        subprocess.run(['dbus-run-session','--','/usr/bin/python3','-B','-c',script],
                       env=env,cwd=root,check=True,timeout=75)


if __name__ == '__main__':
    decisions()
    away_decisions()
    if '--idle' in sys.argv:
        idle(Path.cwd())
