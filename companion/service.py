"""One per-user D-Bus endpoint. Only the current GNOME Shell owner may use it."""
import json
import signal
from .history import Archive
from .hybrid import Hybrid
from gi.repository import Gio, GLib
from .core import Recall
from . import configuration
from .events import require
from .timeline import Timeline
from .worker import Worker
from .summaries import Summaries
from .sources import Sources

NAME = "local.wherewasi.Companion"
PATH = "/local/wherewasi/Companion"
IFACE = NAME + "1"
V2 = NAME + "2"
SHELL = "org.gnome.Shell"
XML = f"""
<node><interface name="{IFACE}">
  <method name="Step">
    <arg name="action" type="s" direction="in"/>
    <arg name="app" type="s" direction="in"/>
    <arg name="title" type="s" direction="in"/>
    <arg name="monitor" type="i" direction="in"/>
    <arg name="workspace" type="i" direction="in"/>
    <arg name="view" type="s" direction="out"/>
  </method>
</interface>
<interface name="{V2}">
  <method name="History">
    <arg name="request" type="s" direction="in"/>
    <arg name="result" type="s" direction="out"/>
  </method>
  <method name="Dispatch">
    <arg name="request" type="s" direction="in"/>
    <arg name="view" type="s" direction="out"/>
  </method>
  <signal name="Ready"><arg name="key" type="s"/></signal>
</interface></node>
"""


class Service:
    challenge = None
    preference_timer = 0

    def __init__(self, bus, *, history_root=None):
        from .adapters import registered
        self.registry = registered
        self.context_registry = lambda app, name: registered(app, name, context=True)
        self.bus = bus
        self.core = Recall()
        self.owner = None
        self.info = Gio.DBusNodeInfo.new_for_xml(XML)
        self.registration = bus.register_object(PATH, self.info.interfaces[0],
                                                self.request, None, None)
        self.registration2 = bus.register_object(PATH, self.info.interfaces[1],
                                                 self.request, None, None)
        self.reset()
        self.archive = Archive(self, history_root=history_root)
        self.hybrid = Hybrid(self)
        self.sources = Sources(self.archive.settings, bus)
        self.monitor = None
        self.watcher = Gio.bus_watch_name_on_connection(
            bus, SHELL, Gio.BusNameWatcherFlags.NONE,
            self.appeared, self.vanished)

    def watch_preferences(self):
        # The config directory may have been created after service startup.
        self.stop_monitor()
        if not self.summaries.ticket:
            return
        try:
            path = configuration.path()
            if path.parent.is_dir():
                self.monitor = Gio.File.new_for_path(str(path.parent)).monitor_directory(
                    Gio.FileMonitorFlags.NONE, None)
                self.monitor.connect('changed', self.settings_changed)
        except (ValueError, OSError, GLib.Error):
            self.monitor = None
        if not getattr(self, 'monitor', None):
            # A full inotify quota must not leave a review for an old profile on screen.
            # Only fall back while there is a ticket. Confirm still rechecks synchronously.
            self.preference_timer = GLib.timeout_add(1000, self.poll_preferences)

    def poll_preferences(self):
        if self.summaries.ticket:
            self.settings_changed()
        if self.summaries.ticket:
            return GLib.SOURCE_CONTINUE
        self.preference_timer = 0
        return GLib.SOURCE_REMOVE

    def stop_monitor(self):
        if self.preference_timer:
            GLib.source_remove(self.preference_timer)
            self.preference_timer = 0
        if getattr(self, 'monitor', None):
            self.monitor.cancel()
            self.monitor = None

    def settings_changed(self, *_):
        if self.summaries.changed():
            self.stop_monitor()
            self.summaries.clear()
            if self.owner and self.timeline.session:
                self.notify([self.timeline.session, self.timeline.generation, 'model', 'changed'])

    def reset(self):
        if hasattr(self, 'hybrid'):
            self.hybrid.cancel()
        if hasattr(self, 'sources'):
            self.sources.stop()
        if hasattr(self, 'archive'):
            self.archive.reset_returns()
            self.archive.stop()
            self.archive.clear_activities()
        self.stop_monitor()
        if hasattr(self, 'access'):
            self.access.cancel()
            self.summaries.clear()
        self.summaries = Summaries()
        self.access = Worker()
        self.pending = None
        self.timeline = Timeline()
        self.core.reset()

    def appeared(self, bus, name, owner):
        self.reset()
        self.owner = owner

    def vanished(self, bus, name):
        self.reset()
        self.owner = None

    def notify(self, key):
        self.bus.emit_signal(self.owner, PATH, V2, 'Ready',
                             GLib.Variant('(s)', (json.dumps(key),)))

    def observe(self):
        timeline = self.timeline
        scope = timeline.key()[:3]

        def ready(result):
            key = timeline.key()
            if timeline is self.timeline and key and key[:3] == scope:
                # Coalesce bursts for the same event behind one acknowledgement.
                signal = not self.pending or self.pending[0] != key
                self.pending = (key, result)
                if signal:
                    self.notify(key)

        try:
            self.access.start('companion.accessibility', timeline.lookup, ready, 750, watch=True)
        except Exception:
            self.access.cancel()
            ready({'status': 'inaccessible'})

    def extra(self, op, data):
        if op == 'enrich' and self.pending:
            key, result = self.pending
            require(data == {'event_id': key[-1]} and key == self.timeline.key())
            self.pending = None
            if (hasattr(self,'archive') and self.archive.away.key == key
                    and (self.timeline.current.get('tab_ref') != result.get('ref') or
                         self.timeline.current.get('tab_label') != result.get('label'))):
                self.archive.away.reset('selection_changed')
                self.archive.choice = None
                if self.archive.away_token:
                    self.archive.release_candidate()
            if (hasattr(self,'archive') and self.archive.returns.anchor == key[-1] and
                    self.timeline.current.get('tab_ref') == result.get('ref') and
                    self.timeline.current.get('tab_label') != result.get('label')):
                self.archive.cancel_return('selection_changed')
            if (not self.timeline.enrich(key, result) and hasattr(self, 'archive')
                    and not self.timeline.broad):
                self.archive.cancel_return('inaccessible' if result.get('status') == 'inaccessible'
                                           else 'no_selection')
            return True
        return self.summaries.handle(op, data, self.timeline, self.notify)

    def dispatch(self, request):
        try:
            return self._dispatch(request)
        except Exception:
            if hasattr(self, 'archive'):
                self.archive.cancel_return()
            raise

    def _dispatch(self, request):
        registry = getattr(self, 'registry', None)
        observing = isinstance(request, dict) and request.get('op') == 'focus'
        if registry and isinstance(request, dict):
            if request.get('op') == 'start':
                for match in request.get('matches') or ():
                    require(isinstance(match,dict) and registry(match.get('app_id')) == 'titles')
            elif request.get('op') == 'focus':
                app = request.get('app_id')
                anonymous = (self.timeline.mode == 'apps' and isinstance(app,str)
                             and app.startswith('window-') and request.get('app') == 'Unregistered window')
                if not anonymous:
                    cap = registry(app, request.get('app'))
                    if self.timeline.context_all and request.get('category') == 'Other' and 'pid' not in request:
                        # A registered desktop entry is required even for uncategorized apps.
                        cap = self.context_registry(app, request.get('app'))
                    temporary = (self.timeline.broad and cap == 'apps' and
                                 request.get('category') in ('WebBrowser', 'TerminalEmulator')
                                 and 'pid' not in request)
                    if cap == 'ignore' or (cap != 'titles' and not temporary and
                                           (request.get('title') or 'pid' in request)):
                        request = {k: v for k,v in request.items() if k in ('version','session','generation','seq')}
                        request['op'] = 'gap'
        try:
            view = self.timeline.dispatch(request, self.extra)
        except (KeyError, TypeError, ValueError):
            if isinstance(request,dict) and request.get('op') == 'focus':
                self.timeline.close()
                self.timeline.gap = True
                self.pending = None
                self.access.cancel()
                self.summaries.clear()
                if hasattr(self, 'hybrid'):
                    self.hybrid.cancel()
                if hasattr(self, 'archive'):
                    self.archive.change('gap')
            raise
        op = request['op']
        if hasattr(self, 'hybrid') and op != 'recall':
            if op in ('invalidate', 'focus', 'enrich'):
                self.hybrid.focus_changed()
            else:
                self.hybrid.cancel(keep_notes=op in ('mark', 'unmark', 'correct', 'notes', 'gap'))
        if hasattr(self, 'archive'):
            self.archive.change(op)
            self.archive.accept_return(op, view)
            if observing:
                self.archive.observed(op == 'focus' and view['active'])
        if op in ('off', 'start', 'invalidate', 'gap'):
            self.access.cancel()
            self.pending = None
            self.core.reset()
        if op in ('off', 'start', 'invalidate', 'focus', 'gap', 'correct', 'notes', 'mark', 'unmark', 'enrich'):
            self.summaries.clear()
        if hasattr(self, 'sources'):
            if op == 'start':
                self.sources.start(view['mode'], self.timeline.policy)
            elif op == 'off':
                self.sources.stop()
            if self.sources.active and op in ('invalidate', 'gap', 'focus'):
                self.sources.media_boundary(resume=op == 'focus' and view['active'])
            if self.sources.active:
                view['signals'] = list(self.sources.events.values())
            if self.sources.unavailable:
                view['folder_warning'] = True
        if op == 'preview':
            self.watch_preferences()
        elif not self.summaries.ticket:
            self.stop_monitor()
        if op in ('preview', 'recall'):
            self.settings_changed()
        view['build'] = '6.7.6'
        view['model'] = self.summaries.state.copy()
        if op == 'focus' and self.timeline.lookup:
            self.observe()
        return view

    def request(self, bus, sender, path, iface, method, params, invocation):
        if not self.owner or sender != self.owner:
            invocation.return_dbus_error(IFACE + ".Denied", "Expected the GNOME Shell owner")
            return
        try:
            if self.challenge:
                require(iface == V2 and method == 'History')
            if iface == V2 and method == 'History':
                size = params.get_size()
                require(size <= 230000)
                data = json.loads(params.unpack()[0])
                require(type(data) is dict)
                if size > 4096:
                    require(data.get('op') == 'hybrid' and data.get('action') == 'screen'
                            and type(data.get('image')) is str and size - len(data['image']) <= 4096)
                json.dumps(data, ensure_ascii=False).encode('utf8')
                def respond(value):
                    invocation.return_value(GLib.Variant('(s)', (json.dumps(value, ensure_ascii=False),)))
                if self.challenge:
                    require(data.get('op') == 'pulse' and data.pop('challenge', None) == self.challenge)
                    self.archive.got_confirmation = False
                self.archive.request(data, respond)
                if self.challenge:
                    self.finish_stop(self.archive.got_confirmation)
                return
            if iface == V2 and method == 'Dispatch':
                require(params.get_type_string() == '(s)' and params.get_size() <= 32768)
                request = json.loads(params.unpack()[0])
                # Reject unpaired escaped surrogates before they can enter a session.
                json.dumps(request, ensure_ascii=False).encode('utf8')
                view = self.dispatch(request)
            else:
                require(iface == IFACE and method == 'Step' and
                        params.get_type_string() == '(sssii)' and params.get_size() <= 2048)
                args = params.unpack()
                if args[0] == 'off':
                    self.reset()
                require(not self.timeline.session)
                view = self.core.step(*args)
            payload = json.dumps(view, ensure_ascii=False)
            payload.encode('utf8', 'strict')
            invocation.return_value(GLib.Variant("(s)", (payload,)))
        except (KeyError, TypeError, ValueError, RecursionError):
            invocation.return_dbus_error(IFACE + ".Invalid", "Invalid event")


def main():
    loop = GLib.MainLoop()
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    service = Service(bus)
    def finish_stop(confirmed=False):
        if not service.archive.closing:
            service.archive.shutdown(loop.quit, confirmed=confirmed)
            service.owner = None
        return False

    def stop(*_):
        if service.challenge or service.archive.closing:
            return False
        service.hybrid.cancel()
        service.sources.stop()
        service.access.cancel()
        service.stop_monitor()
        service.summaries.clear()
        service.archive.cancel_preview()
        GLib.timeout_add(3800, loop.quit)
        if service.archive.probe() and not bus.is_closed():
            # Accept only a fresh verification by the current Shell within the stop budget.
            service.archive.timer.cancel()
            service.challenge = GLib.uuid_string_random()
            GLib.timeout_add(350, finish_stop)
            try:
                service.notify([service.timeline.session, service.timeline.generation, 'shutdown', service.challenge])
                return False
            except GLib.Error:
                pass
        return finish_stop()

    service.finish_stop = finish_stop

    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, stop)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, stop)
    handle = Gio.bus_own_name_on_connection(
        bus, NAME, Gio.BusNameOwnerFlags.DO_NOT_QUEUE, None, stop)
    try:
        loop.run()
    finally:
        Gio.bus_unown_name(handle)
        Gio.bus_unwatch_name(service.watcher)
        service.reset()
        bus.unregister_object(service.registration2)
        bus.unregister_object(service.registration)
    # Explicit systemd stops suppress Restart=on-failure.
    raise SystemExit(1)


if __name__ == "__main__":
    main()
