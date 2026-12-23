"""Optional AT-SPI worker. No desktop imports on the rules path."""
from hashlib import blake2s
import json
import sys
import time


def subscribe(listener, app):
    for kind in ('object:selection-changed', 'object:state-changed:selected'):
        listener.register_with_app(kind, [], app)


def lookup(root, pid, title, nonce, limit=80, seconds=.25, api=None, bound=None):
    deadline = time.monotonic() + seconds

    def check():
        if time.monotonic() >= deadline:
            raise TimeoutError

    def role(node, *names):
        value = node.get_role()
        return any(value == (getattr(api.Role, n) if api else n) for n in names)

    def state(node, name):
        return node.get_state_set().contains(getattr(api.StateType, name) if api else name)

    def children(node):
        nonlocal limit
        for i in range(node.get_child_count()):
            check()
            limit -= 1
            if limit < 0:
                raise TimeoutError
            child = node.get_child_at_index(i)
            if child and child.get_process_id() == pid:
                yield child

    # Only the initial lookup visits the registry's application nodes.
    if bound is not None and bound.get_process_id() != pid:
        return None, None
    apps = [bound] if bound is not None else list(children(root))
    if len(apps) != 1:
        return None, None
    app = apps[0]
    tops = [n for n in children(app) if state(n, 'ACTIVE')]
    if len(tops) != 1 or not role(tops[0], 'FRAME', 'WINDOW'):
        return app, None
    top = tops[0]
    if top.get_name() != title:
        return app, None

    documents, files = [], []

    def strips(parent, depth, chooser=False):
        if depth > 8:
            raise TimeoutError
        for child in children(parent):
            if role(child, 'PAGE_TAB_LIST'):
                yield child
            elif role(child, 'DOCUMENT_TEXT', 'DOCUMENT_SPREADSHEET', 'DOCUMENT_PRESENTATION',
                      'DOCUMENT_FRAME') and state(child, 'SHOWING'):
                documents.append(child)
            elif role(child, 'FILE_CHOOSER'):
                yield from strips(child, depth + 1, True)
            elif chooser and role(child, 'LIST', 'TREE', 'TREE_TABLE', 'TABLE'):
                yield from strips(child, depth + 1, True)
            elif chooser and role(child, 'ICON', 'LIST_ITEM', 'TABLE_CELL') and state(child, 'SELECTED'):
                files.append(child)
            elif role(child, 'PANEL', 'FILLER', 'TOOL_BAR', 'ROOT_PANE', 'LAYERED_PANE',
                      'SCROLL_PANE', 'SPLIT_PANE', 'SECTION', 'GROUPING'):
                yield from strips(child, depth + 1, chooser)
            # No descent into web documents, text fields or tab contents.

    found = list(strips(top, 1))
    if not found and len(documents) + len(files) == 1:
        # Read only a document's accessible name or one selected chooser item.
        node = (files or documents)[0]
        check()
        if not state(top, 'ACTIVE') or not state(node, 'SHOWING'):
            return app, None
        label = node.get_name()
        page = None
        if documents:
            try:
                page = node.get_document_iface().get_current_page_number()
            except Exception:
                pass
        check()
        if (not label or len(label) > 120 or not state(top, 'ACTIVE') or
                (files and not state(node, 'SELECTED'))):
            return app, None
        return app, dict(label=label, kind='file' if files else 'document', page=page)
    if len(found) != 1:
        return app, None
    strip = found[0]

    # Some toolkits group tab headers inside presentation containers. Use
    # the same node/time budget and never descend into a tab or its content.
    def headers(parent, depth=0):
        if depth > 3:
            raise TimeoutError
        for child in children(parent):
            if role(child, 'PAGE_TAB'):
                yield child
            elif role(child, 'PANEL', 'FILLER', 'GROUPING'):
                yield from headers(child, depth+1)
            elif role(child, 'PAGE_TAB_LIST'):
                raise ValueError('Ambiguous tab group')

    tabs = list(headers(strip))
    selected = [n for n in tabs if state(n, 'SELECTED')]
    if len(selected) != 1 or not state(top, 'ACTIVE'):
        return app, None
    tab = selected[0]
    ref = None
    try:
        key = tab.get_accessible_id()
        if (key and not key.isdecimal() and strip.path and tab.path and
                sum(n.get_accessible_id() == key for n in tabs) == 1):
            ref = blake2s(json.dumps([nonce, strip.path, tab.path, key]).encode(),
                          digest_size=16).hexdigest()
    except Exception:
        pass  # Some tools expose selection but no persistent accessible ID.
    check()
    if not state(tab, 'SELECTED') or not state(top, 'ACTIVE'):
        return app, None
    label = tab.get_name()
    check()
    return app, dict(label=label, ref=ref) if label and len(label) <= 4096 else None


def observe(request):
    import gi
    gi.require_version('Atspi', '2.0')
    from gi.repository import Atspi, GLib
    from .adapters import filtered

    Atspi.set_timeout(100, 150)
    Atspi.init()
    root = Atspi.get_desktop(0)
    pending = 0
    bound = None
    loop = GLib.MainLoop()

    def changed(event, *_):
        nonlocal pending
        if not pending:
            pending = GLib.timeout_add(120, scan)

    listener = Atspi.EventListener.new(changed)

    def scan():
        nonlocal pending, bound
        pending = 0
        print('{"busy":true}', flush=True)
        try:
            app, result = lookup(root, request['pid'], request['title'],
                                 request['window_ref'], api=Atspi, bound=bound)
            if app is not None and bound is None:
                bound = app
                subscribe(listener, app)
                try:
                    listener.register_with_app('document:page-changed', [], app)
                except Exception:
                    pass
            if app != bound or bound is None:
                raise ValueError
            if result and result.get('kind') and filtered(result['label']) != result['label']:
                result = None
            if result:
                result['label'] = filtered(result['label'])
                if not result['label']:
                    result = None
            print(json.dumps(result or {'status': 'unknown'}), flush=True)
        except Exception:
            print('{"status":"inaccessible"}', flush=True)
            loop.quit()
        return False

    GLib.io_add_watch(0, GLib.IO_HUP | GLib.IO_ERR, lambda *_: loop.quit())
    GLib.idle_add(scan)
    loop.run()


if __name__ == '__main__':
    try:
        observe(json.loads(sys.stdin.readline(8192)))
    except Exception:
        print('{"status":"inaccessible"}', flush=True)
