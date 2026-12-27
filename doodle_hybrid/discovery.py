"""Bounded English ranking. Scores stay in the ranking process."""
from collections import Counter
from contextlib import closing
from itertools import combinations
import math
import re
import sqlite3
import time

from .engine import lexical, usable, normalized, EMBED, EMBED_MODEL, encode, ModelError, fuse, terms, matching_terms
from .topics import compatible, clusters
from companion import bge_worker

# Experimental operating points, deliberately separate by embedding space.
# (topic, merge, ambiguity margin, possible). Never interpret as probabilities.
# BGE query and merge breakpoints from the English development/validation
# pilot. Keep a separate margin for contrast against competing groups.
POLICY = {'bge':(.623,.653,.055,.52),'minilm':(.48,.49,.06,.32)}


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


def centroid(key, members, sim):
    """Cosine to the mean of unit vectors, using only the existing Gram matrix."""
    other = [sim(key,k) for k in members]
    internal = [sim(a,b) for a,b in combinations(members,2)]
    if not other or min(other+internal) <= -1:
        return -1  # Missing cross-window comparisons cannot support a link.
    norm2 = len(members) + 2*math.fsum(internal)
    return min(1., math.fsum(other)/math.sqrt(norm2)) if norm2 > 0 else -1


def bge_groups(rows, distinct, groups, sim, policy):
    """Discover contrastive pairs, then compare each singleton to frozen cores."""
    _, merge, margin, floor = policy
    keys = {i:label(rows[i]) for i in distinct}
    remaining = set(distinct).difference(*groups)
    neighbors = {}
    for i in distinct:
        neighbors[i] = sorted(((sim(keys[i],keys[j]),j) for j in distinct
                               if i!=j and rows[i].segment==rows[j].segment
                               and sim(keys[i],keys[j]) > -1),reverse=True)
    # A lower absolute score is useful only with a clear local contrast.
    # Do not choose a pair from a uniformly weak or unscored neighborhood.
    for i in distinct:
        near = neighbors[i]
        if i not in remaining or len(near)<2:
            continue
        score,j = near[0]
        if (j not in remaining or len(neighbors[j])<2 or neighbors[j][0][1]!=i
                or not compatible([rows[i],rows[j]])):
            continue
        background = max(near[-1][0],neighbors[j][-1][0])
        # In a tight neighborhood the best pair may be only modestly
        # stronger than background. Require a third independent witness
        # and an outside comparison before relaxing the pair margin.
        supported = (len(near) >= 3 and score >= background+margin and
                     any(k in remaining and k != j and
                         min(v, sim(keys[j], keys[k])) >= max(background+margin/2, floor+margin)
                         and compatible([rows[i],rows[j],rows[k]])
                         for v,k in near[1:]))
        if score >= floor+margin and (score >= background+2*margin or supported):
            groups.append([i,j])
            remaining.difference_update((i,j))

    cores = [tuple(g) for g in groups]
    core_keys = [[keys[j] for j in g] for g in cores]
    possible = {}
    proposals = []
    for i in sorted(remaining):
        choices = []
        for n,group in enumerate(cores):
            if not compatible([rows[j] for j in (*group,i)]):
                continue
            support = sorted((sim(keys[i],k) for k in core_keys[n]),reverse=True)
            affinity = centroid(keys[i],core_keys[n],sim)
            # Large cores inflate centroid similarity for generic titles.
            # Require two near-merge witnesses before expanding one further.
            if (affinity < floor or support[1] < floor-margin or
                    (len(group)>2 and support[1] < merge-margin)):
                continue
            # Resumption can break a close call, never supply a missing witness.
            times = [rows[j].at for j in group]
            resumed = min(times)<rows[i].at<max(times)
            choices.append((affinity,n,support,resumed))
        if not choices:
            continue
        affinity,n,support,resumed = max(choices)
        competitor = max((v for v,j in neighbors[i] if j not in cores[n]),default=-1)
        competitor = max(competitor,max((a for a,g,_,_ in choices if g!=n),default=-1))
        contrast = margin*(.75 if resumed else 1)
        # With no outside contrast require the full absolute operating point.
        threshold = merge if competitor<0 else max(floor+margin,competitor+contrast)
        # A weaker second witness still supports membership when even that
        # edge is clearly stronger than every outside alternative.
        corroborated = (support[1] >= floor or
                        (competitor >= 0 and support[1] >= competitor+contrast and
                         affinity >= competitor+2*margin))
        # A reciprocal edge can rescue an asymmetric triangle. Both edges
        # must beat the rival, with a full two margins on the mean direction.
        if not corroborated and len(cores[n]) == 2 and competitor >= 0:
            anchor = max(cores[n], key=lambda j: sim(keys[i], keys[j]))
            rival = max((v for v,j in neighbors[anchor] if j not in cores[n] and j != i), default=-1)
            corroborated = (support[1] > competitor and affinity >= competitor + 2*margin
                            and support[0] >= max(merge-margin, rival+margin, competitor+2*margin))
        # A high-scoring rival can itself be generic. Allow a close call
        # only when the candidate and one anchor independently prefer each
        # other over every alternative outside the pair. Require full
        # centroid support and independent evidence from the other anchor.
        reciprocal = False
        if len(cores[n]) == 2 and support[1] >= floor and affinity >= merge:
            anchor = max(cores[n],key=lambda j:sim(keys[i],keys[j]))
            reciprocal = (support[0] > competitor and support[0] >= merge-margin
                          and all(v+margin <= support[0] for v,j in neighbors[anchor]
                                  if j not in cores[n] and j != i))
        # A centroid grows more permissive with group size. No weak edge
        # should get into a large core just because the mean is high.
        coherent = len(cores[n]) == 2 or support[-1] >= merge-margin
        if (coherent and (affinity >= threshold or reciprocal)
                and support[0] >= floor+margin and corroborated
                and support[-1] >= floor-margin):
            proposals.append((min(support[1],merge-margin),affinity-max(0,competitor),n,i))
        elif support[0] >= floor+margin and affinity >= competitor:
            possible[i] = groups[n]

    # Two weak additions can compete for the same anchors without being
    # related to one another. Prefer a stronger second witness up to the
    # near-merge threshold. Once both qualify, local contrast breaks the tie.
    # Other proposals may veto an addition, never supply missing support.
    for _,_,n,i in sorted(proposals, reverse=True):
        conflict = any(sim(keys[i],keys[j]) < merge-margin
                       for j in groups[n][len(cores[n]):])
        if compatible([rows[j] for j in groups[n]+[i]]):
            if conflict:
                possible[i] = groups[n]
            else:
                groups[n].append(i)
    return possible


def resolve_rivals(rows, distinct, groups, possible, sim, policy):
    """Break close semantic ties with one uninterrupted return to a topic.

    A proposed replacement must be supported by both original observations
    and prefer them over outside evidence. Never iterate on a revised group.
    """
    _, merge, margin, floor = policy
    occupied = {i for group in groups for i in group}
    for group in groups:
        if len(group) < 3 or any(rows[i].marked or rows[i].group for i in group):
            continue
        ordered = sorted((i for i in distinct if rows[i].segment == rows[group[0]].segment),
                         key=lambda i:rows[i].at)
        if len({rows[i].at for i in ordered}) != len(ordered):
            continue
        def edge(i,j):
            return sim(label(rows[i]),label(rows[j]))
        def strength(indices):
            links = [edge(i,j) for i,j in combinations(indices,2)]
            return sum(links)/len(links)
        original = strength(group)
        choices = []
        size = len(group)
        for start in range(len(ordered)-size+1):
            run = ordered[start:start+size]
            anchors = set(group).intersection(run)
            if (len(anchors)!=size-1 or run[0] not in anchors or run[-1] not in anchors
                    or rows[run[-1]].at-rows[run[0]].at > 600):
                continue
            new, = set(run)-anchors
            if new in occupied or not compatible([rows[i] for i in run]):
                continue
            removed, = set(group)-anchors
            # The retained anchors must form a strong independent core.
            if strength(anchors) < merge:
                continue
            support = [edge(new,i) for i in anchors]
            weak,strong = min(support),max(support)
            outside = max(edge(new,i) for i in ordered if i not in run)
            score = strength(run)
            if (outside > -1 and weak >= floor and strong >= max(merge-margin,outside+margin)
                    and score >= max(merge-margin,original-margin)
                    and max(edge(removed,i) for i in anchors) <= strength(anchors)+margin):
                choices.append((score,removed,new))
        if len(choices)==1:
            _,removed,new = choices[0]
            group[group.index(removed)] = new
            occupied.add(new)
            possible.pop(new,None)
            possible[removed] = group


def group_query_cosine(group, keys, relevance, sim):
    """Cosine between query and unit-normalized sum of distinct group members."""
    distinct = list({keys[i]: i for i in group if keys[i] in relevance}.values())
    if not distinct:
        return -1
    qs = [relevance.get(keys[i], -1) for i in distinct]
    if min(qs) <= -1:
        return -1
    internal = [sim(keys[a], keys[b]) for a, b in combinations(distinct, 2)]
    if internal and min(internal) <= -1:
        return -1
    norm2 = len(distinct) + 2 * math.fsum(internal)
    return min(1.0, math.fsum(qs) / math.sqrt(norm2)) if norm2 > 0 else -1


def bge_named(rows, distinct, core, groups, sim, relevance, words, policy, *, names_file=False):
    """Evaluate against direct evidence, never expand from a newly inferred hit."""
    cutoff, merge, margin, floor = policy
    keys = {i:label(rows[i]) for i in distinct}
    anchors = list(dict.fromkeys(label(rows[i]) for i in core if rows[i].model))
    accepted, possible = [], []
    if not anchors:
        # Compare coherent groups via unit-normalized sum cosine against rivals
        # and outside singletons. Never select a group simply for being large.
        contenders = []
        for group in groups:
            scores = [relevance.get(keys[i], -1) for i in group if i in keys]
            if not scores or min(scores) < floor:
                continue
            gq = group_query_cosine(group, keys, relevance, sim)
            if gq < cutoff - margin:
                continue
            contenders.append((gq, max(scores), min(scores), group))
        contenders.sort(key=lambda item: (item[0], item[1]), reverse=True)
        grouped = {i for g in groups for i in g}
        best_singleton = max((relevance.get(keys[i], -1) for i in keys if i not in grouped), default=-1)
        if contenders:
            gq, max_q, min_q, top = contenders[0]
            rival_gq = contenders[1][0] if len(contenders) > 1 else -1
            clear_rival = rival_gq < 0 or gq - rival_gq >= margin
            strong_group = (gq >= cutoff and max_q >= cutoff and min_q >= floor and clear_rival)
            contrast_group = (gq >= cutoff - margin and min_q >= floor and clear_rival
                              and gq >= best_singleton + margin * 0.75)
            if strong_group or contrast_group:
                accepted.extend(top)
        possible = [i for i, k in keys.items() if i not in accepted and relevance.get(k, -1) >= cutoff]
        return accepted, possible

    # If every literal anchor belongs to one coherent group discovered on the
    # same evidence set (and that group aligns with the query), adopt its
    # compatible members above the floor rather than dropping them piecemeal.
    core_models = [i for i in core if rows[i].model and i in keys]
    if core_models and not names_file:
        core_groups = [g for g in groups if any(i in g for i in core_models)]
        if len(core_groups) == 1:
            g = core_groups[0]
            if (all(i in g for i in core_models) and compatible([rows[j] for j in g])
                    and group_query_cosine(g, keys, relevance, sim) >= cutoff):
                anchor_keys = list(dict.fromkeys(keys[i] for i in core_models))
                # A broad cluster can prefer a distractor with one strong
                # edge. For named queries check independent literal anchors
                # before committing to that cluster. Never expand transitively.
                if len(anchor_keys) >= 2:
                    topic = matching_terms(words)
                    grounded = []
                    for i, key in keys.items():
                        if key in anchors or not compatible([rows[j] for j in core+[i]]):
                            continue
                        # Partial wording can inflate every edge to the
                        # literal anchors without supporting the full subject.
                        if i not in g and len(topic) > 1:
                            overlap = topic & matching_terms(terms(key))
                            if overlap and overlap != topic:
                                continue
                        score = relevance.get(key, -1)
                        if score < max(floor+margin, cutoff-margin/2):
                            continue
                        edges = sorted((sim(key, k) for k in anchor_keys), reverse=True)
                        if edges[1] < merge-margin or edges[-1] < floor:
                            continue
                        rival = max((sim(key,k) for k in keys.values()
                                     if k != key and k not in anchors), default=-1)
                        if rival > edges[0]+margin:
                            continue
                        grounded.append(i)
                    if grounded and compatible([rows[j] for j in core+grounded]):
                        possible = [i for i,k in keys.items() if k not in anchors and i not in grounded
                                    and (i in g or relevance.get(k,-1) >= cutoff)
                                    and compatible([rows[j] for j in core+[i]])]
                        return grounded, possible
                for i in g:
                    if i in keys and keys[i] not in anchors:
                        q_ok = relevance.get(keys[i], -1) >= floor
                        c_ok = centroid(keys[i], anchor_keys, sim) >= floor
                        if (q_ok or c_ok) and compatible([rows[j] for j in core + accepted + [i]]):
                            accepted.append(i)
                possible = [i for i in keys if i not in core and i not in accepted
                            and keys[i] not in anchors and relevance.get(keys[i], -1) >= cutoff
                            and compatible([rows[j] for j in core + [i]])]
                return accepted, possible

    topic = matching_terms(words)
    candidates = {}
    for i,key in keys.items():
        if key in anchors or not compatible([rows[j] for j in core+[i]]):
            continue
        score = relevance.get(key,-1)
        support = sorted((sim(key,k) for k in anchors),reverse=True)
        affinity = centroid(key,anchors,sim)
        # A weak query match with no close title is negative evidence.
        # Keeping it as "possible" would hide a genuine interruption.
        if (score < floor or affinity < floor-margin or
                (score < cutoff and support[0] < floor+margin)):
            continue
        # Partial keyword overlap is weak evidence for a multi-word subject.
        partial = bool(topic & matching_terms(terms(key)))
        if partial and (score < cutoff+margin or affinity < merge):
            possible.append(i)
            continue
        candidates[i] = (score,affinity,support)

    for i,(score,affinity,support) in candidates.items():
        # Two independently supported additions can be close to each other.
        # Only use outside labels and competing groups as negative evidence.
        outside = [j for j,k in keys.items() if k not in anchors and j not in candidates
                   and rows[j].segment==rows[i].segment]
        rival = max((sim(keys[i],keys[j]) for j in outside),default=-1)
        for group in groups:
            if all(j in outside for j in group):
                rival = max(rival,centroid(keys[i],[keys[j] for j in group],sim))
        contrast = rival < 0 or affinity >= rival+margin
        strong = (score>=cutoff and affinity>=merge and support[0]>=merge-margin
                  and (len(support)>1 and support[1]>=floor or
                       len(support)==1 and score>=cutoff+margin and rival>=0))
        collective = (len(support)>=2 and support[1]>=floor and support[-1]>=floor-margin
                      and rival>=0 and affinity>=max(merge-margin,rival+margin)
                      and score>=max(floor+margin,cutoff-margin) and not topic & matching_terms(terms(keys[i])))
        if (strong or collective) and contrast and compatible([rows[j] for j in core+accepted+[i]]):
            accepted.append(i)
        else:
            possible.append(i)
    return accepted,possible


def returns(rows, indexes, scored):
    """Restore repeated visits for accounting, never count them as extra witnesses."""
    labels = {label(rows[i]) for i in indexes}
    result = list(indexes)
    for i in scored:
        if i not in result and label(rows[i]) in labels and compatible([rows[j] for j in result+[i]]):
            result.append(i)
    return result


def rank(job, rows, embed, *, trace=None, policy=None, weight=1.15, full=False, sparse='tfidf'):
    now=int(time.time())
    ids=[i for i,r in enumerate(rows) if usable(r,now)]
    rows=[rows[i] for i in ids]
    backend='bge' if job['semantic']=='bge' else 'minilm'
    policy=policy or POLICY[backend]
    cutoff,merge,margin,possible=policy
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
                ordered_batch=sorted(batch)
                q,raw_pairs,n=matrix(backend,[text[k] for k in ordered_batch],query if full and topic else topic,embed)
                pairs.update({(a.casefold(),b.casefold()):v for (a,b),v in raw_pairs.items()})
                truncated+=n
                relevance.update(zip(ordered_batch,q))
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
    bge = mode=='local-bge'
    marginal = bge_groups(rows,distinct,groups,sim,policy) if bge else {}
    if bge and len(labels) <= bge_worker.LIMIT and len(distinct) == len(rows):
        resolve_rivals(rows,distinct,groups,marginal,sim,policy)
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
        if bge:
            for group in groups:
                group[:] = returns(rows,group,scored)
        groups.sort(key=lambda g:(any(rows[i].marked or rows[i].group for i in g),
                    sum(rows[i].seconds for i in g),len(g),max(rows[i].at for i in g)),reverse=True)
    # A set of bare words supplies no context to choose a single project.
    # Confirmed memberships remain authoritative.
    if (broad and len(distinct)>=3 and all(len(label(rows[i]).split())==1 for i in distinct)
            and not any(r.group or r.marked or r.goal_match for r in rows)):
        groups.clear()
    core=[i for i,r in enumerate(rows) if r.direct or r.goal_match]
    frozen={label(rows[i]) for i in core if rows[i].model}
    accepted=[]
    uncertain=[]
    if broad and groups:
        accepted=groups[0]
        uncertain=[i for i,g in marginal.items() if g is accepted and not any(i in x for x in groups)]
    if bge and not broad:
        names_file = bool(re.search(r'(?<!\.)\b[\w-]+\.[a-z0-9]{1,5}\b', (topic + ' ' + query).casefold()))
        accepted,uncertain=bge_named(rows,distinct,core,groups,sim,relevance,words,policy,names_file=names_file)
        accepted=returns(rows,accepted,scored)
        uncertain=returns(rows,uncertain,scored)
    elif not broad and not frozen:
        # A named query with no literal anchor needs independent agreement.
        candidates=[g for g in groups if all(relevance.get(label(rows[i]),-1)>=cutoff for i in g)]
        if len(candidates)==1:
            accepted=candidates[0]
    for i in ([] if broad or bge else ranked):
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
        if broad:
            frozen={label(rows[i]) for i in accepted}
        for i,r in enumerate(rows):
            key=label(r)
            trace.append(dict(index=i,normalized=key,shortlisted=key in labels,eligible=r.model,lex=lex.index(i)+1 if i in lex else None,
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
