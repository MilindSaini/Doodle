"""Optional protected key entry. Invoke from a private terminal with set or remove."""
import getpass
from hashlib import sha256
import re
import resource
import sys
import warnings

from .configuration import endpoint


def store(provider='openrouter', url=''):
    if provider == 'custom':
        endpoint(url)
        identity = 'custom-' + sha256(url.encode()).hexdigest()
    elif provider in ('openrouter', 'nvidia', 'gemini', 'claude') and not url:
        identity = provider
    else:
        raise ValueError
    import gi
    gi.require_version('Secret', '1')
    from gi.repository import Secret
    schema = Secret.Schema.new('local.wherewasi.OpenRouter', Secret.SchemaFlags.NONE,
                               {'provider': Secret.SchemaAttributeType.STRING})
    return Secret, schema, {'provider': identity}


def valid(key):
    return isinstance(key, str) and re.fullmatch(r'[a-zA-Z0-9._-]{16,512}', key)


def lookup(provider='openrouter', url=''):
    api, schema, attrs = store(provider, url)
    key = api.password_lookup_sync(schema, attrs, None)
    if key is None:
        # Some libsecret builds return None from the password convenience
        # API even when the same schema and attributes resolve on the service.
        service = api.Service.get_sync(api.ServiceFlags.NONE, None)
        value = service.lookup_sync(schema, attrs, None)
        key = value.get_text() if value is not None else None
    return key if valid(key) else None


def remember(provider, url, key):
    if not valid(key) or (provider == 'nvidia' and not key.startswith('nvapi-')):
        return False
    api, schema, attrs = store(provider, url)
    return api.password_store_sync(schema, attrs, api.COLLECTION_DEFAULT,
                                   'Doodle ' + provider, key, None)


def remove(provider, url):
    api, schema, attrs = store(provider, url)
    return api.password_clear_sync(schema, attrs, None)


def configure(action):
    if action == 'remove':
        return remove('openrouter', '')
    if action != 'set' or not sys.stdin.isatty():
        return False
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        key = getpass.getpass('OpenRouter key (hidden) ')
    return remember('openrouter', '', key)


if __name__ == '__main__':
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        ok = len(sys.argv) == 2 and configure(sys.argv[1])
    except (Exception, KeyboardInterrupt):
        ok = False
    if not ok:
        sys.exit('No confirmed change. Check the key, Secret Service and terminal. Local rules still work.')
    print('Keyring change confirmed.')
