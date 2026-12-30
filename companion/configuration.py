"""Validated local model preferences. No credentials or observation data."""
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit

from .events import integer, require

PROVIDERS = {'openrouter': 'OpenRouter', 'ollama': 'Ollama', 'custom': 'OpenAI-compatible',
             'nvidia': 'NVIDIA Build (direct)', 'gemini': 'Google Gemini', 'claude': 'Anthropic Claude'}
NVIDIA_URL = 'https://integrate.api.nvidia.com/v1'
TRIAL = 'nvidia/nemotron-3.5-lightning:free'


def endpoint(url):
    """Only explicit HTTPS origins and simple API prefixes. No embedded secrets."""
    require(isinstance(url, str) and len(url) <= 240 and
            re.fullmatch(r'https://[a-zA-Z0-9.-]+(?::[0-9]{1,5})?(?:/[\w.-]+)*', url, re.ASCII))
    parsed = urlsplit(url)
    require(parsed.hostname and parsed.port != 0 and
            not {'.', '..'}.intersection(parsed.path.split('/')))
    return parsed


def check_model(provider, model):
    require(provider in PROVIDERS and type(model) is str and len(model) <= 150 and
            re.fullmatch(r'[\w.-]+(?:/[\w.-]+)*(?::[\w.-]+)?', model, re.ASCII) and
            not {'..', '.'}.intersection(model.split('/')) and
            not model.lower().startswith(('nvapi-', 'sk-', 'key-', 'bearer', 'aiza', 'aq.')))
    if provider == 'ollama':
        require(':' in model and 'cloud' not in model.lower())
    if provider in ('gemini', 'claude'):
        require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', model))
    if provider == 'nvidia':
        require('/' in model and ':' not in model)
    if provider == 'openrouter':
        require('/' in model and not model.startswith('openrouter/') and
                (':' not in model or model.endswith(':free')))
    return model


def profile(provider, model, temperature=0.3, max_tokens=1024, url='', auth=True, paid=False):
    check_model(provider, model)
    require(type(temperature) in (int, float) and 0 <= temperature <= 2 and
            integer(max_tokens, 8192) and max_tokens >= 64 and
            type(auth) is bool and type(paid) is bool)
    if provider == 'custom':
        endpoint(url)
    else:
        require(url == '')
        auth = provider in ('openrouter', 'nvidia', 'gemini', 'claude')
    if provider != 'openrouter' or model.endswith(':free'):
        paid = False
    return dict(model=model, temperature=temperature, max_tokens=max_tokens,
                url=url, auth=auth, paid=paid)


def defaults():
    return dict(default_provider='rules', profiles={}, daily_request_limit=10,
                allow_cloud_activity=False, fallback='local_rules')


def checked(config):
    require(type(config) is dict and config.keys() == defaults().keys() and
            config['allow_cloud_activity'] is False and config['fallback'] == 'local_rules')
    profiles = config['profiles']
    require(type(profiles) is dict and (config['default_provider'] == 'rules' or
                                        config['default_provider'] in profiles))
    require(integer(config['daily_request_limit'], 100) and config['daily_request_limit'] > 0)
    for name, entry in profiles.items():
        require(type(entry) is dict and name in PROVIDERS and
                entry.keys() == {'model', 'temperature', 'max_tokens', 'url', 'auth', 'paid'} and
                entry == profile(name, **entry))
    return config


def path():
    root = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    require(root.is_absolute())
    return root / 'where-was-i' / 'ai.json'


def load():
    value = _read(path())
    return defaults() if value is None else checked(value)


def _read(file):
    require(not file.is_symlink() and not file.parent.is_symlink())
    if not file.exists():
        return None
    info = file.stat()
    require(file.is_file() and info.st_uid == os.getuid() and
            not info.st_mode & 0o077 and info.st_size <= 8192)
    value = json.loads(file.read_text(encoding='utf8'))
    require(type(value) is dict)
    return value


def save(config):
    _write(path(), checked(config))


def _write(file, values):
    data = json.dumps(values, indent=2, allow_nan=False)
    require(not file.parent.is_symlink() and not file.is_symlink())
    file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = file.parent.stat()
    require(info.st_uid == os.getuid() and not info.st_mode & 0o022)
    with tempfile.NamedTemporaryFile(mode='w', dir=file.parent, delete=False) as temp:
        try:
            temp.write(data)
            temp.close()
            os.replace(temp.name, file)
        finally:
            Path(temp.name).unlink(missing_ok=True)


def _thresholds(values):
    require(type(values) in (tuple,list) and len(values)==4 and
            all(type(x) in (int,float) for x in values))
    query,merge,margin,floor = values
    require(.4 <= floor < min(query,merge) and max(query,merge) <= .95 and .02 <= margin <= .12)
    return tuple(values)


def bge_policy():
    """Optional offline calibration, bound to the exact model and grouping revision."""
    from .bge_worker import REV, SHA
    try:
        data = _read(path().with_name('bge-policy-v1.json'))
        if (data and data.get('revision')==REV and data.get('model')==SHA
                and data.get('grouping') == 4):
            return _thresholds(data.get('policy'))
    except (OSError, ValueError, RecursionError):
        pass
    return None


def save_bge_policy(values):
    from .bge_worker import REV, SHA
    _write(path().with_name('bge-policy-v1.json'),
           dict(revision=REV,model=SHA,grouping=4,policy=_thresholds(values)))
