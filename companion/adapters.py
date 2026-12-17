"""Conservative hints from already permitted metadata. No application control."""
import re

BROWSERS = {'google-chrome', 'google-chrome-stable', 'com.google.chrome', 'chromium',
            'chromium-browser', 'chromium_chromium', 'org.chromium.chromium',
            'firefox', 'firefox_firefox', 'org.mozilla.firefox'}
EDITORS = {'code', 'code_code', 'com.visualstudio.code'}
BLOCK = re.compile(r'(?a:\b(?:nvapi|sk)-[\w.-]{16,})|'
                   r'incognito|inprivate|private (window|browsing|tab)|password|keyring|'
                   r'bearer |api[_ -]?key|secret[=:]|token[=:]|(?:^|\s)(?:select .+ from |'
                   r'insert into |update .+ set |delete from )|[$#]>? ', re.I)


def filtered(text):
    if type(text) is not str or len(text) > 4096:
        return None
    text = ' '.join(''.join(c if c.isprintable() else ' ' for c in text).split())
    if BLOCK.search(text):
        return None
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
    if not allowed:
        status = 'denied'
    elif kind == 'generic' or category == 'TerminalEmulator':
        status = 'not supported'
    elif not title or '[link]' in title:
        status = 'unknown'
    else:
        status = 'pending'
    return dict(adapter=kind, filename=filename, project=project, selection=status)
