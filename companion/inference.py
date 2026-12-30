"""Provider gateway for explicit catalogue checks and one-shot inference."""
from http.client import HTTPConnection, HTTPSConnection
import json
import sys
from threading import Event

from . import credentials, native
from .catalog import normalize, remote
from .configuration import NVIDIA_URL, TRIAL, check_model, endpoint, profile
from .events import require, integer
from .providers import SYSTEM, answer, fixture

CATALOG_LIMIT = 8 * 1024 * 1024


def body(provider, model, evidence, temperature=0.3, max_tokens=1024, paid=False):
    # Phase 3 messages remain supported for older installed panels.
    if provider == 'hosted':
        require(model == TRIAL)
        provider = 'openrouter'
    if provider == 'local':
        provider = 'ollama'
    if provider != 'ollama':
        evidence = fixture()
    options = generation_options(provider, model, temperature, max_tokens, paid)
    return native.wire(provider, dict(model=model, stream=False, messages=[
        dict(role='system', content=SYSTEM),
        dict(role='user', content=json.dumps(evidence, ensure_ascii=False))], **options))


def generation_options(provider, model, temperature, max_tokens, paid):
    """Routing and spend limits, independent of the legacy demo envelope."""
    if provider != 'ollama':
        options = dict(max_tokens=max_tokens, temperature=temperature)
        if provider == 'nvidia' and model == 'nvidia/nemotron-3.5-lightning-30b-a3b':
            # Keep the small output budget for the JSON answer.
            options['chat_template_kwargs'] = {'enable_thinking': False}
        if provider == 'openrouter':
            route = dict(allow_fallbacks=False)
            if model == TRIAL:
                route['only'] = ['nvidia']
            if not paid or model.endswith(':free'):
                route['max_price'] = dict(prompt=0, completion=0, request=0)
            options['provider'] = route
    else:
        options = dict(format='json', options=dict(num_predict=max_tokens, temperature=temperature))
    check_model(provider, model)
    return options


class RequestError(ValueError):
    pass


def request(connection, path, data=None, key=None, limit=65536, *, provider=None):
    headers = {'Content-Type': 'application/json'}
    if provider == 'gemini':
        headers['x-goog-api-key'] = key
    elif provider == 'claude':
        headers.update({'x-api-key': key, 'anthropic-version': '2023-06-01'})
    elif key:
        headers['Authorization'] = 'Bearer ' + key
    try:
        payload = data if isinstance(data, bytes) else (json.dumps(data, ensure_ascii=False).encode() if data else None)
        connection.request('POST' if data else 'GET', path, payload, headers)
        reply = connection.getresponse()
        if reply.status != 200:
            raise RequestError({401: 'Key rejected', 403: 'Access denied', 402: 'Credits required',
                                429: 'Rate limited', 404: 'Endpoint or model unavailable'}
                               .get(reply.status, 'Request failed'))
        raw = reply.read(limit + 1)
        require(len(raw) <= limit)
        return json.loads(raw)
    finally:
        connection.close()


class Adapter:
    def __init__(self, model, temperature=0.3, max_tokens=1024, paid=False):
        self.model = model
        self.controls = dict(temperature=temperature, max_tokens=max_tokens, paid=paid)
        self.tokens = None

    def get_capabilities(self, model):
        for item in self.list_models():
            if item.id == model:
                return item
        raise RequestError('Model missing from catalogue')

    def test_connection(self):
        # Discovery and connection tests never send a completion.
        if self.model:
            return self.get_capabilities(self.model)
        self.list_models()

    def generate(self, evidence, cancellation):
        return answer(self, evidence, cancellation)


class Ollama(Adapter):
    @staticmethod
    def call(path, data=None):
        # Keep discovery short. Loading a local model and returning a complete
        # non-streaming response are bounded by the separate worker deadline.
        timeout = {'/api/chat': 60, '/api/embed': 25}.get(path, 8)
        return request(HTTPConnection('127.0.0.1', 11434, timeout=timeout), path, data,
                       limit=65536 if path == '/api/chat' else CATALOG_LIMIT)

    def list_models(self):
        return normalize('ollama', self.call('/api/tags'))

    def local_details(self, model):
        super().get_capabilities(model)
        info = self.call('/api/show', {'model': model})
        require(not remote(info) and info['details']['format'] == 'gguf')
        return info

    def get_capabilities(self, model):
        info = self.local_details(model)
        context = next((v for k, v in info.get('model_info', {}).items()
                        if k.endswith('.context_length')), 0)
        return normalize('ollama', {'models': [dict(name=model, context_length=context,
                                capabilities=info.get('capabilities', []))]})[0]

    def summarize(self, evidence, question, cancellation):
        payload = body('ollama', self.model, evidence, **self.controls)
        require(not cancellation.is_set())
        self.get_capabilities(self.model)
        require(not cancellation.is_set())
        reply = self.call('/api/chat', payload)
        prompt, output = reply.get('prompt_eval_count'), reply.get('eval_count')
        if integer(prompt) and integer(output):
            self.tokens = prompt + output
        return reply['message']['content']


class Compatible(Adapter):
    provider = 'custom'

    def __init__(self, model, lookup, url, **controls):
        super().__init__(model, **controls)
        self.url = endpoint(url)
        self.lookup = lookup

    def call(self, path, payload=None, *, public=False):
        key = None
        if self.lookup and not public:
            key = self.lookup()
            if not key:
                raise RequestError('Save a valid key in the keyring first')
        timeout = 60 if payload else 10
        return request(HTTPSConnection(self.url.netloc, timeout=timeout), self.url.path + path,
                       payload, key, 65536 if payload else CATALOG_LIMIT)

    def list_models(self):
        return normalize(self.provider, self.call('/models', public=self.provider == 'openrouter'))

    def summarize(self, evidence, question, cancellation):
        # No caller evidence or instructions enter an external request.
        payload = body(self.provider, self.model, fixture(), **self.controls)
        require(not cancellation.is_set())
        reply = self.call(native.path(self.provider, self.model), payload)
        used = (reply.get('usage') or {}).get('total_tokens')
        if integer(used):
            self.tokens = used
        return reply['choices'][0]['message']['content']


class Native(Compatible):
    def __init__(self, provider, model, lookup, **controls):
        self.provider = provider
        super().__init__(model, lookup, native.BASE[provider], **controls)

    def call(self, path, payload=None):
        key = self.lookup()
        if not credentials.valid(key):
            raise RequestError('Save a valid key in the keyring first')
        if payload:
            require(path == native.path(self.provider, self.model))
        data = request(HTTPSConnection(self.url.netloc, timeout=60 if payload else 10),
                       self.url.path + path, payload, key, 65536 if payload else CATALOG_LIMIT,
                       provider=self.provider)
        if not payload:
            return data
        try:
            return native.unwrap(self.provider, data)
        except (KeyError, ValueError, TypeError, AttributeError, IndexError):
            raise RequestError('Incomplete or invalid model response') from None

    def list_models(self):
        if self.provider == 'gemini':
            rows = self.call('/models?pageSize=1000')['models']
            models = [dict(id=r['name'].removeprefix('models/'), name=r.get('displayName'),
                           context_length=r.get('inputTokenLimit'), capabilities=['completion'])
                      for r in rows if 'generateContent' in r.get('supportedGenerationMethods', [])]
        else:
            rows = self.call('/models?limit=1000')['data']
            models = [dict(id=r['id'], name=r.get('display_name'), capabilities=['completion'])
                      for r in rows]
        return normalize(self.provider, dict(data=models))


class Nvidia(Compatible):
    provider = 'nvidia'

    def __init__(self, model, lookup, **controls):
        super().__init__(model, lookup, NVIDIA_URL, **controls)


class OpenRouter(Compatible):
    provider = 'openrouter'

    def __init__(self, model, lookup, **controls):
        super().__init__(model, lookup, 'https://openrouter.ai/api/v1', **controls)

    def test_connection(self):
        require(isinstance(self.call('/key')['data'], dict))
        return self.get_capabilities(self.model) if self.model else None


def adapter(provider, model='', url='', auth=True, **controls):
    if provider == 'ollama':
        return Ollama(model, **controls)

    def key():
        return credentials.lookup(provider, url)

    if provider in native.BASE:
        require(not url)
        return Native(provider, model, key, **controls)
    if provider == 'nvidia':
        require(not url)
        return Nvidia(model, key, **controls)
    if provider == 'openrouter':
        return OpenRouter(model, key, **controls)
    require(provider == 'custom')
    return Compatible(model, key if auth else None, url, **controls)


class Gateway:
    """Resolve one configured provider for the supported context task."""
    def __init__(self, provider, settings):
        self.provider = provider
        self.settings = profile(provider, **settings)

    def preview(self, evidence):
        return body(self.provider, evidence=evidence, **{
            k: self.settings[k] for k in ('model', 'temperature', 'max_tokens', 'paid')})

    def generate(self, task, evidence, cancellation):
        require(task == 'context_analysis' and not cancellation.is_set())
        client = adapter(self.provider, **self.settings)
        if self.provider != 'ollama':
            evidence = fixture()
        links = client.generate(evidence, cancellation)
        return dict(links=links, tokens=client.tokens)


def run(config):
    gateway = Gateway(config['provider'], config['settings'])
    return gateway.generate('context_analysis', config['evidence'], Event())


if __name__ == '__main__':
    try:
        print(json.dumps(run(json.loads(sys.stdin.readline(16384)))), flush=True)
    except TimeoutError:
        print(json.dumps({'status': 'Provider timed out'}), flush=True)
    except RequestError as exc:
        print(json.dumps({'status': str(exc)}), flush=True)
    except OSError:
        print('{"status":"Provider offline"}', flush=True)
    except (ValueError, KeyError, IndexError, TypeError):
        print('{"status":"Invalid response"}', flush=True)
    except Exception:
        print('{"status":"unavailable"}', flush=True)
