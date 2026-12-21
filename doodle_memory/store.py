"""Seven-day local history. Pass only completed, policy-approved Phase 3 spans."""
from __future__ import annotations
from companion.adapters import ceiling
from functools import lru_cache
import hashlib
import json
import os
import re
import sqlite3
import stat
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterable

RETENTION = 7 * 24 * 3600
VERSION = 3
APP_ID = 0x444F4F44
BLOCK = re.compile(r'(?i)(?a:\b(?:nvapi|sk)-[\w.-]{16,})|'
                   r'\b(incognito|inprivate|private (window|browsing|tab)|password|keyring|bearer|api[_ -]?key|access[_ -]?token)\b|'
                   r'://|\bwww\.|(?:^|\s)(?:/|~/|[a-z]:\\)|\b\S+@\S+\.\S+')
ROLES = ('app','title','label')

def default_root():
    path = Path(os.getenv('XDG_DATA_HOME') or '.')
    if not path.is_absolute():
        path = Path.home() / '.local' / 'share'
    return path / 'doodle' / 'history'

def _string(value, limit):
    if not isinstance(value,str) or not value or len(value)>4096:
        return None
    s = ' '.join(''.join(c if c.isprintable() else ' ' for c in value).split())
    return None if BLOCK.search(s) else s[:limit] or None

def _number(v):
    return v if type(v) is int and 0 < v < 10000 else None

def _ref(*parts):
    return hashlib.blake2b(json.dumps(parts).encode(),digest_size=16).hexdigest()

def _day(s):
    return date.fromisoformat(s).isoformat()

def _time(s):
    dt = datetime.fromisoformat(s.replace('Z','+00:00'))
    if dt.utcoffset() is None:
        raise ValueError('An offset-aware start timestamp is required')
    return int(dt.timestamp())

def _label_ok(event):
    return event.get('selection') in ('observed','selected','verified','confirmed')

def prepare(event, *, session, permission, save_titles=False, save_notes=False,
            terminal=False, zone=None):
    """Make an immutable, bounded copy for the writer. No raw events in its queue.
    Input at = start time. seconds = completed whole seconds of continuous focus.
    zone may be a ZoneInfo. None follows the system local timezone.
    """
    if permission not in ROLES or not isinstance(session,str) or not session or len(session)>256:
        return ()
    app_id = _string(event.get('app_id'),160)
    app = _string(event.get('app'),80)
    eid = event.get('event_id')
    if not (app and app_id and app_id == event.get("app_id") and isinstance(eid,str) and 0 < len(eid) <= 256):
        return ()
    if event.get('private') or event.get('blocked') or event.get('gap'):
        return ()
    if not isinstance(event.get('at'), str) or len(event['at']) > 64:
        return ()
    try:
        start = _time(event['at'])
    except (ValueError, OverflowError, OSError):
        return ()
    seconds = event.get('seconds')
    if type(seconds) is not int or not 0 < seconds <= 86400:
        return ()
    category = _string(event.get('category'),40)
    cap = ceiling(app_id, category, app)
    if cap == 'ignore':
        return ()
    terminal = cap != 'titles' or terminal or event.get('adapter') == 'terminal' or 'terminal' in (category or '').casefold()
    title = tab = project = filename = goal = note = None
    if save_titles is True and permission in ('title','label') and not terminal:
        title = _string(event.get('title'),180)
        if event.get('title') and not title:
            return ()  # reject a flagged span rather than saving derived strings
        if title:
            project = _string(event.get('project'),80)
            filename = _string(event.get('filename'),96)
            if filename and ('/' in filename or chr(92) in filename):
                filename = None
        if permission == 'label' and _label_ok(event):
            tab = _string(event.get('tab_label'),120)
            if event.get('tab_label') and not tab:
                return ()
    activity = event.get('activity', 'foreground')
    if activity not in ('foreground', 'idle', 'unknown'):
        return ()
    marked = int(event.get('marked') is True and activity == 'foreground')
    if save_notes is True and marked and permission != 'app' and not terminal:
        goal = _string(event.get('goal'),160)
        note = _string(event.get('next_step'),200)
    source = 'selected_label' if tab else ('window_title' if title else 'app_only')
    result = []
    pos = start
    end = start + seconds
    while pos < end:
        local = datetime.fromtimestamp(pos, zone)
        tomorrow = datetime.combine(local.date()+timedelta(days=1),datetime.min.time(),tzinfo=zone)
        stop = min(end,int(tomorrow.timestamp()))
        if stop <= pos:
            raise ValueError('Invalid local day boundary')
        result.append((_ref(session,eid,pos), _ref(session),pos,stop,local.date().isoformat(),
                       local.isoformat(timespec='seconds'),app_id,app,category,title,tab,
                       project,filename,_number(event.get('workspace')),_number(event.get('monitor')),
                       source,marked,goal,note,activity))
        # A note belongs to its original day, even if focus crosses midnight.
        goal = note = None
        pos = stop
    return tuple(result)

_SCHEMA = """
CREATE TABLE spans(
 id TEXT PRIMARY KEY, session TEXT NOT NULL, start_s INTEGER NOT NULL,
 end_s INTEGER NOT NULL, day TEXT NOT NULL, local_time TEXT NOT NULL,
 app_id TEXT NOT NULL, app TEXT NOT NULL, category TEXT,
 title TEXT, tab_label TEXT, project TEXT, filename TEXT, workspace INTEGER,
 monitor INTEGER, source TEXT NOT NULL, marked INTEGER NOT NULL,
 goal TEXT, next_step TEXT,
 activity TEXT NOT NULL DEFAULT 'foreground' CHECK(activity IN ('foreground','idle','unknown')),
 CHECK(end_s > start_s)
);
CREATE INDEX span_expiry ON spans(start_s,id);
CREATE INDEX span_day ON spans(day,start_s,id);
"""
_TOTALS = """
 count(*) AS spans,
 sum(end_s-start_s) AS screen_seconds,
 sum(CASE WHEN activity='foreground' THEN end_s-start_s ELSE 0 END) AS focus_seconds,
 sum(CASE WHEN activity='idle' THEN end_s-start_s ELSE 0 END) AS idle_seconds,
 sum(CASE WHEN activity='unknown' THEN end_s-start_s ELSE 0 END) AS unknown_seconds,
 sum(marked) AS marked_spans
"""


_VISIBLE = '''permitted(app_id,app,category,
    source!='app_only' OR title IS NOT NULL OR tab_label IS NOT NULL OR project IS NOT NULL
    OR filename IS NOT NULL OR next_step IS NOT NULL OR goal IS NOT NULL)'''


class History:
    """Single-threaded SQLite repository. Use inside the backend worker only."""
    def __init__(self, root=None, *, clock=time.time, registry=None):
        self.clock = clock
        self.pending_links = {}
        root = Path(root) if root is not None else default_root()
        root.mkdir(mode=0o700,parents=True,exist_ok=True)
        if root.is_symlink() or root.stat().st_uid!=os.getuid() or root.stat().st_mode & 0o077:
            raise PermissionError('History requires its own private directory (0700)')
        self.path = root/'history.sqlite3'
        fd = os.open(self.path, os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
        try:
            st=os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode & 0o077 or st.st_nlink!=1:
                raise PermissionError('History requires a private regular database file')
        finally:
            os.close(fd)
        db = self.db = sqlite3.connect(self.path, timeout=1.5, cached_statements=24)
        db.row_factory=sqlite3.Row
        # Query predicate, never a migration. Apply before matching or LIMIT.
        @lru_cache(maxsize=128)
        def permitted(app_id, app, category, detailed):
            cap = ceiling(app_id, category, app)
            if cap == 'ignore' or (detailed and cap != 'titles'):
                return False
            if registry:
                local = registry(app_id, app)
                return local == 'titles' or (not detailed and local == 'apps')
            return True
        self.clear_policy_cache = permitted.cache_clear
        db.create_function('permitted', 4, permitted)
        try:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('PRAGMA trusted_schema=OFF')
            db.execute('PRAGMA cache_size=-1024')
            db.execute('PRAGMA mmap_size=0')
            db.execute('PRAGMA secure_delete=ON')
            db.execute('PRAGMA temp_store=MEMORY')
            db.execute('PRAGMA synchronous=FULL')
            db.execute('PRAGMA journal_mode=DELETE')
            if db.execute('PRAGMA user_version').fetchone()[0]==0:
                db.execute('BEGIN IMMEDIATE')
                if db.execute('PRAGMA user_version').fetchone()[0]==0:
                    if db.execute('SELECT 1 FROM sqlite_master LIMIT 1').fetchone():
                        raise ValueError('Refusing unknown database')
                    for sql in _SCHEMA.split(';'):
                        if sql.strip(): db.execute(sql)
                    db.execute(f'PRAGMA application_id={APP_ID}')
                    db.execute('PRAGMA user_version=2')
                db.commit()
            if (db.execute('PRAGMA user_version').fetchone()[0] == 1
                    and db.execute('PRAGMA application_id').fetchone()[0] == APP_ID):
                db.execute('BEGIN IMMEDIATE')
                if db.execute('PRAGMA user_version').fetchone()[0] == 1:
                    db.execute("ALTER TABLE spans ADD COLUMN activity TEXT NOT NULL "
                               "DEFAULT 'foreground' CHECK(activity IN ('foreground','idle','unknown'))")
                    db.execute('PRAGMA user_version=2')
                db.commit()
            if (db.execute('PRAGMA user_version').fetchone()[0] == 2
                    and db.execute('PRAGMA application_id').fetchone()[0] == APP_ID):
                db.execute('BEGIN IMMEDIATE')
                if db.execute('PRAGMA user_version').fetchone()[0] == 2:
                    db.execute('''CREATE TABLE goals(id TEXT PRIMARY KEY, name TEXT, state TEXT,
                        saved REAL, note TEXT, note_saved REAL, selected REAL, day TEXT, session TEXT)''')
                    db.execute('''CREATE TABLE memberships(span TEXT PRIMARY KEY REFERENCES spans(id)
                        ON DELETE CASCADE, goal TEXT REFERENCES goals(id) ON DELETE CASCADE)''')
                    db.execute(f'PRAGMA user_version={VERSION}')
                db.commit()
            if (db.execute('PRAGMA user_version').fetchone()[0] != VERSION
                or db.execute('PRAGMA application_id').fetchone()[0] != APP_ID):
                raise ValueError('Unsupported database or schema version')
            self.purge()
        except BaseException:
            self.close()
            raise

    def close(self):
        self.db.close()

    def __enter__(self): return self
    def __exit__(self,*args): self.close()

    def _cut(self): return int(self.clock())-RETENTION

    def purge(self):
        self.clear_policy_cache()
        cut = self._cut()
        expiry = self.next_expiry()
        if expiry is None or expiry > self.clock():
            return 0
        with self.db:
            self.db.execute('DELETE FROM goals WHERE saved<=?', (cut,))
            self.db.execute("UPDATE goals SET note='' WHERE note!='' AND note_saved<=?", (cut,))
            return self.db.execute('DELETE FROM spans WHERE start_s<=?',(cut,)).rowcount

    def next_expiry(self):
        first = self.db.execute('''SELECT min(t) FROM (SELECT min(start_s) t FROM spans
            UNION ALL SELECT min(saved) FROM goals UNION ALL
            SELECT min(note_saved) FROM goals WHERE note!='')''').fetchone()[0]
        return first+RETENTION if first is not None else None

    def write(self, rows: Iterable[tuple], *, count_intervals=False):
        self.purge()
        now=int(self.clock())
        accepted=(r for r in rows if now-RETENTION < r[2] < r[3] <= now)
        # A checkpoint can advance only the end of an otherwise identical interval.
        # The caller never reuses IDs across boots, gaps or policy changes.
        fields = ('session', 'start_s', 'day', 'local_time', 'app_id', 'app', 'category',
                  'title', 'tab_label', 'project', 'filename', 'workspace', 'monitor',
                  'source', 'marked', 'goal', 'next_step', 'activity')
        match = ' AND '.join(f'spans.{f} IS excluded.{f}' for f in fields)
        prefix = 'INSERT INTO spans VALUES (' + ','.join(['?']*20) + ') '
        sql = (prefix +
               'ON CONFLICT(id) DO UPDATE SET end_s=excluded.end_s '
               'WHERE excluded.end_s>spans.end_s AND ' + match)
        with self.db:
            # Assignments may precede the first confirmed checkpoint. Pending IDs
            # are volatile and cannot create a span, extend it or bypass deletion.
            if count_intervals:
                # Count first inserts separately from extensions of a checkpoint.
                # Only the bounded writer batch uses this path. An insertion
                # and its later checkpoints can occur in the very same batch.
                insert = prefix + 'ON CONFLICT(id) DO NOTHING'
                count = intervals = 0
                for row in accepted:
                    if self.db.execute(insert, row).rowcount:
                        intervals += 1
                        count += 1
                    else:
                        count += self.db.execute(sql, row).rowcount
            else:
                count = self.db.executemany(sql, accepted).rowcount
            for span, goal in list(self.pending_links.items()):
                if self.db.execute('''INSERT OR IGNORE INTO memberships
                        SELECT s.id,g.id FROM spans s, goals g WHERE s.id=? AND g.id=?
                        AND s.activity='foreground' ''', (span, goal)).rowcount:
                    del self.pending_links[span]
            return (count, intervals) if count_intervals else count

    def record(self,event,**policy):
        return self.write(prepare(event,**policy))

    def forget(self, *, day=None, app_id=None, session=None, session_hash=None, everything=False):
        self.pending_links.clear()
        if sum([day is not None,app_id is not None,session is not None,session_hash is not None,everything is True])!=1:
            raise ValueError('Choose exactly one deletion scope')
        if day is not None: scope,args='day=?',(_day(day),)
        elif app_id is not None: scope,args='app_id=?',(app_id,)
        elif session is not None: scope,args='session=?',(_ref(session),)
        elif session_hash is not None: scope,args='session=?',(session_hash,)
        else: scope,args='1',()
        with self.db:
            if app_id is None:
                self.db.execute('DELETE FROM goals WHERE '+scope,args)
            return self.db.execute('DELETE FROM spans WHERE '+scope,args).rowcount

    def summary(self, day=None):
        self.purge()
        args=[self._cut()]
        where=_VISIBLE+' AND start_s>? AND end_s<=?'
        args.append(int(self.clock()))
        if day is not None:
            where+=' AND day=?'
            args.append(_day(day))
        sql = ('SELECT day, ' + _TOTALS + ' FROM spans WHERE ' + where
               + ' GROUP BY day ORDER BY day DESC')
        return [dict(row) for row in self.db.execute(sql,args)]

    def breakdown(self, *, day):
        """Totals are derived at read time so they expire with the evidence."""
        self.purge()
        sql = ("SELECT app_id, app, " + _TOTALS +
               " FROM spans WHERE "+_VISIBLE+" AND day=? AND start_s>? AND end_s<=? GROUP BY app_id,app "
               "ORDER BY focus_seconds DESC,app LIMIT 100")
        return [dict(row) for row in self.db.execute(sql, (_day(day), self._cut(), int(self.clock())))]

    def resume(self):
        """Last confirmed foreground and most recent work marker, never live state."""
        self.purge()
        now = int(self.clock())
        columns = ("id, app_id, app, day, local_time, start_s, end_s, end_s-start_s AS seconds, "
                   "source, title, tab_label, filename, project, workspace, monitor, "
                   "marked, goal, next_step, activity")
        base = ("SELECT " + columns + " FROM spans WHERE "+_VISIBLE+" AND start_s>? AND end_s<=? "
                "AND activity='foreground' ")
        result = {}
        for key, clause in (("last", ""), ("marked", "AND marked=1 ")):
            row = self.db.execute(base + clause + "ORDER BY start_s DESC,id DESC LIMIT 1",
                                  (now-RETENTION, now)).fetchone()
            result[key] = dict(row) if row else None
        return result

    def recent(self, *, day=None, query='', limit=30, before=None, marked_only=False):
        self.purge()
        if type(limit) is not int or not 1<=limit<=100:
            raise ValueError('Limit must be 1 to 100')
        where=[_VISIBLE,'start_s>?', 'end_s<=?']
        values=[self._cut(), int(self.clock())]
        if day is not None:
            where.append('day=?')
            values.append(_day(day))
        if marked_only:
            where.append('marked=1')
        if before is not None:
            where.append('(start_s,id)<(?,?)')
            values.extend(before)
        if len(query)>120: raise ValueError('Search too long')
        if query.strip():
            # Literal, Unicode-aware search across at most one week, no duplicate FTS index.
            self.db.create_function('fold',1,str.casefold)
            fields=['app','title','tab_label','project','filename','goal','next_step']
            text="||char(10)||".join("coalesce("+f+",'')" for f in fields)
            where.append('instr(fold('+text+'),?)>0')
            values.append(query.strip().casefold())
        values.append(limit)
        sql=('SELECT *,end_s-start_s AS seconds FROM spans WHERE '+' AND '.join(where)
             +' ORDER BY start_s DESC,id DESC LIMIT ?')
        return [dict(row) for row in self.db.execute(sql,values)]

    def context(self, *, day, query='', limit=8, budget=4096, marked_only=False):
        """Local JSON only. Evidence is untrusted. No provider call or disk export."""
        if not 512 <= budget <= 16384 or not 1<=limit<=16:
            raise ValueError('Invalid context bounds')
        day=_day(day)
        rows=self.recent(day=day,query=query,limit=limit+1,marked_only=marked_only)
        data={'day':day,'scope':'matching observations' if query else 'recent observations',
              'order':'newest first','truncated':len(rows)>limit,'evidence':[]}
        if marked_only:
            data['marked_only'] = True
        fields=('id','local_time','seconds','activity','app','category','project','filename','title',
                'tab_label','source','marked','goal','next_step','monitor','workspace')
        encode=lambda:json.dumps(data,ensure_ascii=False,separators=(',',':'))
        for row in rows[:limit]:
            item={f:row[f] for f in fields if row[f] is not None}
            data['evidence'].append(item)
            if len(encode().encode())>budget:
                for f in ('title','tab_label','project','filename','goal','next_step','category'):
                    item.pop(f,None)
                item['details_omitted']=True
                data['truncated']=True
            if len(encode().encode())>budget:
                data['evidence'].pop()
                break
        return encode()

    def reconcile(self, *, levels, fallback, titles, notes):
        """Run before reads and after privacy changes on the same queue as writes."""
        self.pending_links.clear()
        self.purge()
        with self.db:
            # Only hashed preference keys, never a list of observed applications.
            self.db.execute('CREATE TABLE IF NOT EXISTS policy (key TEXT PRIMARY KEY, level TEXT)')
            previous = dict(self.db.execute('SELECT key, level FROM policy'))
            ranks = ('ignore', 'apps', 'titles', 'labels')
            for row in self.db.execute('SELECT DISTINCT app_id FROM spans').fetchall():
                app = row[0]
                level = levels.get(app, fallback)
                old = previous.get(_ref(app), previous.get('*', 'ignore'))
                if level == 'ignore' or ranks.index(level) < ranks.index(old):
                    self.db.execute('DELETE FROM spans WHERE app_id=?', (app,))
                elif level == 'apps':
                    self.db.execute("DELETE FROM spans WHERE app_id=? AND (source!='app_only' OR goal IS NOT NULL OR next_step IS NOT NULL)", (app,))
                elif level == 'titles':
                    self.db.execute("DELETE FROM spans WHERE app_id=? AND tab_label IS NOT NULL", (app,))
            self.db.execute('DELETE FROM policy')
            self.db.executemany('INSERT INTO policy VALUES (?,?)',
                                [('*', fallback)] + [(_ref(k), v) for k,v in levels.items()])
            if not titles:
                self.db.execute("DELETE FROM spans WHERE source!='app_only'")
            if not notes:
                self.db.execute('DELETE FROM goals')
                self.db.execute("DELETE FROM spans WHERE goal IS NOT NULL OR next_step IS NOT NULL")
            self.db.execute("""DELETE FROM spans WHERE lower(category) LIKE '%terminal%'
                                AND (source!='app_only' OR goal IS NOT NULL OR next_step IS NOT NULL)""")
        return True

    def annotate(self, *, session, event, start, goal, note):
        """A user may edit notes while Settings, rather than the marked window, has focus."""
        self.purge()
        with self.db:
            return self.db.execute("""UPDATE spans SET goal=?, next_step=?
                WHERE session=? AND id=? AND marked=1 AND start_s>?""",
                (_string(goal,160), _string(note,200), _ref(session), _ref(session,event,start), self._cut())).rowcount

    def hybrid_rows(self, *, first, last, select, goal=None, marked=False, duration=False):
        """Apply the immutable query on this thread. Never materialize a day in RAM."""
        self.purge()
        # Resolve both local midnights independently (including 23/25-hour
        # days). An old day string may reflect a different timezone.
        begin = int(datetime.fromisoformat(_day(first)).timestamp())
        end = int((datetime.fromisoformat(_day(last))+timedelta(days=1)).timestamp())
        where = [_VISIBLE, "s.start_s>=?", "s.start_s<?", "s.start_s>?", "s.end_s<=?"]
        args = [begin-86400 if duration else begin, end, self._cut(), int(self.clock())]
        if duration:
            where.append('s.end_s>?')
            args.append(begin)
        if not duration:
            where.append("s.activity='foreground'")
        if marked:
            where.append('s.marked=1')
        if goal:
            where.append("(s.activity!='foreground' OR m.membership_id=?)")
            args.append(goal)
        order = 'ASC' if duration else 'DESC'
        sql = """SELECT s.id,s.start_s,s.end_s,s.app_id,s.app,s.activity,s.category,s.title,
                  s.tab_label,s.source,s.marked,s.next_step,s.session AS segment,m.membership_id AS membership
                  FROM spans s LEFT JOIN (SELECT span,goal AS membership_id FROM memberships) m ON m.span=s.id WHERE """ + ' AND '.join(where)
        cursor = self.db.execute(sql + f' ORDER BY s.start_s {order},s.id {order}', args)
        def pages():
            while page := cursor.fetchmany(64):
                for row in page:
                    item = dict(row)
                    if duration:
                        item['start_s'] = max(begin,item['start_s'])
                        item['end_s'] = min(end,item['end_s'])
                    yield item
        try:
            return select(pages())
        finally:
            cursor.close()

    def load_goals(self):
        self.purge()
        goals = {r['id']:dict(r) for r in self.db.execute('SELECT * FROM goals LIMIT 32')}
        links = dict(self.db.execute('SELECT span,m.link FROM (SELECT span,goal AS link FROM memberships) m JOIN spans s ON m.span=s.id WHERE '+_VISIBLE+' LIMIT 512'))
        places = {}
        for row in self.db.execute('''SELECT m.link AS gid, s.app, s.day, s.start_s FROM (SELECT span,goal AS link FROM memberships) m
                JOIN spans s ON s.id=m.span WHERE '''+_VISIBLE+''' ORDER BY s.start_s DESC'''):
            places.setdefault(row['gid'], (row['app'] + ' · ' + row['day'], row['start_s'] + RETENTION))
        return goals, links, places

    def save_goals(self, *, goals, links):
        # Single service owner, serialized on the history queue. Never insert missing evidence.
        if len(goals) > 32 or len(links) > 512:
            raise ValueError('Activity limit')
        with self.db:
            self.db.execute('DELETE FROM goals')
            self.db.executemany('''INSERT INTO goals VALUES
                (:id,:name,:state,:saved,:note,:note_saved,:selected,:day,:session)''',
                [g for g in goals.values() if g['saved'] > self._cut()])
            self.db.executemany('''INSERT INTO memberships SELECT s.id,g.id FROM spans s, goals g
                WHERE s.id=? AND g.id=? AND s.activity='foreground' AND s.start_s>?''',
                [(span, goal, self._cut()) for span, goal in links.items()])
        result = self.load_goals()
        self.pending_links = {span:key for span,key in links.items()
                              if span not in result[1] and key in result[0]}
        return result
