"""Doodle's separate GTK preferences process. Opening it performs no network I/O."""
import json
from datetime import date, timedelta
import time
import os
import sys
from pathlib import Path
import resource
import threading

import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Adw, Gio, GLib, Gtk

from . import configuration as cfg, credentials
from .adapters import filtered
from .inference import RequestError, adapter

NAMES = {'rules': 'Local rules · offline', **cfg.PROVIDERS}
SCHEMA = 'org.gnome.shell.extensions.where-was-i'


def group(page, title, description=''):
    section = Adw.PreferencesGroup(title=title, description=description)
    page.add(section)
    return section


def combo(title, labels):
    return Adw.ComboRow(title=title, model=Gtk.StringList.new(labels))


def spin(title, lower, upper, step=1):
    row = Adw.SpinRow.new_with_range(lower, upper, step)
    row.set_title(title)
    return row


def actions(section, buttons):
    box = Gtk.Box(spacing=8, homogeneous=True, margin_top=8)
    section.add(box)
    for title, callback in buttons:
        button = Gtk.Button(label=title)
        button.connect('clicked', lambda _, run=callback: run())
        box.append(button)


def installed_schemas():
    directory = Path(GLib.get_user_data_dir()) / 'gnome-shell/extensions/where-was-i@companion.local/schemas'
    if not (directory / 'gschemas.compiled').is_file():
        return None
    return Gio.SettingsSchemaSource.new_from_directory(str(directory), None, False)


class Settings(Adw.PreferencesWindow):
    def __init__(self, app, schemas=None, connected=False):
        super().__init__(application=app, title='Doodle Settings', default_width=690,
                         default_height=810, search_enabled=False)
        self.connected = connected
        if connected:
            self.session_page()
            self.buffer = b''
        self.closed = self.busy = False
        self.connect('close-request', self.closed_window)
        try:
            self.config = cfg.load()
            error = None
        except Exception:
            self.config = cfg.defaults()
            error = 'Invalid preferences. Check ai.json and file permissions before saving.'
        page = Adw.PreferencesPage(title='AI Models', icon_name='applications-science-symbolic')
        self.add(page)
        self.main_page = page
        self.connection = group(page, 'Default provider',
            'Local rules always work offline. Model use requires a separate preview and confirmation.')
        self.provider = combo('Provider', list(NAMES.values()))
        self.connection.add(self.provider)
        self.url = Adw.EntryRow(title='HTTPS base URL including API prefix, e.g. https://api.openai.com/v1')
        self.auth = Adw.SwitchRow(title='Use a bearer key', subtitle='Each custom URL has its own key.')
        self.key = Adw.PasswordEntryRow(title='New API key')
        self.key.set_enable_undo(False)
        for row in (self.url, self.auth, self.key):
            self.connection.add(row)
        self.keys = group(page, 'GNOME Keyring',
            'Store the key first. Doodle never displays a previously saved key.')
        actions(self.keys, [('Store key', self.store_key), ('Remove saved key', self.remove_key)])
        self.discovery = group(page, 'Connection and discovery')
        actions(self.discovery, [('Test connection', self.test), ('Refresh models', self.refresh)])
        self.catalog = group(page, 'Model catalogue')
        self.search = Adw.EntryRow(title='Search vendor, name or model ID')
        self.price = combo('Pricing', ['All prices', 'Free', 'Paid', 'Local', 'Unknown price'])
        self.minimum = spin('Minimum context length', 0, 10000000, 1024)
        self.features = {}
        filters = Adw.ExpanderRow(title='Filter capabilities and price')
        for row in (self.price, self.minimum):
            filters.add_row(row)
        for name in ['Text', 'Reasoning', 'Vision', 'Structured']:
            row = Adw.SwitchRow(title=name)
            self.features[name] = row
            filters.add_row(row)
        self.picker = combo('Matches', [])
        self.picker.set_use_subtitle(True)
        self.picker.set_enable_search(True)
        self.model = Adw.EntryRow(title='Selected model ID')
        self.details = Adw.ActionRow(title='Model details', subtitle_lines=4, use_markup=False)
        for row in (self.search, filters, self.picker, self.model, self.details):
            self.catalog.add(row)
        self.controls = group(page, 'Generation')
        self.temp = spin('Temperature', 0, 2, 0.1)
        self.tokens = spin('Maximum output tokens', 64, 8192, 64)
        self.paid = Adw.SwitchRow(title='Allow paid OpenRouter requests',
                                  subtitle='Off requires zero price. Free variants always stay capped at zero.')
        for row in (self.temp, self.tokens, self.paid):
            self.controls.add(row)
        limits = group(page, 'Request budget', 'Failed attempts count. Checks and model listings do not.')
        self.limit = spin('Daily attempts across providers', 1, 100)
        self.limit.set_value(self.config['daily_request_limit'])
        limits.add(self.limit)
        button = Gtk.Button(label='Save Configuration', margin_top=12)
        button.add_css_class('suggested-action')
        button.connect('clicked', lambda _: self.save())
        limits.add(button)
        self.notice = Adw.ActionRow(title='Current default', use_markup=False, subtitle_lines=4)
        self.connection.add(self.notice)
        self.update_default()
        self.results = []
        self.filtered = []
        self.provider.set_selected(list(NAMES).index(self.config['default_provider']))
        self.provider.connect('notify::selected', self.switch)
        self.url.connect('changed', self.endpoint_changed)
        self.auth.connect('notify::active', self.endpoint_changed)
        self.search.connect('changed', self.filter_models)
        self.minimum.connect('notify::value', self.filter_models)
        self.price.connect('notify::selected', self.filter_models)
        for row in self.features.values():
            row.connect('notify::active', self.filter_models)
        self.picker.connect('notify::selected', self.select)
        self.model.connect('changed', self.describe)
        self.switch()
        self.desktop(schemas)
        if error:
            self.message(error)

    @property
    def name(self):
        return list(NAMES)[self.provider.get_selected()]

    def closed_window(self, *_):
        self.closed = True
        self.key.set_text('')
        return False

    def message(self, text):
        self.add_toast(Adw.Toast(title=text, timeout=5))
        self.notice.set_title(text)

    def update_default(self):
        active = self.config['default_provider']
        name = self.config['profiles'].get(active, {}).get('model', '')
        self.notice.set_subtitle('Saved · ' + NAMES[active] + (' · ' + name if name else ''))

    def switch(self, *_):
        name = self.name
        saved = self.config['profiles'].get(name, {})
        self.results = []
        self.key.set_text('')
        self.url.set_text(saved.get('url', ''))
        self.url.set_visible(name == 'custom')
        self.auth.set_visible(name == 'custom')
        self.auth.set_active(saved.get('auth', True))
        for section in (self.discovery, self.catalog, self.controls):
            section.set_visible(name != 'rules')
        self.discovery.set_description({
            'rules': '', 'ollama': 'Only 127.0.0.1:11434. Choose an installed local model. No downloads.',
            'nvidia': 'Store your full nvapi- key from build.nvidia.com. Refresh and Test contact NVIDIA directly. Choose a chat model without :free. Fictional demos only.',
            'openrouter': 'Refresh lists public models. Test checks the saved key and selected ID. Hosted generation uses fictional data only.',
            'custom': 'Only use a trusted HTTPS server. Test and Refresh contact its models endpoint. Enter an ID manually if listing is unsupported. Fictional requests may cost money.',
        }[name])
        self.temp.set_value(saved.get('temperature', 0.3))
        self.tokens.set_value(saved.get('max_tokens', 1024))
        self.paid.set_visible(name == 'openrouter')
        self.price.set_selected(0)
        self.minimum.set_value(0)
        for row in self.features.values():
            row.set_active(False)
        self.search.set_text('')
        self.endpoint_changed()
        self.model.set_text(saved.get('model', ''))
        self.paid.set_active(saved.get('paid', False))
        self.notice.set_title('Current default')

    def endpoint_changed(self, *_):
        self.key.set_text('')
        enabled = self.name in ('openrouter', 'nvidia') or (self.name == 'custom' and self.auth.get_active())
        self.keys.set_visible(enabled)
        self.key.set_visible(enabled)
        self.results = []
        self.model.set_text('')
        self.filter_models()

    def filter_models(self, *_):
        price = self.price.get_selected_item().get_string() if self.price.get_selected() else ''
        flags = [k for k, row in self.features.items() if row.get_active()]
        self.filtered = [m for m in self.results if m.matches(
            self.search.get_text(), price, flags, self.minimum.get_value())]
        self.updating = True
        labels = [m.id + (' · ' + m.name if m.id != m.name else '') for m in self.filtered]
        self.picker.set_model(Gtk.StringList.new(['Choose a model'] + labels))
        self.picker.set_title(f'Matches · {len(labels)}')
        self.picker.set_selected(0)
        self.updating = False
        self.describe()

    def select(self, *_):
        index = self.picker.get_selected()
        if not self.updating and 0 < index <= len(self.filtered):
            self.model.set_text(self.filtered[index-1].id)

    def describe(self, *_):
        model = self.model.get_text().strip()
        if model != getattr(self, 'last_model', None):
            self.paid.set_active(False)
            self.last_model = model
        self.paid.set_sensitive(not model.endswith(':free'))
        item = next((m for m in self.results if m.id == model), None)
        detail = item.caption() if item else 'Refresh models or enter an exact ID. Unknown capabilities are excluded by filters.'
        self.details.set_subtitle(detail)

    def target(self):
        url = self.url.get_text().strip().rstrip('/') if self.name == 'custom' else ''
        if self.name == 'custom':
            cfg.endpoint(url)
        return self.name, url

    def run_job(self, work, completed):
        if self.busy:
            return
        self.busy = True
        self.main_page.set_sensitive(False)
        self.notice.set_title('Working…')

        def finish(value, error):
            if not self.closed:
                self.busy = False
                self.main_page.set_sensitive(True)
                if error:
                    self.message(error)
                else:
                    completed(value)
            return False

        def run():
            try:
                value = work()
            except RequestError as exc:
                GLib.idle_add(finish, None, str(exc))
            except Exception:
                GLib.idle_add(finish, None, 'Check endpoint, local runtime, keyring or model access.')
            else:
                GLib.idle_add(finish, value, None)

        threading.Thread(target=run, daemon=True).start()

    def store_key(self):
        try:
            provider, url = self.target()
        except ValueError:
            self.message('Enter a valid HTTPS base URL first.')
            return
        key = self.key.get_text()
        self.key.set_text('')
        if not credentials.valid(key) or (provider == 'nvidia' and not key.startswith('nvapi-')):
            self.message('Invalid key format.')
            return
        self.run_job(lambda: credentials.remember(provider, url, key),
                     lambda ok: self.message('Key stored in GNOME Keyring' if ok else 'Key not stored'))

    def remove_key(self):
        try:
            provider, url = self.target()
        except ValueError:
            self.message('Enter the original base URL first.')
            return
        self.key.set_text('')
        self.run_job(lambda: credentials.remove(provider, url),
                     lambda ok: self.message('Key removed' if ok else 'No key removed'))

    def client(self):
        name, url = self.target()
        model = self.model.get_text().strip()
        return adapter(name, model, url, self.auth.get_active())

    def refresh(self):
        try:
            client = self.client()
        except ValueError:
            self.message('Enter a valid HTTPS base URL first.')
            return

        def show(records):
            self.results = records
            self.filter_models()
            self.message(f'{len(records)} models listed · access is not guaranteed')

        self.run_job(client.list_models, show)

    def test(self):
        if self.key.get_text():
            self.message('Store the new key before testing.')
            return
        try:
            client = self.client()
        except ValueError:
            self.message('Enter a valid HTTPS base URL first.')
            return

        def show(record):
            if record:
                self.results = [r for r in self.results if r.id != record.id] + [record]
                self.filter_models()
            self.message('Connected · model listed' if record else 'Connected · no model tested')

        self.run_job(client.test_connection, show)

    def save(self):
        if self.key.get_text():
            self.message('Store or clear the new key before saving.')
            return
        try:
            name, url = self.target()
            updated = dict(self.config, default_provider=name,
                           daily_request_limit=int(self.limit.get_value()),
                           profiles=self.config['profiles'].copy())
            if name != 'rules':
                updated['profiles'][name] = cfg.profile(
                    name, self.model.get_text().strip(), round(self.temp.get_value(), 1),
                    int(self.tokens.get_value()), url, self.auth.get_active(), self.paid.get_active())
            cfg.save(updated)
        except (ValueError, OSError):
            self.message('Check model ID, endpoint and configuration permissions.')
            return
        self.config = updated
        self.update_default()
        self.message('Configuration saved · no request sent')

    def session_page(self):
        page = Adw.PreferencesPage(title='Session', icon_name='document-open-recent-symbolic')
        self.add(page)
        self.live_page = page
        self.session = self.anchor = self.ticket = None
        self.recent_ids = []
        places = group(page, 'Where was I?')
        self.places = []
        for title in ('Last observed', 'Before', 'Marked work'):
            row = Adw.ActionRow(title=title, use_markup=False)
            places.add(row)
            self.places.append(row)
        self.notes = group(page, 'Marked work')
        self.goal = Adw.EntryRow(title='Goal')
        self.note = Adw.EntryRow(title='Your next step')
        for field in (self.goal, self.note):
            field.set_enable_undo(False)
            self.notes.add(field)
        actions(self.notes, [('Save on marker', self.save_notes)])
        self.history = group(page, 'Recent activity')
        self.suggestion = Adw.ActionRow(title='Offline suggestion', use_markup=False)
        self.history.add(self.suggestion)
        self.matches = Adw.ActionRow(title='Why related?', use_markup=False)
        self.history.add(self.matches)
        self.recent = combo('Observation', [])
        self.recent.set_use_subtitle(True)
        self.recent.set_use_markup(False)
        self.history.add(self.recent)
        self.adjust = group(page, 'Relationship to marked work')
        actions(self.adjust, [(label, lambda value=value: self.correct(value)) for label, value in
                [('Related', 'related'), ('Separate task', 'separate'), ('Undo', 'undo')]])
        self.recent.connect('notify::selected', lambda *_: self.update_correction())
        self.ai = group(page, 'AI summary',
                        'Hosted tests use fictional data. Providers may log requests. Clearing cannot retract a send.')
        self.result = Adw.ActionRow(title='Local rules', use_markup=False)
        self.result.set_focusable(True)
        self.ai.add(self.result)
        actions(self.ai, [('Preview fictional test', lambda: self.send('preview', {'demo': True})),
                          ('Preview Ollama suggestion', lambda: self.send('preview', {'demo': False}))])
        self.review = Adw.ExpanderRow(title='Review exact request')
        self.payload = Gtk.Label(wrap=True, wrap_mode=2, selectable=True, xalign=0,
                                 margin_start=12, margin_end=12, margin_top=12, margin_bottom=12)
        self.review.add_row(self.payload)
        self.ai.add(self.review)
        self.confirm = Gtk.Button(label='Confirm and send once', margin_top=8)
        self.confirm.connect('clicked', lambda _: self.send('confirm', {'ticket': self.ticket}))
        self.review.connect('notify::expanded', lambda row, _: self.confirm.set_sensitive(True)
                            if row.get_expanded() else None)
        self.ai.add(self.confirm)
        actions(self.ai, [('Cancel and use local rules', lambda: self.send('rules', {}))])
        self.update_session(None)

    def send(self, op, data):
        if self.connected:
            print(json.dumps(dict(op=op, data=data, session=self.session, anchor=self.anchor)), flush=True)

    def save_notes(self):
        data = dict(goal=self.goal.get_text(), note=self.note.get_text())
        if any(len(value) > 120 or filtered(value) is None for value in data.values()):
            self.add_toast(Adw.Toast(title='Use short, non-sensitive notes up to 120 characters.'))
            return
        self.send('notes', data)

    def update_correction(self):
        index = self.recent.get_selected()
        self.adjust.set_sensitive(index < len(self.recent_ids) and self.recent_ids[index] != self.anchor)

    def correct(self, choice):
        index = self.recent.get_selected()
        if index < len(self.recent_ids):
            event = self.recent_ids[index]
            if event != self.anchor:
                self.send('correct', dict(event_id=event, choice=choice))

    def update_session(self, view):
        view = view or {}
        self.session = view.get('session')
        mark = view.get('mark') or {}
        if not mark or self.anchor != mark['event_id']:
            self.goal.set_text(mark.get('goal', ''))
            self.note.set_text(mark.get('note', ''))
        self.anchor = mark.get('event_id')
        self.notes.set_visible(bool(mark))
        for field, widget in zip(('current', 'previous', 'mark'), self.places):
            item = view.get(field)
            widget.set_visible(bool(item) or field == 'current')
            if item:
                title = item.get('tab_label') or item['title']
                details = [item['app'], title, item['source'], item['selection'],
                           'Window ' + item['window_ref'][:6], item['at'],
                           f"Display {item['monitor']} · Workspace {item['workspace']}",
                           f"{int(item['seconds'])} s observed focus"]
                if item.get('tab_label'):
                    details.append('Title · ' + item['title'])
                if item.get('marked_at'):
                    details.append('Marked · ' + item['marked_at'])
                widget.set_subtitle(' · '.join(filter(None, details)))
            else:
                widget.set_subtitle('No observation yet' if self.session else 'Paused · start from the panel')
        rows = view.get('recent', [])
        self.history.set_visible(bool(rows))
        self.suggestion.set_subtitle(view.get('suggestion', ''))
        self.matches.set_visible(bool(mark))
        self.adjust.set_visible(bool(mark and any(r['event_id'] != self.anchor for r in rows)))
        self.matches.set_subtitle('\n'.join(link['event_id'][:6] + ' · ' + link['reason']
                                  for link in view.get('links', [])) or 'No suggested links')
        index = self.recent.get_selected()
        previous = self.recent_ids[index] if index < len(self.recent_ids) else None
        self.recent_ids = [r['event_id'] for r in rows]
        labels = [' · '.join(filter(None, [r['event_id'][:6], r['app'], r.get('tab_label') or r['title'],
                  view.get('corrections', {}).get(r['event_id'])])) for r in rows]
        self.recent.set_model(Gtk.StringList.new(labels))
        if previous in self.recent_ids:
            self.recent.set_selected(self.recent_ids.index(previous))
        self.update_correction()
        model = view.get('model') or {}
        self.ai.set_visible(bool(self.session))
        previous_ticket = self.ticket
        self.ticket = model.get('ticket')
        self.result.set_title('Preview · not sent' if self.ticket else model.get('stage', 'Model status'))
        self.result.set_subtitle(model.get('status', 'Local rules'))
        self.payload.set_text(model.get('preview', ''))
        if not self.ticket or self.ticket != previous_ticket:
            self.review.set_expanded(False)
            self.confirm.set_sensitive(False)
        self.review.set_visible(bool(self.ticket))
        self.confirm.set_visible(bool(self.ticket))

    def focus_summary(self):
        if self.session and not self.closed:
            self.result.grab_focus()
        return False

    def receive(self, *_):
        part = os.read(0, 65536)
        if not part:
            self.destroy()
            return False
        self.buffer += part
        while b'\n' in self.buffer:
            line, self.buffer = self.buffer.split(b'\n', 1)
            message = json.loads(line)
            if ('history' in message and hasattr(self, 'archive_status') and
                    (not message['history'] or self.get_visible_page() == self.archive_page)):
                self.display_archive(message['history'])
            if 'apps' in message:
                self.show_apps(message['apps'])
            self.update_session(message['view'])
            if message.get('summary'):
                self.set_visible_page(self.live_page if self.session else self.main_page)
                if self.session:
                    GLib.idle_add(self.focus_summary)
                else:
                    self.message('Start observation to review a session summary.')
            if message['present']:
                self.present()
        return True

    def desktop(self, schemas):
        page = Adw.PreferencesPage(title='Desktop', icon_name='preferences-desktop-symbolic')
        self.add(page)
        visual = schemas.lookup(SCHEMA, False) if schemas else None
        grants = schemas.lookup(SCHEMA + '.privacy', False) if schemas else None
        if not visual or not grants or not grants.has_key('all-apps') or not grants.has_key('startup'):
            group(page, 'Desktop settings unavailable',
                  'Update Doodle and sign in again to load the current desktop schemas.')
            return
        self.visual = Gio.Settings.new_full(visual, None, None)
        appearance = group(page, 'Appearance', 'These changes apply immediately.')
        for key, title in [('visible', 'Show Doodle'), ('animate', 'Animate Doodle'),
                           ('wander', 'Occasional walks'), ('bubbles', 'Speech bubbles'),
                           ('hide-fullscreen', 'Hide in fullscreen')]:
            row = Adw.SwitchRow(title=title)
            self.visual.bind(key, row, 'active', Gio.SettingsBindFlags.DEFAULT)
            appearance.add(row)
        size = combo('Character size', ['Small', 'Medium', 'Large'])
        size.set_selected(self.visual.get_int('size'))
        size.connect('notify::selected', lambda row, _: self.visual.set_int('size', row.get_selected()))
        appearance.add(size)
        actions(appearance, [('Reset position', lambda: self.visual.reset('position'))])
        if self.connected:
            poses = ['focus', 'curious', 'welcome', 'sleep', 'think', 'pout', 'celebrate', 'walk']
            preview = combo('Animation', [name.title() for name in poses])
            appearance.add(preview)
            actions(appearance, [('Preview animation', lambda: self.send('pose', poses[preview.get_selected()]))])
        self.permissions = Gio.Settings.new_full(grants, None, None)
        page = Adw.PreferencesPage(title='Observation', icon_name='view-list-symbolic')
        self.add(page)
        scope = group(page, 'Observation scope',
            'All apps includes new verified apps automatically. Approved only skips apps without a grant. '
            'Reducing access removes affected saved history. Changes pause recall. Start fresh from the panel.')
        self.scope = combo('Apps to observe', ['Approved only', 'All apps'])
        self.scope.set_selected(int(self.permissions.get_boolean('all-apps')))
        self.scope.connect('notify::selected', lambda row, _:
                           self.permissions.set_boolean('all-apps', bool(row.get_selected())))
        scope.add(self.scope)
        modes = ['off', 'apps', 'titles']
        self.startup = combo('At login', ['Stay paused', 'Start with app names', 'Start with titles'])
        self.startup.set_selected(modes.index(self.permissions.get_string('startup')))
        self.startup.connect('notify::selected', lambda row, _:
                             self.permissions.set_string('startup', modes[row.get_selected()]))
        scope.add(self.startup)
        scope.add(Adw.ActionRow(title='Title privacy', subtitle=
            'Titles may reveal private tabs or filenames. All apps allows titles in title mode unless '
            'restricted below. Selected labels always require an explicit grant.'))
        self.access = group(page, 'Open apps and saved access',
            'Changes are saved immediately. Default follows the scope. Ignore always blocks the app. '
            'To add just a title, focus its tab and use Observation &amp; app access in the panel.')
        if self.connected:
            actions(self.access, [('Refresh open apps', lambda: self.send('list-apps', {}))])
        else:
            self.access.add(Adw.ActionRow(title='Open Settings from the panel to list running apps.'))
        self.app_rows = {}
        self.show_apps({})
        if grants.has_key('history'):
            self.history_page()

    def history_page(self):
        page = Adw.PreferencesPage(title='History', icon_name='document-open-recent-symbolic')
        self.add(page)
        self.archive_page = page
        policy = group(page, 'Local history',
            'Plaintext SQLite under XDG_DATA_HOME/doodle/history (normally ~/.local/share/doodle/history). '
            'Only saved app permissions apply. Changes pause observation. Reducing access deletes affected '
            'records. Turning off history keeps saved records until expiry unless you erase them below.')
        for key, label in [('history', 'Keep activity on this device for 7 days'),
                           ('history-titles', 'Save permitted titles and verified labels'),
                           ('history-notes', 'Save marked goals and next steps')]:
            switch = Adw.SwitchRow(title=label)
            self.permissions.bind(key, switch, 'active', Gio.SettingsBindFlags.DEFAULT)
            policy.add(switch)
        if not self.connected:
            policy.add(Adw.ActionRow(title='Open Settings from Doodle’s panel to inspect or erase history.'))
            return
        self.archive_status = Adw.ActionRow(title='Saved activity', use_markup=False)
        policy.add(self.archive_status)
        self.recovery = Adw.ExpanderRow(title='Pick up where you left off', use_markup=False)
        self.resume_rows = []
        for title in ['Last foreground', 'Previous marked work']:
            item = Adw.ActionRow(title=title, use_markup=False)
            self.recovery.add_row(item)
            self.resume_rows.append(item)
        policy.add(self.recovery)
        self.recovery.connect('notify::expanded', lambda row, _:
                              self.send('history', {'op':'resume'}) if row.get_expanded() else None)
        days = group(page, 'Daily activity',
                     'Times are estimates. Quiet reading may appear idle. Totals cover the day, including '
                     'entries outside the search. Unknown means idle detection was unavailable.')
        self.date_picker = combo('Local date', [])
        self.reset_days()
        days.add(self.date_picker)
        self.keyword = Adw.EntryRow(title='Literal keyword')
        days.add(self.keyword)
        self.marked_only = Adw.SwitchRow(title='Marked work only')
        days.add(self.marked_only)
        actions(days, [('Show day', self.fetch_day),
                       ('Recall up to 8', lambda: self.fetch_day(context=True))])
        self.totals = Adw.ActionRow(title='Day totals', use_markup=False)
        days.add(self.totals)
        self.archive_text = Gtk.Label(xalign=0, wrap=True, wrap_mode=2, selectable=True,
                                      margin_top=12, margin_bottom=12)
        days.add(self.archive_text)
        self.archive_expiry = self.history_ticket = None
        self.local_preview = Adw.ExpanderRow(title='Review exact local request')
        self.request_text = Gtk.Label(xalign=0, wrap=True, wrap_mode=2, selectable=True)
        self.local_preview.add_row(self.request_text)
        days.add(self.local_preview)
        self.send_local = Gtk.Button(label='Confirm once · local Ollama')
        self.send_local.connect('clicked', self.confirm_history)
        self.local_preview.connect('notify::expanded', lambda row, _:
                                   self.send_local.set_sensitive(row.get_expanded() and bool(self.history_ticket)))
        days.add(self.send_local)
        actions(days, [('Preview local Ollama topics', lambda: self.fetch_day(preview=True))])
        self.more = Gtk.Button(label='Older entries')
        self.more.connect('clicked', lambda *_: self.fetch_day(older=True))
        days.add(self.more)
        delete = group(page, 'Delete saved activity',
                       'Deletion pauses observation and clears live recall. Erase all now or leave history off to let it expire.')
        self.app_choice = combo('App from this day · all dates', [])
        self.app_choice.set_use_markup(False)
        delete.add(self.app_choice)
        actions(delete, [('Delete app', lambda: self.ask_erase('app_id')),
                         ('Delete day', lambda: self.ask_erase('day'))])
        actions(delete, [('Delete session', lambda: self.ask_erase('session')),
                         ('Erase all', lambda: self.ask_erase('everything'))])
        self.reset_archive()
        self.connect('notify::visible-page', lambda *_:
                     self.fetch_day() if self.get_visible_page() == page else self.reset_archive())
        self.connect('close-request', lambda *_: self.reset_archive() or False)

    def reset_days(self):
        today = date.today()
        self.days = [(today - timedelta(days=i)).isoformat() for i in range(8)]
        labels = ['Today · ' + self.days[0], 'Yesterday · ' + self.days[1], *self.days[2:]]
        self.date_picker.set_model(Gtk.StringList.new(labels))

    def confirm_history(self, *_):
        if self.history_ticket and self.local_preview.get_expanded():
            self.send('history', dict(op='confirm', ticket=self.history_ticket))
            self.clear_review()
            self.archive_status.set_subtitle('Waiting for local Ollama…')

    def clear_review(self):
        self.history_ticket = None
        self.request_text.set_text('')
        self.local_preview.set_expanded(False)
        self.local_preview.set_visible(False)
        self.send_local.set_visible(False)
        self.send_local.set_sensitive(False)

    def reset_archive(self):
        self.clear_review()
        if self.archive_expiry:
            GLib.source_remove(self.archive_expiry)
            self.archive_expiry = None
        self.recovery.set_expanded(False)
        for row in self.resume_rows:
            row.set_subtitle('No confirmed work available')
        self.totals.set_subtitle('Choose a day to view saved activity')
        self.archive_text.set_text('')
        self.more.set_visible(False)
        self.cursor = self.search_scope = None
        self.app_ids = []
        self.app_choice.set_model(Gtk.StringList.new([]))
        self.app_choice.set_visible(False)
        self.keyword.set_text('')
        self.archive_status.set_subtitle('Refresh to check storage')

    def ask_erase(self, key):
        value = True
        if key == 'day':
            value = self.days[self.date_picker.get_selected()]
        elif key == 'app_id':
            if self.app_choice.get_selected() >= len(self.app_ids):
                return
            value = self.app_ids[self.app_choice.get_selected()]
        label = {'everything':'all saved activity', 'session':'the current capture session'}.get(key, str(value))
        dialog = Adw.MessageDialog(transient_for=self, heading='Delete ' + label + '?',
                                   body='This cannot be undone. Live recall will also be cleared.')
        dialog.add_response('cancel', 'Cancel')
        dialog.add_response('erase', 'Delete')
        dialog.set_response_appearance('erase', Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response('cancel')
        dialog.set_close_response('cancel')
        def answer(_, response):
            if response == 'erase':
                self.reset_archive()
                self.send('history', dict(op='forget', scope={key:value}, confirm=True))
        dialog.connect('response', answer)
        dialog.present()

    def fetch_day(self, older=False, context=False, preview=False):
        self.clear_review()
        if self.days[0] != date.today().isoformat():
            self.reset_days()
        request = dict(op='preview' if preview else 'context' if context else 'page', day=self.days[self.date_picker.get_selected()],
                       query=self.keyword.get_text()[:120], marked=self.marked_only.get_active())
        if older and self.search_scope == request and self.cursor:
            request['before'] = self.cursor
        else:
            self.search_scope = request.copy()
        self.more.set_visible(False)
        self.send('history', request)

    def display_archive(self, result):
        def describe(row):
            if not row:
                return 'No confirmed work available'
            fields = [row['local_time'], row['app'], row.get('tab_label') or row.get('filename') or row.get('title'),
                      row['activity'], str(row['seconds']) + ' s', row['source'], row['id'][:8],
                      'Marked' if row.get('marked') else None]
            for key, label in [('goal','Goal'), ('next_step','Next step')]:
                if row.get(key):
                    fields.append(label + ' · ' + row[key])
            return ' · '.join(filter(None, fields))

        def duration(item):
            return ' · '.join(f"{label} {item[key+'_seconds']} s" for key,label in
                             [('screen','Visible'), ('focus','Focus'), ('idle','Idle'), ('unknown','Unknown')])

        if not self.search_scope and 'rows' in result:
            return
        self.clear_review()
        if not any(k in result for k in ('resume','rows','context')):
            self.reset_archive()
        self.archive_status.set_subtitle(result.get('status', 'Paused'))
        if result.get('expires'):
            if self.archive_expiry:
                GLib.source_remove(self.archive_expiry)
            def expire():
                self.archive_expiry = None
                self.reset_archive()
                return False
            remaining = result['expires'] - time.time()
            if remaining <= 0:
                expire()
                return
            self.archive_expiry = GLib.timeout_add(max(1,int(remaining * 1000)), expire)
        if 'ticket' in result:
            self.history_ticket = result['ticket']
            self.request_text.set_text(result['preview'])
            self.local_preview.set_visible(True)
            self.send_local.set_visible(True)
        if 'resume' in result:
            for item,key in zip(self.resume_rows, ('last','marked')):
                item.set_subtitle(describe(result['resume'][key]))
            return
        if 'context' in result:
            data = json.loads(result['context'])
            self.totals.set_subtitle(data['day'] + (' · Partial evidence' if data['truncated'] else ' · Recall'))
            rows = data['evidence']
        elif 'rows' in result:
            day = self.search_scope['day']
            today = next((s for s in result['summary'] if s['day'] == day), None)
            details = [day, duration(today) if today else 'No saved activity']
            details.extend(app['app'] + ' · ' + duration(app) for app in result['apps'])
            self.totals.set_subtitle(chr(10).join(details))
            self.app_ids = [app['app_id'] for app in result['apps']]
            self.app_choice.set_model(Gtk.StringList.new(self.app_ids))
            self.app_choice.set_visible(bool(self.app_ids))
            self.cursor = result.get('before')
            self.more.set_visible(bool(self.cursor))
            rows = result['rows']
        else:
            return
        self.archive_text.set_text((chr(10)*2).join(map(describe, rows)) or 'No matching saved activity')



    def show_apps(self, apps):
        if not hasattr(self, 'access'):
            return
        for row in self.app_rows.values():
            self.access.remove(row)
        self.app_rows = {}
        entries = self.permissions.get_value('permissions').unpack()
        levels = [None, 'ignore', 'apps', 'titles', 'labels']

        def change(row, _, identity):
            current = self.permissions.get_value('permissions').unpack()
            level = levels[row.get_selected()]
            if level is None:
                current.pop(identity, None)
            else:
                current[identity] = level
            if len(current) > 128 or not self.permissions.set_value('permissions', GLib.Variant('a{ss}', current)):
                self.message('Cannot save access. Check settings or remove an entry (limit 128).')
                row.set_selected(levels.index(self.permissions.get_value('permissions').unpack().get(identity)))

        for identity in sorted(set(entries) | set(apps), key=lambda k: (k not in apps, apps.get(k, k))):
            level = entries.get(identity)
            if level not in levels:
                continue
            row = combo('', ['Default', 'Ignore', 'App only', 'Titles', 'Titles and selected labels'])
            row.set_use_markup(False)
            row.set_title(apps.get(identity, identity))
            if identity in apps:
                row.set_subtitle(identity)
            row.set_selected(levels.index(level))
            row.connect('notify::selected', change, identity)
            self.access.add(row)
            self.app_rows[identity] = row


def main():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    connected = '--panel' in sys.argv
    flags = Gio.ApplicationFlags.NON_UNIQUE if connected else Gio.ApplicationFlags.FLAGS_NONE
    app = Adw.Application(application_id='local.wherewasi.Settings', flags=flags)

    def activate(application):
        window = application.get_active_window()
        if not window:
            window = Settings(application, installed_schemas(), connected)
            if connected:
                GLib.io_add_watch(0, GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP, window.receive)
        window.present()

    app.connect('activate', activate)
    return app.run([])


if __name__ == '__main__':
    raise SystemExit(main())
