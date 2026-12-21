"""Bounded English ranking. Scores stay in the ranking process."""
from collections import Counter
from contextlib import closing
from itertools import combinations
import math
import sqlite3
import time

from .engine import lexical, usable, normalized, EMBED, EMBED_MODEL, encode, ModelError, fuse
from .topics import compatible, clusters
from companion import bge_worker

# Experimental operating points, deliberately separate by embedding space.
# (topic, merge, ambiguity margin, possible). Never interpret as probabilities.
POLICY = {'bge':(.68,.72,.055,.52),'minilm':(.48,.49,.06,.32)}


def bm25(query, rows):
    """Opt-in benchmark. Keep the existing sparse baseline until validated."""
    tokens=list(dict.fromkeys(query.split()))[:12]
    if not tokens:
        return []
    def quote(s):
        return '"'+s.replace('"','""')+'"'
    expression=' OR '.join(map(quote,[' '.join(tokens),*tokens]))
    try:
        with closing(sqlite3.connect(':memory:')) as db:
            db.execute('PRAGMA temp_store=MEMORY')
            db.execute('CREATE VIRTUAL TABLE docs USING fts5(label)')
            db.executemany('INSERT INTO docs VALUES (?)',((r.content or r.label,) for r in rows))
            return [i-1 for i, in db.execute('SELECT rowid FROM docs WHERE docs MATCH ? '
                                            'ORDER BY bm25(docs) ASC,rowid',(expression,))]
    except sqlite3.Error:
        return None


def label(r):
    return (r.content or r.label).casefold()


def sample(rows, ranked, limit):
    counts=Counter(label(r) for r in rows if r.model)
    pool=sorted((i for i,r in enumerate(rows) if r.model),key=lambda i:rows[i].at)
    if not pool:
        return []
    anchors=[i for i in ranked if rows[i].model][:4]
    neighbors=[i+d for i in anchors for d in (-1,1) if 0<=i+d<len(rows)]
    spread=[pool[(len(pool)-1)*n//4] for n in range(5)]
    returns=sorted(pool,key=lambda i:(-counts[label(rows[i])],-rows[i].seconds))
    order=anchors+neighbors[:2]+spread+returns[:3]+neighbors+returns
    return list(dict.fromkeys(label(rows[i]) for i in order if rows[i].model))[:limit]


def matrix(backend,labels,topic,embed):
    if backend=='bge':
        result=bge_worker.score(labels,topic)
        pairs=dict(zip(combinations(labels,2),result['pairs'],strict=True))
        return result['query'],pairs,result['truncated']
    inputs=([topic] if topic else [])+labels
    result=embed(EMBED,encode(dict(model=EMBED_MODEL,input=inputs,truncate=False,keep_alive=0)))
    vectors=list(map(normalized,result['embeddings']))
    if len(vectors)!=len(inputs) or len({len(v) for v in vectors})!=1:
        raise ValueError
    def dot(x,y):
        return math.fsum(a*b for a,b in zip(x,y))
    vs=vectors[-len(labels):]
    return ([dot(vectors[0],x) for x in vs] if topic else [],
            {k:dot(*pair) for k,pair in zip(combinations(labels,2),combinations(vs,2))},0)


def linkage(rows, indexes, similarity, threshold, margin):
    """Average linkage over a bounded window. Require cross-support at both ends."""
    groups=[[i] for i in indexes]
    while len(groups)>1:
        best=None
        for a,b in combinations(range(len(groups)),2):
            x,y=groups[a],groups[b]
            if not compatible([rows[i] for i in x+y]):
                continue
            cross=[similarity(label(rows[i]),label(rows[j])) for i in x for j in y]
            if min(cross)<threshold-margin:
                continue
            mean=sum(cross)/len(cross)
            if mean>=threshold and (not best or mean>best[0]):
                best=mean,a,b
        if not best:
            break
        _,a,b=best
        groups[a]+=groups.pop(b)
    return [g for g in groups if len(g)>1]


def rank(job, rows, embed, *, trace=None, policy=None, weight=1.15, full=False, sparse='tfidf'):
    now=int(time.time())
    ids=[i for i,r in enumerate(rows) if usable(r,now)]
    rows=[rows[i] for i in ids]
    backend='bge' if job['semantic']=='bge' else 'minilm'
    cutoff,merge,margin,possible=policy or POLICY[backend]
    words=job.get('keywords',[])
    broad=job.get('broad') or job.get('overview') or not words
    query=job['question']
    topic='' if broad else job.get('topic') or ' '.join(words)
    scores=lexical(topic,rows)
    order=sorted(range(len(rows)),key=lambda i:(-rows[i].goal_match,-rows[i].direct,-scores[i],-rows[i].at))
    lex=[i for i in order if scores[i] or rows[i].goal_match]
    if sparse=='fts' and topic:
        fts=bm25(topic,rows)
        if fts is not None:
            lex=fts
    labels=sample(rows,lex,16 if backend=='bge' else 12)
    pairs={}
    relevance={}
    warning=''
    truncated=0
    mode='lexical'
    windows=[]
    if job['semantic'] and labels:
        try:
            text={label(r):r.content or r.label for r in rows if r.model}
            # Bound long-day discovery to two stratified windows and one
            # representative comparison. No cross-window chain expansion.
            if broad and backend=='bge' and len(text)>16:
                ordered=sorted((i for i,r in enumerate(rows) if r.model), key=lambda i:rows[i].at)
                cut=len(ordered)//2
                windows=[sample([rows[i] for i in part],[],16)
                         for part in (ordered[:cut],ordered[cut:])]
            for batch in [*windows,labels]:
                q,raw_pairs,n=matrix(backend,[text[k] for k in batch],query if full and topic else topic,embed)
                pairs.update({(a.casefold(),b.casefold()):v for (a,b),v in raw_pairs.items()})
                truncated+=n
                relevance.update(zip(batch,q))
            labels=list(dict.fromkeys(labels+[k for batch in windows for k in batch]))
            mode='local-'+backend
        except (bge_worker.Unavailable,ModelError) as exc:
            warning='Keyword search used · '+str(exc)
        except (ValueError,KeyError,TypeError,ArithmeticError,OSError):
            warning='Keyword search used · invalid local model response'
    if mode=='lexical':
        pairs.clear()
        relevance.clear()
        truncated=0
    def sim(a,b):
        return pairs.get((a,b),pairs.get((b,a),-1))
    scored=[i for i in order if rows[i].model and label(rows[i]) in labels and mode!='lexical']
    semantic=sorted(scored,key=lambda i:-relevance[label(rows[i])]) if relevance else []
    ranked=fuse(lex,semantic,weight)
    distinct=list({label(rows[i]):i for i in reversed(scored)}.values())
    groups=linkage(rows,distinct,sim,merge,margin)
    # A score from the same space can corroborate two different titles.
    # Identical text is not an independent witness.
    if len(rows)==2 and label(rows[0])==label(rows[1]) and not rows[0].group:
        groups=[]
    if broad:
        for _,group in clusters(rows,set()):
            if not any(set(group)&set(other) for other in groups):
                groups.append(list(group))
        goals={}
        for i,r in enumerate(rows):
            if r.group:
                goals.setdefault((r.segment,r.group),[]).append(i)
        for group in goals.values():
            if len(group)>1 and compatible([rows[i] for i in group]):
                groups=[g for g in groups if not set(g)&set(group)]
                groups.append(list(group))
        groups.sort(key=lambda g:(any(rows[i].marked or rows[i].group for i in g),
                    sum(rows[i].seconds for i in g),len(g),max(rows[i].at for i in g)),reverse=True)
    core=[i for i,r in enumerate(rows) if r.direct or r.goal_match]
    frozen={label(rows[i]) for i in core if rows[i].model}
    accepted=[]
    uncertain=[]
    if broad and groups:
        accepted=groups[0]
    if not broad and not frozen:
        # A named query with no literal anchor needs independent agreement.
        candidates=[g for g in groups if all(relevance.get(label(rows[i]),-1)>=cutoff for i in g)]
        if len(candidates)==1:
            accepted=candidates[0]
    for i in ranked:
        r=rows[i]
        key=label(r)
        score=relevance.get(key,-1)
        support=sorted([sim(key,k) for k in frozen if k!=key],reverse=True)
        competing=max((sim(key,k) for k in labels if k!=key and k not in frozen),default=-1)
        if (not broad and i in scored and i not in core+accepted and
                compatible([rows[j] for j in core+accepted+[i]])):
            if (len(support)>=2 and score>=cutoff and support[0]>=merge and
                    support[1]>=merge-margin and support[0]-competing>=margin):
                accepted.append(i)
            elif score>=possible and (support or score>=cutoff):
                uncertain.append(i)
    if not broad:
        positions={i:n for n,i in enumerate(ranked)}
        accepted.sort(key=lambda i:positions.get(i,len(rows)))
    included=set(core+accepted)
    visible=(accepted if broad else [i for i in ranked if i in included])[:4]
    if trace is not None:
        for i,r in enumerate(rows):
            key=label(r)
            trace.append(dict(index=i,eligible=r.model,lex=lex.index(i)+1 if i in lex else None,
                ranked=ranked.index(i)+1 if i in ranked else None,embedded=i in scored,
                query=relevance.get(key),nearest=sorted(((sim(key,k),j) for j,k in enumerate(labels)
                    if key!=k and sim(key,k)>-1),reverse=True)[:2],
                support=sorted([sim(key,k) for k in frozen if k!=key],reverse=True)[:2],
                decision='direct' if i in core else 'supported' if i in accepted else
                    'possible' if i in uncertain else 'unscored' if i not in scored else 'insufficient',
                seconds=r.seconds if i in core+accepted else 0,visible=i in visible))
    def original(indexes):
        return [ids[i] for i in indexes]
    return dict(refs=[rows[i].ref for i in visible],retrieval=mode,warning=warning,
                embedded=len(labels) if mode!='lexical' else 0,truncated=truncated,
                decision=dict(accepted=original(accepted),possible=original(uncertain),
                              groups=[original(g) for g in groups[:4]]))
