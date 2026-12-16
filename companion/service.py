"""One per-user D-Bus endpoint. Only the current GNOME Shell owner may use it."""
import json
from gi.repository import Gio, GLib
from .core import Recall

NAME = "local.wherewasi.Companion"
PATH = "/local/wherewasi/Companion"
IFACE = NAME + "1"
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
</interface></node>
"""


class Service:
    def __init__(self, bus):
        self.core = Recall()
        self.owner = None
        self.info = Gio.DBusNodeInfo.new_for_xml(XML)
        self.registration = bus.register_object(PATH, self.info.interfaces[0],
                                                self.request, None, None)
        self.watcher = Gio.bus_watch_name_on_connection(
            bus, SHELL, Gio.BusNameWatcherFlags.NONE,
            self.appeared, self.vanished)

    def appeared(self, bus, name, owner):
        self.core.reset()
        self.owner = owner

    def vanished(self, bus, name):
        self.core.reset()
        self.owner = None

    def request(self, bus, sender, path, iface, method, params, invocation):
        if not self.owner or sender != self.owner:
            invocation.return_dbus_error(IFACE + ".Denied", "Expected the GNOME Shell owner")
            return
        try:
            if (method != "Step" or params.get_type_string() != "(sssii)"
                    or params.get_size() > 2048):
                raise ValueError
            view = self.core.step(*params.unpack())
            invocation.return_value(GLib.Variant("(s)", (json.dumps(view),)))
        except (TypeError, ValueError):
            invocation.return_dbus_error(IFACE + ".Invalid", "Invalid event")


def main():
    loop = GLib.MainLoop()
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    service = Service(bus)
    handle = Gio.bus_own_name_on_connection(
        bus, NAME, Gio.BusNameOwnerFlags.DO_NOT_QUEUE, None, lambda *_: loop.quit())
    try:
        loop.run()
    finally:
        Gio.bus_unown_name(handle)
        Gio.bus_unwatch_name(service.watcher)
        bus.unregister_object(service.registration)
    # Only loss of our bus name quits this loop. Let systemd see the failure.
    raise SystemExit(1)


if __name__ == "__main__":
    main()
