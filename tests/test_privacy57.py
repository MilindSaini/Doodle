"""Canaries exist only in a private temporary database and synthetic IPC."""
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from companion.events import normalize
from companion.timeline import Timeline
from doodle_memory.store import History, prepare
from tests.test_events import sample

CASES = json.loads(Path(__file__).with_name('privacy-cases.json').read_text())


class Privacy(unittest.TestCase):
    def test_policy_and_lookup(self):
        for app, category, cap in CASES:
            with self.subTest(app=app):
                data = sample('fixture', uuid4().hex, category=category, app_id=app, pid=23)
                if cap == 'titles':
                    self.assertTrue(normalize(data, {app:'labels'}, 'titles','now')[1])
                else:
                    with self.assertRaises(ValueError):
                        normalize(data, {app:'labels'}, 'titles','now')
                    if cap == 'ignore':
                        with self.assertRaises(ValueError):
                            normalize(dict(data, title=''), {'*':'titles'}, 'titles', 'now')

    def test_old_history_is_hidden_without_deletion(self):
        now = 1780000200
        day = datetime.fromtimestamp(now-120).date().isoformat()
        canary = uuid4().hex
        event = dict(app_id='org.mozilla.firefox.desktop',app='Viewer',event_id='one',
                     category='Development',title=canary,tab_label=canary,marked=True,
                     selection='observed',goal=canary,seconds=60,
                     at=datetime.fromtimestamp(now-120,timezone.utc).isoformat())
        rows = prepare(event, session='demo', permission='label', save_titles=True, save_notes=True)
        self.assertNotIn(canary, str(rows))
        with tempfile.TemporaryDirectory() as root:
            with History(root,clock=lambda:now) as db:
                old = list(rows[0])
                old[9]=old[10]=old[17]=canary
                old[15]='selected_label'
                db.db.execute('INSERT INTO spans VALUES ('+','.join('?'*20)+')', old)
                db.db.commit()
            with History(root,clock=lambda:now) as db:
                self.assertFalse(db.recent(query=canary))
                for value in [db.resume(),db.context(day=day),db.recent(),
                              db.hybrid_rows(first=day,last=day,select=list)]:
                    self.assertNotIn(canary,str(value))
                self.assertEqual(db.db.execute('SELECT title FROM spans').fetchone()[0],canary)
                self.assertEqual(db.forget(day=day),1)

    def test_browser_media_and_delayed_selection(self):
        from companion.sources import Playback, Sources, PREFIX
        from gi.repository import GLib
        app = 'org.mozilla.firefox.desktop'
        with patch('companion.sources.Gio.bus_watch_name_on_connection',return_value=1):
            player = Playback(Sources(None, Mock()),PREFIX+'firefox',{app:'labels'},True)
            player.get = Mock()
            player.authorize(GLib.Variant('s',app))
            player.get.assert_not_called()
        timeline = Timeline()
        timeline.mode, timeline.session = 'titles','fixture'
        timeline.policy = {'*':'labels'}
        timeline.focus(sample('editor',pid=222))
        old = timeline.key()
        timeline.close()
        timeline.focus(sample('viewer','',category='WebBrowser', app_id=app))
        self.assertFalse(timeline.lookup)
        self.assertFalse(timeline.enrich(old,dict(label='late canary')))
        self.assertNotIn('late canary',json.dumps(timeline.view()))

    def test_unknown_registry_independent_of_wire_category(self):
        from companion.service import Service
        from companion.core import Recall
        s = Service.__new__(Service)
        s.core = Recall()
        s.appeared(None,None,'fixture')
        s.registry = Mock(return_value='apps')
        state = s.dispatch(dict(version=2,op='start',mode='titles',permissions={'fixture.desktop':'labels'}))
        data = dict(session=state['session'],version=2,generation=1)
        s.dispatch(dict(data,op='invalidate',seq=1))
        canary = uuid4().hex
        with patch.object(s.access,'start') as read:
            reply = s.dispatch(dict(data,op='focus',seq=2,**sample('fixture',canary,pid=5)))
            read.assert_not_called()
            self.assertNotIn(canary,json.dumps(reply))
            self.assertTrue(s.timeline.gap)


class Pipeline(unittest.TestCase):
    def test_queue_index_logs_and_model_boundaries(self):
        from contextlib import redirect_stdout, redirect_stderr
        from io import StringIO
        from tests.test_ai_replay import Replay
        from doodle_memory import default_root
        import sqlite3
        case = Replay()
        self.addCleanup(case.doCleanups)
        case.setUp()
        case.hosted()
        case.options['hybrid-minilm'] = True
        canary = 'Résumé ' + uuid4().hex
        bad_key = 'nvapi-' + uuid4().hex
        event = dict(app='Viewer',app_id='org.mozilla.firefox.desktop',event_id='ref',
                     at=datetime.fromisoformat(case.day+'T09:00').astimezone().isoformat(),
                     title=canary,tab_label=canary,goal=canary,project=canary,filename=canary,
                     selection='observed',category='Office',marked=True,seconds=15)
        w = case.a.writer
        session = w.begin()
        capture = StringIO()
        with redirect_stdout(capture), redirect_stderr(capture), patch.object(
                w._jobs,'put_nowait',wraps=w._jobs.put_nowait) as queue:
            self.assertTrue(w.submit(session,event,permission='label',save_titles=True,save_notes=True))
            self.assertFalse(w.submit(session,dict(event,app_id='reader.desktop',app='reader',title=bad_key),
                                      permission='label',save_titles=True))
            queued = str(queue.call_args_list)
            w.request('flush').result(3)
            case.populate(1)
            with patch('companion.hybrid_worker.embed',return_value={'embeddings':[]}) as embed:
                review = case.summary()
                self.assertIn('ticket',review)
                self.assertIn('Rainwater',review['preview'])
                self.assertTrue(embed.called)
            rows = case.request('page',day=case.day,query='',marked=False)
            for text in (canary,bad_key):
                self.assertFalse(w.request('recent',query=text).result(3))
            db = default_root()/'history.sqlite3'
            with sqlite3.connect(db) as conn:
                dump = '\n'.join(conn.iterdump())
                self.assertEqual(conn.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            conn.close()
        for text in (canary,bad_key):
            for value in [queued,dump,repr(case.jobs),json.dumps(rows,ensure_ascii=False),
                          json.dumps(review,ensure_ascii=False),repr(embed.call_args_list),capture.getvalue()]:
                self.assertNotIn(text,value)
            self.assertNotIn(text.encode(),db.read_bytes())
        case.http.assert_not_called()
        case.keys.assert_not_called()
