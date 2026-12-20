"""Synthetic probes of service and simulated retrieval, no HTTP or desktop."""
import json
import resource
import statistics
import time

from tests.test_ai_replay import Replay, TEXT
from doodle_hybrid import Engine, Evidence
from doodle_hybrid.engine import EMBED


def run():
    queries = {3:'rainwater',4:'What was I doing before I opened the cinema listings?',
               5:'How long were rainwater-related windows in the foreground?',
               6:'How long for the two rehearsal windows?',10:'rainwater',15:'rainwater'}
    for number, query in queries.items():
        case = Replay()
        try:
            case.setUp()
            case.populate(number)
            if number == 3:
                case.reopen()
            if number == 10:
                case.hosted()
            reply = case.ask(question=query,**case.dates)
            if number == 10:
                reply = case.approve(reply)
                print('Mock text unchanged',reply['answer']['interpretation']==TEXT)
            if number == 15:
                reply = case.ask(question='When did I first see it?',**case.dates)
            print(number,reply['answer']['fact'],len(reply['facts']),'support rows')
        finally:
            case.doCleanups()
    def mock(url, payload):
        assert url == EMBED
        inputs = json.loads(payload)['input']
        return {'embeddings':[[1.0]+[0.0]*383 for _ in inputs]}
    rows = [Evidence(str(i),int(time.time())-i,'synthetic label '+str(i),True) for i in range(100)]
    engine = Engine(transport=mock)
    times = []
    for _ in range(101):
        start = time.perf_counter()
        result = engine.retrieve('synthetic', rows, semantic=True)
        times.append(1000*(time.perf_counter()-start))
        assert result.retrieval == 'local-minilm'
    print('Simulated semantic first / subsequent median ms, harness peak MiB',
          round(times[0],3),round(statistics.median(times[1:]),3),
          resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)


if __name__ == '__main__':
    run()
