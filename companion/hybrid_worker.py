"""Single-use child process. Only the service may construct the private job."""
from hashlib import blake2s
import hmac
import secrets
import json
from dataclasses import asdict
import sys
import time

from doodle_hybrid import Engine, Evidence, Result, InvalidReview
from doodle_hybrid.topics import Narration
from doodle_hybrid.engine import CHAT, EMBED, EMBED_MODEL, ModelError
from . import configuration as cfg, credentials
from .events import require
from .inference import Ollama, RequestError, adapter, generation_options


def controls(provider, profile):
    # Keep the existing gateway's cost limits, generation controls and routing rules.
    params = generation_options(provider, profile['model'], **{k: profile[k] for k in
                  ('temperature', 'max_tokens', 'paid')})
    if provider == 'ollama':
        params['options']['num_ctx'] = 2048
    return {k: v for k, v in params.items() if k in
            ('provider', 'temperature', 'max_tokens', 'options', 'chat_template_kwargs')}


CATALOGUE_TTL = 300


class LocalModeError(RequestError):
    """Message is fixed in code and safe for the Settings window."""


def verify_local(model, capability):
    cfg.check_model('ollama', model)
    require('/' not in model)
    try:
        cloud = Ollama.call('/api/status')['cloud']['disabled']
    except (KeyError, TypeError, RequestError, ValueError):
        raise LocalModeError('verification blocked: this Ollama server cannot confirm local-only mode') from None
    if cloud is False:
        raise LocalModeError('verification blocked: disable Ollama Cloud on the server (OLLAMA_NO_CLOUD=1)')
    if cloud is not True:
        raise LocalModeError('verification blocked: this Ollama server cannot confirm local-only mode')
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
    except LocalModeError as exc:
        raise ModelError(str(exc)) from None
    except RequestError as exc:
        raise ModelError('model missing' if str(exc) == 'Model missing from catalogue'
                         else 'local model unavailable') from None
    except OSError:
        raise ModelError('local model unavailable') from None
    except Exception:
        raise ModelError('local verification blocked') from None


def rank(job):
    engine = Engine(transport=embed)
    def select(items, semantic):
        signals, scores = {}, {}
        rows = [Evidence(**r) for r in items]
        result = engine.retrieve(job['question'], rows, semantic=semantic,
                                 similarities=scores, signals=signals,
                                 broad=job.get('broad', False), overview=job.get('overview', False),
                                 keywords=job.get('keywords'))
        return dict(refs=[r.ref for r in result.hits], retrieval=result.retrieval,
                    warning=result.warning, signals=signals, embedded=len(scores))
    local = select(job['rows'], job['semantic'])
    # Always the same lexical policy, even when the two sets happen to match.
    if job.get('projection'):
        local['review'] = select(job['projection'],False)
    return local


def nvidia_catalogue(client, model, key, previous):
    """A RAM-only receipt for one endpoint, model and key. No cached authorization."""
    # The service never receives the credential. Recompute the binding with the
    # current keyring value inside the single-use worker on every dispatch.
    def binding(salt):
        data = json.dumps([CHAT['nvidia'], model, salt, key]).encode()
        return blake2s(data, digest_size=20).hexdigest()

    if (previous and 0 < previous['expires'] - time.monotonic() <= CATALOGUE_TTL
            and hmac.compare_digest(previous['tag'], binding(previous['salt']))):
        return previous, 'cached'
    client.get_capabilities(model)
    salt = secrets.token_hex(16)
    return dict(salt=salt, tag=binding(salt), expires=time.monotonic()+CATALOGUE_TTL), 'checked'


def confirm(job):
    provider, profile = job['provider'], job['profile']
    model = profile['model']
    client = adapter(provider, **profile)
    error = ''
    sent = False
    metrics = {}
    receipt = None

    def authorized(_):
        return time.monotonic() < job['deadline'] and cfg.load() == job['config']

    def transport(url, payload, key=''):
        nonlocal error, sent, receipt
        require(url == CHAT[provider] and payload.decode() == job['payload'])
        try:
            if provider == 'ollama':
                require(not key)
                verify_local(model, 'completion')
                if not authorized(None):
                    raise InvalidReview()
                sent = True
                return client.call('/api/chat', payload)
            require(provider in ('nvidia', 'openrouter') and credentials.valid(key))
            client.lookup = lambda: key
            begin = time.monotonic()
            if provider == 'nvidia':
                receipt, metrics['catalogue'] = nvidia_catalogue(client, model, key, job.get('catalogue'))
            else:
                client.get_capabilities(model)
                metrics['catalogue'] = 'checked'
            metrics['catalogue_ms'] = int((time.monotonic()-begin)*1000)
            if not authorized(None):
                raise InvalidReview()
            sent = True
            begin = time.monotonic()
            try:
                return client.call('/chat/completions', payload)
            finally:
                metrics['generation_ms'] = int((time.monotonic()-begin)*1000)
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
    # Never send a key or an unvalidated explanation through the private pipe.
    meta = dict(metrics=metrics, catalogue=receipt if sent and result.decision else None)
    # Transport only validated statements. The service validates them again.
    if isinstance(result.decision, Narration):
        return dict(decision=asdict(result.decision), source=result.source, sent=sent, **meta)
    return dict(decision=dict(asdict(result.decision), evidence=list(result.decision.evidence)) if result.decision else None, source=result.source, sent=sent,
                warning=error or result.warning, **meta)


if __name__ == '__main__':
    try:
        job = json.loads(sys.stdin.readline(524288))
        reply = confirm(job) if job['action'] == 'confirm' else rank(job)
    except Exception:
        reply = {'status': 'Review unavailable'}
    print(json.dumps(reply), flush=True)
