"""Single-use child process. Only the service may construct the private job."""
import json
from dataclasses import asdict
import sys
import time

from doodle_hybrid import Engine, Evidence, Result, InvalidReview
from doodle_hybrid.engine import CHAT, EMBED, EMBED_MODEL, ModelError
from . import configuration as cfg, credentials
from .events import require
from .inference import Ollama, RequestError, adapter, body


def controls(provider, profile):
    # Keep the existing gateway's cost limits, generation controls and routing rules.
    params = body(provider, profile['model'], {}, **{k: profile[k] for k in
                  ('temperature', 'max_tokens', 'paid')})
    if provider == 'ollama':
        params['options']['num_ctx'] = 2048
    return {k: v for k, v in params.items() if k in
            ('provider', 'temperature', 'max_tokens', 'options', 'chat_template_kwargs')}


def verify_local(model, capability):
    cfg.check_model('ollama', model)
    require('/' not in model and Ollama.call('/api/status')['cloud']['disabled'] is True)
    info = Ollama(model).local_details(model)
    require(capability in info.get('capabilities', []))


def embed(url, payload):
    if url != EMBED:
        raise ModelError('Local embeddings only')
    try:
        verify_local(EMBED_MODEL, 'embedding')
        return Ollama.call('/api/embed', payload)
    except TimeoutError:
        raise ModelError('local model timed out') from None
    except RequestError as exc:
        raise ModelError('model missing' if str(exc) == 'Model missing from catalogue'
                         else 'local model unavailable') from None
    except OSError:
        raise ModelError('local model unavailable') from None
    except Exception:
        raise ModelError('local verification blocked') from None


def rank(job):
    rows = [Evidence(**r) for r in job['rows']]
    result = Engine(transport=embed).retrieve(job['question'], rows, semantic=job['semantic'],
                                             broad=job.get('broad', False), keywords=job.get('keywords'))
    return dict(refs=[r.ref for r in result.hits], retrieval=result.retrieval, warning=result.warning)


def confirm(job):
    provider, profile = job['provider'], job['profile']
    model = profile['model']
    client = adapter(provider, **profile)
    error = ''

    def authorized(_):
        return time.monotonic() < job['deadline'] and cfg.load() == job['config']

    def transport(url, payload, key=''):
        nonlocal error
        require(url == CHAT[provider] and payload.decode() == job['payload'])
        try:
            if provider == 'ollama':
                require(not key)
                verify_local(model, 'completion')
                if not authorized(None):
                    raise InvalidReview()
                return client.call('/api/chat', payload)
            require(provider in ('nvidia', 'openrouter') and credentials.valid(key))
            client.lookup = lambda: key
            client.get_capabilities(model)
            if not authorized(None):
                raise InvalidReview()
            return client.call('/chat/completions', payload)
        except TimeoutError:
            error = 'Provider timed out'
            raise
        except RequestError as exc:
            error = str(exc)
            raise

    # Reconstitute the frozen preview from the service's private pipe. No client
    # request supplies the body, settings, model, endpoint, aliases or deadline.
    engine = Engine(transport=transport)
    hits = tuple(Evidence(**row) for row in job['rows'])
    plan = engine.prepare(job['question'], Result(hits, job['retrieval']), provider=provider,
                          model=model, cloud_enabled=job['cloud'], controls=controls(provider, profile))
    require(plan.payload.decode() == job['payload'])
    # The service has already consumed the user's ticket. This one-use engine
    # only releases its independently reconstructed, byte-identical request.
    result = engine.confirm(plan.nonce, still_allowed=authorized, get_key=credentials.lookup)
    # Never return free-form model prose. The service reconstructs the display.
    return dict(decision=dict(asdict(result.decision), evidence=list(result.decision.evidence)) if result.decision else None, source=result.source,
                warning=error or result.warning)


if __name__ == '__main__':
    try:
        job = json.loads(sys.stdin.readline(262144))
        reply = confirm(job) if job['action'] == 'confirm' else rank(job)
    except Exception:
        reply = {'status': 'Review unavailable'}
    print(json.dumps(reply), flush=True)
