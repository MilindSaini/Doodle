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
from . import native, configuration as cfg, credentials
from .events import require
from .inference import Ollama, RequestError, adapter, generation_options


def controls(provider, profile, warm=False):
    # Keep the existing gateway's cost limits, generation controls and routing rules.
    params = generation_options(provider, profile['model'], **{k: profile[k] for k in
                  ('temperature', 'max_tokens', 'paid')})
    if provider == 'ollama':
        if warm:
            params['keep_alive'] = '5m'
        params['options']['num_ctx'] = 2048
        params['options']['num_predict'] = min(400, params['options']['num_predict'])
    elif provider not in native.BASE:
        params['max_tokens'] = min(640,params['max_tokens'])
    return {k: v for k, v in params.items() if k in
            ('provider', 'temperature', 'max_tokens', 'options', 'chat_template_kwargs', 'keep_alive')}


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


def screen_matches(job):
    """Hybrid retrieval for up to 32 seven-day excerpts. No hosted transport."""
    from .answer_policy import note_words
    from doodle_hybrid.discovery import matrix
    labels, query, backend = job['labels'], job['question'], job['backend']
    require(len(labels) <= 32)
    if not labels or not query:
        return dict(indices=list(range(min(len(labels), 3))), retrieval='recent')
    words = note_words(query)
    scores = {}
    for i, label in enumerate(labels):
        if query.casefold() in label.casefold():
            scores[i] = 2.0
        elif words & note_words(label):
            scores[i] = len(words & note_words(label)) / len(words)
    retrieval = 'Keywords'
    fallback = False
    if backend in ('bge', 'minilm'):
        try:
            similarities, _, _ = matrix(backend, labels, query, local_transport(job))
            threshold = (cfg.bge_policy() or (0.65,))[0] if backend == 'bge' else 0.45
            for i, value in enumerate(similarities):
                if i in scores or value >= threshold:
                    scores[i] = scores.get(i, 0) + value
            retrieval += ' + ' + ('BGE' if backend == 'bge' else 'MiniLM')
        except (OSError, ValueError, KeyError, TypeError, RuntimeError):
            fallback = True
    return dict(indices=sorted(scores, key=lambda i: (-scores[i], i))[:3],
                retrieval=retrieval, fallback=fallback)


def local_transport(job):
    def local_embed(url, payload):
        # Both ranking paths use this local-only transport.
        if job.get('warm'):
            payload = json.dumps(dict(json.loads(payload), keep_alive='5m')).encode()
        return embed(url, payload)
    return local_embed


def rank(job):
    local_embed = local_transport(job)
    engine = Engine(transport=local_embed)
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
        local = english_rank(job,[Evidence(**r) for r in job['rows']],local_embed,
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


def chat_endpoint(provider, profile):
    if provider in native.BASE:
        return native.BASE[provider] + native.path(provider, profile['model'])
    if provider == 'custom':
        cfg.endpoint(profile['url'])
        return profile['url'] + '/chat/completions'
    return CHAT[provider]


def lookup_key(job):
    provider, profile = job['provider'], job['profile']
    if provider == 'custom':
        require(profile == job['config']['profiles']['custom'])
        return credentials.lookup(provider, profile['url']) if profile['auth'] else None
    return credentials.lookup(provider)


def check_hosted(client, job, key, metrics):
    provider, profile = job['provider'], job['profile']
    require(provider in ('nvidia', 'openrouter', 'custom', 'gemini', 'claude'))
    if profile['auth'] and not credentials.valid(key):
        raise RequestError('Key rejected')
    client.lookup = (lambda: key) if profile['auth'] else None
    begin = time.monotonic()
    receipt = None
    if provider == 'nvidia':
        receipt, metrics['catalogue'] = nvidia_catalogue(client, profile['model'], key, job.get('catalogue'))
    elif provider == 'openrouter':
        client.get_capabilities(profile['model'])
        metrics['catalogue'] = 'checked'
    else:
        # A compatible chat endpoint need not expose a model catalogue.
        metrics['catalogue'] = 'manual'
    metrics['catalogue_ms'] = int((time.monotonic()-begin)*1000)
    return receipt


def dispatch_allowed(job, key=None):
    # Only the private subprocess transport has a parent. In-process tests
    # supply fake adapters and do not run a second GLib event loop.
    if job.get('dispatch_gate'):
        if key and lookup_key(job) != key:
            return False
        print('{"dispatch":true}', flush=True)
        if sys.stdin.readline(8) != 'yes\n':
            return False
    return time.monotonic() < job['deadline'] and cfg.load() == job['config']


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
        # dispatch_allowed still checks the deadline just before transmission.
        return (sent or time.monotonic() < job['deadline']) and cfg.load() == job['config']

    def transport(url, payload, key=''):
        nonlocal error, outcome, sent, receipt
        require(url == chat_endpoint(provider, profile) and payload.decode() == job['payload'])
        try:
            if provider == 'ollama':
                require(not key)
                verify_local(model, 'completion')
                if not dispatch_allowed(job, key):
                    raise InvalidReview()
                sent = True
                begin = time.monotonic()
                try:
                    return client.call('/api/chat', payload)
                finally:
                    metrics['generation_ms'] = int((time.monotonic()-begin)*1000)
            receipt = check_hosted(client, job, key, metrics)
            if not dispatch_allowed(job, key):
                raise InvalidReview()
            sent = True
            begin = time.monotonic()
            try:
                return client.call(native.path(provider, model), payload)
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
                'Incomplete or invalid model response': 'malformed',
                'Model missing from catalogue': 'model_missing',
                'model missing': 'model_missing',
                'Endpoint or model unavailable': 'transport_error',
            }.get(error, 'auth_error' if 'verification blocked' in error else 'transport_error')
            raise

    # Reconstitute the frozen preview from the service's private pipe. No client
    # request supplies the body, settings, model, endpoint, aliases or deadline.
    engine = Engine(transport=transport)
    hits = tuple(Evidence(**row) for row in job['rows'])
    plan = engine.prepare(job['question'], Result(hits, job['retrieval']), provider=provider,
                          model=model, cloud_enabled=job['cloud'], controls=controls(provider, profile, job.get('warm')),
                          custom_base=profile['url'])
    require(plan.payload.decode() == job['payload'])
    # The service has already consumed the user's ticket. This one-use engine
    # only releases its independently reconstructed, byte-identical request.
    started = time.monotonic()
    result = engine.confirm(plan.nonce, still_allowed=authorized, get_key=lambda _: lookup_key(job))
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


def generate(job):
    """Purpose-specific generation worker for general, draft, and personal contracts."""
    from . import answer_contracts as contracts
    provider, profile = job['provider'], job['profile']
    model = profile['model']
    contract = job['contract']
    client = adapter(provider, **profile)
    error = outcome = ''
    sent = False
    metrics = {}
    receipt = None

    def authorized():
        return time.monotonic() < job['deadline'] and cfg.load() == job['config']

    raw_payload = job['payload'].encode('utf-8')
    rows = [Evidence(**r) for r in job.get('rows', ())]
    expected_bytes = contracts.build_payload(
        contract=contract, provider=provider, image=job.get('image', ''),
        model=model,
        question=job['question'],
        controls=controls(provider, profile, job.get('warm')),
        source_text=job.get('source_text', ''),
        records=rows, brief=job.get("brief",False),
    )
    require(raw_payload == expected_bytes)

    try:
        if not authorized():
            return dict(source=provider, sent=False, outcome='revoked', warning='Settings changed before sending.', metrics=metrics)
        if provider == 'ollama':
            verify_local(model, 'completion')
            if not dispatch_allowed(job):
                return dict(source=provider, sent=False, outcome='revoked', warning='Settings changed before sending.', metrics=metrics)
            sent = True
            begin = time.monotonic()
            try:
                response = client.call('/api/chat', raw_payload)
            finally:
                metrics['generation_ms'] = int((time.monotonic() - begin) * 1000)
            content = ((response or {}).get('message') or {}).get('content', '')
        else:
            key = lookup_key(job)
            receipt = check_hosted(client, job, key, metrics)
            if not dispatch_allowed(job, key):
                return dict(source=provider, sent=False, outcome='revoked',
                            warning='Settings changed before sending.', metrics=metrics)
            sent = True
            begin = time.monotonic()
            try:
                response = client.call(native.path(provider, model), raw_payload)
            finally:
                metrics['generation_ms'] = int((time.monotonic() - begin) * 1000)
            choices = (response or {}).get('choices') or []
            content = ((choices[0].get('message') or {}).get('content', '')) if choices else ''
    except TimeoutError:
        return dict(source=provider, sent=sent, outcome='timeout', warning='Provider timed out',
                    metrics=metrics, catalogue=None)
    except RequestError as exc:
        error = str(exc)
        outcome = {
            'Rate limited': 'rate_limited',
            'Key rejected': 'auth_error',
            'Access denied': 'auth_error',
            'Credits required': 'quota_error',
            'Incomplete or invalid model response': 'malformed',
            'Model missing from catalogue': 'model_missing',
            'model missing': 'model_missing',
            'Endpoint or model unavailable': 'transport_error',
        }.get(error, 'auth_error' if 'verification blocked' in error.casefold() else 'transport_error')
        return dict(source=provider, sent=sent, outcome=outcome, warning=error,
                    metrics=metrics, catalogue=None)
    except (ValueError, KeyError, TypeError, OSError):
        return dict(source=provider, sent=sent,
                    outcome='unknown_dispatch' if sent else 'transport_error',
                    warning='Provider unavailable', metrics=metrics, catalogue=None)

    started = time.monotonic()
    if contract in ('general', 'screen'):
        ok, msg, unc, out_code = contracts.validate_general(content)
        metrics['validation_ms'] = int((time.monotonic() - started) * 1000)
        return dict(source=provider, sent=sent, outcome=out_code, message=msg if ok else '',
                    uncertainty=unc if ok else '', metrics=metrics,
                    catalogue=receipt if sent and ok else None)
    if contract == 'draft':
        ok, draft, unc, out_code = contracts.validate_draft(content, source_text=job.get('source_text', ''))
        metrics['validation_ms'] = int((time.monotonic() - started) * 1000)
        return dict(source=provider, sent=sent, outcome=out_code, draft=draft if ok else '',
                    uncertainty=unc if ok else '', metrics=metrics,
                    catalogue=receipt if sent and ok else None)
    if contract == 'personal' and job.get('source_text'):
        from doodle_hybrid.topics import narration
        note = Evidence('e1', int(time.time()), job['source_text'], True)
        ok, parsed, code = contracts.validate_personal(content, allowed_aliases={'e1'})
        if ok:
            try:
                narration(dict(interpretations=[dict(text=parsed['message'], evidence=['e1'])],
                               suggestion=None), {'e1':note})
            except ValueError:
                ok, code = False, 'unverified'
        return dict(source=provider, sent=sent, outcome=code, message=parsed['message'] if ok else '',
                    metrics=metrics, catalogue=receipt if sent and ok else None)
    aliases = {f'e{i}': r.ref for i, r in enumerate(rows[:4], 1)}
    ok, parsed, out_code = contracts.validate_personal(content, allowed_aliases=set(aliases))
    metrics['validation_ms'] = int((time.monotonic() - started) * 1000)
    return dict(source=provider, sent=sent, outcome=out_code,
                personal=parsed if ok else None, metrics=metrics,
                catalogue=receipt if sent and ok else None)


if __name__ == '__main__':
    try:
        job = json.loads(sys.stdin.readline(524288))
        if job['action'] == 'screen-search':
            reply = screen_matches(job)
        elif job['action'] == 'confirm':
            reply = confirm(job)
        elif job['action'] == 'generate':
            reply = generate(job)
        else:
            reply = rank(job)
    except Exception:
        reply = {'status': 'Review unavailable'}
    print(json.dumps(reply), flush=True)
