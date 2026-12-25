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
    except RequestError:
        raise LocalModeError('verification blocked: status unsupported or unavailable') from None
    except (KeyError, TypeError, ValueError):
        raise LocalModeError('verification blocked: this Ollama server cannot confirm local-only mode') from None
    if cloud is False:
        raise LocalModeError('verification blocked: disable Ollama Cloud on the server (OLLAMA_NO_CLOUD=1)')
    if cloud is not True:
        raise LocalModeError('verification blocked: this Ollama server cannot confirm local-only mode')
    if capability == 'embedding' and model != EMBED_MODEL:
        raise LocalModeError('model missing')
    from .catalog import remote
    try:
        entries = Ollama.call('/api/tags')['models']
        matched = [item for item in entries if item.get('name') == model]
        if not matched:
            raise LocalModeError('model missing')
        if any(remote(item) for item in matched):
            raise LocalModeError('verification blocked: remote model')
        info = Ollama.call('/api/show', {'model':model})
        if remote(info):
            raise LocalModeError('verification blocked: remote model')
        if info.get('details',{}).get('format') != 'gguf':
            raise LocalModeError('verification blocked: expected local GGUF')
        caps = info.get('capabilities')
        if type(caps) is not list or capability not in caps:
            raise LocalModeError('verification blocked: wrong model capability')
    except LocalModeError:
        raise
    except (TypeError, ValueError, AttributeError, KeyError):
        raise LocalModeError('local verification blocked') from None


def check_embeddings():
    # Same verifier and vector validation as retrieval. Only explicit user checks run this.
    rows = [Evidence('one', int(time.time()), 'Sample label one', True),
            Evidence('two', int(time.time()), 'Sample label two', True)]
    result = Engine(transport=embed).retrieve('Sample question', rows, semantic=True)
    if result.retrieval != 'local-minilm':
        raise LocalModeError(result.warning or 'local verification blocked')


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
        raise ModelError('local model unavailable: server unreachable') from None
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
    if job.get('english') or job['semantic']=='bge':
        from doodle_hybrid.discovery import rank as english_rank
        local = english_rank(job,[Evidence(**r) for r in job['rows']],embed,
                             policy=cfg.bge_policy() if job['semantic']=='bge' else None)
    else:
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
    outcome = ''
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
                begin = time.monotonic()
                try:
                    return client.call('/api/chat', payload)
                finally:
                    metrics['generation_ms'] = int((time.monotonic()-begin)*1000)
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
            outcome = 'timeout'
            raise
        except RequestError as exc:
            error = str(exc)
            outcome = {
                'Rate limited': 'rate_limited',
                'Key rejected': 'auth_error',
                'Access denied': 'auth_error',
                'Credits required': 'quota_error',
                'Model missing from catalogue': 'model_missing',
                'Endpoint or model unavailable': 'transport_error',
            }.get(error, 'transport_error')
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
    started = time.monotonic()
    result = engine.confirm(plan.nonce, still_allowed=authorized, get_key=credentials.lookup)
    # Never send a key or an unvalidated explanation through the private pipe.
    metrics['validation_ms'] = max(0,int((time.monotonic()-started)*1000)
        -metrics.get('catalogue_ms',0)-metrics.get('generation_ms',0))
    meta = dict(metrics=metrics, catalogue=receipt if sent and result.decision else None)
    # Transport only validated statements. The service validates them again.
    if isinstance(result.decision, Narration):
        if result.decision.evidence:
            return dict(decision=asdict(result.decision), source=result.source, sent=sent,
                        outcome='valid', **meta)
        return dict(decision=asdict(result.decision), source=result.source, sent=sent,
                    outcome='abstained', **meta)
    if not outcome:
        w = (result.warning or '').casefold()
        if result.decision and result.decision.evidence:
            outcome = 'valid'
        elif result.decision:
            outcome = 'abstained'
        elif 'lacked support' in w:
            outcome = 'unverified'
        elif 'format' in w or 'safety check' in w:
            outcome = 'malformed'
        elif 'ollama' in w:
            outcome = 'auth_error'
        elif sent:
            outcome = 'unverified'
        else:
            outcome = 'transport_error'
    return dict(decision=dict(asdict(result.decision), evidence=list(result.decision.evidence)) if result.decision else None,
                source=result.source, sent=sent, outcome=outcome,
                warning=error or result.warning, **meta)


if __name__ == '__main__':
    try:
        job = json.loads(sys.stdin.readline(524288))
        reply = confirm(job) if job['action'] == 'confirm' else rank(job)
    except Exception:
        reply = {'status': 'Review unavailable'}
    print(json.dumps(reply), flush=True)
