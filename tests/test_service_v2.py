import unittest
import os
from unittest.mock import Mock, patch
from companion.core import Recall
from companion.service import Service
from tests.test_events import sample


class Dispatch(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, XDG_CONFIG_HOME='/dev/null/config')
        env.start()
        self.addCleanup(env.stop)
        self.s = Service.__new__(Service)
        self.s.core = Recall()
        self.s.bus = Mock()
        self.s.appeared(None, None, ':1.1')
        self.s.access = Mock()
        self.start = dict(version=2, op='start', mode='titles', permissions={'reviewer.desktop': 'labels'})
        self.s.dispatch(self.start)

    def step(self, op, **data):
        t = self.s.timeline
        return self.s.dispatch(dict(version=2, op=op, session=t.session,
                                    seq=t.seq+1, generation=t.generation+(op == 'invalidate'), **data))

    def test_revocation_and_focus(self):
        self.step('invalidate')
        event = self.step('focus', **sample(pid=9))['current']
        done = self.s.access.start.call_args.args[2]
        done(dict(label='Old', ref='a'*32))
        done(dict(label='New', ref='b'*32))
        self.s.bus.emit_signal.assert_called_once()
        self.assertIsNone(self.s.timeline.current['tab_label'])
        current = self.step('enrich', event_id=event['event_id'])['current']
        self.assertEqual(current['tab_label'], 'New')
        self.step('invalidate')
        self.step('focus', **sample(pid=10))
        done(dict(label='Late'))
        self.assertIsNone(self.s.pending)
        self.s.dispatch(dict(self.start, permissions={}))
        done(dict(label='Revoked'))
        self.assertIsNone(self.s.pending)
        self.assertFalse(self.s.timeline.spans)

    def test_no_optional_io_or_title_bypass(self):
        self.s.dispatch(dict(self.start, mode='apps'))
        self.step('invalidate')
        with self.assertRaises(ValueError):
            self.step('focus', **sample(pid=3))
        self.step('focus', **sample(title=''))
        self.s.access.start.assert_not_called()
        self.assertFalse(self.s.summaries.worker.proc)

    def test_optional_result_cannot_survive_correction(self):
        self.step('invalidate')
        first = self.step('focus', **sample(title='JWT authentication'))['current']
        self.step('mark', event_id=first['event_id'])
        self.step('invalidate')
        second = self.step('focus', **sample(title='JWT authentication reference'))['current']
        model = self.s.summaries
        model.worker = Mock()
        preview = self.step('preview', provider='local', model='fixture:1b', limit=2,
                            demo=False)['model']
        with patch('companion.summaries.reserve'):
            self.step('confirm', ticket=preview['ticket'])
        done = model.worker.start.call_args.args[2]
        self.step('correct', event_id=second['event_id'], choice='separate')
        done({'links': [['e2', ['authentication', 'jwt']]]})
        self.s.bus.emit_signal.assert_not_called()
        self.assertEqual(self.step('recall')['model']['status'], 'Local rules')

    @patch('companion.service.GLib.source_remove')
    @patch('companion.service.GLib.timeout_add', return_value=77)
    @patch('companion.service.configuration.path', side_effect=OSError)
    def test_review_invalidated_with_unavailable_file_monitor(self, path, schedule, remove):
        self.s.watch_preferences()
        schedule.assert_not_called()
        self.s.summaries.ticket = 'open'
        self.s.watch_preferences()
        schedule.assert_called_once_with(1000, self.s.poll_preferences)
        with patch.object(self.s.summaries, 'changed', return_value=True):
            self.assertFalse(self.s.poll_preferences())
        self.assertIsNone(self.s.summaries.ticket)
        remove.assert_called_once_with(77)
        self.s.bus.emit_signal.assert_called_once()
