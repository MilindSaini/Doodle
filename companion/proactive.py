"""Bounded, ephemeral return decisions. Callers supply time and accepted evidence."""
from collections import Counter
from typing import Callable
from .reminder_preferences import DEFAULT


def strong(row):
    return bool(row and row['object_kind'] == 'tab' and row['selection'] == 'observed'
                and row['tab_ref'] and row['tab_label'] and
                not any(x in row['tab_label'] for x in ('/', '\\', '[', ']', '://')))


def window_ready(t, row):
    return bool(t.broad and row and row['title'] and '[link]' not in row['title']
                and row['selection'] != 'pending' and not row['tab_ref']
                and t.policy.get(row['app_id'], t.policy.get('*')) in ('titles', 'labels'))


def capability(t, row):
    return 'window_ready' if window_ready(t, row) else identity(row)


def identity(row):
    """Closed diagnostics for the most recently accepted observation."""
    if not row:
        return 'no_focus'
    if strong(row):
        return 'verified'
    if not row['title']:
        return 'app_only'
    if '[link]' in row['title']:
        return 'masked'
    if row['object_kind'] in ('document', 'file'):
        return 'document_only'
    return {'pending': 'pending', 'denied': 'permission', 'inaccessible': 'inaccessible',
            'tab unknown': 'no_tab_id', 'observed': 'weak_identity'}.get(
                row['selection'], 'no_selection')


class Budget:
    def __init__(self):
        self.last = -1800000
        self.count = 0
        self.hold = None
        self.last_test = False

    def available(self, now, quick=False):
        if self.hold and now >= self.hold[1]:
            self.hold = None
        cooldown = 30000 if quick and self.last_test else 1800000
        return not self.hold and self.count < 3 and now - self.last >= cooldown

    def reserve(self, now, token, quick=False):
        if self.available(now, quick):
            self.hold = token, now + 5000
            return True
        return False

    def finish(self, now, token, shown, quick=False):
        if not self.hold or self.hold[0] != token:
            return False
        _, until = self.hold
        self.hold = None
        if shown and now < until:
            self.last = now
            self.last_test = quick
            self.count += 1
            return True
        return False


class Returns:
    def __init__(self, clock: Callable[[], int]):
        self.clock = clock
        self.real = Budget()
        self.snooze = None
        self.preferences = DEFAULT
        self.setting = None
        self.mode('off')

    def mode(self, value):
        if value != self.setting:
            self.setting = value
            self.stats = Counter()
            self.shadow = Budget()
            self.set_quick(False)

    def timing(self, preferences):
        self.preferences = preferences
        self.away_target = preferences.threshold_ms('return', quick=self.quick)
        self.checkin_target = preferences.threshold_ms('away', quick=self.quick)

    def set_quick(self, enabled):
        self.quick = enabled
        self.timing(self.preferences)
        self.stable_target = 3000 if enabled else 5000
        self.cue_limit = 15000 if enabled else 60000
        self.stats.clear()
        self.reset('no_anchor')

    def snapshot(self, t):
        now = self.clock()
        elapsed = self.away
        if self.since is not None:
            elapsed += max(0, now-self.since)
        elif not elapsed:
            elapsed = self.completed
        stable = self.stable_target - max(0, self.pending-now) if self.pending else self.stable_completed
        reason = self.reason
        if self.setting == 'off':
            reason = 'off'
        elif not t.session:
            reason = 'paused'
        elif t.mode != 'titles':
            reason = 'titles_required'
        return dict(self.stats, reason=reason, quick=self.quick, mode=self.setting,
                    active=bool(t.key() and t.timing), anchor=bool(self.anchor),
                    identity=capability(t, t.current) if t.key() else self.last_identity,
                    awayMs=elapsed, awayTarget=self.away_target,
                    stableMs=max(0, stable), stableTarget=self.stable_target)

    def reset(self, reason='context_changed'):
        self.window_match = False
        self.anchor = self.goal = self.revision = None
        self.last_identity = 'no_focus'
        self.last = self.clock()
        self.completed = self.stable_completed = 0
        self.goal_expiry = None
        self.away = 0
        self.reason = reason
        self.cancel()

    def cancel(self):
        self.pending = self.key = self.since = None

    def accept(self, t, op, book=None):
        if self.setting == 'off':
            return
        now = self.clock()
        if now < self.last or op in ('gap','off','start','unmark','correct','reset'):
            return self.reset('clock_changed' if now < self.last else {
                'start':'no_anchor','unmark':'no_anchor','correct':'correction','gap':'gap'
            }.get(op, 'context_changed'))
        self.last = now
        if op == 'invalidate':
            if self.pending:
                self.reason = 'focus_changed'
            if self.since is not None:
                self.away += now - self.since
            self.cancel()
            return
        # Editing a note in our own Settings window closes foreground timing.
        # Never bind a different object just because the user updated a note.
        if op == 'notes':
            self.cancel()
            self.away = self.completed = self.stable_completed = 0
            if not t.mark or self.anchor != t.mark['event_id']:
                return self.reset('mark_again')
            self.reason = 'note_saved'
            return
        row = t.current
        if not t.key() or not t.timing or t.mode != 'titles':
            return self.reset('titles_required' if t.mode != 'titles' else 'no_focus')
        self.last_identity = capability(t, row)
        eid = row['event_id']
        current = book.current() if book else None
        gid = current['id'] if current else None
        links = book.links if book else {}
        if not self.anchor and op not in ('mark','goal'):
            return
        live = {x['event_id']:x for x in t.spans}
        if op in ('mark','goal'):
            self.reset('mark_again')
            self.last_identity = capability(t, row)
            self.window_match = bool(op == 'mark' and t.mark and window_ready(t, row)
                                     and window_ready(t, t.mark))
            if not strong(row) and not self.window_match:
                self.reason = self.last_identity
                self.stats['unsupported'] += 1
                return
            if t.mark:
                if t.mark['event_id'] != eid or not (strong(t.mark) or self.window_match):
                    return
            elif op != 'goal' or not gid or links.get(eid) != gid or sum(
                    links.get(i) == gid and strong(x) for i,x in live.items()) != 1:
                return
            self.anchor = eid
            self.goal = gid
            self.revision = book.revision if book else None
        if not self.anchor:
            return
        base = t.mark or live.get(self.anchor)
        if (not base or base['event_id'] != self.anchor or self.anchor not in live
                or gid != self.goal or (book and book.revision != self.revision)
                or (not t.mark and links.get(self.anchor) != gid)
                or any(i in links and links[i] != gid for i in (eid,self.anchor))
                or t.corrections.get(eid) == 'separate'
                or (book and any({eid,self.anchor} <= pair for pair in book.separate))):
            return self.reset('anchor_changed')
        if row['selection'] == 'pending':
            self.reason = 'pending'
            self.cancel()
            return
        same = row['window_ref'] == base['window_ref']
        # Only an explicit window mark can use window evidence. A strong
        # mark must never fall back when its identity disappears.
        if same and self.window_match:
            if not window_ready(t, row) or row['object_kind'] != base['object_kind']:
                return self.reset('selection_changed')
        elif same or not t.broad:
            if row['selection'] in ('unknown','inaccessible','tab unknown') or not row['title']:
                return self.reset(identity(row))
            if same and not strong(row):
                return self.reset('weak_identity')
        if same and row['app_id'] != base['app_id']:
            return self.reset('weak_identity')
        if same and row['tab_ref'] == base['tab_ref']:
            if row['tab_label'] != base['tab_label'] or row['title'] != base['title']:
                return self.reset('content_changed')
            if self.key == t.key():
                return
            # An AT-SPI selection can change with no Shell window or
            # title signal. Close that interval here if invalidate did not.
            if self.since is not None:
                self.away += now - self.since
            self.cancel()
            self.stable_completed = 0
            self.key = t.key()
            self.reason = 'too_short' if self.away else 'at_anchor'
            self.completed = self.away
            if self.away >= self.away_target:
                self.pending = now + self.stable_target
                self.reason = 'returning'
            self.away = 0
            return
        # A revisit can have a new event id. Only transfer explicit continuity
        # from a still-live, independently strong selection. Never match text alone.
        related = eid in links or t.corrections.get(eid) == 'related'
        if strong(row):
            for other_id, item in live.items():
                if other_id == eid or not strong(item) or any(
                        item[k] != row[k] for k in ('app_id','window_ref','tab_ref')):
                    continue
                if (item['tab_label'] != row['tab_label'] or item['title'] != row['title']
                        or t.corrections.get(other_id) == 'separate'
                        or other_id in links and links[other_id] != gid):
                    return self.reset()
                related |= other_id in links or t.corrections.get(other_id) == 'related'
        if related or self.since is None:
            self.cancel()
            self.completed = self.stable_completed = 0
            if related:
                self.reason = 'related'
                self.away = 0
            else:
                self.reason = 'away'
                self.since = now

    def check(self):
        now = self.clock()
        if now < self.last:
            self.reset()
        if not self.pending or now < self.pending:
            return False
        self.last = now
        self.pending = None
        self.stable_completed = self.stable_target
        self.stats['eligible'] += 1
        if (not self.real.available(now,self.quick) or
                (self.snooze and self.snooze[0] == self.anchor and now < self.snooze[1]) or
                (self.setting == 'evaluate' and not self.shadow.available(now,self.quick))):
            self.reason = 'session_limit' if self.real.count >= 3 or (
                self.setting == 'evaluate' and self.shadow.count >= 3) else 'cooldown'
            if self.snooze and self.snooze[0] == self.anchor and now < self.snooze[1]:
                self.reason = 'snoozed'
            self.stats['blocked'] += 1
            return False
        if self.setting == 'evaluate':
            self.shadow.last = now
            self.shadow.last_test = self.quick
            self.shadow.count += 1
            self.reason = 'would_show'
            self.stats[self.reason] += 1
            return False
        return True


class Away:
    """One opt-in departure. Only opaque references survive event processing."""
    def __init__(self, returns):
        self.r = returns
        self.setting = 'off'
        self.break_until = 0
        self.counts = Counter()
        self.last_attempt = None
        self.shadow = Budget()
        self.reset()

    def mode(self, value):
        self.setting = value if value in ('cue','evaluate') else 'off'
        self.counts.clear()
        self.last_attempt = None
        self.reset()

    def reset(self, reason='no_anchor'):
        self.anchor = self.revision = self.goal = self.scope = None
        self.window = self.consumed = False
        self.decisions = {}
        self.feedback = self.undo = None
        self.clear(reason)

    def clear(self, reason):
        self.group = self.key = self.since = self.deadline = None
        self.item = None
        self.elapsed = 0
        self.reason = reason
        self.resolved = False

    def duration(self):
        return self.elapsed + (max(0,self.r.clock()-self.since) if self.since is not None else 0)

    def breaking(self):
        return self.r.clock() < self.break_until

    def snapshot(self):
        return dict(mode=self.setting, reason=self.reason, relationship=self.relationship(),
                    eligibleMs=self.duration(), threshold=self.r.checkin_target,
                    identity=('window' if self.window else 'tab') if self.anchor else 'none',
                    counts=dict(self.counts), lastAttempt=self.last_attempt, onBreak=self.breaking(), selectable=bool(self.key),
                    anchored=bool(self.anchor),
                    paired=bool(self.key and self.group and self.group[0]=='pair'))

    def relationship(self):
        if self.feedback and self.feedback == self.key:
            return 'related'
        return self.decisions.get(self.group,'unknown')

    def accept(self,t,op,book):
        now = self.r.clock()
        if self.setting == 'off':
            return
        if self.since is not None and now < self.since:
            return self.reset('clock_changed')
        if op in ('start','off','unmark','gap','correct','reset'):
            return self.reset(op)
        if op == 'invalidate':
            self.elapsed = self.duration()
            self.since = self.key = self.deadline = self.feedback = self.undo = None
            return
        if op == 'notes':
            self.clear('note_saved')
            return
        if not t.key() or not t.timing or t.mode != 'titles':
            return self.reset('no_focus')
        row = t.current
        current = book.current()
        gid = current and current['id']
        eid = row['event_id']
        live = {x['event_id']:x for x in t.spans}
        if op in ('mark','goal'):
            self.reset()
            if t.mark:
                if t.mark['event_id'] != eid or not (strong(t.mark) or window_ready(t,t.mark)):
                    return
                self.window = not strong(t.mark)
            elif (op != 'goal' or not gid or not strong(row) or book.links.get(eid)!=gid or
                  sum(strong(x) and book.links.get(i)==gid for i,x in live.items()) != 1):
                return
            self.anchor,self.goal,self.revision,self.scope = eid,gid,book.revision,t.session
        if not self.anchor:
            return
        base = t.mark or live.get(self.anchor)
        if (t.session != self.scope or self.anchor not in live or not base or
                base['event_id'] != self.anchor or self.revision != book.revision or gid != self.goal or
                (not t.mark and book.links.get(self.anchor) != gid)):
            return self.reset('anchor_changed')
        if row['selection']=='pending':
            self.key = self.deadline = None
            return
        if self.breaking():
            return self.clear('break')
        if self.break_until:
            self.break_until = 0
            self.clear('break_ended')
            if op=='enrich':
                return
        if row['window_ref']==base['window_ref']:
            if row['app_id']!=base['app_id'] or self.window or not strong(row) or row['tab_ref']==base['tab_ref']:
                if (row['app_id']!=base['app_id'] or row['title']!=base['title'] or
                        row['tab_label']!=base['tab_label'] or row['tab_ref']!=base['tab_ref']):
                    return self.reset('identity_changed')
                if self.consumed:
                    self.r.pending = None
                    self.r.reason = 'already_shown'
                self.consumed = False
                return self.clear('at_anchor')
        if not (strong(row) or window_ready(t,row) or
                (row['title'] and '[link]' not in row['title'] and row['selection']=='denied')):
            return self.clear('weak_identity')
        left,right = book.links.get(self.anchor),book.links.get(eid)
        if (right and right in (left,gid)) or t.corrections.get(eid)=='related':
            return self.clear('linked_work')
        group = ('pair',left,right) if left and right else ('visit',eid,t.generation)
        if self.key == t.key() and self.item and self.item != (row['tab_ref'] or row['window_ref']):
            self.decisions.pop(group,None)
            return self.clear('selection_changed')
        if self.group != group:
            self.clear('unknown_relation')
            self.feedback = self.undo = None
        self.group,self.key = group,t.key()
        self.item = row['tab_ref'] or row['window_ref']
        if self.relationship() != 'separate' or self.resolved or self.consumed:
            return
        if self.since is None:
            self.since = now
            self.deadline = now + max(0,self.r.checkin_target-self.elapsed)
            self.reason = 'separate_confirmed'

    def choose(self,t,book,action):
        if not self.key or self.key != t.key() or self.revision != book.revision or self.breaking():
            raise ValueError('Stale decision')
        group,key = self.group,self.key
        if action == 'undo':
            if not self.undo or self.undo[0]!=key:
                raise ValueError('No current decision')
            _,previous,self.feedback = self.undo
            self.undo = None
            if previous:
                self.decisions[group] = previous
            else:
                self.decisions.pop(group,None)
        else:
            if action not in ('related','separate','working'):
                raise ValueError('Unknown relationship')
            self.undo = key,self.decisions.get(group),self.feedback
            self.feedback = key if action=='working' else None
            if not self.feedback:
                if len(self.decisions)>=100 and group not in self.decisions:
                    self.decisions.pop(next(iter(self.decisions)))
                self.decisions[group] = action
        self.clear('linked_work' if self.relationship()=='related' else 'unknown_relation')
        self.group,self.key = group,key
        self.resolved = self.consumed
        self.accept(t,'enrich',book)

    def finish(self,reason):
        self.elapsed = self.duration()
        self.since = self.deadline = None
        self.resolved = True
        self.reason = reason
        self.last_attempt = reason
        self.counts[reason] += 1

    def check(self):
        now = self.r.clock()
        if self.deadline is None or now < self.deadline or self.breaking():
            return False
        self.counts['eligible'] += 1
        if now >= self.deadline+self.r.cue_limit:
            self.finish('expired')
        elif not self.r.real.available(now,self.r.quick):
            self.finish('cooldown')
        elif self.setting == 'evaluate':
            if self.shadow.reserve(now,'silent',self.r.quick):
                self.shadow.finish(now,'silent',True,self.r.quick)
                self.finish('would_show')
            else:
                self.finish('cooldown')
        else:
            self.finish('reserved')
            return True
        return False
