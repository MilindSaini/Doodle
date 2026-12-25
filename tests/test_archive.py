"""Synthetic integration across Dispatch, the GLib loop and the actual SQLite writer."""
from datetime import date
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
from gi.repository import GLib
from companion.service import Service
from companion.history import Archive
from companion.core import Recall
from companion import configuration as cfg
from tests.test_events import sample
from doodle_memory import default_root


class HistoryIntegration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, XDG_DATA_HOME=tmp.name, XDG_CONFIG_HOME=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.options = {'history':False, 'all-apps':False, 'history-titles':True, 'history-notes':True}
        self.grants = {'code.desktop':'titles', 'terminal.desktop':'titles'}
        self.preferences = Mock()
        self.preferences.props.settings_schema.has_key.side_effect = lambda key: key != 'reminder-preferences'
        self.preferences.get_boolean.side_effect = self.options.get
        self.preferences.get_value.return_value.unpack.side_effect = lambda: self.grants.copy()
        self.preferences.get_string.return_value = ''
        self.preferences.set_string.side_effect = self.save
        self.s = Service.__new__(Service)
        self.s.core = Recall()
        self.s.bus = Mock()
        self.s.appeared(None,None,':1.1')
        with patch('companion.history.preferences',return_value=self.preferences):
            self.a = self.s.archive = Archive(self.s)
        self.addCleanup(self.close)
        self.clock = int(time.time())-120
        self.query = dict(day=date.fromtimestamp(self.clock).isoformat(),query='',marked=False)

    def close(self):
        if self.a.writer and not self.a.writer.done.done():
            self.a.stop()
            self.a.writer.request('close').result(4)

    def save(self,key,value):
        self.preferences.get_string.return_value = value
        return True

    def wait(self, test):
        deadline = time.monotonic()+5
        while not test():
            GLib.MainContext.default().iteration(False)
            self.assertLess(time.monotonic(),deadline)
            time.sleep(.005)

    def enable(self):
        self.options['history'] = True
        self.a.configure()
        self.wait(lambda: self.a.failed or not self.a.cleaning)
        self.a.writer._clock = lambda: self.clock
        self.s.dispatch(dict(version=2,op='start',mode='titles',permissions=self.grants))

    def step(self, op, **args):
        t = self.s.timeline
        self.s.dispatch(dict(version=2,op=op,session=t.session,seq=t.seq+1,
                             generation=t.generation+(op=='invalidate'),**args))

    def request(self, op, **args):
        results = []
        self.a.request(dict(op=op,**args),results.append)
        self.wait(lambda: results)
        return results[0]

    def pulse(self, activity):
        t = self.s.timeline
        self.request('pulse',event=t.current['event_id'],session=t.session,
                     generation=t.generation,stamp=GLib.get_monotonic_time(),activity=activity)

    def visit(self,name='code',title='Lecture notes',**kw):
        self.step('invalidate')
        self.step('focus',**sample(name,title,**kw))
        self.pulse('foreground')
        self.a.tracker.monotonic = lambda: self.clock
        self.a.tracker._origin = self.a.tracker._last = self.clock

    def test_default_off_no_backfill_terminal_and_session_delete(self):
        self.assertIsNone(self.a.writer)
        self.request('resume')
        self.assertFalse(default_root().exists())
        self.enable()
        self.visit('terminal','',category='TerminalEmulator')
        self.step('mark',event_id=self.s.timeline.current['event_id'])
        self.pulse('foreground')
        self.clock += 10
        self.pulse('boundary')
        self.step('notes',goal='Canary',note='Canary')
        rows = self.request('page',**self.query)['rows']
        self.assertEqual(len(rows),1)
        self.assertNotIn('Canary',json.dumps(rows))
        self.assertNotIn('session',rows[0])
        prep = self.request('prepare-forget',scope={'session':True})
        self.request('confirm-forget',ticket=prep['ticket'])
        self.wait(lambda:not self.a.cleaning)
        self.assertFalse(self.request('page',**self.query)['rows'])

    def test_all_apps_session_does_not_expand_saved_history_scope(self):
        self.enable()
        self.s.dispatch(dict(version=2, op='start', mode='titles', permissions=self.grants, all_apps=True))
        self.step('invalidate')
        self.step('focus', **sample('unlisted', 'Volatile title'))
        self.pulse('foreground')
        self.assertEqual(self.s.timeline.current['title'], 'Volatile title')
        self.assertIsNone(self.a.tracker)
        self.assertFalse(self.request('page', **self.query)['rows'])
        self.visit()
        self.clock += 12
        self.pulse('boundary')
        self.assertEqual([row['app'] for row in self.request('page', **self.query)['rows']], ['code'])

    def test_revoke_and_stale_read(self):
        self.enable()
        self.visit()
        self.clock += 10
        self.pulse('boundary')
        cached = []
        self.a.request(dict(op='resume'),cached.append)
        self.grants.clear()
        self.a.configure()
        self.wait(lambda:cached and not self.a.cleaning)
        self.assertNotIn('resume',cached[0])
        self.assertIsNone(self.request('resume')['resume']['last'])

    def test_bad_disk_keeps_live_recall(self):
        root = default_root()
        root.mkdir(parents=True,mode=0o755)
        root.chmod(0o755)
        self.enable()
        self.assertTrue(self.a.failed)
        self.step('invalidate')
        self.step('focus',**sample('code'))
        self.assertEqual(self.s.timeline.current['title'],'Guide')
        self.assertNotIn('resume',self.request('resume'))
        prep = self.request('prepare-forget',scope={'everything':True})
        self.assertEqual(self.request('confirm-forget',ticket=prep['ticket'])['status'],
                         'Deletion unconfirmed')

    def test_duplicate_pulse_and_unverified_gap(self):
        self.enable()
        self.visit()
        self.clock += 30
        self.pulse('foreground')
        self.assertTrue(self.a.timer._tick())
        self.clock += 7
        self.a.checked -= 10
        self.pulse('boundary')
        self.assertEqual(self.request('resume')['resume']['last']['seconds'],30)

    def test_short_visit_commits_once_and_health_never_exposes_the_title(self):
        self.enable()
        self.visit(title='Unpublished manuscript')
        def snapshot():
            self.a.writer.request('flush').result(3)
            return self.request('observation-health',session=self.s.timeline.session)['health']
        self.assertEqual(snapshot()['committed'],0)
        self.clock += 3
        self.pulse('foreground')
        health = snapshot()
        self.assertEqual([health[k] for k in ('received','accepted','started','committed')],[1]*4)
        self.assertNotIn('manuscript',json.dumps(health))
        self.assertNotIn('code.desktop',json.dumps(health))
        self.assertIsInstance(health['lastObserved'],int)
        self.clock += 2
        self.pulse('boundary')
        self.assertEqual(snapshot()['committed'],1)
        self.assertEqual(self.request('resume')['resume']['last']['seconds'],5)

    def test_long_and_short_visits_across_checkpoint(self):
        self.enable()
        self.clock -= 120
        for i, duration in enumerate((40,40,5,5)):
            self.visit(title=f'Example {i}')
            for elapsed in range(1,duration+1):
                self.clock += 1
                if elapsed % 3 == 0:
                    self.pulse('foreground')
                if elapsed == 30:
                    self.assertTrue(self.a.timer._tick())
            self.pulse('boundary')
            self.a.writer.request('flush').result(3)
            health = self.request('observation-health',session=self.s.timeline.session)['health']
            self.assertEqual(health['committed'],i+1)
            self.assertEqual(self.request('resume')['resume']['last']['seconds'],duration)

    def test_live_only_access_explained_and_never_saved(self):
        self.enable()
        self.step('invalidate')
        self.a.rules['levels'].pop('code.desktop')
        self.step('focus',**sample('code','Fictional private draft'))
        self.pulse('foreground')
        self.clock += 5
        self.pulse('boundary')
        health = self.request('observation-health',session=self.s.timeline.session)['health']
        self.assertEqual((health['accepted'],health['committed']),(1,0))
        self.assertIn('Live only',health['detail'])
        self.assertFalse(self.request('page',**self.query)['rows'])

    @patch('companion.inference.request')
    def test_history_preview_never_hosted_and_ticket_revoked(self, network):
        self.enable()
        for title in ('Lecture notes', 'Lecture notes example'):
            self.visit(title=title)
            self.clock += 3
            self.pulse('boundary')
        profile = cfg.defaults()
        profile.update(default_provider='nvidia', profiles={'nvidia':cfg.profile('nvidia','fake/chat'),
                                                            'ollama':cfg.profile('ollama','test:1b')})
        cfg.save(profile)
        self.assertNotIn('preview', self.request('preview',**self.query))
        profile['default_provider']='ollama'
        cfg.save(profile)
        review = self.request('preview',**self.query)
        self.assertIn('lecture', review['preview'])
        passive = self.request('resume', bubble=True)
        self.assertEqual(passive['resume']['last']['app'], 'code')
        self.assertEqual(self.a.review_id, review['ticket'])
        prep = self.request('prepare-forget',scope={'everything':True})
        self.request('confirm-forget',ticket=prep['ticket'])
        with self.assertRaises(ValueError):
            self.request('confirm',ticket=review['ticket'])
        network.assert_not_called()

    def test_changed_evidence_requires_another_review(self):
        self.enable()
        self.visit()
        t = self.s.timeline
        scope = dict(session=t.session, generation=t.generation)
        state = self.request('activities', **scope)
        t.current['title'] = 'Updated label'
        reply = self.request('activities', action='create', revision=state['revision'],
                             items=[t.current['event_id']], name='Fixture', **scope)
        self.assertIn('status', reply)
        self.assertFalse(self.request('activities', **scope)['goals'])

    def test_assignment_before_first_checkpoint(self):
        self.enable()
        self.visit()
        t = self.s.timeline
        def ask(**kw):
            return self.request('activities', session=t.session, generation=t.generation, **kw)
        state = ask()
        ask(action='create', revision=state['revision'], items=[t.current['event_id']], name='First')
        self.assertFalse(self.a.places)
        self.clock += 12
        self.pulse('boundary')
        self.a.clear_activities()
        self.assertIn('code', ask()['goals'][0]['place'])

    def test_membership_persistence_and_revocation(self):
        self.enable()
        self.visit()
        self.clock += 12
        self.pulse('boundary')
        t = self.s.timeline
        def ask(**kw):
            return self.request('activities', session=t.session, generation=t.generation, **kw)
        state = ask()
        self.assertTrue(state['persistent'])
        chosen = state['items'][0]['event_id']
        state = ask(action='create', revision=state['revision'], items=[chosen], name='Manual goal')
        key = state['goals'][0]['id']
        self.assertEqual(state['items'][0]['activity'], key)
        self.assertTrue(self.a.places)
        self.a.clear_activities()
        self.assertEqual(ask()['goals'][0]['id'], key)
        self.grants.clear()
        self.a.configure()
        self.wait(lambda:not self.a.cleaning)
        self.s.dispatch(dict(version=2, op='off'))
        self.assertFalse(ask()['goals'][0]['place'])
        prep = self.request('prepare-forget', scope={'everything':True})
        self.request('confirm-forget', ticket=prep['ticket'])
        self.wait(lambda:not self.a.cleaning)
        self.assertFalse(ask()['goals'])
