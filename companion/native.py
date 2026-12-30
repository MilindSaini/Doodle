"""Native hosted protocols. The service previews the same bytes the worker posts."""
import base64
import hashlib

from .configuration import check_model
from .events import require

BASE = {'gemini': 'https://generativelanguage.googleapis.com/v1beta',
        'claude': 'https://api.anthropic.com/v1'}
MAX_IMAGE = 160 * 1024


def image_hash(encoded):
    require(type(encoded) is str and len(encoded) <= 220000)
    jpeg = base64.b64decode(encoded, validate=True)
    require(len(jpeg) <= MAX_IMAGE and jpeg.startswith(b'\xff\xd8\xff') and jpeg.endswith(b'\xff\xd9'))
    return hashlib.sha256(jpeg).hexdigest()


def path(provider, model):
    if provider in BASE:
        check_model(provider, model)
        return '/messages' if provider == 'claude' else f'/models/{model}:generateContent'
    return '/chat/completions'


def wire(provider, req, image=''):
    require(not image or provider in BASE)
    if provider not in BASE:
        return req
    system, user = (msg['content'] for msg in req['messages'])
    if provider == 'gemini':
        parts = [dict(text=user)]
        if image:
            parts.append(dict(inlineData=dict(mimeType='image/jpeg', data=image)))
        return dict(systemInstruction=dict(parts=[dict(text=system)]),
                    contents=[dict(role='user', parts=parts)],
                    generationConfig=dict(responseMimeType='application/json',
                                          maxOutputTokens=req['max_tokens'],
                                          temperature=req.get('temperature', 0.3)))
    content = [dict(type='text', text=user)]
    if image:
        content.append(dict(type='image', source=dict(type='base64', media_type='image/jpeg', data=image)))
    return dict(model=req['model'], system=system, max_tokens=req['max_tokens'],
                messages=[dict(role='user', content=content)])


def unwrap(provider, response):
    if provider == 'gemini':
        candidate, = response['candidates']
        require(candidate['finishReason'] == 'STOP' and candidate['content']['role'] == 'model')
        parts = candidate['content']['parts']
        for part in parts:
            require(set(part) <= {'text', 'thought', 'thoughtSignature'} and type(part['text']) is str)
        text = ''.join(p['text'] for p in parts if not p.get('thought'))
    else:
        require(response['stop_reason'] == 'end_turn' and response['role'] == 'assistant')
        parts = response['content']
        require(all(p['type'] == 'text' for p in parts))
        text = ''.join(p['text'] for p in parts)
    text = text.strip()
    # Some chat models surround otherwise valid JSON with a Markdown code block.
    if text.startswith('```json') and text.endswith('```'):
        text = text[7:-3].strip()
    require(bool(text))
    return dict(choices=[dict(message=dict(content=text))])
