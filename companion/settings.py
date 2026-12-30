"""Doodle's separate GTK preferences process. Opening it performs no network I/O."""
import base64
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
from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, Gtk

from . import configuration as cfg, credentials, native
from .adapters import filtered
from . import reminder_preferences as timing
from .inference import RequestError, adapter

NAMES = {'rules': 'Local rules · offline', **cfg.PROVIDERS}
WRITERS = ('off', 'ollama', 'nvidia', 'openrouter', 'custom', 'gemini', 'claude')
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
    (section.add_row if isinstance(section, Adw.ExpanderRow) else section.add)(box)
    for title, callback in buttons:
        button = Gtk.Button(label=title)
        button.connect('clicked', lambda _, run=callback: run())
        box.append(button)
    return box


def screen_jpeg(texture):
    """Bound both the working set and the transport. Discard source metadata."""
    width, height = texture.get_width(), texture.get_height()
    if not 0 < width * height <= 18000000:
        raise ValueError
    pixbuf = Gdk.pixbuf_get_from_texture(texture)
    for edge, quality in [(1440, 84), (1280, 75), (1024, 65), (800, 55)]:
        scale = min(1, edge / max(width, height))
        scaled = pixbuf.scale_simple(max(1, int(width*scale)), max(1, int(height*scale)),
                                     GdkPixbuf.InterpType.BILINEAR)
        ok, data = scaled.save_to_bufferv('jpeg', ['quality'], [str(quality)])
        if ok and len(data) <= native.MAX_IMAGE:
            return data
    raise ValueError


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
        self.home = Adw.PreferencesPage(title='Settings', icon_name='preferences-system-symbolic')
        self.add(self.home)
        self.help_page = Adw.PreferencesPage(title='Help', icon_name='help-browser-symbolic')
        self.diagnostics = group(self.help_page, 'Diagnostics')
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
        page = Adw.PreferencesPage(title='Answers', icon_name='starred-symbolic')
        self.add(page)
        self.main_page = page
        self.writer_section = group(page, 'Who answers?', 'Save a model below before changing writer.')
        self.connection = group(page, 'Connection setup',
            'Saving a connection keeps your Ask writer. Online answers always need review.')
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
        self.tokens.set_subtitle('Ask caps each response at 400 tokens locally or 640 online. Lower limits still apply.')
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
        self.add(self.help_page)
        menu = group(self.home, 'Doodle')
        self.destinations = {}
        for title, target, description in [
                ('Answers', self.main_page, 'Change writer and model'),
                ('Memory', getattr(self,'observation_page',None), 'App access, saved notes and seven-day history'),
                ('Reminders', getattr(self,'reminders_page',None), 'Return, away and quiet hours'),
                ('Appearance', getattr(self,'appearance_page',None), 'Character, motion and size')]:
            if target:
                row = Adw.ActionRow(title=title, subtitle=description, activatable=True, use_markup=False)
                row.connect('activated', lambda _, dest=target: self.set_visible_page(dest))
                menu.add(row)
                self.destinations[title] = row
        if hasattr(self,'permissions'):
            self.permissions.connect('changed', lambda *_: self.update_home())
            self.visual.connect('changed', lambda *_: self.update_home())
            self.update_home()
        self.set_visible_page(self.live_page if connected else self.home)
        if error:
            self.message(error)

    @property
    def name(self):
        return list(NAMES)[self.provider.get_selected()]

    def closed_window(self, *_):
        self.closed = True
        if hasattr(self, 'edit_question'):
            self.forget_question()
            self.clear_image()
        self.show_hybrid_review()
        self.key.set_text('')
        return False

    def message(self, text):
        self.add_toast(Adw.Toast(title=text, timeout=5))
        self.notice.set_title(text)

    def update_home(self):
        p = self.permissions
        if 'Reminders' not in self.destinations or not hasattr(self,'reasoning'):
            return
        self.destinations['Answers'].set_subtitle(self.hybrid_info.get_subtitle())
        self.destinations['Memory'].set_subtitle('App access · ' + ('Saved locally for up to seven days'
            if p.get_boolean('history') else 'Saving off'))
        modes = {'off':'Off', 'evaluate':'Test quietly', 'cue':'Quiet dot'}
        returning, away = (modes.get(p.get_string(key), 'Unavailable')
                           for key in ('return-assistance', 'away-assistance'))
        summary = f'On return · {returning}   While away · {away}'
        if returning == away == 'Off':
            summary = 'Off · Choose a quiet dot on return or while away'
        if p.get_boolean('mute-suggestions'):
            summary = 'Muted · ' + summary
        self.destinations['Reminders'].set_subtitle(summary)
        self.destinations['Appearance'].set_subtitle(('Visible' if self.visual.get_boolean('visible') else 'Hidden')
            + (' · Motion on' if self.visual.get_boolean('animate') else ' · Motion off'))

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
            'gemini': 'Use a Gemini API key and a generateContent model. Save, then select Google Gemini as Answer writer. Charges may apply.',
            'claude': 'Use an Anthropic API key and a Claude model ID. Save, then select Anthropic Claude as Answer writer. Charges may apply.',
            'nvidia': 'Store your full nvapi- key from build.nvidia.com. Refresh and Test contact NVIDIA directly. Choose a chat model without :free. Real activity needs separate consent and review.',
            'openrouter': 'Refresh lists public models. Test checks the saved key and selected ID. Real activity needs separate consent and review.',
            'custom': 'Only use a trusted HTTPS server. Test and Refresh contact its models endpoint. Enter the model ID manually if listing is unsupported. Save, then select Online · OpenAI-compatible above. Each send may cost money.',
        }[name])
        self.temp.set_visible(name != 'claude')
        self.tokens.set_subtitle('Includes thinking tokens. Increase if the response is cut short.'
            if name in native.BASE else 'Ask caps each response at 400 tokens locally or 640 online. Lower limits still apply.')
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
        self.notice.set_title('Connection profile · separate from Answer writer')

    def endpoint_changed(self, *_):
        self.key.set_text('')
        enabled = self.name in ('openrouter', 'nvidia', 'gemini', 'claude') or (self.name == 'custom' and self.auth.get_active())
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
        selected = self.config['profiles'].get(self.name,{}).get('model')
        self.filtered.sort(key=lambda item: item.id != selected)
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

    def model_id(self):
        value = self.model.get_text().strip()
        return value.removeprefix('models/') if self.name == 'gemini' else value

    def describe(self, *_):
        model = self.model_id()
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
        if not self.invalidate_key():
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
        if not self.invalidate_key():
            return
        self.run_job(lambda: credentials.remove(provider, url),
                     lambda ok: self.message('Key removed' if ok else 'No key removed'))

    def invalidate_key(self):
        if hasattr(self, 'permissions') and self.permissions.props.settings_schema.has_key('credential-revision'):
            if not self.permissions.set_string('credential-revision', GLib.uuid_string_random()):
                self.message('Credential changes are locked.')
                return False
            Gio.Settings.sync()
        return True

    def client(self):
        name, url = self.target()
        model = self.model_id()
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

        if self.name != 'ollama':
            return self.run_job(client.list_models, show)
        selected = self.model_id()
        def compatible():
            from .hybrid_worker import verify_local, LocalModeError
            # On-demand metadata only. Never run inference or pull a model.
            records = sorted(client.list_models(),key=lambda item: item.id != selected)
            result = []
            for record in records[:32]:
                try:
                    verify_local(record.id,'completion')
                except LocalModeError as exc:
                    if 'status' in str(exc) or 'cloud' in str(exc).lower() or 'local-only' in str(exc):
                        raise
                    continue
                except ValueError:
                    continue
                result.append(record)
            return result
        def present(records):
            self.results = records
            self.filter_models()
            self.message(f'{len(records)} local chat models found among the first 32 tags.'
                         if records else 'No compatible local chat model found. Check local-only mode or use Built-in.')
        self.run_job(compatible, present)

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

        local = self.name == 'ollama'
        def check():
            if local and client.model:
                from .hybrid_worker import verify_local
                verify_local(client.model, 'completion')
            return client.test_connection()
        self.run_job(check, show)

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
                    name, self.model_id(), round(self.temp.get_value(), 1),
                    int(self.tokens.get_value()), url, self.auth.get_active(), self.paid.get_active())
            if name == 'ollama' and hasattr(self,'ollama_auto') and (
                    updated['profiles'][name] != self.config['profiles'].get(name)):
                self.ollama_auto.set_active(False)
            cfg.save(updated)
            if cfg.load() != updated:
                raise ValueError
        except (ValueError, OSError):
            self.message('Check model ID, endpoint and configuration permissions.')
            return
        self.config = updated
        if hasattr(self, 'hybrid_info'):
            self.hybrid_status()
            self.update_home()
        self.update_default()
        if name in native.BASE and hasattr(self, 'reasoning') and WRITERS[self.reasoning.get_selected()] != name:
            return self.message('Saved. Select ' + NAMES[name] + ' under Answer writer to use it.')
        self.message('Configuration saved · no request sent')

    def hybrid_options(self):
        section = self.writer_section
        from .bge_worker import backend
        self.backends = ('keywords','bge','minilm')
        self.retrieval = combo('Local search', ['Keywords','BGE Small English (local)','MiniLM (Ollama)'])
        self.retrieval.set_selected(self.backends.index(backend(self.permissions)))
        self.retrieval.set_subtitle('BGE uses optional local files. MiniLM uses local-only Ollama. '
                                    'Both process permitted labels before any chat review.')
        section.add(self.retrieval)
        self.reasoning = combo('Answer writer', ['Built-in', 'On this device · Ollama', 'Online · NVIDIA direct', 'Online · OpenRouter', 'Online · OpenAI-compatible', 'Online · Google Gemini', 'Online · Anthropic Claude'])
        section.add(self.reasoning)
        self.sharing = Adw.SwitchRow(title='Allow reviewed hosted questions',
            subtitle='Only for this feature. Enables review of your question and up to four labels from '
                     'approved apps or live Context across apps. Each send needs confirmation. Charges and provider logging '
                     'may apply. With this off, hosted providers can only test fictional data.')
        section.add(self.sharing)
        self.summary_sharing = Adw.SwitchRow(title='Also allow reviewed hosted summaries',
            subtitle='Requires hosted questions above. Applies to real live and saved scopes. '
                     'Review up to four individually eligible titles and confirm each send.')
        section.add(self.summary_sharing)
        p = self.permissions
        if p.props.settings_schema.has_key('ollama-keep-warm'):
            self.keep_warm = Adw.SwitchRow(title='Keep Ollama models loaded for 5 minutes',
                subtitle='Speeds up repeat chat and MiniLM searches. Uses memory and may keep prompt data in Ollama RAM. Off requests unloading after use.')
            section.add(self.keep_warm)
            p.bind('ollama-keep-warm', self.keep_warm, 'active', Gio.SettingsBindFlags.DEFAULT)
        if p.props.settings_schema.has_key('general-cloud-text'):
            self.general_cloud = Adw.SwitchRow(title='Allow general questions online',
                subtitle='Send independent typed questions or non-note drafts online with review. '
                         'Separate from activity title sharing.')
            section.add(self.general_cloud)
            p.bind('general-cloud-text', self.general_cloud, 'active', Gio.SettingsBindFlags.DEFAULT)
            self.notes_cloud = Adw.SwitchRow(title='Allow manual notes online',
                subtitle='Each selected note needs review and Send once. Switch off again after use.')
            section.add(self.notes_cloud)
            p.bind('share-notes-cloud', self.notes_cloud, 'active', Gio.SettingsBindFlags.DEFAULT)
            self.ollama_auto = Adw.SwitchRow(title='Automatic local Ollama answers',
                subtitle='Skip preview only for a verified local-only Ollama chat model.')
            section.add(self.ollama_auto)
            if p.props.settings_schema.has_key('ollama-auto-model'):
                tag = self.config['profiles'].get('ollama', {}).get('model')
                self.ollama_auto.set_active(bool(tag and p.get_boolean('ollama-auto-local')
                                                and p.get_string('ollama-auto-model') == tag))
                def auto(row, *_):
                    model = self.config['profiles'].get('ollama', {}).get('model')
                    on = row.get_active()
                    if (on and (not model or not p.set_string('ollama-auto-model',model))
                            or not p.set_boolean('ollama-auto-local',on)):
                        if on:
                            row.set_active(False)
                        self.message('Save a local model first and check locked settings.')
                self.ollama_auto.connect('notify::active', auto)
            else:
                self.ollama_auto.set_sensitive(False)
        p.bind('hybrid-summaries', self.summary_sharing, 'active', Gio.SettingsBindFlags.DEFAULT)
        def select_backend(row, *_):
            if not p.set_string('hybrid-backend', self.backends[row.get_selected()]):
                row.set_selected(self.backends.index(backend(p)))
                self.message('Local search is locked.')
            self.hybrid_status()
        self.retrieval.connect('notify::selected', select_backend)
        p.bind('hybrid-sharing', self.sharing, 'active', Gio.SettingsBindFlags.DEFAULT)
        choices = WRITERS
        self.reasoning.set_selected(choices.index(p.get_string('hybrid-reasoning')))
        def changed(*_):
            name = choices[self.reasoning.get_selected()]
            if not p.set_string('hybrid-reasoning', name) or p.get_string('hybrid-reasoning') != name:
                self.reasoning.set_selected(choices.index(p.get_string('hybrid-reasoning')))
                self.message('Answer writer is locked.')
            self.hybrid_status()
            self.update_home()
        self.hybrid_info = Adw.ActionRow(title='Readiness', use_markup=False)
        section.add(self.hybrid_info)
        self.reasoning.connect('notify::selected', changed)
        for switch in (self.sharing,):
            switch.connect('notify::active', lambda *_: self.hybrid_status())
        self.hybrid_status()
        actions(section, [('Check local readiness', self.check_local)])
        if p.props.settings_schema.has_key('brief-answers'):
            short = Adw.SwitchRow(title='Brief answers', subtitle='Keep supporting observations under Why when an interpretation is available.')
            section.add(short)
            p.bind('brief-answers', short, 'active', Gio.SettingsBindFlags.DEFAULT)
            counts = Adw.SwitchRow(title='Allow local answer ratings',
                subtitle='Rate answers under Details. Saves two totals only. No titles or model training.')
            section.add(counts)
            p.bind('count-feedback', counts, 'active', Gio.SettingsBindFlags.DEFAULT)
            totals = Adw.ActionRow(title='Answer ratings on this device')
            section.add(totals)
            def update_totals(*_):
                totals.set_subtitle(f"Helpful {p.get_uint('useful-count')} · Not helpful {p.get_uint('unhelpful-count')}")
            for key in ('useful-count', 'unhelpful-count'):
                p.connect('changed::'+key, update_totals)
            update_totals()
            def reset_preferences():
                for key in ('brief-answers','count-feedback','useful-count','unhelpful-count'):
                    p.reset(key)
            self.reset_answer_preferences = reset_preferences
            actions(section, [('Reset answer style and ratings', reset_preferences)])
        if self.connected:
            actions(section, [('Test connection · fictional review', lambda: self.send('hybrid', dict(action='demo')))])

    def check_local(self):
        from .hybrid_worker import verify_local, check_embeddings
        from doodle_hybrid.engine import EMBED_MODEL
        checks = []
        if self.retrieval.get_selected() == 1:
            checks.append(('BGE Small English','bge'))
        elif self.retrieval.get_selected() == 2:
            checks.append((EMBED_MODEL, 'embedding'))
        if self.reasoning.get_selected() == 1:
            model = self.config['profiles'].get('ollama', {}).get('model')
            if not model:
                return self.message('Save a local Ollama chat model first.')
            checks.append((model, 'completion'))
        if not checks:
            return self.message('Keywords ready. No local model selected.')

        def verify():
            for model, capability in checks:
                if capability == 'bge':
                    from .bge_worker import check, Unavailable
                    try:
                        check()
                    except Unavailable as error:
                        raise RequestError(str(error)) from None
                elif capability == 'embedding':
                    check_embeddings()
                else:
                    verify_local(model, capability)
            return 'Local checks passed · ' + ', '.join(model for model, _ in checks)
        self.run_job(verify, self.message)

    def hybrid_status(self):
        provider = WRITERS[self.reasoning.get_selected()]
        text = [['Keywords ready','BGE Small English selected','all-minilm:22m selected'][self.retrieval.get_selected()]]
        if provider == 'off':
            text.insert(0,'Built-in')
        else:
            profile = self.config['profiles'].get(provider)
            text.insert(0, NAMES[provider])
            text.append(profile['model'] + ' · checked at send' if profile else 'Save a model for this provider')
            if provider != 'ollama' and not self.sharing.get_active():
                text.append('Activity sharing off')
        legacy = self.config['default_provider']
        if legacy not in ('rules',provider):
            text.append(NAMES[legacy] + ' saved separately. Ask keeps the selected writer.')
        self.hybrid_info.set_subtitle(' · '.join(text))

    def question_controls(self, page):
        section = group(page, 'Ask Doodle', 'Leave a note or ask a question. Online requests always need review.')
        self.question = Adw.EntryRow(title='Ask something or leave a note…')
        self.question.connect('entry-activated', lambda *_: self.ask('search'))
        self.edit_question = Gtk.Button(icon_name='document-edit-symbolic',
            tooltip_text='Edit last question', visible=False, valign=Gtk.Align.CENTER)
        self.edit_question.update_property([Gtk.AccessibleProperty.LABEL], ['Edit last question'])
        self.edit_question.connect('clicked', self.restore_question)
        self.question.add_suffix(self.edit_question)
        self.last_question = ''
        self.edit_timer = 0
        self.question.set_enable_undo(False)
        section.add(self.question)
        self.interval = combo('Search in', ['Live session', 'Today', 'Yesterday', 'Last 3 calendar days',
                                            'Last 7 calendar days'])
        actions(section, [('Ask', lambda: self.ask('search')), ('Clear conversation', self.clear_conversation)])
        self.image_data = ''
        self.image_serial = self.image_timer = 0
        self.image_preview = Gtk.Picture(visible=False, height_request=180, can_shrink=True,
                                         alternative_text='Screenshot going to the selected model')
        section.add(self.image_preview)
        self.screen_controls = Adw.ExpanderRow(title='Ask about a screenshot',
            subtitle='Copy a selection with Print Screen. Paste here, type a question above and review.')
        section.add(self.screen_controls)
        actions(self.screen_controls, [('Paste screenshot', self.paste_image),
                                       ('Remove image', self.remove_image)])
        actions(self.screen_controls, [('Review with Gemini or Claude', lambda: self.ask('screen'))])
        self.excerpt = Adw.EntryRow(title='Screen note · up to 160 characters')
        self.excerpt.set_enable_undo(False)
        self.screen_controls.add_row(self.excerpt)
        actions(self.screen_controls, [('Save text locally', self.save_excerpt),
                                       ('Find screen notes', self.find_excerpts)])
        options = Adw.ExpanderRow(title='Search scope and shortcuts')
        section.add(options)
        options.add_row(self.interval)
        self.scope_goal = Adw.SwitchRow(title='Only the selected activity', subtitle='Choose it in Activities below.')
        options.add_row(self.scope_goal)
        self.question_status = Adw.ActionRow(title='Ready for local search', use_markup=False)
        section.add(self.question_status)
        self.response = Gtk.Label(wrap=True, wrap_mode=2, xalign=0, selectable=True, max_width_chars=54)
        section.add(self.response)
        self.reply_buttons = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        section.add(self.reply_buttons)
        self.reply_revision = None
        self.why = Adw.ExpanderRow(title='Why?', visible=False)
        self.evidence = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        self.why.add_row(self.evidence)
        section.add(self.why)
        self.why_revision = None
        self.build_status = Adw.ActionRow(title='Loaded versions', use_markup=False)
        self.diagnostics.add(self.build_status)
        self.chat_review = Adw.ExpanderRow(title='Review exact request', visible=False, use_markup=False)
        self.chat_preview = Gtk.Label(wrap=True, wrap_mode=2, selectable=True, xalign=0, max_width_chars=60)
        self.chat_actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.chat_review.add_row(self.chat_preview)
        self.chat_review.add_row(self.chat_actions)
        self.chat_ticket = None
        self.chat_expiry = 0
        section.add(self.chat_review)
        for label, action in [('Summarize today','summary'), ('Compare selected activity','compare'),
                              ('Selected recent item','object')]:
            actions(options, [(label, lambda op=action: self.ask(op))])
        self.change_handler = self.question.connect('changed', self.question_changed)
        for row, signal in [(self.interval, 'notify::selected'), (self.scope_goal, 'notify::active')]:
            row.connect(signal, lambda *_: self.cancel_question())
        self.asking = False

    def clear_image(self):
        self.image_serial += 1
        if self.image_timer:
            GLib.source_remove(self.image_timer)
            self.image_timer = 0
        self.image_data = ''
        self.image_preview.set_paintable(None)
        self.image_preview.set_visible(False)

    def remove_image(self):
        self.clear_image()
        self.cancel_question()

    def paste_image(self):
        self.remove_image()
        serial = self.image_serial

        def loaded(clipboard, result):
            if self.closed or serial != self.image_serial:
                return
            try:
                data = screen_jpeg(clipboard.read_texture_finish(result))
                picture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(data))
            except (GLib.Error, ValueError, TypeError, AttributeError):
                self.message('Copy a smaller screenshot or selection first.')
                return
            self.image_data = base64.b64encode(data).decode('ascii')
            self.image_preview.set_paintable(picture)
            self.image_preview.set_visible(True)
            self.message('Image attached. Ask will open a review before sending.')
            self.arm_image()
            self.question.grab_focus()

        self.get_clipboard().read_texture_async(None, loaded)

    def arm_image(self):
        if self.image_timer:
            GLib.source_remove(self.image_timer)
        def expire():
            self.image_timer = 0
            self.remove_image()
            return False
        self.image_timer = GLib.timeout_add_seconds(120, expire)

    def save_excerpt(self):
        value = self.excerpt.get_text().strip()
        if not 0 < len(value) <= 160:
            return self.message('Enter a screen note of 1 to 160 characters.')
        self.remove_image()
        self.send('hybrid', dict(action='note-save-saved', text=value, label='Screen excerpt'))

    def find_excerpts(self):
        self.remove_image()
        self.interval.set_selected(0)
        self.scope_goal.set_active(False)
        self.question.set_text('Show screen notes')
        self.ask('search')

    def forget_question(self):
        if self.edit_timer:
            GLib.source_remove(self.edit_timer)
            self.edit_timer = 0
        self.last_question = ''
        self.edit_question.set_visible(False)

    def restore_question(self, *_):
        if self.last_question and not self.question.get_text():
            self.question.set_text(self.last_question)
            self.question.grab_focus()

    def question_changed(self, *_):
        self.edit_question.set_visible(bool(self.last_question and not self.question.get_text()))
        # Editing a review revokes it. Starting to type a follow-up must
        # leave the accepted reply available to read until submission.
        if not getattr(self, 'answered', False):
            self.cancel_question()

    def open_help_setting(self, action):
        if action == 'open_note_settings':
            self.set_visible_page(self.main_page)
            self.notes_cloud.grab_focus()
        else:
            self.set_visible_page(self.reminders_page)
            self.return_choice.grab_focus()

    def show_evidence(self, packet):
        if not hasattr(self, 'why'):
            return
        packet = packet or {}
        revision = packet.get('revision')
        if revision and revision == self.why_revision:
            return
        self.why_revision = revision
        while child := self.evidence.get_first_child():
            self.evidence.remove(child)
        self.why.set_visible(bool(packet))
        if not packet:
            return
        self.evidence.append(Gtk.Label(label='\n'.join(packet.get('details') or []),
                                       wrap=True, xalign=0, wrap_mode=2))
        def add(label, action, **extra):
            widget = Gtk.Button()
            widget.set_child(Gtk.Label(label=label, wrap=True, wrap_mode=2, xalign=0))
            def clicked(_):
                if revision and self.why_revision == revision and time.time()<packet['expires']:
                    self.show_evidence(None)
                    self.show_hybrid_review()
                    self.send('hybrid',dict(action=action, revision=revision, **extra))
            widget.connect('clicked',clicked)
            self.evidence.append(widget)
        if packet.get('undo'):
            add('Undo last change','undo-adjust')
        for i,m in enumerate(packet.get('members') or []):
            change = (f"Exclude · {round(m['seconds'])} s included" if m['included']
                      else f"Include · adds {m['additional']} s")
            add(f"{change} · {m['label']} · {m['reason']}",'adjust',index=i)
            if m.get('possible'):
                add('Keep separate · '+m['label'], 'adjust', index=i, keepSeparate=True)

    def display_reply(self, packet):
        """The Shell publishes one immutable answer revision to both renderers."""
        r = packet.get('hybridReply') or {}
        p = r.get('provenance') or {}
        pending = packet.get('hybridPending')
        self.answered = not pending and not packet.get('hybridReview') and bool(
            r.get('state') == 'answered' or r.get('earlier_answer'))
        if packet.get('clearQuestion') or packet.get('hybridStatus') == 'Ready for local search':
            self.forget_question()
        draft = packet.get('noteDraft')
        revision = (r, draft, pending, packet.get('hybridChoices'), packet.get('sessionNoteId'))
        if revision == self.reply_revision:
            return
        self.reply_revision = revision
        if self.answered and r.get('source') == 'screen':
            self.excerpt.set_text(r.get('message', '')[:160])
            self.screen_controls.set_expanded(True)
        elif not pending and draft is None:
            self.excerpt.set_text('')
        while child := self.reply_buttons.get_first_child():
            self.reply_buttons.remove(child)
        text = [r.get(k) for k in ('message','qualification','next_step')]
        if r.get('earlier_answer'):
            text.append('Earlier answer\n' + r['earlier_answer'])
        self.response.set_text('\n'.join(filter(None,text)))
        source = ''
        if p.get('actual_writer','off') != 'off':
            source = p['model'] + ' · ' + {'ollama':'On this device','nvidia':'NVIDIA',
                                           'openrouter':'OpenRouter', 'custom':'OpenAI-compatible','gemini':'Google Gemini','claude':'Anthropic Claude'}[p['actual_writer']]
        elif r.get('state') == 'answered':
            source = 'Built-in' + (' · Your note' if r.get('source') == 'note' else '')
        self.question_status.set_subtitle(' · '.join(filter(None,[source,
            p.get('retrieval') if p.get('retrieval') != 'none' else '', p.get('coverage')])))
        def add(label, action, **fields):
            button = Gtk.Button(label=label, tooltip_text=label)
            def clicked(*_):
                if self.reply_revision is revision:
                    self.reply_revision = None
                    self.reply_buttons.set_sensitive(False)
                    self.send('hybrid',dict(action=action,**fields))
            button.connect('clicked', clicked)
            self.reply_buttons.append(button)
        self.reply_buttons.set_sensitive(True)
        if pending:
            add('Stop','stop')
            return
        if draft:
            add('Save note · This session','note-save-session',text=draft)
            add('Save on this computer · up to seven days','note-save-saved',text=draft)
        if packet.get('sessionNoteId'):
            add('Save on this computer · up to seven days','note-save-saved',note_id=packet['sessionNoteId'])
            add('Remove this session note', 'note-delete-session', note_id=packet['sessionNoteId'])
        if (packet.get('hybridReview') or {}).get('refreshReview'):
            add('Cancel review', 'stop')
            add('Refresh review', 'retry', turnId=r['turn_id'], attemptId=r['attempt_id'])
            return
        if r.get('retry_allowed') and not r.get('review_required'):
            ids = dict(turnId=r['turn_id'],attemptId=r['attempt_id'])
            add('Retry','retry',**ids)
            if 'use_builtin_once' in r['actions']:
                add('Use built-in once','retry',forceBuiltinOnce=True,**ids)
        for choice in packet.get('hybridChoices') or []:
            add(choice['label'],'search',question=choice['question'])
        for action, caption in [('open_note_settings','Note sharing'), ('open_reminders','Reminders')]:
            if action in r.get('actions',[]):
                button = Gtk.Button(label=caption)
                button.connect('clicked', lambda _, a=action: self.open_help_setting(a))
                self.reply_buttons.append(button)
        if 'change_model' in r.get('actions',[]):
            button = Gtk.Button(label='Change model')
            button.connect('clicked',lambda *_: self.set_visible_page(self.main_page))
            self.reply_buttons.append(button)

    def show_hybrid_review(self, packet=None):
        # Shell and GTK share the service ticket. No provider code runs in this view.
        if not hasattr(self, 'chat_review'):
            return
        packet = packet or {}
        ticket = packet.get('ticket')
        digest = packet.get('imageHash')
        if digest and (not self.image_data or native.image_hash(self.image_data) != digest):
            packet, ticket = {}, None
        expiry = packet.get('expires', 0)
        if ticket and ticket == self.chat_ticket and expiry > time.time():
            return
        if self.chat_expiry:
            GLib.source_remove(self.chat_expiry)
            self.chat_expiry = 0
        self.chat_ticket = None
        self.chat_review.set_expanded(False)
        self.chat_review.set_visible(False)
        self.chat_review.set_subtitle('')
        self.chat_preview.set_text('')
        while child := self.chat_actions.get_first_child():
            self.chat_actions.remove(child)
        if time.time() >= expiry:
            return
        def expire():
            self.chat_expiry = 0
            if digest:
                self.clear_image()
            self.show_hybrid_review()
            return False

        if not ticket and not packet.get('refreshReview'):
            return
        self.chat_expiry = GLib.timeout_add(max(1, min(90000, int((expiry-time.time())*1000))), expire)
        if packet.get('refreshReview'):
            self.chat_preview.set_text(packet['preview'])
            self.chat_review.set_subtitle('Focus changed · approval cancelled')
            self.chat_review.set_visible(True)
            self.chat_review.set_expanded(True)
            return
        self.chat_ticket = ticket
        self.chat_preview.set_text(packet['preview'])
        self.chat_review.set_subtitle(' · '.join([packet['provider'], packet['model'], packet['endpoint'],
            'Expires ' + time.strftime('%H:%M:%S', time.localtime(expiry)),
            'On this device' if packet['provider'] == 'ollama' else 'Charges and logging possible. Cannot retract.']))

        def button(label, action, **args):
            def clicked(_):
                if ticket != self.chat_ticket or not self.chat_review.get_expanded():
                    return
                if time.time() >= expiry:
                    self.show_hybrid_review()
                    return
                if digest:
                    if not self.image_data or native.image_hash(self.image_data) != digest:
                        return
                    self.clear_image()
                if action != 'focus-review':
                    self.show_hybrid_review()
                self.send('hybrid', dict(action=action, ticket=ticket, **args))
            widget = Gtk.Button(label=label)
            widget.connect('clicked', clicked)
            self.chat_actions.append(widget)
            return widget

        for index, item in enumerate(packet.get('review', [])):
            self.chat_actions.append(Gtk.Label(label=item, wrap=True, wrap_mode=2, xalign=0))
            button(f'Exclude item {index+1} and review again', 'exclude', index=index)
        if packet.get('bubble'):
            button('Focus Review in Doodle', 'focus-review')
        button('Cancel review', 'stop')
        self.chat_send = button('Send once', packet.get('confirmAction','confirm'))
        self.chat_review.set_visible(True)
        self.chat_review.set_expanded(bool(packet.get('confirmAction') or packet.get('direct')))

    def compare_pair(self):
        pair = [key for key, row in self.clue_rows.items() if row.get_active()]
        if len(pair) != 2 or not set(pair).issubset(self.recent_ids):
            self.message('Select exactly two live recent visits under Choose observations.')
            return
        self.show_hybrid_review()
        self.asking = True
        self.send('hybrid', dict(action='search', question='Are these activities related?', pair=pair))

    def clear_conversation(self):
        self.clear_image()
        self.excerpt.set_text('')
        self.show_hybrid_review()
        self.asking = False
        self.question.set_text('')
        self.forget_question()
        self.send('hybrid', dict(action='clear-thread'))

    def cancel_question(self):
        self.show_hybrid_review()
        if self.asking:
            self.asking = False
            self.send('hybrid', dict(action='cancel'))

    def ask(self, action):
        if action == 'screen' or action == 'search' and self.image_data:
            if not self.image_data:
                return self.message('Paste a screenshot first.')
            question = self.question.get_text().strip()
            if not 0 < len(question) <= 300:
                return self.message('Type a question above before reviewing the image.')
            self.show_hybrid_review()
            self.arm_image()
            self.answered = False
            self.asking = True
            return self.send('hybrid', dict(action='screen', question=question, image=self.image_data))
        self.clear_image()
        if action == 'cancel':
            self.show_hybrid_review()
            self.send('hybrid',dict(action='abort'))
            return
        data = dict(action=action, question=self.question.get_text().strip())
        if action == 'summary':
            data['question'] = 'Summarize today'
            data['action'] = 'search'
        if action in ('search', 'compare') and not 0 < len(data['question']) <= 300:
            self.question_status.set_title('Enter a question of up to 300 characters.')
            return
        if action == 'object':
            index = self.recent.get_selected()
            if index >= len(self.recent_ids):
                self.question_status.set_title('Select a live item under Recent activity first.')
                return
            data['event'] = self.recent_ids[index]
        elif action != 'summary' and self.interval.get_selected():
            first, last = [(0, 0), (1, 1), (2, 0), (6, 0)][self.interval.get_selected()-1]
            data.update(first=(date.today()-timedelta(days=first)).isoformat(),
                        last=(date.today()-timedelta(days=last)).isoformat())
        if action == 'compare' or (action != 'summary' and self.scope_goal.get_active()):
            index = self.activity_picker.get_selected()
            if index >= len(self.goal_ids):
                self.question_status.set_title('Refresh Activities and select a goal first.')
                return
            data['goal'] = self.goal_ids[index]
        self.show_hybrid_review()
        self.asking = True
        self.answered = False
        self.send('hybrid', data)
        if action in ('search', 'compare'):
            self.forget_question()
            self.last_question = data['question']
            # Programmatic clearing must not cancel the request just sent.
            with self.question.handler_block(self.change_handler):
                self.question.set_text('')
            self.edit_question.set_visible(True)
            def expire_edit():
                self.edit_timer = 0
                self.forget_question()
                return False
            self.edit_timer = GLib.timeout_add_seconds(600, expire_edit)

    def activity_controls(self, page):
        self.activity_section = group(page, 'Activities',
            'Choose evidence explicitly. A goal never assigns future windows. '
            'Save goals across restarts only with both History and saved notes enabled.')
        self.activity_info = Adw.ActionRow(title='Manual check-in', use_markup=False)
        self.activity_section.add(self.activity_info)
        self.activity_name = Adw.EntryRow(title='Goal name or next step')
        self.activity_name.set_enable_undo(False)
        self.activity_section.add(self.activity_name)
        self.activity_note = Adw.ActionRow(title='Saved next step', use_markup=False)
        self.activity_section.add(self.activity_note)
        self.goal_notes = []
        self.goal_data = []
        self.goals_persistent = False
        self.activity_picker = combo('Activity', [])
        self.merge_picker = combo('Merge from', [])
        self.activity_picker.connect('notify::selected', self.show_step)
        self.show_step()
        for widget in (self.activity_picker, self.merge_picker):
            widget.set_use_markup(False)
            self.activity_section.add(widget)
        self.clues = Adw.ExpanderRow(title='Choose observations', use_markup=False)
        self.activity_section.add(self.clues)
        actions(self.activity_section, [('Compare two selected live visits', self.compare_pair)])
        self.clue_rows = {}
        self.goal_ids = []
        self.revision = None
        menu = Adw.ExpanderRow(title='Manage activities')
        self.activity_section.add(menu)
        self.activity_buttons = {}
        for pair in [(('Refresh', 'list'), ('Name a goal', 'create')),
                     (('Resume or switch', 'switch'), ('Pause activity', 'pause')),
                     (('Rename', 'rename'), ('Save next step', 'note')),
                     (('Add selection', 'assign'), ('Remove selection', 'detach')),
                     (('Split selection', 'split'), ('Merge into activity', 'merge')),
                     (('Keep separate', 'separate'), ('Finish', 'finish')),
                     (('Undo', 'undo'), ('Delete activity…', 'delete'))]:
            for label, op in pair:
                self.activity_buttons[op] = actions(menu, [(label, lambda key=op: self.activity_change(key))])
        self.update_activity_actions()

    def update_activity_actions(self, *_):
        count = sum(row.get_active() for row in self.clue_rows.values())
        for op, widget in self.activity_buttons.items():
            enabled = op in ('list','create') or bool(self.goal_ids)
            if op == 'undo':
                enabled = getattr(self,'activity_undo',False)
            if op in ('assign','detach','split','separate'):
                enabled = count >= 2 if op == 'separate' else enabled and count > 0
            if op == 'merge':
                enabled = len(self.goal_ids) >= 2
            widget.set_visible(enabled)

    def show_step(self, *_):
        index = self.activity_picker.get_selected()
        text = self.goal_notes[index] if index < len(self.goal_notes) else ''
        self.activity_note.set_subtitle(text)
        self.activity_note.set_visible(bool(text))

    def activity_change(self, action):
        if action == 'list' or not self.revision:
            self.send('activities', dict(action='list'))
            if action != 'list':
                self.add_toast(Adw.Toast(title='Refresh activities before saving.'))
            return
        def selected(widget):
            index = widget.get_selected()
            return self.goal_ids[index] if index < len(self.goal_ids) else None
        data = dict(action=action, id=selected(self.activity_picker), revision=self.revision)
        if action in ('create', 'assign', 'detach', 'split', 'separate'):
            data['items'] = [key for key,row in self.clue_rows.items() if row.get_active()]
        if action in ('rename', 'note', 'create', 'split'):
            data['name'] = self.activity_name.get_text()
        if action == 'merge':
            data['other'] = selected(self.merge_picker)
        if action in ('note','merge'):
            index = self.activity_picker.get_selected()
            if index >= len(self.goal_data):
                return
            goal = self.goal_data[index]
            if action == 'note':
                from doodle_memory.store import RETENTION
                lifetime = ('Saved locally until ' +
                            datetime.fromtimestamp(goal['saved']+RETENTION).strftime('%b %d at %H:%M')
                            if self.goals_persistent else 'This session only')
                body = f"Activity · {goal['name']}\nCurrent · {goal.get('note') or 'None'}\nNew · {data['name'] or 'Remove next step'}\n{lifetime}"
                title = 'Change this next step?'
            else:
                if not data['other'] or data['other'] == data['id']:
                    return self.message('Choose two different activities first.')
                other = self.goal_data[self.merge_picker.get_selected()]
                title = 'Merge these activities?'
                body = f"Move the visits from {other['name']} into {goal['name']} and remove the original activity."
            dialog = Adw.MessageDialog.new(self,title,body)
            dialog.add_response('cancel','Cancel')
            dialog.add_response('apply','Confirm')
            dialog.set_default_response('cancel')
            dialog.set_close_response('cancel')
            dialog.connect('response',lambda _,response: self.send('activities',data)
                           if response == 'apply' and self.revision == data['revision'] else None)
            dialog.present()
            return
        if action == 'delete':
            dialog = Adw.MessageDialog.new(self, 'Delete this activity?', 'This removes its goal and associations.')
            dialog.add_response('cancel', 'Cancel')
            dialog.add_response('delete', 'Delete')
            dialog.set_response_appearance('delete', Adw.ResponseAppearance.DESTRUCTIVE)
            dialog.connect('response', lambda _, response: self.send('activities', data)
                           if response == 'delete' and self.revision == data['revision'] else None)
            dialog.present()
            return
        self.send('activities', data)

    def display_activities(self, state):
        if state.get('status'):
            self.activity_info.set_subtitle(state['status'])
            return
        for row in self.clue_rows.values():
            self.clues.remove(row)
        self.clue_rows = {}
        if not state or self.revision and self.revision != state.get('revision'):
            self.activity_name.set_text('')
        self.revision = state.get('revision')
        self.activity_undo = bool(state.get('undo'))
        goals = state.get('goals', [])
        self.goal_ids = [g['id'] for g in goals]
        names = [' · '.join(filter(None, [g['name'] or 'Untitled activity', g['state'], g.get('place')]))
                 for g in goals]
        self.goal_notes = [g.get('note', '') for g in goals]
        self.goal_data = goals
        self.goals_persistent = bool(state.get('persistent'))
        self.activity_picker.set_model(Gtk.StringList.new(names))
        self.show_step()
        self.merge_picker.set_model(Gtk.StringList.new(names))
        guess = state.get('candidate') or {}
        self.activity_info.set_title('Saved locally · seven days' if state.get('persistent') else 'Session only')
        self.activity_info.set_subtitle(guess.get('question', 'Refresh to load goals and eligible items.'))
        for item in state.get('items', []):
            key = item['event_id']
            owner = item.get('activity')
            row = Adw.SwitchRow(title=item['approved_label'], use_markup=False,
                subtitle=' · '.join(filter(None,[item['source'], item.get('origin_app'),
                    names[self.goal_ids.index(owner)] if owner in self.goal_ids else 'Unassigned'])))
            row.set_active(key in guess.get('ids', []))
            self.clues.add_row(row)
            self.clue_rows[key] = row
            row.connect('notify::active',self.update_activity_actions)
        self.update_activity_actions()
        self.clues.set_subtitle(str(len(self.clue_rows)) + ' available · select only items that belong together')

    def session_page(self):
        page = Adw.PreferencesPage(title='Session', icon_name='document-open-recent-symbolic')
        self.add(page)
        self.live_page = page
        self.question_controls(page)
        self.activity_controls(page)
        self.activity_picker.connect('notify::selected', lambda *_: self.scope_goal.get_active() and self.cancel_question())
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
        self.ai = group(page, 'Connection test and legacy local topics',
                        'Hosted tests use fictional data. Providers may log requests. Clearing cannot retract a send.')
        self.result = Adw.ActionRow(title='Local rules', use_markup=False)
        self.result.set_focusable(True)
        self.ai.add(self.result)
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
        extra = group(self.live_page, 'Background evidence', 'These events do not count as foreground time.')
        self.signals_row = Adw.ActionRow(title='Latest changes', use_markup=False)
        extra.add(self.signals_row)
        actions(extra, [('Refresh evidence', lambda: self.send('refresh-signals', {}))])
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
        signals = [r['source'] + ' · ' + r['approved_label'] for r in reversed(view.get('signals', []))]
        if view.get('folder_warning'):
            signals.insert(0, 'Folder monitoring unavailable. Check approved paths and restart observation.')
        self.signals_row.set_subtitle('\n'.join(signals) or 'No auxiliary evidence')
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
        self.ai.set_visible(bool(model.get('ticket')))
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
            self.interval.grab_focus()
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
            if hasattr(self, 'temporary_scope'):
                self.temporary_scope.set_visible(bool(message.get('sessionAll') and not message.get('broad')))
                if self.connected:
                    self.sync_broad(message)
            self.update_session(message['view'])
            if hasattr(self, 'observation_status'):
                self.display_health(message.get('observationHealth') or {})
            if 'activities' in message:
                self.display_activities(message['activities'])
            shell = message.get('shellBuild') or 'unknown'
            service = (message.get('view') or {}).get('build') or 'unverified'
            if hasattr(self, 'resume_stats'):
                self.display_returns(message.get('reminderStats') or
                    dict(reason='no_anchor' if self.session else 'paused'))
            if hasattr(self,'away_choice'):
                self.away_choice.set_visible(shell == '6.7.6' and service == '6.7.6')
            versions = f'Settings 6.7.6 · Shell {shell} · service {service}'
            if shell != '6.7.6' or (message.get('view') and service != '6.7.6'):
                versions += ' · Version mismatch. Check source comparison and sign out after updating.'
            self.build_status.set_subtitle(versions)
            self.show_evidence(message.get('hybridWhy'))
            self.show_hybrid_review(message.get('hybridReview'))
            self.display_reply(message)
            if 'hybridStatus' in message:
                self.question_status.set_title(message['hybridStatus'])
                self.asking = message['hybridStatus'] != 'Ready for local search'
            if message.get('clearQuestion'):
                self.clear_image()
                self.excerpt.set_text('')
                self.asking = False
                self.question.set_text('')
            if message.get('focusHome'):
                self.set_visible_page(self.home)
            if message.get('focusScreen'):
                self.screen_controls.set_expanded(True)
            if message.get('focusQuestion'):
                self.set_visible_page(self.live_page)
                self.question.grab_focus()
            if message.get('focusNotes'):
                self.open_help_setting('open_note_settings')
            if message.get('focusReminders'):
                self.open_help_setting('open_reminders')
            if message.get('focusAnswers'):
                self.set_visible_page(self.main_page)
            if message.get('focusMemory') and hasattr(self,'observation_page'):
                self.set_visible_page(self.observation_page)
            if message.get('focusHistory') and hasattr(self, 'archive_page'):
                self.set_visible_page(self.archive_page)
            if message.get('focusGoals'):
                self.set_visible_page(self.live_page)
                self.activity_name.grab_focus()
            if message.get('summary'):
                self.set_visible_page(self.live_page)
                self.ask('summary')
            if message['present']:
                self.present()
        return True

    def sync_broad(self, message):
        self.broad_revision = message.get('accessRevision')
        active = bool(message.get('contextAll'))
        with self.context_switch.handler_block(self.context_handler):
            self.context_switch.set_active(active)
        self.context_switch.set_sensitive(type(self.broad_revision) is int)
        self.broad_switch.handler_block(self.broad_handler)
        self.broad_switch.set_active(bool(message.get('broad')) and not active)
        self.broad_switch.handler_unblock(self.broad_handler)
        self.broad_switch.set_sensitive(type(self.broad_revision) is int and not active)

    def change_broad(self, row, *_):
        self.send('broad', dict(enabled=row.get_active(), revision=self.broad_revision))

    def reminder_settings(self, page):
        section = group(page, 'Reminder timing',
            'Delays count active minutes. Quiet hours silence automatic questions and reminders '
            'in local time. You can still open Doodle. Quick test uses 15 seconds and respects quiet hours.')
        values = [f'{minutes} min' for minutes in timing.DELAYS]
        self.return_delay = combo('Minimum time away before a return reminder', values)
        self.checkin_delay = combo('Check in after separate activity', values)
        self.quiet_switch = Adw.SwitchRow(title='Quiet hours', subtitle='An end before the start means overnight.')
        self.quiet_start = Adw.EntryRow(title='Start · HH:MM')
        self.quiet_end = Adw.EntryRow(title='End · HH:MM')
        self.timing_status = Adw.ActionRow(title='Saved on this device', use_markup=False)
        for row in (self.return_delay, self.checkin_delay, self.quiet_switch,
                    self.quiet_start, self.quiet_end, self.timing_status):
            section.add(row)
        actions(section, [('Save timing', self.save_reminder_timing),
                          ('Reset timing only', self.reset_reminder_timing)])
        self.permissions.connect('changed::' + timing.KEY, self.load_reminder_timing)
        self.load_reminder_timing()
        if self.connected:
            self.mute_revision = None
            self.work_mute = Adw.ActionRow(title='Current work · session only', use_markup=False)
            self.allow_work = Gtk.Button(label='Unmute', valign=Gtk.Align.CENTER, sensitive=False)
            self.allow_work.connect('clicked', lambda *_: self.send('unmute-work',
                dict(revision=self.mute_revision)) if self.mute_revision else None)
            self.work_mute.add_suffix(self.allow_work)
            section.add(self.work_mute)
            self.show_work_mute({})

    def show_work_mute(self, stats):
        self.mute_revision = stats.get('muteRevision')
        scope = stats.get('workMute')
        text = 'No active work mute reported. Use Refresh counts to check.'
        if scope in ('mark','goal') and self.mute_revision:
            text = f'Return and away reminders muted for this {scope} until it changes or the session ends.'
        self.work_mute.set_subtitle(text)
        self.allow_work.set_sensitive(bool(self.mute_revision))

    def load_reminder_timing(self, *_):
        saved = timing.read_preferences(self.permissions)
        p = saved or timing.DEFAULT
        self.return_delay.set_selected(timing.DELAYS.index(p.return_minutes))
        self.checkin_delay.set_selected(timing.DELAYS.index(p.away_minutes))
        self.quiet_switch.set_active(p.quiet)
        start, end = map(timing.format_time, (p.start, p.end))
        self.quiet_start.set_text(start)
        self.quiet_end.set_text(end)
        quiet = f'{start}–{end} local time' if p.quiet else 'Off'
        self.timing_status.set_subtitle(
            f'Return {p.return_minutes} min · Away {p.away_minutes} min · Quiet hours {quiet}'
            if saved else 'Saved timing is invalid. Automatic prompts are paused. Reset or save new times.')

    def save_reminder_timing(self):
        try:
            p = timing.Preferences(timing.DELAYS[self.return_delay.get_selected()],
                timing.DELAYS[self.checkin_delay.get_selected()], self.quiet_switch.get_active(),
                timing.parse_time(self.quiet_start.get_text()), timing.parse_time(self.quiet_end.get_text()))
        except ValueError as error:
            self.timing_status.set_subtitle(str(error) + ' Changes were not saved.')
            return
        if timing.apply_preferences(self.permissions, p):
            self.load_reminder_timing()
        else:
            self.timing_status.set_subtitle('Save failed. Check whether this setting is writable.')

    def reset_reminder_timing(self):
        if timing.reset_preferences(self.permissions):
            self.load_reminder_timing()
        else:
            self.timing_status.set_subtitle('Reset failed. Check whether this setting is writable.')

    def display_returns(self, stats):
        if hasattr(self, 'work_mute'):
            self.show_work_mute(stats)
        mode = self.permissions.get_string('return-assistance')
        muted = self.permissions.get_boolean('mute-suggestions')
        quick = bool(stats.get('quick') and mode != 'off')
        reason = stats.get('reason','no_anchor')
        if mode == 'off':
            reason = 'off'
        elif muted:
            reason = 'muted'
        messages = {
            'window_ready':'Window ready. Mark this window. The exact tab cannot be verified.',
            'work_muted':'Reminders muted for this work. See Reminder timing to unmute.',
            'quiet_ended':'Quiet hours ended. Start a fresh departure from marked work.',
            'quiet_hours':'Quiet hours are active. Automatic prompts are paused.',
            'invalid_timing':'Reset or save valid reminder timing to enable automatic prompts.',
            'timing_changed':'Timing updated. Start a fresh departure from marked work.',
            'off':'Off. Select Test quietly for counts or Show a quiet reminder for a dot.',
            'muted':'Mute proactive questions is on. No reminder will appear.',
            'paused':'Start observation with titles first.',
            'titles_required':'Start observation with titles first.',
            'no_anchor':'Wait for a verified tab, then mark it as work.',
            'mark_again':'Return to the tab and mark it once the selection is verified.',
            'at_anchor':'Marked or linked tab confirmed. Switch to another approved task.',
            'note_saved':'Note saved. Switch to another approved task.',
            'away':'Counting active time in another permitted item.',
            'returning':'Back on the same tab. Keep it focused and leave menus closed.',
            'too_short':'Returned too early. Start a new absence.',
            'would_show':'Passed in Test quietly. Select Show a quiet reminder to see the dot.',
            'shown':'Dot displayed. Click it or choose Review return reminder.',
            'reviewed':'You opened local Review.',
            'later':'Snoozed. A fresh departure and return are required.',
            'dismiss':'Dismissed for this return.',
            'snoozed':'This marker is snoozed.',
            'related':'Linked work continues the same task. Away time cleared.',
            'session_limit':'Three prompts reached in this session.',
            'cooldown':'A recent prompt or reservation blocked this return.',
            'gap':'Private, excluded or unidentified window. Mark again in an approved app.',
            'idle':'Idle detection interrupted the run. Mark again.',
            'overview':'The overview interrupted the run. Mark again.',
            'no_monitor':'Idle information unavailable. Use manual recall.',
            'no_indicator':'Sharing status unavailable. Use manual recall.',
            'no_focus':'No verified foreground window.',
            'pending':'Waiting for the selected tab.',
            'app_only':'App name alone cannot identify a tab.',
            'masked':'A filtered title cannot identify a tab.',
            'permission':'Selected-label access is required in a permitted native app.',
            'inaccessible':'Accessibility lookup failed. Try a supported native editor.',
            'no_selection':'No unique selection found. Try a single tab group.',
            'no_tab_id':'Selected tab has no stable identifier. Use Where was I?',
            'weak_identity':'No stable tab identifier. Use Where was I?',
            'document_only':'A document or file label alone cannot identify a tab.',
            'focus_changed':'Focus changed before the reminder completed.',
            'selection_changed':'Selection changed or could not be verified.',
            'anchor_changed':'The marked or linked item changed. Mark again.',
            'content_changed':'The tab label or title changed. Verify it and mark again.',
            'correction':'A correction cleared the previous match.',
            'fullscreen':'Fullscreen prevented display.',
            'hidden':'Show Doodle and enable speech bubbles.',
            'sharing':'Sharing or recording prevented display.',
            'dnd':'Do Not Disturb or busy notifications prevented display.',
            'menu':'A menu was open during the check.',
            'busy':'Doodle was busy. Close other conversations before returning.',
            'review_busy':'Another review is pending.',
            'storage_busy':'History is changing or unavailable.',
            'cue_expired':'The reminder expired without an action.',
            'expired':'The response arrived too late.',
            'goal_expired':'Goal or note expired or near expiry.',
            'closed':'Reminder closed.',
            'clock_changed':'Timing changed. Mark again.',
            'check_failed':'Unable to confirm safe display.',
            'unavailable':'Check the service and extension versions, then refresh.',
        }
        self.resume_stats.set_title('Quick test · this session' if quick else 'Return diagnostics')
        lines = [messages.get(reason,'Context changed. Verify the selected tab and mark again.')]
        if mode != 'off' and stats.get('mode') == mode:
            identity = stats.get('identity')
            if identity and identity != 'no_focus':
                detail = 'Verified tab' if identity == 'verified' else messages.get(identity,'Unverified')
                lines.append(('Current item · ' if stats.get('active') else 'Last item · ') + detail)
            lines.append('Anchor · ' + ('confirmed' if stats.get('anchor') else 'none'))
            lines.append('Away %.1f / %d s · Stable %.1f / %d s' % (
                stats['awayMs']/1000, stats['awayTarget']//1000,
                stats['stableMs']/1000, stats['stableTarget']//1000))
            counts = {'unsafe':'safety checks failed'}
            lines.append(' · '.join(f'{counts.get(k, k.replace("_"," "))} {stats.get(k,0)}'
                         for k in ('eligible','would_show','shown','blocked','reviewed','unsupported',
                                   'unsafe','ignored','dismiss','later')))
        away = stats.get('away')
        if away:
            if mode == 'off':
                lines = ['Return reminders off']
            if muted:
                lines.append('Muted · automatic reminders are off.')
            lines.append('Away check-in · %s · %s · %s' % (
                away['identity'],away['relationship'],away['reason'].replace('_',' ')))
            lines.append('Eligible %.1f / %d s' % (away['eligibleMs']/1000,away['threshold']//1000))
            if away.get('lastAttempt'):
                lines.append('Last attempt · ' + away['lastAttempt'].replace('_',' '))
            lines.append(' · '.join(k.replace('_',' ')+' '+str(v) for k,v in away['counts'].items()))
        if stats.get('quiet') in ('quiet_hours', 'invalid_timing'):
            lines = [messages[stats['quiet']]] + [line for line in lines if line != messages[stats['quiet']]]
        self.resume_stats.set_subtitle('\n'.join(lines))

    def desktop(self, schemas):
        page = self.appearance_page = Adw.PreferencesPage(title='Appearance', icon_name='preferences-desktop-symbolic')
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
        if grants.has_key('hybrid-minilm'):
            self.hybrid_options()
        page = self.reminders_page = Adw.PreferencesPage(title='Reminders',icon_name='alarm-symbolic')
        self.add(page)
        if grants.has_key('daily-check-in'):
            prompts = group(page, 'Reminders',
                'Choose Show a quiet reminder for a dot. Mark an approved window first. For an away check-in, also mark the next task as separate. Test quietly only counts opportunities.')
            for key, label in [('daily-check-in', 'Ask about goals at login'),
                               ('suggest-activities', 'Suggest groups during observation'),
                               ('mute-suggestions', 'Mute proactive questions')]:
                row = Adw.SwitchRow(title=label)
                self.permissions.bind(key, row, 'active', Gio.SettingsBindFlags.DEFAULT)
                prompts.add(row)
            if grants.has_key('return-assistance'):
                return_modes = ('off', 'evaluate', 'cue')
                self.return_choice = combo('Help me resume',
                    ['Off', 'Test quietly', 'Show a quiet reminder'])
                self.return_choice.set_subtitle('Test quietly counts returns without showing the dot.')
                self.return_choice.set_selected(return_modes.index(self.permissions.get_string('return-assistance')))
                self.return_choice.connect('notify::selected', lambda row, *_:
                    self.permissions.set_string('return-assistance', return_modes[row.get_selected()]))
                prompts.add(self.return_choice)
                if self.connected and grants.has_key('away-assistance'):
                    self.away_choice = combo('Check in while away',
                        ['Off','Test quietly','Show a quiet reminder'])
                    self.away_choice.set_visible(False)
                    self.away_choice.set_subtitle('Remember work, then choose Different task in the panel. '
                        'A break pauses reminders only. End it in the panel.')
                    def sync_away(settings, *_):
                        self.away_choice.set_selected(return_modes.index(settings.get_string('away-assistance')))
                    sync_away(self.permissions)
                    self.permissions.connect('changed::away-assistance', sync_away)
                    self.away_choice.connect('notify::selected', lambda row, *_:
                        self.permissions.set_string('away-assistance', return_modes[row.get_selected()]))
                    prompts.add(self.away_choice)
                self.resume_stats = Adw.ActionRow(use_markup=False)
                prompts.add(self.resume_stats)

                def reset_resume(settings, *_):
                    self.return_choice.set_selected(return_modes.index(settings.get_string('return-assistance')))
                    self.display_returns(dict(reason='paused' if not getattr(self,'session',None) else 'no_anchor'))

                for key in ('return-assistance','mute-suggestions'):
                    self.permissions.connect('changed::' + key, reset_resume)
                reset_resume(self.permissions)
                if self.connected:
                    self.diagnostics.add(Adw.ActionRow(title='Quick test', use_markup=False,
                        subtitle='Start observation with titles first. Start the test, then mark a verified tab. '
                                 'Watch the panel for 15 s away and 3 s back. Stop or pause to restore normal timing. '
                                 'Starting or stopping clears test progress, not saved work.'))
                    actions(self.diagnostics, [('Start / reset test', lambda: self.send('quick-start', {})),
                                      ('Refresh counts', lambda: self.send('reminder-stats', {})),
                                      ('Stop test', lambda: self.send('quick-stop', {}))])
            if grants.has_key(timing.KEY):
                self.reminder_settings(page)
        page = Adw.PreferencesPage(title='Memory', icon_name='view-list-symbolic')
        self.observation_page = page
        self.add(page)
        health = group(page, 'Observation health',
            'Counts cover this live session. Focus changes can be filtered or combined. '
            'Refresh after switching windows to see confirmed saves.')
        self.observation_status = Adw.ActionRow(title='Observation status', use_markup=False,
            subtitle='Waiting for the panel' if self.connected else 'Open Settings from the Doodle panel.')
        health.add(self.observation_status)
        if self.connected:
            self.observation_events = Adw.ActionRow(title='Focus listener', use_markup=False)
            self.observation_storage = Adw.ActionRow(title='History intervals', use_markup=False)
            self.diagnostics.add(self.observation_events)
            self.diagnostics.add(self.observation_storage)
            actions(self.diagnostics, [('Refresh health', lambda: self.send('observation-health', {}))])
            self.start_saved = group(page, 'Start with saved app access',
                'Uses the saved scope below. Titles can reveal documents. History settings apply immediately.')
            self.start_saved.set_visible(False)
            def start(mode):
                self.start_saved.set_visible(False)
                self.send('start-saved', dict(mode=mode, revision=self.start_revision))
            actions(self.start_saved, [('Start · app names', lambda: start('apps')),
                                       ('Start · include titles', lambda: start('titles'))])
        scope = group(page, 'Observation scope',
            'Ordinary sessions hide browser and terminal titles. Unknown apps leave gaps. '
            'Choose Ignore to hide app presence. All apps includes new verified apps. '
            'Reducing access removes affected saved history. Changes pause recall. Restart here or from the panel.')
        if self.connected:
            self.context_switch = Adw.SwitchRow(title='Context across apps', sensitive=False,
                subtitle='Start fresh with live titles from verified apps, including browsers and terminals. '
                         'Ask can search them and offer them for online review. Ignore and App only still apply. '
                         'Private windows can be missed. Off pauses and clears the session.')
            self.context_handler = self.context_switch.connect('notify::active', lambda row, _:
                self.send('context-all', dict(enabled=row.get_active(), revision=self.broad_revision)))
            scope.add(self.context_switch)
            self.broad_switch = Adw.SwitchRow(title='Broader observation · this session', sensitive=False,
                subtitle='Starts fresh and clears live visits and your marker. Includes browser and terminal titles. '
                         'Private windows may be indistinguishable and sensitive titles may appear. '
                         'Allows window reminders without tab IDs. Ignore and App only still apply. '
                         'Off pauses and clears live data.')
            self.broad_handler = self.broad_switch.connect('notify::active', self.change_broad)
            scope.add(self.broad_switch)
        self.temporary_scope = Adw.ActionRow(title='All apps this session',
            subtitle='Permitted titles are included. Exclusions still apply. Pause to return to your saved scope.',
            visible=False)
        scope.add(self.temporary_scope)
        self.scope = combo('Saved app scope', ['Approved only', 'All apps'])
        self.scope.set_selected(int(self.permissions.get_boolean('all-apps')))
        self.scope.connect('notify::selected', lambda row, _:
                           self.permissions.set_boolean('all-apps', bool(row.get_selected())))
        scope.add(self.scope)
        modes = ['off', 'apps', 'titles', 'context']
        self.startup = combo('At login', ['Stay paused', 'Start with app names', 'Start with titles', 'Context across apps'])
        self.startup.set_selected(modes.index(self.permissions.get_string('startup')))
        self.startup.connect('notify::selected', lambda row, _:
                             self.permissions.set_string('startup', modes[row.get_selected()]))
        scope.add(self.startup)
        scope.add(Adw.ActionRow(title='Title privacy', subtitle=
            'Titles may reveal private tabs or filenames. All apps allows titles in title mode unless '
            'restricted below. Selected labels always require an explicit grant.'))
        self.access = group(page, 'Open apps and saved access',
            'The list updates during observation. Changes are saved immediately. '
            'Default follows the scope. Ignore always blocks the app. '
            'To add just a title, focus its tab and use Observation &amp; app access in the panel.')
        if self.connected:
            actions(self.access, [('Refresh open apps', lambda: self.send('list-apps', {}))])
            self.connect('notify::visible-page', lambda *_:
                         self.send('app-page', dict(visible=self.get_visible_page() == page)))
        else:
            self.access.add(Adw.ActionRow(title='Open Settings from the panel to list running apps.'))
        self.app_rows = {}
        self.show_apps({})
        if grants.has_key('folders'):
            self.folder_controls(page)
            self.media_controls(page)
        if grants.has_key('history'):
            self.history_page()

    def display_health(self, h):
        if not self.connected:
            return
        def age(key):
            seconds = h.get(key)
            return f'{seconds} s ago' if type(seconds) is int else 'none this session'
        self.start_revision = h.get('startRevision')
        self.start_saved.set_visible(type(self.start_revision) is int and not h.get('running'))
        running = h.get('running')
        hint = h.get('hint', '')
        if not running:
            hint += '\nStart here after changing permissions, or use Observation & app access in the panel.'
        self.observation_status.set_subtitle(h.get('state', 'Unavailable')+' · '+hint)
        self.observation_events.set_title('Focus listener · '+('Connected' if h.get('connected') else 'Disconnected'))
        self.observation_events.set_subtitle(
            f"Focus changes {h.get('focus',0)} · stable samples {h.get('stable',0)} · approved {h.get('approved',0)}\n"
            f"Dispatched {h.get('dispatched',0)} · acknowledged {h.get('acknowledged',0)} · "
            f"service received {h.get('received','—')}\n"
            f"Filtered by Shell {h.get('filtered',0)} · rejected by service "
            f"{h.get('received',0)-h.get('accepted',0) if 'received' in h else '—'} · "
            f"reconnections {h.get('recovered',0)}\nLast successful observation · {age('lastObserved')}")
        storage = h.get('storage') or ('Waiting for a session' if h.get('historyEnabled') else 'History off')
        details = h.get('detail','')
        if h.get('historyEnabled') and not h.get('saveTitles'):
            details += '\nSaving titles is off.'
        self.observation_storage.set_subtitle(
            f"{storage} · started {h.get('started',0)} · committed {h.get('committed',0)}\n"
            f"Last commit · {age('lastCommit')}\n{details}".strip())

    def media_controls(self, page):
        section = group(page, 'Playback context',
            'Approve a running MPRIS player and explicitly allow its app. Start in title mode. '
            'Playback is separate from attention. Refresh evidence in Session to see the state.')
        self.players = combo('Running players', [])
        self.approved = combo('Allowed players', self.permissions.get_strv('media-players'))
        for widget in (self.players, self.approved):
            widget.set_use_markup(False)
            section.add(widget)
        titles = Adw.SwitchRow(title='Include playing title', subtitle='Also requires app title access.')
        self.permissions.bind('media-titles', titles, 'active', Gio.SettingsBindFlags.DEFAULT)
        section.add(titles)

        def refresh():
            def ready(bus, result):
                try:
                    names = bus.call_finish(result).unpack()[0]
                    self.players.set_model(Gtk.StringList.new(sorted(n for n in names
                        if n.startswith('org.mpris.MediaPlayer2.'))[:128]))
                except GLib.Error:
                    self.message('Player list unavailable.')
            def connected(_, result):
                try:
                    bus = Gio.bus_get_finish(result)
                    bus.call('org.freedesktop.DBus', '/org/freedesktop/DBus',
                        'org.freedesktop.DBus', 'ListNames', None, GLib.VariantType.new('(as)'),
                        Gio.DBusCallFlags.NONE, 1500, None, ready)
                except GLib.Error:
                    self.message('Session bus unavailable.')
            Gio.bus_get(Gio.BusType.SESSION, None, connected)

        def change(add):
            choice = (self.players if add else self.approved).get_selected_item()
            if not choice:
                return
            names = set(self.permissions.get_strv('media-players'))
            if add:
                names.add(choice.get_string())
            else:
                names.discard(choice.get_string())
            if len(names) <= 8:
                self.permissions.set_strv('media-players', sorted(names))
                self.approved.set_model(Gtk.StringList.new(sorted(names)))
        actions(section, [('Refresh players', refresh), ('Allow', lambda: change(True)),
                          ('Revoke', lambda: change(False))])

    def folder_controls(self, page):
        section = group(page, 'Folder changes',
            'Only direct children of selected folders in title mode. Filenames stay in memory. '
            'Hidden paths, symlinks, home and filesystem root are excluded. Changes pause observation.')
        self.folders = combo('Approved directories', self.permissions.get_strv('folders'))
        self.folders.set_use_markup(False)
        section.add(self.folders)
        patterns = Adw.EntryRow(title='Exclude names or glob patterns, separated by commas')
        patterns.set_text(', '.join(self.permissions.get_strv('folder-excludes')))
        section.add(patterns)

        def save(paths):
            self.permissions.set_strv('folders', paths)
            self.folders.set_model(Gtk.StringList.new(paths))

        def add():
            dialog = Gtk.FileDialog(title='Allow filename changes in one folder')
            def selected(source, result):
                try:
                    path = source.select_folder_finish(result).get_path()
                    paths = self.permissions.get_strv('folders')
                    if (not path or path in paths or len(paths) >= 12 or
                            Path(path) in (Path.home(), Path('/')) or Path(path).resolve() != Path(path)
                            or any(p.startswith('.') for p in Path(path).parts)):
                        self.message('Choose a visible local subfolder. Limit 12.')
                        return
                    save(paths + [path])
                except (GLib.Error, OSError, RuntimeError):
                    return
            dialog.select_folder(self, None, selected)

        def remove():
            paths = self.permissions.get_strv('folders')
            if self.folders.get_selected() < len(paths):
                paths.pop(self.folders.get_selected())
                save(paths)
        actions(section, [('Add folder', add), ('Revoke', remove),
            ('Save exclusions', lambda: self.permissions.set_strv('folder-excludes',
                [p.strip() for p in patterns.get_text().split(',') if p.strip()]))])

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
                           ('history-notes', 'Save confirmed activities, marked goals and next steps')]:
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
        def summarize_day():
            day = self.days[self.date_picker.get_selected()]
            self.set_visible_page(self.live_page)
            self.send('hybrid', dict(action='summary',question='Summarize my activities',first=day,last=day))
        actions(days, [('Summarize selected day', summarize_day)])
        self.more = Gtk.Button(label='Older entries')
        self.more.connect('clicked', lambda *_: self.fetch_day(older=True))
        days.add(self.more)
        delete = group(page, 'Delete saved activity',
                       'Deletion pauses observation and clears live recall. Erase all now or leave history off to let it expire.')
        self.app_choice = combo('App on this day or in saved access · deletes all dates', [])
        self.app_choice.set_use_markup(False)
        delete.add(self.app_choice)
        self.quarantine_button = Gtk.Button(label='Clear legacy pending deletion', visible=False)
        self.quarantine_button.connect('clicked', lambda *_: self.send('history', {'op': 'clear-quarantine'}))
        delete.add(self.quarantine_button)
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
        if getattr(self, 'erase_ticket', None):
            self.erase_ticket = None
            self.send('history', {'op': 'cancel-forget'})
        self.erase_pending = False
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
        self.erase_ticket = None
        self.erase_pending = True
        self.send('history', dict(op='prepare-forget', scope={key: value}))

    def open_erase_dialog(self, prepared):
        if not getattr(self, 'erase_pending', False):
            if prepared.get('ticket'):
                self.send('history', {'op': 'cancel-forget'})
            return
        self.erase_pending = False
        ticket = prepared.get('ticket')
        if not ticket:
            self.archive_status.set_subtitle(prepared.get('status') or 'Nothing to delete')
            return
        self.erase_ticket = ticket
        key = prepared.get('key')
        label = prepared.get('label') or 'the selected saved activity'
        if key == 'everything':
            heading = 'Delete all saved activity?'
            body = ('This deletes all saved visits and associated saved goals and notes. '
                    'Doodle will pause. You can’t undo this. Forensic erasure is not guaranteed.')
        elif key == 'day':
            heading = f'Delete saved activity for {label}?'
            body = (f'This deletes saved visits on {label}. Associated notes on those visits are removed. '
                    'Doodle will pause. You can’t undo this. Forensic erasure is not guaranteed.')
        elif key == 'app_id':
            heading = f'Delete saved activity for {label}?'
            body = (f'This deletes saved visits for {label} across all saved dates. '
                    'Doodle will pause. You can’t undo this. Forensic erasure is not guaranteed.')
        else:
            heading = 'Delete saved session?'
            body = ('This deletes saved visits from the current capture session. '
                    'Doodle will pause. You can’t undo this. Forensic erasure is not guaranteed.')
        dialog = Adw.MessageDialog(transient_for=self, heading=heading, body=body)
        dialog.add_response('cancel', 'Cancel')
        dialog.add_response('erase', 'Delete saved activity')
        dialog.set_response_appearance('erase', Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response('cancel')
        dialog.set_close_response('cancel')
        def answer(_, response):
            current = self.erase_ticket
            self.erase_ticket = None
            if response == 'erase' and current == ticket and time.time() < prepared.get('expires', 0):
                self.reset_archive()
                self.send('history', dict(op='confirm-forget', ticket=ticket))
            else:
                self.send('history', {'op': 'cancel-forget'})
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

        if 'erasePrepare' in result:
            self.open_erase_dialog(result['erasePrepare'])
            return
        if not self.search_scope and 'rows' in result:
            return
        self.clear_review()
        if not any(k in result for k in ('resume','rows','context')):
            self.reset_archive()
        if hasattr(self, 'quarantine_button'):
            qflag = result.get('quarantined')
            self.quarantine_button.set_visible(
                bool(qflag) if isinstance(qflag, bool)
                else 'needs review' in (result.get('status') or '').casefold())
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
            # Older sensitive rows remain hidden even in the deletion picker.
            # Offer existing preferences without enumerating blocked records.
            self.app_ids.extend(sorted(self.permissions.get_value('permissions').unpack().keys() - set(self.app_ids)))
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
        entries = self.permissions.get_value('permissions').unpack()
        for identity in self.app_rows.keys() - entries.keys() - apps.keys():
            self.access.remove(self.app_rows.pop(identity))
        levels = [None, 'ignore', 'apps', 'titles', 'labels']

        def change(row, _, identity):
            current = self.permissions.get_value('permissions').unpack()
            level = levels[row.get_selected()]
            if current.get(identity) == level:
                return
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
            # Keep existing rows and their keyboard focus when other windows open.
            if identity in self.app_rows:
                row = self.app_rows[identity]
                row.set_title(apps.get(identity, identity))
                row.set_subtitle(identity if identity in apps else 'Saved · currently closed')
                row.set_selected(levels.index(level))
                continue
            row = combo('', ['Default', 'Ignore', 'App only', 'Titles', 'Titles and selected labels'])
            row.set_use_markup(False)
            row.set_title(apps.get(identity, identity))
            row.set_subtitle(identity if identity in apps else 'Saved · currently closed')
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
