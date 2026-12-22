"""Measure the supplied fictional activity sequence. No chat or desktop access."""
import argparse
from datetime import datetime
import json
import os
from statistics import median
import tempfile
from time import perf_counter
from unittest.mock import patch

from tools import phase5_probe as probe


def measure(real=False):
    from tests.test_ai_replay import Replay
    ask = Replay.ask
    answers = {}

    def observed(case, *args, **kwargs):
        start = perf_counter()
        result = ask(case, *args, **kwargs)
        if 'question' in kwargs:
            answers[kwargs['question']] = (result, 1000*(perf_counter()-start))
        return result

    with patch.object(Replay,'ask',observed):
        probe.experiment(real=real)
    topic, elapsed = answers[probe.QUESTION]
    first, follow = answers['When did I first see it?']
    duration, timing = answers['How long did I spend on it?']
    expected = set(probe.LABELS[:4])
    selected = {m['label'] for m in topic.get('members',[]) if m['included']}
    true = len(expected & selected)
    first_at = first.get('measurement',{}).get('first')
    def seconds(labels):
        return sum(s for _,s,_,label in probe.VISITS if label in labels)
    return dict(mode='loopback' if real else 'mock',
                retrieval=topic['answer']['retrieval'],fallback=topic['answer']['fallback'],
                precision=true/max(1,len(selected)), recall=true/len(expected),
                missed_s=seconds(expected-selected), wrong_s=seconds(selected-expected),
                correct_first=bool(first_at and datetime.fromtimestamp(first_at).strftime('%H:%M')=='09:00'),
                clarification=topic.get('ambiguous'), measured_s=duration.get('measurement',{}).get('seconds'),
                search_ms=round(elapsed,2),first_ms=round(follow,2),duration_ms=round(timing,2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local-minilm',action='store_true',
                        help='Explicitly test fictional data on trusted, cloud-disabled loopback Ollama')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as root, patch.dict(os.environ,
            HOME=root,XDG_DATA_HOME=root,XDG_STATE_HOME=root,XDG_CONFIG_HOME=root,
            XDG_CACHE_HOME=root,GSETTINGS_BACKEND='memory',DISPLAY='',WAYLAND_DISPLAY='',
            DBUS_SESSION_BUS_ADDRESS='unix:path=/dev/null'):
        runs = [measure(args.local_minilm) for _ in range(1 if args.local_minilm else 10)]
    result = runs[0]
    for name in ('search_ms','first_ms','duration_ms'):
        result[name] = round(median(r[name] for r in runs),2)
    print(json.dumps(dict(result, runs=len(runs), timing='median'),indent=2))
    return int(any(r['retrieval']!='Local MiniLM' or r['precision']!=1 or r['recall']!=1
                   or not r['correct_first'] or r['clarification'] or r['measured_s']!=376 for r in runs))


if __name__ == '__main__':
    raise SystemExit(main())
