"""Opt-in synthetic English pilot. No desktop history or provider credentials."""
import argparse
from collections import Counter,defaultdict
from itertools import combinations
import json
import math
import os
from pathlib import Path
import resource
import statistics
import tempfile
from time import perf_counter
from unittest.mock import patch

from companion import bge_worker, configuration, inference, hybrid_worker
from doodle_hybrid import discovery as d
from doodle_hybrid.engine import Evidence

ROOT=Path(__file__).resolve().parents[1]
REQUEST=inference.request


def loopback(conn,path,data=None,key=None,limit=65536):
    if (conn.host,conn.port)!=('127.0.0.1',11434) or key or path not in (
            '/api/status','/api/tags','/api/show','/api/embed'):
        raise AssertionError('Only verified loopback embeddings allowed')
    return REQUEST(conn,path,data,key,limit)


def sessions():
    for split,topic,a,b,c in json.loads((ROOT/'tests/fixtures/english-sessions.json').read_text()):
        yield split,topic,[a,'Calendar display settings',b,c,'Window size'],{0,2,3}
        yield split,topic,['Transit map',b,a,'Printer status',c],{1,2,4}
    yield 'negative','museum',['Invoice','Concert','Printer','Laundry','Crossword'],set()
    yield 'negative','tapestry',['Weather','Carpet','Reading','Settings','Font'],set()
    yield 'ambiguous','draft',['Draft contract','Draft design','Draft roster','Clock','Labels'],set()


def metrics(c):
    def ratio(n,total):
        return round(n/total,3) if total else None
    tp,fp,fn=c['tp'],c['fp'],c['fn']
    return dict(c,precision=ratio(tp,tp+fp),recall=ratio(tp,tp+fn),
                F1=ratio(2*tp,2*tp+fp+fn),recall4=ratio(c['hits4'],tp+fn),
                poolRecall=ratio(c['pool'],tp+fn),pairF1=ratio(2*c['pairs'],2*c['pairs']+
                c['false_merges']+c['missed_pairs']),clarificationRate=ratio(c['clarifications'],c['positive']))


def record(c,want,found,top,seconds,embedded,broad,eligible):
    c.update(n=1,tp=len(want&found),fp=len(found-want),fn=len(want-found),
             missed_s=sum(seconds[i] for i in want-found),extra_s=sum(seconds[i] for i in found-want),
             hits4=len(want&set(top[:4])),pool=len(want&eligible),eligible=len(eligible),embedded=embedded,
             positive=int(bool(want)),complete=int(bool(want) and want==found),
             clarifications=int(bool(want) and not found),
             negative=int(not want),correct_empty=int(not want and not found))
    if broad:
        pred=set(combinations(sorted(found),2))
        gold=set(combinations(sorted(want),2))
        c.update(pairs=len(pred&gold),false_merges=len(pred-gold),missed_pairs=len(gold-pred))


def timings(times):
    return {k:dict(n=len(t),p50=round(statistics.median(t),3),p95=round(sorted(t)[math.ceil(len(t)*.95)-1],3))
            for k,t in times.items()}


def candidates(policy,queries,similarities):
    """Bounded grid derived from all development sessions, before validation."""
    def points(values,percentiles,low,high):
        ordered=sorted(values)
        return {round(max(low,min(high,ordered[int((len(ordered)-1)*p)])),3) for p in percentiles}
    if not queries or not similarities:
        return [policy]
    topic,merge,margin,floor=policy
    topics=points(queries,(.1,.25,.5),.5,.9)|{topic}
    merges=points(similarities,(.25,.5,.75),.52,.95)|{merge}
    floors=points(similarities,(.1,.25),.4,.62)|{floor}
    return [policy]+sorted({(q,m,g,f) for q in topics for m in merges for g in (.035,margin,.08)
                            for f in floors if f+g<=min(q,m)}-{policy})


def discovery_cases():
    """Reuse only fictional filenames. Retries in the report are one test item."""
    report=json.loads((ROOT/'tests/fixtures/desktop-2026-12-21.json').read_text())
    for i in range(1,10):
        labels=list(dict.fromkeys(r['name'] for r in report['windows'] if r['group']==f'D{i}'))
        if len(labels)!=4:
            raise ValueError('Incomplete four-document fixture')
        yield labels


def evaluate(backend,verbose):
    from tests.test_phase57 import Queries, question, A
    from tests.test_ai_replay import Replay
    from tools import phase5_probe as probe
    def load(c,*args):
        from types import SimpleNamespace
        Queries.load(SimpleNamespace(c=c,assertTrue=c.assertTrue),*args)
    counts=defaultdict(Counter)
    times=defaultdict(list)
    seconds=[60,90,75,45,60]
    matrix=d.matrix
    calls=Counter()
    samples={}
    def capture(engine,labels,topic,embed):
        key=engine,tuple(labels),topic
        if key not in samples:
            start=perf_counter()
            samples[key]=matrix(engine,labels,topic,embed)
            times['model_ms'].append((perf_counter()-start)*1000)
            calls[len(labels)]+=1
        return samples[key]
    def ask(c,q,name):
        start=perf_counter()
        reply=c.ask(question=q,englishVersion=1,**c.dates)
        times[name].append((perf_counter()-start)*1000)
        if 'answer' not in reply:
            raise RuntimeError('Service did not produce an answer')
        return reply
    def setup(c):
        c.setUp()
        c.preferences.get_string.side_effect=lambda k:backend if k=='hybrid-backend' else ''
        if backend=='minilm':
            c.http.side_effect=loopback
    def close(c):
        c.keys.assert_not_called()
        if backend!='minilm':
            c.http.assert_not_called()
        c.doCleanups()
        samples.clear()
    # Explicitly labeled engineering regressions, separate from the pilot.
    for name,labels,q in [('photography',probe.LABELS,probe.QUESTION),
            ('bread',None,question(2)),('laptop',None,question(39))]:
        c=Replay()
        try:
            setup(c)
            if labels:
                probe.populate(c,False)
            elif name=='bread':
                load(c)
            else:
                load(c,
                             ['Notebook processor comparison','Cricket highlights','Comparing gaming laptops',
                              'Restaurant menus','Laptop price comparison'],[120,60,120,60,120])
            r=ask(c,q,'regression')
            initial=r.get('measurement',{})
            print(name,'automatic_s',initial.get('seconds'),'possible_s',initial.get('possible'),
                  'actual',r['answer']['retrieval'])
            if verbose and c.jobs:
                job=c.jobs[0]
                trace=[]
                d.rank(job,[Evidence(**r) for r in job['rows']],hybrid_worker.embed,trace=trace)
                print('synthetic trace',trace,r['answer']['fact'])
            desired={'photography':set(probe.LABELS[:4]),'bread':set(A[:4]),
                     'laptop':{'Notebook processor comparison','Comparing gaming laptops','Laptop price comparison'}}[name]
            for i,m in enumerate(r.get('members',[])):
                if m['included']!=(m['label'] in desired):
                    r=c.ask('adjust',revision=r['revision'],index=i)
            if name=='laptop':
                print('interruptions after confirmation',ask(c,'What interrupted my research?','interruptions')['answer']['fact'])
            print('after available corrections_s',r.get('measurement',{}).get('seconds'))
        finally:
            close(c)
    groups=agreement=0
    for i in range(20,29):
        c=Replay()
        try:
            setup(c)
            labels=question(i).split(', ')+['Transit timetable','Text size preferences']
            load(c,labels)
            outcomes=[]
            for q in ('What was I exploring?','What was I working on?'):
                r=ask(c,q,'discovery')
                ids={labels.index(m['label']) for m in r.get('members',[]) if m['included']}
                groups+=int(ids=={0,1,2})
                outcomes.append(ids)
            agreement+=int(outcomes[0]==outcomes[1] and bool(outcomes[0]))
        finally:
            close(c)
    print('original broad exact',groups,'/18 nonempty agreement',agreement,'/9')
    # Raw variants reuse only this synthetic session's matrices in the benchmark.
    policy=d.POLICY.get(backend)
    settings=[policy]
    development_queries,development_pairs=[],[]
    frozen=None
    def cost(p):
        c=counts['validation/'+str(p)]
        return (10*c['tp']<9*(c['tp']+c['fp']),
                c['missed_s']+3*c['extra_s']+30*(c['false_merges']+c['missed_pairs']),-c['complete'])

    for split,topic,labels,want in sessions():
        if split=='validation' and development_queries:
            settings=candidates(policy,development_queries,development_pairs)
            development_queries.clear()
        if split=='held-out' and policy and frozen is None:
            frozen=min(settings,key=cost)
            print('validation choice',frozen,'production pilot',policy)
        c=Replay()
        try:
            setup(c)
            load(c,labels)
            q='What was I researching about '+topic+'?'
            for broad,prompt in [(False,q),(True,'What was I exploring?')]:
                if broad and not want:
                    continue
                samples.clear()
                with patch.object(d,'matrix',capture):
                    r=ask(c,prompt,'first')
                samples.clear()
                with patch.object(d,'matrix',capture):
                    repeated=ask(c,prompt,'repeat')
                if backend!='keywords' and any(a['answer']['retrieval'] not in ('Local MiniLM','Local BGE Small English')
                                               for a in (r,repeated)):
                    raise RuntimeError('Backend unavailable during pilot')
                job=c.jobs[-1]
                rows=[Evidence(**x) for x in job['rows']]
                lookup=lambda i:labels.index(rows[i].label)
                indexes={lookup(i) for i in range(len(rows))}
                aggregate=counts[split+('/discovery' if broad else '/service')]
                actual={labels.index(m['label']) for m in r.get('members',[]) if m['included']}
                if not broad and actual:
                    before=len(c.jobs)
                    follow=ask(c,'How long did I spend on it?','followup')
                    aggregate.update(followups=1,reranked=len(c.jobs)-before,stable=int(follow.get('measurement',{}).get('seconds')==
                                     sum(seconds[i] for i in actual)))
                corrected=follow if not broad and actual else repeated
                if not broad and want:
                    for index,m in enumerate(corrected.get('members',[])):
                        if m['included']!=(labels.index(m['label']) in want):
                            corrected=c.ask('adjust',revision=corrected['revision'],index=index)
                    aggregate.update(corrected_exact=int(corrected.get('measurement',{}).get('seconds')==
                                                       sum(seconds[i] for i in want)))
                def variant(method,found,top,embedded=0):
                    record(counts[split+'/'+method],want,found,top,seconds,embedded,broad,indexes)
                with patch.object(d,'matrix',capture):
                    trace=[]
                    result=d.rank(job,rows,None,trace=trace,policy=policy)
                    top=[lookup(t['index']) for t in sorted(trace,key=lambda t:t['ranked'] or 999) if t['ranked']]
                    if broad:
                        top=[lookup(i) for i in result['decision']['accepted']]
                    variant('discovery' if broad else 'service',actual,top,result['embedded'])
                    if frozen and split=='held-out':
                        v=d.rank(job,rows,None,policy=frozen)['decision']
                        found={lookup(i) for i in v['accepted']}|{lookup(i) for i,x in enumerate(rows) if x.direct}
                        frozen_top=[lookup(i) for i in v['accepted']] if broad else top
                        variant('frozen-discovery' if broad else 'frozen-named',found,frozen_top,result['embedded'])
                    if verbose:
                        print(split,topic,trace,r['answer']['fact'])
                        print('scenario',json.dumps(dict(split=split,topic=topic,
                            question='broad' if broad else 'named',
                            correct=len(actual & want),extra=len(actual-want),missed=len(want-actual),
                            missed_s=sum(seconds[i] for i in want-actual),
                            extra_s=sum(seconds[i] for i in actual-want),
                            clarified=bool(r.get('ambiguous') or r.get('choices')),
                            corrected_exact=None if broad or not want else
                                corrected.get('measurement',{}).get('seconds')==sum(seconds[i] for i in want),
                            stable=actual=={labels.index(m['label']) for m in repeated.get('members',[]) if m['included']})))
                    if not broad:
                        for method in ['tfidf','fts']:
                            start=perf_counter()
                            if method=='fts':
                                ranks=d.bm25(topic,rows)
                                if ranks is None:
                                    continue
                            else:
                                scores=d.lexical(topic,rows)
                                ranks=[i for i in sorted(range(len(rows)),key=lambda i:-scores[i]) if scores[i]]
                            times[method].append((perf_counter()-start)*1000)
                            ranked=list(map(lookup,ranks))
                            variant(method,set(ranked[:4]),ranked)
                        if policy:
                            for method,options in [('semantic',{}),('equal',dict(weight=1)),('weighted',{}),('full',dict(full=True))]:
                                trace=[]
                                d.rank(job,rows,hybrid_worker.embed,
                                       trace=trace,**options)
                                rank=[lookup(t['index']) for t in sorted(trace,key=lambda t:
                                      -t['query'] if method=='semantic' else t['ranked'] or 999)]
                                variant(method,set(rank[:4]),rank,result['embedded'])
                    if policy and split=='validation':
                        for candidate in settings:
                            v=d.rank(job,rows,None,policy=candidate)['decision']
                            found={lookup(i) for i in v['accepted']}|{lookup(i) for i,x in enumerate(rows) if x.direct}
                            variant(str(candidate),found,top,result['embedded'])
                    if backend=='bge' and split=='development' and not broad:
                        batch=next(iter(samples.values()))
                        q_scores,pair_scores,_=batch
                        # The model order comes from the batch, not the SQLite row order.
                        ordered=next(iter(samples))[1]
                        desired={labels[i] for i in want}
                        development_queries.extend(v for label,v in zip(ordered,q_scores) if label in desired)
                        development_pairs.extend(v for (a,b),v in pair_scores.items() if {a,b}<=desired)
        finally:
            close(c)
    if backend=='bge' and frozen:
        for number,labels in enumerate(discovery_cases(),1):
            c=Replay()
            try:
                setup(c)
                load(c,labels,[5]*len(labels))
                for name, thresholds in [('default/D1-D9', policy), ('D1-D9', frozen)]:
                    outcomes=[]
                    with patch.object(configuration,'bge_policy',return_value=thresholds):
                        for prompt in probe.RELATED:
                            c.ask('cancel')
                            r=ask(c,prompt,'four_document_replay')
                            if r['answer']['retrieval']!='Local BGE Small English':
                                raise RuntimeError('BGE unavailable during discovery replay')
                            outcomes.append({labels.index(m['label']) for m in r.get('members',[]) if m['included']})
                    found=outcomes[0]
                    record(counts[name],{0,2,3},found,sorted(found),[5]*4,4,True,set(range(4)))
                    counts[name].update(consistent=int(outcomes[0]==outcomes[1]))
                    print(name, 'D'+str(number),'selected positions',[[i+1 for i in sorted(s)] for s in outcomes])
            finally:
                close(c)
    print(json.dumps({k:metrics(c) for k,c in counts.items() if '/(' not in k},indent=2))
    print('milliseconds',timings(times),'batches by label count',dict(calls),
          'harness peak MiB',round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2),
          'child peak MiB',round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss/1024,2))
    if backend=='bge' and frozen:
        # Hold-out evidence is a release gate, never an input to threshold selection.
        def passes(c):
            return (c['tp']>0 and 10*c['tp']>=9*(c['tp']+c['fp'])
                    and 100*c['tp']>=85*(c['tp']+c['fn']))
        broad=counts['D1-D9']
        named=counts['held-out/service']
        if (broad['complete']>=8 and broad['consistent']==9 and passes(broad)
                and named['corrected_exact']==named['positive'] and not named['reranked']
                and named['stable']==named['followups']>0
                and passes(counts['held-out/frozen-named']) and passes(counts['held-out/frozen-discovery'])):
            return frozen


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--synthetic',action='store_true',required=True)
    parser.add_argument('--backend',choices=['keywords','bge','minilm'],required=True)
    parser.add_argument('--trace',action='store_true')
    parser.add_argument('--save-calibration',action='store_true',
                        help='Save only a passing BGE threshold profile in the user configuration')
    args=parser.parse_args()
    if args.save_calibration and args.backend!='bge':
        parser.error('--save-calibration requires --backend bge')
    if args.backend=='bge':
        print('Pinned BGE',bge_worker.REV,'CLS or sentence · L2 · 128 tokens')

        try:
            bge_worker.check()
        except bge_worker.Unavailable as e:
            raise SystemExit(str(e))
    with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,HOME=tmp,XDG_DATA_HOME=tmp,
        XDG_CONFIG_HOME=tmp,XDG_STATE_HOME=tmp,XDG_CACHE_HOME=tmp,GSETTINGS_BACKEND='memory',
        DISPLAY='',WAYLAND_DISPLAY='',DBUS_SESSION_BUS_ADDRESS='unix:path=/dev/null'):
        choice=evaluate(args.backend,args.trace)
    if args.save_calibration:
        if not choice:
            raise SystemExit('Calibration gates missed. No settings changed.')
        configuration.save_bge_policy(choice)
        print('Saved BGE thresholds',choice)


if __name__=='__main__':
    main()
