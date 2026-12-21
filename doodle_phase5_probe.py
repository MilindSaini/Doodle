"""Diagnostic for Doodle 14. Run from the Doodle repo with /usr/bin/python3 -B.
Default: temporary SQLite, fictional visits, simulated embeddings, no network.
--local-minilm: also try the same fictional topic through verified local Ollama.
No chat approval, key lookup, provider call or real activity is required.
"""
import argparse
from datetime import datetime, timedelta
import json
import math
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

# Offsets, seconds and app names form a controlled reconstruction, not the user's log.
VISITS = [
    (0, 51, 'library', 'Best mirrorless cameras for beginners'),
    (120, 75, 'library', 'Photography exposure tutorial'),
    (240, 131, 'viewer', 'Camera lens comparison'),
    (371, 119, 'sheets', 'Photography equipment budget.rtf'),
    (490, 60, 'library', 'Cricket highlights'),
]
LABELS = [row[3] for row in VISITS]
QUESTION = 'What was I researching about photography?'
RELATED = ['Which activities might be related?', 'What connects these activities?']


def populate(case, large):
    writer = case.a.writer
    sid = writer.begin()
    start = datetime.fromisoformat(case.day+'T09:00:00').astimezone()
    visits = VISITS.copy()
    if large:
        # One dominant topic with three distinct titles, plus many distractions.
        # 5 + 15 + 400 = 420 visits. No intervals overlap.
        visits += [(600+i*60, 55, 'reader', f'Community garden plan {i%3}') for i in range(15)]
        visits += [(1800+i*45, 3, 'reader', f'Unsorted sample {i}') for i in range(400)]
    for index, (offset, duration, app, title) in enumerate(visits):
        event = dict(category='TextEditor',event_id='visit'+str(index), app=app, app_id=app+'.desktop',
                     title=title, activity='foreground', seconds=duration,
                     at=(start+timedelta(seconds=offset)).isoformat())
        case.assertTrue(writer.submit(sid,event,permission='title',save_titles=True))
        if index % 40 == 0:
            writer.request('flush').result(3)
    writer.request('flush').result(3)


def experiment(review=False, large=False, real=False, keywords=False):
    from companion import inference
    from tests.test_ai_replay import Replay, EMBED_MODEL
    original = inference.request
    case = Replay()
    batches = []
    scores = []
    blocked = []
    def transport(conn, path, data=None, key=None, limit=65536):
        # Allow no hosted destination, even in the optional review simulation.
        if (conn.host != '127.0.0.1' or conn.port != 11434 or key or
                path not in ('/api/status','/api/tags','/api/show','/api/embed')):
            blocked.append('unexpected endpoint')
            raise AssertionError('Prohibited request')
        if path == '/api/embed':
            packet = json.loads(data)
            case.assertEqual(packet['model'], EMBED_MODEL)
            labels = packet['input'][1:]
            batches.append(labels)
        if real:
            result = original(conn, path, data, key, limit)
            if path == '/api/embed':
                # Diagnostic output is limited to synthetic strings and cosine scores.
                try:
                    query, *rows = result['embeddings']
                    dot = lambda a,b: math.fsum(x*y for x,y in zip(a,b,strict=True))
                    values = [dot(query,row)/math.sqrt(dot(query,query)*dot(row,row)) for row in rows]
                    scores.append({label:round(value,3) for label,value in zip(labels,values,strict=True)
                                   if math.isfinite(value)})
                except (KeyError, TypeError, ArithmeticError, ValueError):
                    scores.append({})
            return result
        if path == '/api/status':
            return {'cloud':{'disabled':True}}
        if path == '/api/tags':
            return {'models':[{'name':EMBED_MODEL}]}
        if path == '/api/show':
            return {'details':{'format':'gguf'},'capabilities':['embedding']}
        # Deliberately favorable scores isolate plumbing from real model quality.
        sims = dict(zip(LABELS, (.85,.96,.88,.91,.02)))
        return {'embeddings':[[1.,0.]]+[[s,math.sqrt(1-s*s)] for s in
                              (sims.get(label,0.) for label in labels)]}

    def ask(q):
        count = len(batches)
        score_count = len(scores)
        reply = case.ask(question=q, **case.dates)
        answer = reply.get('answer',{})
        out = dict(fact=answer.get('fact',reply.get('status','')),
                   interpretation=answer.get('interpretation',''),
                   facts=reply.get('facts',[]), retrieval=answer.get('retrieval',''),
                   warning=answer.get('fallback',''), embedded=batches[count:])
        if real:
            out['query_cosine'] = scores[score_count:]
        if 'preview' in reply:
            body = json.loads(reply['preview'])
            labels = [item['label'] for item in json.loads(body['messages'][1]['content'])['observations']]
            out['review_labels'] = labels
            for private in LABELS[2:4]:
                case.assertNotIn(private, reply['preview'])
        return out

    try:
        case.setUp()
        case.options['hybrid-minilm'] = not keywords
        if review:
            case.hosted()
        case.http.side_effect = transport
        populate(case, large)
        if large:
            summary = ask('Summarize my activities today')
            return dict(summary=summary, expected_visits=420, expected_distinct_labels=408,
                        expected_garden_seconds=825, expected_foreground_seconds=2461)
        result = {'subject':ask(QUESTION)}
        case.ask('dismiss')
        case.step('invalidate')
        result['first'] = ask('When did I first see it?')
        result['duration'] = ask('How long did I spend on it?')
        result['hinglish'] = ask('Photography par kitna time bitaya?')
        result['english'] = ask('How long did I spend on photography?')
        result['before'] = ask('What was I doing before cricket highlights?')
        result['unfiltered'] = ask('How long in total?')
        if keywords:
            result['relations'] = [ask(q) for q in RELATED]
        return result
    finally:
        try:
            if hasattr(case,'keys'):
                case.keys.assert_not_called()
            if blocked:
                raise AssertionError('Unexpected non-local request was blocked')
        finally:
            case.doCleanups()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local-minilm',action='store_true',
                        help='Also send fictional questions and labels to trusted loopback Ollama only')
    parser.add_argument('--json',action='store_true',help='Print the full synthetic report as JSON')
    args = parser.parse_args()
    if not Path('tests/test_ai_replay.py').is_file() or not Path('Doodle-AI-Replay.json').is_file():
        parser.error('Run from the Doodle source root containing tests/test_ai_replay.py.')
    sys.path.insert(0,str(Path.cwd()))
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
        'HOME':tmp, 'XDG_DATA_HOME':tmp, 'XDG_CONFIG_HOME':tmp, 'XDG_STATE_HOME':tmp,
        'XDG_CACHE_HOME':tmp, 'GSETTINGS_BACKEND':'memory', 'DBUS_SESSION_BUS_ADDRESS':'unix:path=/dev/null',
        'DISPLAY':'','WAYLAND_DISPLAY':''}):
        from companion import answers
        report = {'grammar':{q:dict(route=answers.route(q),keywords=sorted(answers.keywords(q)),
                                      broad=answers.broad(q)) for q in RELATED},
                  'keyword':experiment(keywords=True), 'simulated_local':experiment(),
                  'simulated_review':experiment(review=True), 'synthetic_day':experiment(large=True)}
        if args.local_minilm:
            report['loopback_only'] = experiment(real=True)
    if args.json:
        print(json.dumps(report,indent=2,ensure_ascii=False))
        return
    print('Diagnostic only. Synthetic SQLite, fictional titles. No chat dispatch.')
    print('Expected · 194 s in literal title matches, 376 s in the intended group, 436 s across all five.')
    for q,g in report['grammar'].items():
        print(q, g)
    for name, result in report.items():
        if name=='grammar':
            continue
        print('\n'+name)
        if 'summary' in result:
            r = result['summary']
            print('Expected 420 visits, 408 distinct titles, garden group 825 s, total 2461 s.')
            print(r['fact'],r['warning'])
            print('Distinct labels sent to simulated embedder',len(set(sum(r['embedded'],[]))))
            continue
        r = result['subject']
        print('Local search',r['retrieval'],r['warning'])
        print('Embedding inputs',r['embedded'])
        if 'query_cosine' in r:
            print('Query-to-title cosine scores (not probabilities)',r['query_cosine'])
        print('Selected evidence',r['facts'])
        print('Answer',r['fact'],r['interpretation'])
        if 'review_labels' in r:
            print('Preview only',r['review_labels'])
        for key in ('first','duration','hinglish','english','before','unfiltered'):
            print(key,result[key]['fact'])
        for q,part in zip(RELATED,result.get('relations',[])):
            print(q, part['fact'])
    print('\nA successful exit means the diagnostic finished. Compare behavior with the acceptance criteria.')


if __name__ == '__main__':
    main()
