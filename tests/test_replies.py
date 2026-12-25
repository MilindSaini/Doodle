"""Stage C pure reply contract and acceptance scenarios (C01-C08). No real bus or models."""
from datetime import datetime, timedelta
import json
import unittest

from companion import replies
from tests import test_hybrid_service as harness


class ReplyContract(unittest.TestCase):
    def test_closed_action_allowlist_and_sanitization(self):
        out = replies.build_reply(
            kind='answer\x00bad',
            message='Hello\x07 world',
            qualification='Partial\x1b',
            next_step='Ask again',
            source='unexpected',
            coverage='weird',
            evidence_refs=['a', '', 'a', 123, 'b'],
            actions=['show_sources', 'rm_rf', 'execute_command', 'clarify', 'show_sources'],
            review_required=1,
        )
        self.assertEqual(out['kind'], 'answerbad')
        self.assertEqual(out['message'], 'Hello world')
        self.assertEqual(out['qualification'], 'Partial')
        self.assertEqual(out['source'], 'none')
        self.assertEqual(out['coverage'], 'none')
        self.assertEqual(out['evidence_refs'], ['a', 'b'])
        self.assertEqual(out['actions'], ['show_sources', 'clarify'])
        self.assertTrue(out['review_required'])

    def test_duration_formatting(self):
        self.assertEqual(replies.format_duration(0), 'no active window time')
        self.assertEqual(replies.format_duration(45), '45 s')
        self.assertEqual(replies.format_duration(840), '14 min')
        self.assertEqual(replies.format_duration(865), '14 min 25 s')
        self.assertEqual(replies.format_duration(3600), '1 hr')
        self.assertEqual(replies.format_duration(3900), '1 hr 5 min')

    def test_friendly_fallback_hides_internal_jargon(self):
        self.assertIn('online service in time',
                      replies.friendly_fallback('Provider timed out', hosted=True))
        self.assertIn('local helper wasn’t available',
                      replies.friendly_fallback('local model unavailable', local_model=True))
        self.assertIn('word matching',
                      replies.friendly_fallback('BGE missing; fallback'))
        self.assertIn('stayed on this device',
                      replies.friendly_fallback('Some labels are local only.'))


class EverydayAnswers(harness.HybridHarness, unittest.TestCase):
    def visit_at(self, minute, title, app='Document Viewer', category='Office'):
        base = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0) - timedelta(days=1)
        t = self.s.timeline
        t.clock = lambda: 0
        t.wall = lambda: (base + timedelta(minutes=minute)).astimezone().isoformat()
        self.visit(title=title, app=app, category=category)
        return base

    def test_C01_mark_note_and_chronological_predecessor(self):
        self.visit_at(0, 'Balcony Garden', app='Document Viewer', category='Office')
        self.step('mark', event_id=self.s.timeline.current['event_id'])
        self.step('notes', goal='Balcony Garden', note='Check how often to water the seedlings')
        self.visit_at(5, 'Shopping list', app='Notes', category='TextEditor')
        self.visit_at(9, 'Sports results', app='Reader', category='Office')

        recall = self.ask(question='Where was I?', englishVersion=1)
        self.assertEqual(recall['reply']['kind'], 'recall')
        self.assertIn('Balcony Garden', recall['reply']['message'])
        self.assertIn('Check how often to water the seedlings', recall['reply']['next_step'])

        intent = self.ask(question='What was I going to check?', englishVersion=1)
        self.assertEqual(intent['reply']['kind'], 'next_step')
        self.assertIn('water the seedlings', intent['reply']['message'])
        self.assertIn('Balcony Garden', intent['reply']['message'])

        before = self.ask(question='What did I open just before the sports results?', englishVersion=1)
        self.assertEqual(before['reply']['kind'], 'previous')
        self.assertIn('Shopping list', before['reply']['message'])
        self.assertNotIn('Balcony Garden', before['reply']['message'])
        self.http.assert_not_called()

    def test_C02_disambiguation_returns_structured_choices(self):
        self.visit_at(0, 'Grocery budget', app='Sheet', category='Office')
        self.visit_at(4, 'Dinner budget', app='Sheet', category='Office')
        # No manual separation! Two distinct titles sharing only "budget" must be ambiguous.
        reply = self.ask(question='budget', englishVersion=1)
        self.assertTrue(reply['ambiguous'])
        self.assertEqual(reply['reply']['kind'], 'clarify')
        self.assertEqual(len(reply['choices']), 2)
        labels = {c['label'] for c in reply['choices']}
        self.assertEqual(labels, {'Grocery budget', 'Dinner budget'})
        chosen = self.ask(question=reply['choices'][0]['question'], englishVersion=1)
        self.assertFalse(chosen['ambiguous'])
        self.assertIn(reply['choices'][0]['label'], chosen['reply']['message'])

    def test_C03_overlapping_intervals_and_idle_exclusion(self):
        day = (datetime.now() - timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
        w = self.a.writer
        key = w.begin()
        spans = [
            (0, 600, 'Dinner budget', 'foreground'),
            (480, 480, 'Dinner budget', 'foreground'),
            (300, 120, 'Dinner budget', 'idle'),
        ]
        for i, (start, length, title, activity) in enumerate(spans):
            event = dict(category='Office', app_id='code.desktop', app='Sheet', event_id=f'c03-{i}',
                         title=title, at=(day + timedelta(seconds=start)).astimezone().isoformat(),
                         seconds=length, activity=activity)
            self.assertTrue(w.submit(key, event, permission='title', save_titles=True))
        w.request('flush').result(3)
        dates = dict(first=day.date().isoformat(), last=day.date().isoformat())
        out = self.ask(question='How long was I working on Dinner budget?', englishVersion=1, **dates)
        self.assertEqual(out['measurement']['seconds'], 840)
        self.assertEqual(out['reply']['kind'], 'duration')
        self.assertIn('14 min', out['reply']['message'])
        self.assertNotIn('Local evidence', out['reply']['message'])

    def test_C06_contents_question_with_title_only_is_honest(self):
        self.visit_at(0, 'Balcony Garden', app='Document Viewer', category='Office')
        for question in ('What did it say?', 'What does Balcony Garden say?', 'What is inside Balcony Garden?'):
            out = self.ask(question=question, englishVersion=1)
            self.assertEqual(out['reply']['kind'], 'contents_unavailable', question)
            self.assertIn('not what’s written inside', out['reply']['message'])
            self.assertFalse(out['facts'])
            self.assertNotIn('ticket', out)
        self.http.assert_not_called()

    def test_C05_and_C08_no_model_or_invalid_ticket_safety(self):
        self.visit_at(0, 'Balcony Garden', app='Document Viewer', category='Office')
        out = self.ask(question='Balcony Garden', englishVersion=1)
        self.assertEqual(out['reply']['source'], 'activity')
        self.assertFalse(out['reply']['review_required'])
        self.assertNotIn('Local evidence', out['reply']['message'])
        self.assertNotIn('local-bge', out['reply']['message'])
        # Confirming a forged ticket must never dispatch.
        bad = self.ask('confirm', ticket='forged-ticket')
        self.assertNotIn('ticket', bad)
        self.http.assert_not_called()

    def test_C07_provider_prose_stays_plain_text_and_never_creates_controls(self):
        self.visit_at(0, 'Balcony Garden guide', app='Document Viewer', category='Office')
        self.visit_at(2, 'Balcony Garden notes', app='Document Viewer', category='Office')
        self.provider = 'nvidia'
        self.options['hybrid-sharing'] = True
        plan = self.ask(question='What connects these?', englishVersion=1)
        self.assertTrue(plan['reply']['review_required'])
        self.assertIn('review_send', plan['reply']['actions'])
        self.keys.side_effect = None
        self.keys.return_value = 'x' * 32
        def respond(connection, path, *args, **kw):
            if path.endswith('/models'):
                return {'data': [{'id': plan['model']}]}
            return {'choices': [{'message': {'content': json.dumps(dict(
                relation='same_topic', evidence=['e1', 'e2'],
                topic_source='e1', next_step='review_last'))}}]}
        self.http.side_effect = respond
        result = self.ask('confirm', ticket=plan['ticket'])
        self.assertFalse(result['reply']['review_required'])
        self.assertNotIn('review_send', result['reply']['actions'])
        self.assertNotIn('execute', str(result['reply']['actions']))
