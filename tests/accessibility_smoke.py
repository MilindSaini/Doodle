"""Probe a real GTK tab strip with and without application-supplied IDs on a private bus."""
import os
from pathlib import Path
import subprocess
import sys
import time


def fixture(Gtk, GLib, identified):
    window = Gtk.Window(title='Notebook fixture')
    book = Gtk.Notebook()
    for index in range(2):
        book.append_page(Gtk.Label(label='Body'), Gtk.Label(label=f'Tab {index}'))
    window.add(book)
    window.show_all()
    if identified:
        for index in range(2):
            tab = book.get_accessible().ref_accessible_child(index)
            tab.set_accessible_id(f'fixture-tab-{index}')
    window.present()
    window.get_window().focus(0)
    GLib.timeout_add(8000, Gtk.main_quit)
    Gtk.main()


def check(Atspi, identified):
    from companion.accessibility import lookup
    child = subprocess.Popen([sys.executable, '-B', '-m', 'tests.accessibility_smoke', identified])
    try:
        deadline = time.monotonic() + 5
        root = Atspi.get_desktop(0)
        while time.monotonic() < deadline and child.poll() is None:
            time.sleep(.1)
            _, result = lookup(root, child.pid, 'Notebook fixture', 'window', api=Atspi)
            if result:
                assert result['label'] == 'Tab 0'
                assert bool(result['ref']) == (identified == 'ids')
                _, again = lookup(root, child.pid, 'Notebook fixture', 'window', api=Atspi)
                assert result == again
                return
        raise AssertionError('No selected tab from the private GTK fixture')
    finally:
        child.terminate()
        child.wait(timeout=3)


if __name__ == '__main__':
    if not (os.getenv('DOODLE_TEST_DISPLAY') == '1' and os.getenv('GDK_BACKEND') == 'x11'
            and Path.home() / 'run' == Path(os.environ.get('XDG_RUNTIME_DIR', ''))
            and os.getenv('GSETTINGS_BACKEND') == 'memory' and os.getenv('DBUS_SESSION_BUS_ADDRESS')):
        raise SystemExit('Use bash test.sh --settings')
    import gi
    try:
        gi.require_version('Gtk', '3.0')
        gi.require_version('Atspi', '2.0')
        gi.require_version('Atk', '1.0')
        from gi.repository import Atk, Atspi
    except (ValueError, ImportError):
        print('SKIP  GTK 3 or AT-SPI unavailable')
        sys.exit(0)
    if len(sys.argv) > 1:
        from gi.repository import Gtk, GLib
        fixture(Gtk, GLib, sys.argv[1] == 'ids')
    elif hasattr(Atk.Object, 'set_accessible_id') and hasattr(Atspi.Accessible, 'get_accessible_id'):
        Atspi.init()
        Atspi.set_timeout(100, 150)
        for mode in ('plain', 'ids'):
            check(Atspi, mode)
        print('PASS  Private GTK notebook via AT-SPI, label-only selection and unique tab reference')
    else:
        print('SKIP  GTK accessibility ID support unavailable')
