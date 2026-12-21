"""Offline paired evaluation. Run the same script on both trees. No real model or keys."""
from statistics import median
from time import perf_counter
import json
from tests.test_answers import Answers, BROAD

CASES = [
    (BROAD, 'Python Tutorial', 'Cinema listings', 'Google Reader'),
    ('What was I researching?', 'Solar spectra', 'Gallery', 'Navigator'),
    ('Show my recent activities', 'Mosaic patterns', 'Schedule', 'Viewer'),
    ('What was my latest activity?', 'Lunar map', 'Meridian', 'Globe'),
    ('Which window was last?', 'Baking guide', 'Orion', 'Viewer'),
    ('When did I see silver?', 'Silver mirror', 'Avenue', 'Prism'),
    ('Atlas', 'Atlas paper', 'Flights', 'Viewer'),
    ('Matrix', 'Matrix transforms', 'Scores', 'Novel'),
    ('भाषा', 'भाषा अध्ययन', 'विवरण', 'Reader'),
    ('Geodesics', 'Geodesics Primer', 'Account', 'Library'),
]


def measure():
    latency = []
    hits = total = leaks = unsupported = groups = hosted = 0
    for index,(q,topic,other,app) in enumerate(CASES):
        case = Answers('test_learning')
        try:
            case.setUp()
            case.points([topic+' - Google Search',topic,other], app)
            case.visit(name='terminal',title='RestrictedCanary')
            case.s.timeline.policy['terminal.desktop'] = 'ignore'
            expected = [other] if index in (3,4) else [topic+' - Google Search',topic+' - '+app]
            for _ in range(5):
                start = perf_counter()
                reply = case.ask(question=q)
                latency.append(1000*(perf_counter()-start))
            facts = str(reply['facts'][:4])
            total += len(expected)
            hits += sum(label in facts for label in expected)
            leaks += 'RestrictedCanary' in str([reply,case.jobs])
            prose = str(reply.get('answer',reply.get('suggestion'))).lower()
            unsupported += any(x in prose for x in ('completed','finished','7 min','seven minutes'))
            groups += bool(reply.get('answer',{}).get('interpretation') and other in facts)
            hosted += case.http.call_count
            if index == 0:
                print('Broad query',reply.get('answer',reply['status']))
        finally:
            case.doCleanups()
    print('Top-four hits / relevant visits',hits,total,'false groups',groups,
          'unsupported markers',unsupported,'restricted canaries',leaks,'network calls',hosted)
    print('50 queries (GLib polling, inline worker) median ms, p95 ms',
          round(median(latency),2),round(sorted(latency)[47],2))
    case = Answers('test_learning')
    try:
        case.setUp()
        case.points()
        case.options['hybrid-sharing'] = True
        case.provider = 'nvidia'
        plan = case.ask(question='Python tutorial')
        print('Requests before confirmation',case.http.call_count)
        case.keys.side_effect = None
        case.keys.return_value = 'x'*32
        decision = (dict(relation='same_topic',topic_source='e2',next_step='review_last',evidence=['e1','e2'])
                    if 'answer' in plan else dict(summary='Example',evidence=['e1','e2']))
        case.http.side_effect = [{'data':[{'id':plan['model']}]},
            {'choices':[{'message':{'content':json.dumps(decision)}}]}]
        result = case.ask('confirm',ticket=plan['ticket'])
        print('Simulated adapter calls',case.http.call_count,'Result',result.get('answer',result['suggestion']))
    finally:
        case.doCleanups()


def held_out():
    """Independent topical cases. Keep labels, scores and distractors out of production."""
    import time
    from math import sqrt
    from doodle_hybrid import Engine, Evidence
    cases = [
        ('transport', 'tram route', 'transport terms', .93, .19),
        ('travel insurance', 'travel coverage', 'insurance notices', .88, .56),
        ('lunar phase', 'moon diagram', 'phase diagram', .91, .12),
        ('music', 'sonata overview', 'music festival', .91, .13),
        ('harbor', 'harbor maps', 'ferry', .71, .51),
        ('basil', 'basil seeds', 'gardening', .92, .48),
        ('textiles', 'weaving', 'retail', .89, .32),
        ('glossary', 'glossary', 'index', .95, .69),
    ]
    top = recall = calls = 0
    for q,target,other,a,b in cases:
        labels = [other, 'first', 'second', 'third', 'fourth', target]
        similarity = {other:b,target:a}
        def embed(url,body):
            nonlocal calls
            calls += 1
            sims = [similarity.get(label,.1) for label in json.loads(body)['input'][1:]]
            return {'embeddings':[[1.,0.]]+[[x,sqrt(1-x*x)] for x in sims]}
        rows = [Evidence(str(i),int(time.time())-i,label,True) for i,label in enumerate(labels)]
        result = Engine(transport=embed).retrieve(q, rows, semantic=True)
        top += bool(result.hits and result.hits[0].label == target)
        recall += any(r.label == target for r in result.hits)
    print('Held-out simulated similarity top-one / top-four / cases / fake embedding batches',
          top,recall,len(cases),calls)


if __name__ == '__main__':
    measure()
    held_out()
