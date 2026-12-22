"""Session-only auxiliary observations. No directory enumeration or content access."""
from collections import OrderedDict
from fnmatch import fnmatchcase
from pathlib import Path
import stat

from gi.repository import Gio, GLib
from .adapters import filtered
from .core import local_time
from .events import token


class Sources:
    keys = ('folders', 'folder-excludes', 'media-players', 'media-titles', 'permissions', 'all-apps')

    def __init__(self, settings, bus):
        self.settings, self.bus = settings, bus
        self.events = OrderedDict()
        self.monitors = []
        self.unavailable = 0
        self.players = []
        self.generation = 0
        self.active = False
        if settings:
            for key in self.keys:
                settings.connect('changed::' + key, lambda *_: self.stop())

    def stop(self):
        self.generation += 1
        self.active = False
        for monitor in self.monitors:
            monitor.cancel()
        self.monitors.clear()
        self.unavailable = 0
        for player in self.players:
            player.stop()
        self.players.clear()
        self.events.clear()

    def start(self, mode, policy=None):
        self.stop()
        if not self.settings or mode != 'titles':
            return
        self.active = True
        for name in self.settings.get_strv('media-players')[:8]:
            if (name.startswith(PREFIX) and Gio.dbus_is_name(name) and filtered(name) == name
                    and name not in {p.name for p in self.players}):
                self.players.append(Playback(self, name, policy or {}, self.settings.get_boolean('media-titles')))
        self.exclude = self.settings.get_strv('folder-excludes')
        paths = self.settings.get_strv('folders')[:12]
        for path in paths:
            root = Path(path)
            try:
                if (not root.is_absolute() or root == Path('/') or root == Path.home()
                        or root.resolve(strict=True) != root or not root.is_dir()
                        or any(p.startswith('.') for p in root.parts)):
                    continue
                identity = root.stat()
                monitor = Gio.File.new_for_path(path).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
                monitor.set_rate_limit(500)
                monitor.connect('changed', self.changed, root, identity, self.generation)
                self.monitors.append(monitor)
            except (OSError, GLib.Error, RuntimeError):
                continue
        self.unavailable = len(paths) - len(self.monitors)

    def media_boundary(self, resume=False):
        # Invalidate outstanding property reads before another window can
        # inherit them. Never request metadata during an anonymous gap.
        for player in self.players:
            player.suspended = not resume
            if resume:
                if player.owner and player.subscription and not player.delay:
                    player.changed(None, player.owner)
            else:
                player.serial += 1
                self.events.pop(player.name, None)
                if player.delay:
                    GLib.source_remove(player.delay)
                    player.delay = 0

    def record(self, key, source, label, kind, previous=None):
        prior = self.events.pop(key, None) or previous
        now = local_time()
        self.events[key] = dict(version=1, event_id=prior['event_id'] if prior else token(),
            observed_at=prior['observed_at'] if prior else now, end_at=now, source=source,
            certainty='observed', object_kind=kind, approved_label=label, origin_app=None,
            opaque_object_ref=prior['opaque_object_ref'] if prior else token(),
            focus_state='background', permission_generation=self.generation, eligible=True, seconds=0)
        while len(self.events) > 30:
            self.events.popitem(last=False)

    def changed(self, monitor, file, other, change, root, identity, generation):
        if generation != self.generation or not self.active:
            return
        event = Gio.FileMonitorEvent
        try:
            current = root.stat()
            valid = (current.st_ino == identity.st_ino and current.st_dev == identity.st_dev
                     and root.resolve(strict=True) == root)
        except (OSError, RuntimeError):
            valid = False
        if not valid or change in (event.PRE_UNMOUNT, event.UNMOUNTED):
            self.stop()
            self.unavailable = 1
            return
        try:
            path = Path(file.get_path())
            if path.parent != root:
                return
            previous = None
            if change in (event.DELETED, event.MOVED_OUT, event.RENAMED, event.MOVED):
                previous = self.events.pop(path, None)
                if not other or change in (event.DELETED, event.MOVED_OUT):
                    return
                path = Path(other.get_path())
            elif change not in (event.CREATED, event.CHANGES_DONE_HINT, event.MOVED_IN):
                return
            name = path.name
            if (path.parent != root or name.startswith(('.', '~', '#')) or name.endswith(('~', '.tmp', '.swp'))
                    or any(fnmatchcase(name, pat) for pat in self.exclude)
                    or filtered(name) != name or not stat.S_ISREG(path.lstat().st_mode)):
                self.events.pop(path, None)
                return
            self.record(path, 'folder change', name, 'file', previous)
        except (OSError, RuntimeError, TypeError):
            self.events.pop(root / file.get_basename(), None)


PREFIX = 'org.mpris.MediaPlayer2.'
BASE = 'org.mpris.MediaPlayer2'
PLAYER = BASE + '.Player'
PROPERTIES = 'org.freedesktop.DBus.Properties'
PATH = '/org/mpris/MediaPlayer2'


class Playback:
    """An exact bus-name grant. Rebind to the unique owner after each restart."""
    def __init__(self, sources, name, policy, titles):
        self.source, self.name, self.policy, self.titles = sources, name, policy, titles
        self.bus = sources.bus
        self.serial = self.subscription = self.delay = 0
        self.owner = None
        self.binding = 0
        self.suspended = False
        self.watch = Gio.bus_watch_name_on_connection(self.bus, name, Gio.BusNameWatcherFlags.NONE,
                                                       self.appeared, self.disconnected)

    def disconnected(self, *_):
        self.binding += 1
        self.serial += 1
        self.source.events.pop(self.name, None)
        self.owner = None
        if self.subscription:
            self.bus.signal_unsubscribe(self.subscription)
            self.subscription = 0
        if self.delay:
            GLib.source_remove(self.delay)
            self.delay = 0

    def stop(self):
        self.disconnected()
        Gio.bus_unwatch_name(self.watch)
        self.watch = 0

    def get(self, interface, prop, receive):
        serial, binding = self.serial, self.binding
        def completed(bus, result):
            if (not self.owner or binding != self.binding or
                    (interface == PLAYER and (self.suspended or serial != self.serial))):
                return
            try:
                value = bus.call_finish(result).get_child_value(0).get_variant()
                receive(value)
            except (GLib.Error, TypeError, ValueError):
                self.source.events.pop(self.name, None)
        self.bus.call(self.owner, PATH, PROPERTIES, 'Get', GLib.Variant('(ss)', (interface, prop)),
                      GLib.VariantType.new('(v)'), Gio.DBusCallFlags.NO_AUTO_START, 1200, None, completed)

    def appeared(self, bus, name, owner):
        if not self.watch:
            return
        self.disconnected()
        self.owner = owner
        self.get(BASE, 'DesktopEntry', self.authorize)

    def authorize(self, value):
        if value.get_type_string() != 's':
            return
        app = value.unpack().removesuffix('.desktop') + '.desktop'
        if self.policy.get(app) not in ('apps', 'titles', 'labels'):
            return
        from .adapters import registered, WEB
        # Do not subscribe to browser property signals or request their metadata.
        if WEB.search(self.name) or registered(app) != 'titles':
            return
        self.details = self.titles and self.policy[app] in ('titles', 'labels')
        self.subscription = self.bus.signal_subscribe(self.owner, PROPERTIES, 'PropertiesChanged',
            PATH, PLAYER, Gio.DBusSignalFlags.NONE, self.changed)
        self.read()

    def changed(self, bus, sender, *_):
        if self.suspended or sender != self.owner or self.delay:
            return
        self.serial += 1
        self.delay = GLib.timeout_add(350, self.read)

    def read(self):
        self.delay = 0
        if not self.suspended:
            self.get(PLAYER, 'PlaybackStatus', self.status)
        return False

    def status(self, value):
        state = value.unpack() if value.get_type_string() == 's' else None
        if state not in ('Playing', 'Paused'):
            self.source.events.pop(self.name, None)
            return
        label = self.name[len(PREFIX):]
        self.source.record(self.name, 'Playback · ' + state, label, 'media')
        self.source.events[self.name].update(eligible=False, playback=state)
        if self.details and state == 'Playing':
            self.get(PLAYER, 'Metadata', self.title)

    def title(self, metadata):
        if not self.details or metadata.get_type_string() != 'a{sv}' or metadata.get_size() > 65536:
            return
        title = metadata.lookup_value('xesam:title', GLib.VariantType.new('s'))
        event = self.source.events.get(self.name)
        if title and event and event.get('playback') == 'Playing':
            text = title.unpack()
            if text and filtered(text) == text:
                event['approved_label'] = text
