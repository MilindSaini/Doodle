"""Fictional service to writer to presentation regressions. No real connections."""
import json
import time
import unittest
from unittest.mock import Mock, patch
from companion import configuration as cfg, hybrid_worker
from tests.test_hybrid_service import HybridHarness
from tests.test_phase6_complete import Phase6Harness


class ActivityDelivery(HybridHarness, unittest.TestCase):
    def test_focus_preserves_frozen_review_but_revokes_dispatch(self):
        self.provider = 'nvidia'
        self.options['hybrid-sharing'] = True
        self.visit(title='Orchard inventory')
        review = self.ask(question='Orchard')
        deadline = self.h.context['deadline']
        self.visit(title='Orchard new activity')
        self.assertIsNotNone(self.h.context)
        self.assertTrue(review['frozenActivity'])
        self.assertIsNone(self.h.plan)
        self.assertEqual(deadline, self.h.context['deadline'])
        stale = self.ask('confirm', ticket=review['ticket'])
        self.assertNotIn('ticket', stale)
        refreshed = self.ask('retry', turnId=review['turnId'], attemptId=review['attemptId'])
        self.assertNotEqual(refreshed['ticket'], review['ticket'])
        self.assertEqual(refreshed['preview'], review['preview'])
        self.assertLessEqual(refreshed['expires'], time.time()+90)
        self.step('invalidate')
        self.step('gap')
        self.assertIsNone(self.h.context)
        self.http.assert_not_called()
        self.keys.assert_not_called()

    def test_earlier_today_stays_frozen_but_current_focus_does_not(self):
        self.provider = 'nvidia'
        self.options.update({'hybrid-sharing': True, 'hybrid-summaries': True})
        self.visit(title='Orchard inventory')
        self.clock += 12
        self.pulse('boundary')
        self.visit(title='Harbour timetable')
        review = self.ask(question='What was I working on earlier today?', englishVersion=1)
        self.assertTrue(review['frozenActivity'])
        self.visit(title='New unrelated window')
        again = self.ask('retry', turnId=review['turnId'], attemptId=review['attemptId'])
        self.assertEqual(again['preview'], review['preview'])
        self.assertNotIn('New unrelated window', again['preview'])
        live = self.ask('current')
        self.assertFalse(live['frozenActivity'])
        self.step('invalidate')
        self.assertIsNone(self.h.context)
        self.http.assert_not_called()

    def test_retry_cannot_restore_last_excluded_title(self):
        self.provider = 'nvidia'
        self.options['hybrid-sharing'] = True
        self.visit(title='Orchard inventory')
        review = self.ask(question='Orchard')
        removed = self.ask('exclude', ticket=review['ticket'], index=0)
        self.assertNotIn('ticket', removed)
        again = self.ask('retry', turnId=removed['turnId'], attemptId=removed['attemptId'])
        self.assertNotIn('preview', again)
        self.assertNotIn('ticket', again)
        self.http.assert_not_called()

    def test_focus_during_dispatch_still_revokes_worker(self):
        self.provider = 'nvidia'
        self.options['hybrid-sharing'] = True
        self.visit()
        review = self.ask()
        timeline = self.s.timeline
        received = []
        self.h.worker.start = Mock()
        self.h.request(dict(op='hybrid', action='confirm', ticket=review['ticket'],
                            session=timeline.session, generation=timeline.generation), received.append)
        self.h.worker.start.assert_called_once()
        authorized = self.h.worker.authorize
        self.assertTrue(authorized())
        self.step('invalidate')
        self.assertFalse(authorized())
        self.assertIsNone(self.h.context)
        self.assertIn('cancelled', received[0]['status'])
        self.http.assert_not_called()

    def test_focus_cannot_rebind_changed_policy_or_expired_review(self):
        self.provider = 'nvidia'
        self.options['hybrid-sharing'] = True
        self.visit()
        review = self.ask()
        self.assertIn('ticket', review)
        self.h.context['deadline'] = time.monotonic() - 1
        self.step('invalidate')
        self.assertIsNone(self.h.context)
        self.visit()
        review = self.ask()
        self.assertIn('ticket', review)
        self.options['hybrid-sharing'] = False
        self.step('invalidate')
        self.assertIsNone(self.h.context)
        self.http.assert_not_called()

    def test_B02_C01_D01_typed_duration_and_retry(self):
        self.provider = 'nvidia'
        self.options['hybrid-sharing'] = True
        self.visit(title='Orchard inventory')
        self.clock += 14
        self.pulse('boundary')
        self.visit(title='Salt marsh')
        review = self.ask(question='How long on orchard inventory?', englishVersion=1)
        self.assertIn('ticket', review)
        self.assertEqual(review['reply']['state'], 'review')
        self.assertNotIn('Salt marsh', review['preview'])
        self.assertNotIn('seconds', json.loads(review['preview'])['messages'][1]['content'])
        again = self.ask('retry', turnId=review['turnId'], attemptId=review['attemptId'])
        self.assertNotEqual(again['ticket'], review['ticket'])
        self.assertEqual(again['measurement'], review['measurement'])
        self.assertNotIn('ticket', self.ask('retry', turnId=review['turnId'], attemptId=review['attemptId']))
        self.http.assert_not_called()

    def test_C01_C03_D09_approved_bytes_and_failed_retry(self):
        self.provider = 'nvidia'
        self.options['hybrid-sharing'] = True
        self.visit(title='Orchard records')
        self.visit(title='Orchard inventory')
        review = self.ask(question='Orchard')
        reviewed = self.ask('exclude', ticket=review['ticket'], index=0)
        self.http.assert_not_called()
        self.keys.side_effect = None
        self.keys.return_value = 'f'*32
        prose = 'The titles suggest a likely interest in orchard inventory.'
        def response(text):
            answer = dict(interpretations=[dict(text=text, evidence=['e1'])], suggestion=None)
            return dict(choices=[dict(message=dict(content=json.dumps(answer)))])
        self.http.side_effect = [dict(data=[dict(id=reviewed['model'])]),response(prose),
                                 response('You completed a booking.')]
        valid = self.ask('confirm', ticket=reviewed['ticket'])
        self.assertEqual(self.http.call_args.args[2],reviewed['preview'].encode())
        self.assertEqual(valid['reply']['message'].count(prose), 1, valid)
        self.assertLessEqual(reviewed['expires'], time.time()+90)
        self.assertGreater(valid['expires'], time.time()+300)
        self.assertGreater(self.h.context['deadline'], time.monotonic()+300)
        self.assertEqual(valid['reply']['provenance']['actual_writer'],'nvidia')
        self.visit(title='New orchard document')
        retry = self.ask('retry', turnId=valid['turnId'],attemptId=valid['attemptId'])
        self.assertEqual(valid['turnId'],retry['turnId'])
        self.assertEqual(retry['preview'], reviewed['preview'])
        self.assertNotIn('Orchard records', retry['preview'])
        self.assertNotIn(prose, retry['preview'])
        self.assertEqual(self.http.call_count,2)
        failed = self.ask('confirm',ticket=retry['ticket'])
        self.assertEqual(self.http.call_count,3)
        self.assertEqual(failed['reply']['state'],'failed',failed)
        self.assertEqual(failed['reply']['earlier_answer'],valid['reply']['message'])
        self.assertNotIn('booking',str(failed))
        self.assertEqual(valid['expires'], failed['expires'])
        self.assertGreater(self.h.context['deadline'], time.monotonic()+300)

    def test_dispatch_cutoff_does_not_discard_activity_already_sent(self):
        self.provider = 'nvidia'
        self.options['hybrid-sharing'] = True
        self.visit(title='Orchard inventory')
        review = self.ask(question='Orchard')
        self.keys.side_effect = None
        self.keys.return_value = 'f'*32
        before = self.h.context['deadline']
        def delayed(*args, **kw):
            if len(self.http.call_args_list) == 1:
                return dict(data=[dict(id=review['model'])])
            self.assertEqual(self.jobs[-1]['deadline'], before)
            self.jobs[-1]['deadline'] = 0
            prose = dict(text='The titles suggest interest in orchard inventory.', evidence=['e1'])
            return dict(choices=[dict(message=dict(content=json.dumps(dict(
                interpretations=[prose], suggestion=None))))])
        self.http.side_effect = delayed
        result = self.ask('confirm', ticket=review['ticket'])
        self.assertEqual(result['reply']['provenance']['actual_writer'], 'nvidia')
        self.assertEqual(self.http.call_count, 2)

    def test_F02_mark_bound_reminder_does_not_borrow_focus(self):
        self.visit(title='Community poster')
        ref = self.s.timeline.current['event_id']
        self.step('mark', event_id=ref)
        self.visit(title='Different reading')
        result = self.ask(question='What should I pick up next?', reminderRef=ref,englishVersion=1)
        self.assertIn('Community poster',str(result['facts']))
        self.assertNotIn('Different reading',str(result['facts']))
        self.step('mark',event_id=self.s.timeline.current['event_id'])
        self.assertNotIn('answer',self.ask(question='What next?',reminderRef=ref,englishVersion=1))
        self.http.assert_not_called()

    def test_F02_D03_reminder_draft_uses_only_the_reviewed_note(self):
        self.provider = 'nvidia'
        self.options['hybrid-sharing'] = True
        self.visit(title='Marked place')
        ref = self.s.timeline.current['event_id']
        self.step('mark',event_id=ref)
        self.step('notes',goal='Workshop',note='Ask whether stools are included.')
        self.visit(title='Unrelated window')
        args = dict(question='Can you turn that into a message?',reminderRef=ref,englishVersion=1)
        denied = self.ask(**args)
        self.assertNotIn('ticket',denied)
        self.options['share-notes-cloud'] = True
        review = self.ask(**args)
        self.assertIn('stools',review['preview'])
        self.assertNotIn('Marked place',review['preview'])
        self.assertNotIn('Unrelated window',review['preview'])
        self.step('unmark',event_id=ref)
        self.assertNotIn('ticket',self.ask('retry',turnId=review['turnId'],attemptId=review['attemptId']))
        self.http.assert_not_called()

    def test_A04_notes_survive_ordinary_mark_edits(self):
        self.ask('note-save-session',text='Revisit creek survey')
        self.visit(title='Meeting agenda')
        self.step('mark',event_id=self.s.timeline.current['event_id'])
        self.assertIn('creek',str(self.ask('note-list')['session']))
        self.step('unmark',event_id=self.s.timeline.current['event_id'])
        self.assertIn('creek',str(self.ask('note-list')['session']))

    def test_D08_aggregate_over_100_mixed_scope(self):
        from datetime import datetime, timedelta
        self.provider = 'nvidia'
        self.options.update({'hybrid-sharing':True,'hybrid-summaries':True})
        self.grants['unseen.desktop'] = 'apps'
        self.enable()
        writer = self.a.writer
        session = writer.begin()
        start = (datetime.now().astimezone()-timedelta(days=1)).replace(hour=9,minute=0,second=0,microsecond=0)
        for i in range(120):
            title = i%3 == 0
            self.assertTrue(writer.submit(session,dict(app_id='code.desktop' if title else 'unseen.desktop',
                app='Quill' if title else 'Loom', category='TextEditor',event_id=str(i),
                title='Market timetable' if title else 'Withheld canary',seconds=10,activity='foreground',
                at=(start+timedelta(seconds=10*i)).isoformat()),permission='title' if title else 'app',save_titles=True))
            if i%25 == 24:
                writer.request('flush').result(5)
        writer.request('flush').result(5)
        result=self.ask(question='Summarize yesterday',englishVersion=1)
        self.assertEqual(result['overview']['seconds'],1200)
        self.assertEqual(result['overview']['visits'],120)
        self.assertNotIn('Withheld',str(result))
        packet=json.loads(result['preview'])['messages'][1]['content']
        self.assertNotIn('Loom',packet)
        self.assertNotIn('120',packet)
        self.assertLessEqual(len(json.loads(packet)['observations']),4)
        self.assertIn('Market timetable',packet)

    def test_B08_summary_routes_blocked(self):
        self.visit(title='Desert survey')
        self.provider = 'nvidia'
        self.options.update({'hybrid-sharing':True,'hybrid-summaries':False})
        for action in ('summary','search'):
            answer = self.ask(action,question='Summarize today', englishVersion=1)
            self.assertNotIn('ticket',answer)
        self.assertTrue(all(job['action']=='rank' for job in self.jobs))
        self.http.assert_not_called()

    def test_D02_D06_predecessor_of_an_ordered_choice(self):
        self.visit(title='First unrelated place')
        self.visit(title='Kitchen budget')
        self.visit(title='Second unrelated place')
        self.visit(title='Trip budget')
        prompt = self.ask(question='How long on the budget?', englishVersion=1)
        expected = {'Kitchen budget':'First unrelated place', 'Trip budget':'Second unrelated place'}
        choice = prompt['choices'][1]['label']
        earlier = self.ask(question='What came before the second one?',englishVersion=1)
        self.assertIn(expected[choice],str(earlier['facts']))
        self.ask('clear-thread')
        self.assertIn('expired',self.ask(question='the second one',englishVersion=1)['status'])

    def test_D02_ordinal(self):
        self.visit(title='Kitchen budget')
        self.visit(title='Trip budget')
        choices = self.ask(question='How long on the budget?', englishVersion=1)['choices']
        result = self.ask(question='the second one', englishVersion=1)
        self.assertIn(choices[1]['label'], result['answer']['fact'])
        self.assertFalse(result['ambiguous'])


class Conversations(Phase6Harness, unittest.TestCase):
    def setUp(self):
        super().setUp()
        config = cfg.defaults()
        config['profiles']['nvidia'] = cfg.profile('nvidia', 'vendor/sample')
        cfg.save(config)
        self.settings.set_string('hybrid-reasoning', 'nvidia')
        self.settings.set_boolean('general-cloud-text', True)
        self.settings.set_boolean('share-notes-cloud', True)

    def test_note_sharing_and_reminder_setup_are_explicit(self):
        self.settings.set_boolean('share-notes-cloud', False)
        self.ask_hybrid(action='note-save-session', text='Confirm the room capacity')
        denial = self.ask_hybrid(action='search', question='Turn that into an email')
        self.assertNotIn('ticket', denial)
        self.assertIn('open_note_settings', denial['reply']['actions'])
        self.assertNotIn('use_builtin_once', denial['reply']['actions'])
        self.assertIn('Allow manual notes online', denial['reply']['message'])
        self.settings.set_boolean('share-notes-cloud', True)
        review = self.ask_hybrid(action='retry', turnId=denial['turnId'], attemptId=denial['attemptId'])
        self.assertIn('Confirm the room capacity', review['preview'])
        self.settings.set_boolean('share-notes-cloud', False)
        expired = self.ask_hybrid(action='confirm-gen', ticket=review['ticket'])
        self.assertEqual(expired['outcome'], 'expired')
        alarm = self.ask_hybrid(action='search', question='Remind me in ten minutes to return')
        self.assertIn('open_reminders', alarm['reply']['actions'])
        self.assertEqual(self.settings.get_string('return-assistance'), 'off')
        self.assertFalse(self.settings.get_boolean('share-notes-cloud'))

    def test_general_review_expires_before_answer(self):
        rev = self.ask_hybrid(action='search', question='What is a mural?')
        self.assertLessEqual(rev['expires'], time.time()+90)
        plan = self.service.hybrid.gen_plan
        def delayed(module, job, cb, timeout):
            self.assertTrue(self.service.hybrid.worker.authorize())
            plan['deadline'] = 0  # Review expires after transport accepted the request.
            self.assertFalse(self.service.hybrid.worker.authorize())
            cb(dict(source='nvidia', outcome='valid', sent=True, message='A mural is a painting on a wall.'))
        self.service.hybrid.worker.start = delayed
        answer = self.ask_hybrid(action='confirm-gen', ticket=rev['ticket'])
        self.assertGreater(answer['expires'], time.time()+300)
        self.assertLessEqual(answer['expires'], time.time()+600)
        self.assertNotIn('ticket', answer)
        retry = self.ask_hybrid(action='retry', turnId=answer['turnId'], attemptId=answer['attemptId'])
        self.assertLessEqual(retry['expires'], time.time()+90)
        self.assertEqual(retry['preview'], rev['preview'])
        stopped = self.ask_hybrid(action='stop')
        self.assertEqual(stopped['reply']['earlier_answer'], answer['reply']['message'])
        self.assertEqual(stopped['expires'], answer['expires'])

    def test_A03_undo_of_prior_edit_keeps_the_new_note(self):
        self.settings.set_boolean('history', True)
        self.settings.set_boolean('history-notes', True)
        archive = self.service.archive
        self.wait(lambda: not archive.cleaning)
        book = archive.book
        timeline = self.service.timeline
        def change(action, **fields):
            result = []
            archive.activity_request(dict(action=action, revision=book.revision,
                session=timeline.session, generation=timeline.generation, **fields), result.append)
            self.wait(lambda: bool(result))
            self.assertIn('goals', result[0])
        change('create', name='Lanterns')
        key = book.current()['id']
        change('rename', id=key, name='Lights')
        deadline = book.undo_until
        note = self.ask_hybrid(action='note-save-saved', text='Ask for the shipping date')
        self.assertTrue(note['ok'])
        self.assertIsNotNone(book.undo)
        self.assertEqual(book.undo_until, deadline)
        change('undo')
        stored, _, _ = archive.writer.request('load_goals').result(4)
        self.assertEqual(stored[key]['name'], 'Lanterns')
        self.assertEqual(stored[note['id']]['note'], 'Ask for the shipping date')
        self.assertEqual(book.current()['id'], key)

    def test_A04_promote_only_selected_session_note(self):
        for text in ('Temporary text','Keep this one'):
            ref = self.ask_hybrid(action='note-save-session',text=text)['sessionNoteId']
        self.assertFalse(self.ask_hybrid(action='note-save-saved',note_id=ref)['ok'])
        self.settings.set_boolean('history',True)
        self.settings.set_boolean('history-notes',True)
        self.wait(lambda: not self.service.archive.cleaning)
        self.assertFalse(self.ask_hybrid(action='note-list')['saved'])
        self.assertTrue(self.ask_hybrid(action='note-save-saved',note_id=ref)['ok'])
        self.assertFalse(self.ask_hybrid(action='note-save-saved',note_id=ref)['ok'])
        notes=self.ask_hybrid(action='note-list')
        self.assertEqual([n['text'] for n in notes['saved']],['Keep this one'])
        self.assertEqual([n['text'] for n in notes['session']],['Temporary text'])

    def test_A06_expiry_across_restart_and_retry(self):
        from doodle_memory import History, RETENTION
        from companion.conversation_state import ConversationState
        root = self.tmp / 'expiry'
        now = [1_800_000_000]
        memory = ConversationState(wall=lambda:now[0])
        saved = now[0]-RETENTION+60
        with History(root, clock=lambda:now[0]) as store:
            goal = dict(id='one',name='Shelf labels',note='Measure all shelves',saved=saved,
                        note_saved=saved,day='2026-12-19',selected=saved,state='paused',session='fixture')
            store.save_goals(goals={'one':goal},links={})
            self.assertIn('one',store.load_goals()[0])
            turn = memory.start_turn(task='personal',question='My note?',source_kind='note',
                evidence_refs=['one'],retryable=True,expires_wall=saved+RETENTION)
            memory.finish_attempt(turn.turn_id,turn.attempt_id,state='answered',message=goal['note'])
            now[0] += 59
            self.assertTrue(memory.new_attempt(turn.turn_id))
        now[0] += 1
        with History(root, clock=lambda:now[0]) as store:
            self.assertEqual(store.load_goals()[0],{})
        self.assertIsNone(memory.new_attempt(turn.turn_id))
        self.assertFalse(memory.turns)

    def test_A01_D03_E05_note_draft_source_retry_and_revocation(self):
        preview = self.ask_hybrid(action='search', question='Ask the venue whether tables are included.')
        note = self.ask_hybrid(action='note-save-session', text=preview['noteDraft'])['note']
        rev = self.ask_hybrid(action='search', question='Turn that into an email')
        self.assertIn('tables', rev['preview'])
        self.assertGreater(rev['expires'], time.time())
        self.ask_hybrid(action='stop')
        retry = self.ask_hybrid(action='retry', turnId=rev['turnId'], attemptId=rev['attemptId'])
        self.assertEqual(retry['preview'], rev['preview'])
        self.ask_hybrid(action='note-delete-session', note_id=note['id'])
        self.assertNotIn('ticket', self.ask_hybrid(action='retry', turnId=retry['turnId'], attemptId=retry['attemptId']))
        self.assertIsNone(self.service.hybrid.gen_plan)

    def test_C04_C07_duplicate_and_late_callbacks(self):
        worker = self.service.hybrid.worker
        worker.start = Mock()
        rev = self.ask_hybrid(action='search', question='What is a delta?')
        results = []
        self.service.hybrid.request(dict(action='confirm-gen', ticket=rev['ticket']), results.append)
        self.assertNotIn('ticket', self.ask_hybrid(action='retry', turnId=rev['turnId'], attemptId=rev['attemptId']))
        self.ask_hybrid(action='clear-thread')
        worker.start.call_args.args[2](dict(source='nvidia', outcome='valid', sent=True, message='Stale'))
        self.wait(lambda: bool(results))
        self.assertNotIn('Stale', str(results))
        self.assertIsNone(self.service.hybrid.conversation.latest_turn())
        worker.start.assert_called_once()

    def test_A01_D02_select_then_delete_only_one_note(self):
        for text in ('Borrow the chairs','Reserve the hall'):
            self.ask_hybrid(action='note-save-session',text=text)
        listed = self.ask_hybrid(action='search',question='Show my notes')
        self.assertNotIn('ticket',listed)
        self.assertGreater(listed['expires'], time.time()+300)
        self.assertIn('1. Session note: “Reserve',listed['status'])
        second = self.ask_hybrid(action='search',question='the second one')
        self.assertIn('chairs',second['reply']['message'])
        self.ask_hybrid(action='note-delete-session',note_id=second['sessionNoteId'])
        self.assertNotIn('chairs',str(self.ask_hybrid(action='note-list')))
        self.assertNotIn('ticket',self.ask_hybrid(action='search',question='Turn that into a draft'))

    def test_B03_B07_B09_C05_C06_verified_boundaries(self):
        engine = self.service.hybrid
        engine.worker.start = Mock()
        review = self.ask_hybrid(action='search',question='Explain evaporation')
        result = []
        engine.request(dict(action='confirm-gen',ticket=review['ticket']), result.append)
        permit = engine.worker.authorize
        self.assertTrue(permit())
        self.settings.set_boolean('general-cloud-text',False)
        self.assertFalse(permit())
        self.settings.set_boolean('general-cloud-text',True)
        for outcome, sent, hint in [('auth_error',False,'key'),('model_missing',False,'model'),
                                    ('timeout',True,'twice')]:
            review = self.ask_hybrid(action='search',question='Define condensation')
            engine.worker.start = lambda m,p,cb,t: cb(dict(source='nvidia',sent=sent,outcome=outcome))
            answer = self.ask_hybrid(action='confirm-gen',ticket=review['ticket'])
            self.assertIn(hint,answer['reply']['message'])
            self.assertEqual(answer['reply']['provenance']['actual_writer'],'off')
            self.assertEqual(self.settings.get_string('hybrid-reasoning'),'nvidia')

    def test_B03_no_history_read_and_style_is_frozen(self):
        self.settings.set_boolean('brief-answers',True)
        with patch.object(self.service.hybrid,'fetch',side_effect=AssertionError) as fetch, \
                patch.object(self.service.archive,'search_saved_notes',side_effect=AssertionError) as saved:
            reply=self.ask_hybrid(action='search',question='What is a kite?')
        fetch.assert_not_called()
        saved.assert_not_called()
        payload=json.loads(reply['preview'])
        self.assertIn('one or two',payload['messages'][0]['content'])
        self.assertEqual(json.loads(payload['messages'][1]['content']),dict(task='general',question='What is a kite?'))
        self.assertEqual(payload['max_tokens'],640)
        self.assertNotIn('ticket',self.ask_hybrid(action='confirm-gen',ticket=reply['ticket'],payload='replace'))

    def test_D03_last_valid_draft_and_no_automatic_share(self):
        self.ask_hybrid(action='note-save-session',text='Ask whether chairs are included.')
        preview = self.ask_hybrid(action='search',question='Turn that into an email')
        draft = 'Hi, could you tell me whether chairs are included?'
        self.service.hybrid.worker.start = lambda m,p,cb,t: cb(dict(
            source='nvidia',sent=True,outcome='valid',draft=draft))
        result = self.ask_hybrid(action='confirm-gen',ticket=preview['ticket'])
        self.assertEqual(result['reply']['message'],draft)
        revised = self.ask_hybrid(action='search',question='Make it shorter')
        self.assertIn(draft,revised['preview'])
        self.settings.set_boolean('share-notes-cloud',False)
        again = self.ask_hybrid(action='retry',turnId=revised['turnId'],attemptId=revised['attemptId'])
        self.assertNotIn('ticket',again)
        self.assertNotIn('chairs',str(again))

    def test_D04_followup_and_topic_switch(self):
        rev = self.ask_hybrid(action='search', question='What is a delta?')
        self.assertTrue(rev['ticket'])
        self.service.hybrid.worker.start = lambda m, p, cb, t: cb(dict(
            source='nvidia', outcome='valid', sent=True, message='A delta is a sediment deposit.'))
        self.ask_hybrid(action='confirm-gen', ticket=rev['ticket'])
        self.assertIn('sediment', self.ask_hybrid(action='search', question='Explain that')['preview'])
        fresh = self.ask_hybrid(action='search', question='What is evaporation?')
        self.assertNotIn('sediment', fresh['preview'])
        self.assertNotIn('ticket', self.ask_hybrid(action='search', question='What is a ' + 'a'*300))
