"""Conservative hints from already permitted metadata. No application control."""
import re

BROWSERS = {'google-chrome', 'google-chrome-stable', 'com.google.chrome', 'chromium',
            'chromium-browser', 'chromium_chromium', 'org.chromium.chromium',
            'firefox', 'firefox_firefox', 'org.mozilla.firefox'}
EDITORS = {'code', 'code_code', 'com.visualstudio.code'}
BLOCK = re.compile(r'(?a:\b(?:(?:nvapi|sk)-|AIza|AQ\.)[\w.-]{16,})|'
                   r'incognito|inprivate|private (window|browsing|tab)|password|keyring|'
                   r'bearer |api[_ -]?key|secret[=:]|token[=:]|(?:^|\s)(?:select .+ from |'
                   r'insert into |update .+ set |delete from )|[$#]>? ', re.I)


def filtered(text):
    if type(text) is not str or len(text) > 4096:
        return None
    text = ' '.join(''.join(c if c.isprintable() else ' ' for c in text).split())
    if BLOCK.search(text):
        return None
    # Match Shell's grouped folder redaction before masking single tokens.
    text = re.sub(r'(^| )\((?:~?/|[a-z]:\\|\\\\).*\)(?= [-–—|·] |$)', r'\1[link]', text, flags=re.I)
    return re.sub(r'\S*(?:/|\\|\?|www\.|@)\S*', '[link]', text, flags=re.I)[:120].rstrip()


def hints(app_id, title):
    key = app_id.removesuffix('.desktop').lower()
    if key in BROWSERS:
        return 'browser', None, None
    if key in EDITORS:
        parts = re.split(' [—–-] ', title.lstrip('● •'))
        if parts[-1] in ('Visual Studio Code', 'Code'):
            parts.pop()
        if parts and re.fullmatch(r'[\w.+-]+\.\w{1,12}', parts[0]):
            project = parts[1] if len(parts) == 2 and re.fullmatch(r'[\w .+-]+', parts[1]) else None
            return 'editor', parts[0], project
        return 'editor', None, None
    return 'generic', None, None


def capability(app_id, category, title, allowed):
    """Return derived evidence and the maximum lookup capability."""
    kind, filename, project = hints(app_id, title)
    if ceiling(app_id, category) != 'titles':
        return dict(adapter=kind, filename=None, project=None, selection='denied')
    if not allowed:
        status = 'denied'
    elif category == 'TerminalEmulator':
        status = 'not supported'
    elif not title or '[link]' in title:
        status = 'unknown'
    else:
        status = 'pending'
    return dict(adapter=kind, filename=filename, project=project, selection=status)

# Positive desktop roles only. A matching name never establishes eligibility.
DETAIL = ('TextEditor', 'Development', 'Office', 'AudioVideo', 'Graphics',
          'Science', 'Education', 'FileManager')
WEB = re.compile(r'browser|chrom(?:e|ium)|firefox|webkit|webapp|epiphany|brave|vivaldi|'
                 r'librewolf|waterfox|microsoft.edge|--app[= -]|x-scheme-handler/https?|https?://', re.I)
DENIED = re.compile(r'--app(?:-id)?[= -]|(?:^|\s)(?:crx_|chrome-[a-p]{32}-)|'
                    r'password|keyring|keepass|bitwarden|credential|incognito|inprivate|'
                    r'private (window|browsing|tab)', re.I)


def ceiling(app_id, category, name='', metadata='', *, context=False):
    fields = f'{app_id} {name} {metadata}'
    if DENIED.search(fields):
        return 'ignore'
    if context and category in (*DETAIL, 'Other', 'WebBrowser', 'TerminalEmulator'):
        return 'titles'
    if category in ('WebBrowser','TerminalEmulator','Terminal') or WEB.search(fields):
        return 'apps'
    return 'titles' if category in DETAIL else 'ignore'


def registered(app_id, name=None, *, context=False):
    """Re-resolve the desktop file on the service side, never trust a window flag."""
    from gi.repository import Gio, GLib
    if type(app_id) is not str or not re.fullmatch(r'[\w+.-]{1,180}\.desktop', app_id, re.ASCII):
        return 'ignore'
    try:
        entry = Gio.DesktopAppInfo.new(app_id)
        if not entry or entry.get_id() != app_id:
            return 'ignore'
        actual = ' '.join((entry.get_display_name() or entry.get_name()).split())
        if not actual or (name is not None and actual != name) or filtered(actual) != actual:
            return 'ignore'
        tags = (entry.get_categories() or '').split(';')
        kind = next((tag for tag in DETAIL if tag in tags), None)
        if not entry.get_executable():
            return 'ignore'
        if 'TerminalEmulator' in tags:
            kind = 'TerminalEmulator'
        metadata = ' '.join([entry.get_generic_name() or '', entry.get_executable() or '',
                             entry.get_startup_wm_class() or '', entry.get_string('X-Flatpak') or '',
                             entry.get_string('X-SnapInstanceName') or '',
                             entry.get_commandline() or '', *(entry.get_supported_types() or ()), *tags])
        return ceiling(app_id, kind or 'Other', actual, metadata, context=context)
    except (AttributeError, TypeError, ValueError, OSError, GLib.Error):
        return 'ignore'
