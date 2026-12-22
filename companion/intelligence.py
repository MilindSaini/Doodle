"""Request-local grouping and interval accounting. No I/O or model access."""
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta

from doodle_hybrid.topics import compatible


def elapsed(seconds):
    return f'{int(seconds)//60} min {int(seconds)%60} s'


def clip(raw, row, words):
    start, end = row.at, raw['end_s']
    if words & {'morning','afternoon','evening'}:
        a,b = (0,12) if 'morning' in words else (12,18) if 'afternoon' in words else (18,24)
        day = datetime.fromtimestamp(start).replace(hour=0, minute=0, second=0, microsecond=0)
        start = max(start, int((day+timedelta(hours=a)).timestamp()))
        end = min(end, int((day+timedelta(hours=b)).timestamp()))
    return start, end


class Day:
    """Ascending sweep. Give each second to the active interval reaching furthest.
    Blocked intervals win. Only label aggregates survive, bounded independently
    of visit count. Overflow still contributes to exact total and remainder.
    """
    LIMIT = 2048

    def __init__(self):
        self.cursor = self.active = self.blocked = self.total = 0
        self.owner = None
        self.labels = {}
        self.count = Counter()
        self.seconds = Counter()
        self.distinct = set()
        self.partial = False

    def advance(self, at):
        delta = max(0,min(at,self.active)-max(self.cursor,self.blocked))
        self.seconds[self.owner] += delta
        self.total += delta
        self.cursor = at

    def add(self, r, saved, aggregate=True):
        label = (r.content or r.label).casefold()
        if r.ref and r.model:
            if len(self.distinct) < self.LIMIT:
                self.distinct.add(label)
            elif label not in self.distinct:
                self.partial = True
        if not aggregate:
            return
        if not r.ref:
            self.advance(r.at)
            self.blocked = max(self.blocked,r.at+r.seconds)
            return
        key = (r.segment, r.group, label, r.ref if r.separate else '', r.model)
        if len(self.labels) >= self.LIMIT and key not in self.labels:
            key = None
            self.partial = True
        else:
            self.labels[key] = r
        self.count[key] += 1
        if saved:
            self.advance(r.at)
            if r.at+r.seconds > self.active:
                self.active, self.owner = r.at+r.seconds, key
        else:
            self.total += r.seconds
            self.seconds[key] += r.seconds

    def finish(self):
        self.advance(max(self.cursor,self.active))
        # Group only repeated labels with a distinctive shared prefix.
        # Keep a single primary assignment. Never use a shared suffix such
        # as an application name, or merge a flood of one-off titles.
        prefixes = Counter()
        def stems(key, r):
            segment, goal, label, separate, _ = key
            if not r.model or goal or separate or self.count[key] < 2:
                return
            words = label.split()
            for n in range(min(len(words),5),1,-1):
                yield segment, ' '.join(words[:n])
        for key,r in self.labels.items():
            prefixes.update(stems(key,r))
        groups = {}
        for key,r in self.labels.items():
            segment,goal,label,separate,_ = key
            stem = next((pair[1] for pair in stems(key,r) if 2 <= prefixes[pair] <= 8),label)
            group = (segment,goal,'' if goal else stem,separate,r.model)
            item = groups.setdefault(group,[0,0,r,0])
            item[0] += self.seconds[key]
            item[1] += self.count[key]
            if self.seconds[key] > item[3]:
                item[2],item[3] = r,self.seconds[key]
        ranked = sorted(groups.values(),key=lambda x:(x[0],bool(x[2].group),x[1],x[2].at),reverse=True)
        top = ranked[:4]
        cards = [dict(label=r.content or r.label, seconds=int(seconds),visits=n,confirmed=bool(r.group))
                 for seconds,n,r,_ in top]
        total = round(round(self.total,3))
        # Apportion fractions after rounding the union once. The displayed
        # remainder must never become negative or invent a new activity.
        other = max(0,self.total-sum(g[0] for g in top))
        buckets = [g[0] for g in top] + [other]
        seconds = list(map(int,buckets))
        fractions = sorted(range(len(buckets)),key=lambda i:buckets[i]-seconds[i],reverse=True)
        for i in fractions[:total-sum(seconds)]:
            seconds[i] += 1
        for i,card in enumerate(cards):
            card['seconds'] = seconds[i]
        return dict(seconds=total,groups=cards,other=seconds[-1],
                    distinct=len(self.distinct),partial=self.partial), [r for _,_,r,_ in top]


@dataclass
class Subject:
    """Ephemeral membership, separate from the visible four and chat aliases."""
    reasons: dict = field(default_factory=dict)
    seeds: set = field(default_factory=set)
    possible: set = field(default_factory=set)
    manual: set = field(default_factory=set)
    excluded: set = field(default_factory=set)
    ambiguous: bool = False

    @property
    def accepted(self):
        return self.reasons.keys() - self.possible - self.excluded - self.manual


def resolve(rows, signals, exact=False, decision=None):
    """One hop from literal or confirmed seeds. Never chain through a guess."""
    seeds = [r for r in rows if r.direct or r.goal_match]
    result = Subject(seeds={r.ref for r in seeds if r.direct})
    for r in seeds:
        result.reasons[r.ref] = 'confirmed goal' if r.goal_match else 'direct match'
    # Literal measurements are a filter, never a claim of related work.
    # Independent direct hits in different sessions can satisfy the same
    # query. A semantic expansion still requires support in its own segment.
    result.ambiguous = bool(seeds and not exact and not compatible(
        [replace(r,segment='') for r in seeds]))
    if exact or result.ambiguous:
        return result
    if decision is not None:
        members=seeds.copy()
        for key,reason in [('accepted','supported group'),('possible','possible semantic match')]:
            for i in decision[key]:
                r=rows[i]
                if r.ref in result.reasons or not r.model or not compatible(members+[r]):
                    continue
                result.reasons[r.ref]=reason
                if key=='possible':
                    result.possible.add(r.ref)
                else:
                    members.append(r)
        return result
    if not seeds and signals:
        # Competing strong candidates cannot resolve a correction by a small
        # difference in cosine score. Offer alternatives instead.
        high = max(score for score,_ in signals.values())
        competing = [r for r in rows if r.model and
                     signals.get(r.ref,(0,0))[0] >= max(.82,high-.06)]
        if len(competing)>1 and not compatible(competing):
            result.ambiguous = True
            result.reasons = {r.ref:'competing match' for r in competing}
            return result
    goals = {r.group for r in seeds if r.group}
    accepted = {r.ref for r in seeds}
    forbidden = {ref for r in seeds for ref in r.separate}
    segments = {r.segment for r in seeds}
    confirmed = goals.copy()
    for r in sorted(rows,key=lambda r:signals.get(r.ref,(0,0))[0],reverse=True):
        if r.ref in result.reasons or (not r.model and r.group not in confirmed):
            continue
        if r.ref in forbidden or accepted.intersection(r.separate):
            continue
        if r.group and goals and r.group not in goals:
            continue
        if segments and r.segment not in segments and r.group not in confirmed:
            continue
        score, affinity = signals.get(r.ref,(0,0))
        if r.group and r.group in confirmed:
            reason = 'confirmed membership'
        elif score >= (.75 if seeds else .82) and affinity >= .72:
            reason = 'strong semantic match'
        elif score >= .50:
            result.reasons[r.ref] = 'possible semantic match'
            result.possible.add(r.ref)
            continue
        else:
            continue
        result.reasons[r.ref] = reason
        accepted.add(r.ref)
        forbidden.update(r.separate)
        segments.add(r.segment)
        if r.group:
            goals.add(r.group)
    return result


def measure(rows, blocked, subject, saved):
    """Attribute each foreground second once. Re-run independently for literals."""
    rows = sorted((r for r in rows if r.ref in subject.reasons),key=lambda r:r.at)
    def union(ids):
        cursor = overlap = idle = total = pos = 0
        included = {}
        for r in rows:
            if r.ref not in ids:
                continue
            seconds = r.seconds
            if saved:
                end = r.at+seconds
                start = min(end,max(cursor,r.at))
                overlap += start-r.at
                while pos < len(blocked) and blocked[pos][1] <= start:
                    pos += 1
                i, removed = pos, 0
                while i < len(blocked) and blocked[i][0] < end:
                    a,b = blocked[i]
                    removed += max(0,min(end,b)-max(start,a))
                    i += 1
                idle += removed
                cursor = max(cursor,end)
                seconds = end-start-removed
            total += seconds
            included[r.ref] = seconds
        return round(round(total,3)),round(overlap),round(idle),included
    ids = subject.accepted
    total,overlap,idle,amounts = union(ids)
    literal = union(ids & subject.seeds)[0]
    members = [dict(label=r.label,at=r.at,recorded=r.seconds,seconds=amounts.get(r.ref,0),included=r.ref in ids,
                    additional=union(ids | {r.ref})[0]-total if r.ref not in ids else 0,
                    reason=subject.reasons[r.ref],possible=r.ref in subject.possible) for r in rows]
    return members,dict(seconds=total,possible=union(ids | subject.possible)[0]-total,literal=literal,overlap=overlap,blocked=idle,
                        excluded=union(ids | subject.excluded)[0]-total if subject.excluded else 0,
                        first=min((r.at for r in rows if r.ref in ids),default=None),
                        first_literal=min((r.at for r in rows if r.ref in ids & subject.seeds),default=None))


def interruptions(rows, group, possible):
    """A detour must fit between non-overlapping visits in one observation segment."""
    ids = {r.ref for r in group}
    visits, uncertain = [], False
    ordered = sorted(group,key=lambda r:r.at)
    spans = []
    end = 0
    for member in ordered:
        if end and end < member.at:
            spans.append((end,member.at))
        end = max(end,member.at+member.seconds)
    for row in sorted(rows,key=lambda r:r.at):
        if row.ref in ids or row.segment!=ordered[0].segment:
            continue
        if any(lo<=row.at<hi and row.at+row.seconds<=hi for lo,hi in spans):
            if row.ref in possible:
                uncertain = True
            else:
                visits.append(row)
    return visits,uncertain


def leading(rows):
    """Rank independent repeated anchors. Never connect a chain through an intermediate label."""
    from doodle_hybrid.engine import matching_terms, terms
    from doodle_hybrid.topics import phrases
    groups = {}
    for r in sorted(rows,key=lambda item:item.at):
        keys = set()
        if r.group:
            keys.add(('goal',r.group))
        if r.model:
            keys.update(('phrase',key) for key in phrases(r) if ' ' in key)
            keys.update(('term',key) for key in matching_terms(terms(r.content or r.label)) if len(key)>=5)
        for kind,key in sorted(keys):
            groups.setdefault((r.segment,kind,key),[]).append(r)
    supported = []
    for (_,kind,_),group in groups.items():
        if len(group) < (3 if kind=='term' else 2) or not compatible(group):
            continue
        returns = sum(a.at+a.seconds < b.at for a,b in zip(group,group[1:]))
        supported.append(((kind=='goal',sum(r.seconds for r in group),returns,len(group),group[-1].at),group))
    return max(supported,key=lambda item:item[0])[1] if supported else []
