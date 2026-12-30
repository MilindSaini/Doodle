"""Exercise settings on an isolated Xvfb or Wayland display with no desktop bus."""
import os
from pathlib import Path
import tempfile
import time
from unittest.mock import patch

if not (os.getenv('GSETTINGS_BACKEND') == 'memory' and os.getenv('DOODLE_TEST_DISPLAY') == '1'
        and os.getenv('DBUS_SESSION_BUS_ADDRESS') == 'unix:path=/dev/null'):
    raise SystemExit('Use bash test.sh --settings')

cache = tempfile.TemporaryDirectory()
os.environ['XDG_CACHE_HOME'] = cache.name
import manage
from companion import configuration as cfg
from companion.settings import Adw, Gio, GLib, Settings
from companion.catalog import normalize


def settle():
    deadline = time.monotonic() + 3
    while window.busy or GLib.MainContext.default().pending():
        assert time.monotonic() < deadline
        GLib.MainContext.default().iteration(False)


with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_CONFIG_HOME=tmp), \
        patch('companion.inference.request') as network, patch('companion.credentials.store') as store:
    Adw.init()
    Path(tmp, 'gschemas.compiled').write_bytes(manage.package()[manage.COMPILED])
    source = Gio.SettingsSchemaSource.new_from_directory(tmp, None, False)
    privacy = Gio.Settings.new_full(source.lookup('org.gnome.shell.extensions.where-was-i.privacy', False),
                                    None, None)
    privacy.set_value('permissions', GLib.Variant('a{ss}', {'fixture.desktop': 'titles'}))
    window = Settings(None, source)
    window.present()
    settle()
    from companion import reminder_preferences as timing
    assert privacy.get_user_value(timing.KEY) is None
    window.return_delay.set_selected(1)
    window.checkin_delay.set_selected(4)
    window.quiet_switch.set_active(True)
    window.quiet_start.set_text('23:15')
    window.quiet_end.set_text('23:15')
    window.save_reminder_timing()
    assert privacy.get_user_value(timing.KEY) is None
    window.quiet_end.set_text('06:20')
    window.save_reminder_timing()
    assert timing.read_preferences(privacy) == timing.Preferences(15,45,True,1395,380)
    window.reset_reminder_timing()
    assert privacy.get_user_value(timing.KEY) is None
    assert not window.quiet_switch.get_active()
    assert privacy.get_value('permissions').unpack() == {'fixture.desktop':'titles'}
    assert not window.retrieval.get_selected() and not window.sharing.get_active()
    assert not window.summary_sharing.get_active()
    window.summary_sharing.set_active(True)
    assert privacy.get_boolean('hybrid-summaries') and not privacy.get_boolean('hybrid-sharing')
    window.summary_sharing.set_active(False)
    assert window.reasoning.get_selected() == 0
    window.reasoning.set_selected(2)
    assert privacy.get_string('hybrid-reasoning') == 'nvidia'
    window.reasoning.set_selected(0)
    assert window.permissions.get_string('return-assistance') == 'off'
    assert window.return_choice.get_model().get_n_items() == 3
    for index, mode in ((1,'evaluate'),(2,'cue'),(0,'off')):
        window.return_choice.set_selected(index)
        assert window.permissions.get_string('return-assistance') == mode
    window.permissions.set_string('return-assistance','cue')
    assert window.return_choice.get_selected() == 2
    window.display_returns(dict(reason='no_tab_id', quick=True, anchor=False))
    assert 'stable' in window.resume_stats.get_subtitle()
    window.permissions.set_string('return-assistance','off')
    assert window.scope.get_selected() == window.startup.get_selected() == 0
    window.scope.set_selected(1)
    window.startup.set_selected(3)
    assert privacy.get_string('startup') == 'context'
    window.startup.set_selected(2)
    assert privacy.get_boolean('all-apps') and privacy.get_string('startup') == 'titles'
    window.show_apps({'new.desktop': 'Test app'})
    window.app_rows['new.desktop'].set_selected(2)
    assert privacy.get_value('permissions').unpack()['new.desktop'] == 'apps'
    window.app_rows['new.desktop'].set_selected(1)
    assert privacy.get_value('permissions').unpack()['new.desktop'] == 'ignore'
    window.show_apps({})
    window.app_rows['new.desktop'].set_selected(0)
    assert 'new.desktop' not in privacy.get_value('permissions').unpack()
    assert window.name == 'rules' and not cfg.path().exists()
    window.provider.set_selected(1)
    window.key.set_text('x'*40)
    with patch('companion.credentials.remember', return_value=True) as save:
        window.store_key()
        settle()
        save.assert_called_once()
    assert not window.key.get_text()
    items = normalize('openrouter', {'data': [{'id': cfg.TRIAL, 'name': 'Nemotron'},
                                              {'id': 'sample/b', 'name': 'Other'}]})
    with patch('companion.settings.adapter') as provider:
        provider.return_value.list_models.return_value = items
        window.refresh()
        settle()
        window.search.set_text('nemotron')
        assert len(window.filtered) == 1
        window.picker.set_selected(1)
        assert window.model.get_text() == cfg.TRIAL
        provider.return_value.test_connection.return_value = items[0]
        window.test()
        settle()
        window.save()
    assert cfg.load()['default_provider'] == 'openrouter'
    window.provider.set_selected(2)
    assert not window.key.get_visible()
    window.model.set_text('example:1b')
    window.temp.set_value(0.7)
    window.save()
    assert cfg.load()['profiles']['ollama']['temperature'] == 0.7
    window.provider.set_selected(3)
    window.url.set_text('https://example.org/v1')
    window.auth.set_active(False)
    window.model.set_text('fixture')
    window.save()
    assert not cfg.load()['profiles']['custom']['auth']
    window.reasoning.set_selected(4)
    assert privacy.get_string('hybrid-reasoning') == 'custom'
    assert 'fixture' in window.hybrid_info.get_subtitle()
    assert window.keep_warm.get_active()
    window.keep_warm.set_active(False)
    assert not privacy.get_boolean('ollama-keep-warm')
    window.keep_warm.set_active(True)
    assert privacy.get_boolean('ollama-keep-warm')
    window.keep_warm.set_active(False)
    for index, provider in [(5,'gemini'),(6,'claude')]:
        window.provider.set_selected(index)
        assert window.name == provider and window.key.get_visible()
        window.model.set_text(('models/' if provider == 'gemini' else '') + 'example-chat')
        window.save()
        assert cfg.load()['profiles'][provider]['model'] == 'example-chat'
        window.reasoning.set_selected(index)
        assert privacy.get_string('hybrid-reasoning') == provider
        assert 'example-chat' in window.hybrid_info.get_subtitle()
    window.reasoning.set_selected(0)
    window.provider.set_selected(1)
    assert window.model.get_text() == cfg.TRIAL
    window.provider.set_selected(0)
    window.save()
    assert cfg.load()['default_provider'] == 'rules'
    window.provider.set_selected(4)
    assert window.name == "nvidia" and window.key.get_visible() and not window.url.get_visible()
    window.model.set_text("nvidia/fixture-chat")
    window.save()
    assert cfg.load()["default_provider"] == "nvidia"
    # Resolve the two production schema loaders from the same staged install path.
    from companion.history import preferences
    from companion.settings import installed_schemas
    from tests.test_answers import Answers
    staged = Path(tmp, 'gnome-shell/extensions/where-was-i@companion.local/schemas')
    staged.mkdir(parents=True)
    (staged/'gschemas.compiled').write_bytes(manage.package()[manage.COMPILED])
    with patch.object(GLib,'get_user_data_dir',return_value=tmp):
        prefs = preferences()
        ui = Settings(None, installed_schemas())
    case = Answers('test_learning')
    try:
        case.setUp()
        case.points()
        case.a.settings = prefs
        assert not ui.retrieval.get_selected()
        assert case.ask(question='tutorial')['answer']['retrieval'] == 'Keyword search'
        ui.retrieval.set_selected(1)
        assert prefs.get_string('hybrid-backend')=='bge'
        result=case.ask(question='tutorial',englishVersion=1)
        assert 'BGE missing' in result['answer']['fallback'], result['status']
        assert result['answer']['retrieval']=='Keyword search'
        ui.retrieval.set_selected(2)
        case.batch([[1,0],[0,1],[1,0]])
        assert case.ask(question='tutorial')['answer']['retrieval'] == 'Local MiniLM'
        case.http.side_effect = ConnectionRefusedError()
        assert 'unavailable' in case.ask(question='tutorial')['answer']['fallback']
        ui.retrieval.set_selected(0)
        ui.reasoning.set_selected(2)
        case.http.reset_mock()
        plan = case.ask('demo')
        assert not ui.sharing.get_active() and plan['provider'] == 'nvidia'
        assert 'Cinema' not in plan['preview'] and case.http.call_count == 0
        window57 = Settings(None, source, connected=True)
        test_packets = Path.home() / 'verified-replies.json'
        if test_packets.exists():
            import json
            packets = json.loads(test_packets.read_text())
            assert len(packets) == 3
            for packet in packets:
                window57.display_reply(packet)
                assert window57.response.get_text().count(packet['expected']) == 1
                assert 'fixture:1b' in window57.question_status.get_subtitle()
                with patch.object(window57, 'send') as send:
                    retry = window57.reply_buttons.get_first_child()
                    retry.emit('clicked')
                    retry.emit('clicked')
                    r = packet['hybridReply']
                    send.assert_called_once_with('hybrid', dict(action='retry',turnId=r['turn_id'],attemptId=r['attempt_id']))
            from gi.repository import Gtk
            display = Gtk.Settings.get_default()
            original = display.get_property('gtk-xft-dpi')
            try:
                for scale in (1, 1.5, 2):
                    display.set_property('gtk-xft-dpi',int(96*1024*scale))
                    window57.set_default_size(480,640)
                    window57.present()
                    window57.display_reply(packets[0])
                    settle()
                    assert window57.response.get_wrap() and window57.response.get_selectable()
                    assert window57.response.get_text().count(packets[0]['expected']) == 1
                    assert window57.reply_buttons.get_first_child().get_focusable()
                    assert window57.reply_buttons.get_first_child().get_tooltip_text() == 'Retry'
            finally:
                display.set_property('gtk-xft-dpi',original)
            import resource
            usage = resource.getrusage(resource.RUSAGE_SELF)
            (Path.home()/'gtk-resource').write_text(
                f'GTK harness peak KiB {usage.ru_maxrss}, CPU {usage.ru_utime+usage.ru_stime:.3f} s')
            print('PASS  GTK rendered the same general, daily and duration turns and bound Retry')
            window57.destroy()
        window57.show_evidence(dict(revision='new',details=result['details'],expires=time.time()+10,
                              members=[dict(included=False,label='A < B',additional=23,reason='possible')]))
        control=window57.evidence.get_last_child()
        assert 'adds 23 s' in control.get_child().get_text()
        with patch.object(window57,'send') as send:
            control.emit('clicked')
            control.emit('clicked')
            send.assert_called_once_with('hybrid',dict(action='adjust',index=0,revision='new'))
        with patch.object(window57,'send') as command:
            window57.show_hybrid_review(plan)
            assert window57.chat_preview.get_text() == plan['preview']
            assert not window57.chat_review.get_expanded()
            window57.chat_review.set_expanded(True)
            command.assert_not_called()
            previous = window57.chat_send
            frozen = dict(plan, ticket=None, refreshReview=True)
            window57.show_hybrid_review(frozen)
            window57.display_reply(dict(hybridReview=frozen, hybridReply=dict(
                state='review', message='Focus changed', turn_id='t', attempt_id='a')))
            assert window57.chat_review.get_expanded()
            assert window57.chat_preview.get_text() == plan['preview']
            assert window57.chat_actions.get_first_child() is None
            previous.emit('clicked')
            command.assert_not_called()
            refresh = window57.reply_buttons.get_last_child()
            assert refresh.get_label() == 'Refresh review'
            refresh.emit('clicked')
            refresh.emit('clicked')
            command.assert_called_once_with('hybrid', dict(action='retry', turnId='t', attemptId='a'))
            command.reset_mock()
            window57.show_hybrid_review(dict(plan,ticket='new-token'))
            previous.emit('clicked')
            command.assert_not_called()
            window57.chat_review.set_expanded(True)
            window57.chat_send.emit('clicked')
            window57.chat_send.emit('clicked')
            command.assert_called_once_with('hybrid',dict(action='confirm',ticket='new-token'))
            window57.show_hybrid_review(dict(plan,ticket='general', confirmAction='confirm-gen',review=[]))
            assert window57.chat_review.get_expanded()
            window57.chat_send.emit('clicked')
            command.assert_called_with('hybrid', dict(action='confirm-gen',ticket='general'))
            window57.show_hybrid_review(dict(plan,expires=1))
            assert not window57.chat_review.get_visible()
        prefs.set_uint("unhelpful-count", 2)
        prefs.set_boolean("brief-answers", True)
        consent = prefs.get_boolean("hybrid-sharing")
        ui.reset_answer_preferences()
        assert prefs.get_uint("unhelpful-count") == 0
        assert prefs.get_user_value("brief-answers") is None
        assert prefs.get_boolean("hybrid-sharing") == consent
        window57.destroy()
        result = case.approve(plan,dict(relation='unclear',evidence=[],topic_source=None,next_step='none'))
        assert result['answer']['reasoning'] == 'Local' and not result['ai']
        assert 'NVIDIA' in str(result['details']) and case.http.call_count == 2
        print('PASS  Installed schema paths, GTK switches, service search, simulated MiniLM, missing Ollama and fictional NVIDIA review')
    finally:
        case.doCleanups()
        ui.destroy()
    window.destroy()
    from tests.test_timeline import Session
    from tests.test_events import sample
    fixture = Session()
    fixture.setUp()
    fixture.visit(sample(title='Project'))
    fixture.mark()
    fixture.do('notes', goal='Fix JWT', note='Try example')
    view = fixture.visit(sample(title='Reference'))
    window = Settings(None, source, connected=True)
    window.present()
    view['model'] = dict(ticket='abc', preview='fictional request', status='Review first')
    window.update_session(view)
    settle()
    assert window.goal.get_text() == 'Fix JWT'
    window.display_activities(dict(revision='1', goals=[dict(id='g',name='你好',state='current')],
        candidate=dict(question='Group?', ids=['e']),items=[dict(event_id='e', source='file',
            approved_label='<title>')]))
    assert window.clue_rows['e'].get_active()
    window.display_activities({})
    assert not window.clue_rows and not window.goal_ids
    assert not privacy.get_boolean('history') and not privacy.get_boolean('history-notes')
    with patch.object(window, 'send') as sent:
        assert window.away_choice.get_selected()==0
        for index,value in ((1,'evaluate'),(2,'cue'),(0,'off')):
            window.away_choice.set_selected(index)
            assert window.permissions.get_string('away-assistance') == value
            assert window.permissions.get_string('return-assistance') == 'off'
        window.sync_broad(dict(broad=False,accessRevision=4))
        window.context_switch.set_active(True)
        sent.assert_called_with('context-all',dict(enabled=True,revision=4))
        window.sync_broad(dict(broad=True,contextAll=True,accessRevision=5))
        assert not window.broad_switch.get_sensitive()
        window.context_switch.set_active(False)
        sent.assert_called_with('context-all',dict(enabled=False,revision=5))
        window.sync_broad(dict(broad=False,accessRevision=4))
        window.broad_switch.set_active(True)
        sent.assert_called_with('broad',dict(enabled=True,revision=4))
        window.sync_broad(dict(broad=True,accessRevision=5))
        window.broad_switch.set_active(False)
        sent.assert_called_with('broad',dict(enabled=False,revision=5))
        def buttons(widget):
            child = widget.get_first_child()
            while child:
                if hasattr(child, 'get_label') and hasattr(child, 'set_action_name'):
                    yield child
                yield from buttons(child)
                child = child.get_next_sibling()

        controls = {button.get_label():button for button in buttons(window)}
        for label, action in [('Start / reset test', 'quick-start'), ('Refresh counts', 'reminder-stats'),
                              ('Stop test', 'quick-stop')]:
            controls[label].emit('clicked')
            sent.assert_called_with(action, {})
        from companion.settings import Gdk, GdkPixbuf, native
        pixels = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 240, 90)
        pixels.fill(0x0000ffff)
        texture = Gdk.Texture.new_for_pixbuf(pixels)
        with patch.object(window, 'get_clipboard') as clipboard:
            cb = clipboard.return_value
            cb.read_texture_finish.return_value = texture
            cb.read_texture_async.side_effect = lambda _,loaded: loaded(cb,None)
            window.paste_image()
        assert window.image_preview.get_visible()
        window.question.set_text('What color?')
        window.ask('search')
        image = sent.call_args.args[1]['image']
        plan = dict(ticket='t',expires=time.time()+60,provider='gemini',model='example-chat',
                    confirmAction='confirm-gen',endpoint='example',preview='[JPEG shown above]')
        window.show_hybrid_review(dict(plan,imageHash='mismatch'))
        assert not window.chat_review.get_visible()
        window.show_hybrid_review(dict(plan,imageHash=native.image_hash(image)))
        window.chat_review.set_expanded(True)
        window.chat_send.emit('clicked')
        sent.assert_called_with('hybrid',dict(action='confirm-gen',ticket='t'))
        assert not window.image_data and not window.image_preview.get_visible()
        window.display_reply(dict(hybridReply=dict(source='screen',state='answered',message='Blue.')))
        assert window.excerpt.get_text() == 'Blue.'
        window.save_excerpt()
        sent.assert_called_with('hybrid',dict(action='note-save-saved',label='Screen excerpt',text='Blue.'))
        window.display_reply({})
        window.question.set_text('Synthetic')
        window.ask('search')
        sent.assert_called_with('hybrid', {'action':'search', 'question':'Synthetic'})
        assert window.question.get_text() == ''
        assert window.edit_question.get_visible()
        window.edit_question.emit('clicked')
        assert window.question.get_text() == 'Synthetic'
        window.question.set_text('Revised')
        sent.assert_called_with('hybrid', {'action':'cancel'})
        window.ask('summary')
        sent.assert_called_with('hybrid', {'action':'search','question':'Summarize today'})
        window.cancel_question()
        window.display_reply(dict(hybridReply=dict(state='answered', message='First answer')))
        sent.reset_mock()
        window.question.set_text('Follow-up')
        sent.assert_not_called()
        assert window.response.get_text() == 'First answer'
        window.display_reply(dict(hybridReply=dict(state='failed', message='Try again',
                                                   earlier_answer='First answer')))
        window.asking = True
        window.question.set_text('Another follow-up')
        sent.assert_not_called()
        assert 'Earlier answer' in window.response.get_text()
        window.question.set_text('')
        for action, page in [('open_note_settings', window.main_page), ('open_reminders', window.reminders_page)]:
            window.display_reply(dict(hybridReply=dict(state='blocked', actions=[action])))
            window.reply_buttons.get_first_child().emit('clicked')
            assert window.get_visible_page() == page
        window.set_visible_page(window.observation_page)
        settle()
        sent.assert_called_with('app-page', {'visible': True})
        window.display_health(dict(state='Paused',startRevision=8))
        assert window.start_saved.get_visible()
        window.display_health(dict(state='Running',running=True,connected=True,
                                   committed=2,received=3,accepted=2))
        assert not window.start_saved.get_visible()
        assert 'committed 2' in window.observation_storage.get_subtitle()
        assert 'rejected by service 1' in window.observation_events.get_subtitle()
        window.show_apps({'a.desktop': 'First'})
        first = window.app_rows['a.desktop']
        window.show_apps({'a.desktop': 'First', 'b.desktop': 'Second'})
        assert window.app_rows['a.desktop'] is first
        assert 'b.desktop' in window.app_rows
        window.show_apps({'a.desktop': 'First'})
        assert 'b.desktop' not in window.app_rows
        assert 'fixture.desktop' in window.app_rows
        window.set_visible_page(window.archive_page)
        settle()
        assert any(c.args == ('app-page', {'visible': False}) for c in sent.call_args_list)
        window.fetch_day()
        assert sent.call_args.args[1]['op'] == 'page'
        day = window.days[0]
        row = dict(app='Synthetic <app>', activity='foreground', id='12345678', source='app_only',
                   local_time='08:00', seconds=100, marked=True, goal='Review <example>')
        total = dict(day=day, screen_seconds=100, focus_seconds=100, unknown_seconds=0, idle_seconds=0)
        window.display_archive(dict(status='History paused', summary=[total], rows=[row],
                                    apps=[dict(total,app='Test',app_id='test.desktop')]))
        assert '<example>' in window.archive_text.get_text() and '100 s' in window.totals.get_subtitle()
        window.recovery.set_expanded(True)
        window.display_archive(dict(resume=dict(last=row, marked=None)))
        assert 'Synthetic' in window.resume_rows[0].get_subtitle()
        window.display_archive({})
        assert not window.archive_text.get_text() and not window.recovery.get_expanded()
    assert window.review.get_visible() and not window.review.get_expanded()
    assert window.confirm.get_visible() and window.payload.get_text() == 'fictional request'
    assert not window.confirm.get_sensitive()
    window.review.set_expanded(True)
    assert window.confirm.get_sensitive()
    with patch.object(window, 'send') as send:
        window.confirm.emit('clicked')
        send.assert_called_once_with('confirm', {'ticket': 'abc'})
    window.update_session(None)
    assert not window.confirm.get_visible() and not window.goal.get_text()
    assert not window.payload.get_text() and not window.recent_ids
    window.destroy()
    import subprocess
    import json
    child = subprocess.run(['/usr/bin/python3', '-Bs', '-m', 'companion.settings', '--panel'],
                           input=json.dumps(dict(view=view, present=True)) + '\n',
                           env={**os.environ, 'XDG_DATA_HOME': tmp}, capture_output=True,
                           text=True, timeout=8)
    assert child.returncode == 0 and 'Traceback' not in child.stderr, child.stderr
    store.assert_not_called()
    network.assert_not_called()
cache.cleanup()
print('PASS  GTK4 settings with temporary profiles, memory schemas and fake providers')
