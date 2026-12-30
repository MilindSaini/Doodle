"""Pure presentation contract for everyday Ask Doodle replies. No I/O or model calls."""
from collections.abc import Iterable
from datetime import datetime
import re

ALLOWED_ACTIONS = frozenset({
    'open_note_settings', 'open_reminders',
    'show_sources', 'clarify', 'open_settings', 'review_send', 'share_text',
    'retry_answer', 'stop_request', 'save_note', 'use_builtin_once', 'change_model',
})
CONTROL_CHARS = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
APP_SUFFIX = re.compile(r'\s+[-–—|]\s+(?:Google Chrome|Chromium|Firefox|Visual Studio Code|VS Code|LibreOffice.*)$', re.I)

VALID_OUTCOMES = frozenset({
    'local_only', 'review_pending', 'cancelled', 'expired', 'revoked',
    'timeout', 'transport_error', 'unverified', 'malformed', 'abstained',
    'auth_error', 'quota_error', 'model_missing', 'rate_limited',
    'valid', 'unknown_dispatch',
})

OUTCOME_MESSAGES = {
    'timeout': 'I couldn’t reach the online service in time. Here’s what I found locally.',
    'transport_error': 'I couldn’t reach the online service right now. Here’s what I found locally.',
    'unverified': 'I couldn’t verify the online answer. Here’s what your recorded activity shows.',
    'malformed': 'I couldn’t read the online response. Here’s the local result.',
    'abstained': 'The online answer didn’t add anything I could confirm.',
    'auth_error': 'Check the saved key or local server settings in Advanced.',
    'quota_error': 'The online service reported a billing or credit limit. Here’s the local result.',
    'model_missing': 'The selected model wasn’t found. Here’s what I found locally.',
    'rate_limited': 'The online service is busy right now. Here’s what I found locally.',
    'cancelled': 'Cancelled before anything new was sent.',
    'expired': 'That preview expired before anything was sent.',
    'revoked': 'Permissions changed, so nothing was sent.',
    'unknown_dispatch': 'I couldn’t confirm whether the online request went out.',
}


def plain(text, limit=600):
    if not isinstance(text, str):
        return ''
    value = CONTROL_CHARS.sub('', text).strip()
    return value[:limit]


def display_label(text, limit=120):
    value = plain(text, limit + 40)
    return plain(APP_SUFFIX.sub('', value), limit)


def format_duration(seconds):
    total = max(0, int(round(seconds)))
    if not total:
        return 'no active window time'
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f'{hours} hr {minutes} min' if minutes else f'{hours} hr'
    if minutes:
        return f'{minutes} min {secs} s' if secs else f'{minutes} min'
    return f'{secs} s'


def failure(outcome, writer, warning=''):
    if outcome == 'unknown_dispatch':
        return f'I can’t tell whether the request reached {writer}. Trying again may count twice.'
    if outcome == 'cancelled':
        return 'Cancelled before sending.'
    if writer.endswith('On this device') and warning.startswith('verification blocked:'):
        return 'Local ' + warning
    reason = {
        'auth_error': 'Check your saved key or local-only server settings.',
        'quota_error': 'Check your credit limit.',
        'model_missing': 'Choose an available chat model in Answers.',
        'rate_limited': 'The provider is busy. Wait before retrying.',
        'timeout': 'The connection timed out.',
        'malformed': 'The response was incomplete or in the wrong format. Check the model and output token limit.',
        'transport_error': 'Check the connection in Answers.',
        'revoked': 'Permissions changed. Review again.',
    }.get(outcome, 'I couldn’t verify the answer. Try again or change model.')
    return f'{writer} · {reason}'


def friendly_fallback(warning, *, hosted=False, local_model=False, outcome=''):
    if outcome in OUTCOME_MESSAGES:
        return OUTCOME_MESSAGES[outcome]
    text = (warning or '').strip()
    if not text:
        return ''
    low = text.casefold()
    if 'daily limit' in low:
        return 'Daily request limit reached, so nothing was sent.'
    if 'timed out' in low:
        return OUTCOME_MESSAGES['timeout'] if hosted else 'The local helper took too long, so I used word matching on this device.'
    if 'abstained' in low or 'not enough model evidence' in low:
        return OUTCOME_MESSAGES['abstained']
    if 'format' in low or 'safety check' in low:
        return OUTCOME_MESSAGES['malformed']
    if 'lacked support' in low or 'no verified' in low:
        return OUTCOME_MESSAGES['unverified']
    if 'rate limited' in low:
        return OUTCOME_MESSAGES['rate_limited']
    if 'credits required' in low:
        return OUTCOME_MESSAGES['quota_error']
    if 'key rejected' in low or 'access denied' in low or 'verification blocked' in low:
        return OUTCOME_MESSAGES['auth_error']
    if 'model missing' in low:
        return OUTCOME_MESSAGES['model_missing']
    if 'unavailable' in low:
        if hosted:
            return OUTCOME_MESSAGES['transport_error']
        if local_model or 'local model' in low or 'minilm' in low or 'bge' in low or 'ollama' in low:
            return 'The local helper wasn’t available, so I used word matching on this device.'
        return 'I couldn’t get a helper reply, so here’s what I found on this device.'
    if 'hosted sharing is off' in low or 'summaries are off' in low or 'save this provider' in low:
        return 'Online explanations are off. Here’s what I found on this device.'
    if 'bge missing' in low:
        return 'Using word matching on this device.'
    if 'no provider-eligible' in low or 'some labels are local only' in low:
        return 'These details stayed on this device.'
    if 'partial' in low or 'sampled' in low or 'truncated' in low:
        return 'Showing part of this time range. Narrow it for a full total.'
    return ''


def build_reply(*, kind, message, qualification='', next_step='', source='activity',
                evidence_refs=(), actions=(), coverage='full', review_required=False,
                outcome='local_only', turn_id='', attempt_id='', state='answered',
                provenance=None, retry_allowed=False, earlier_answer=''):
    safe_source = source if source in ('activity', 'history', 'demo', 'note', 'general', 'screen', 'none') else 'none'
    safe_coverage = coverage if coverage in ('full', 'partial', 'none') else 'none'
    safe_outcome = outcome if outcome in VALID_OUTCOMES else 'local_only'
    safe_state = state if state in (
        'preparing', 'clarify', 'blocked', 'review', 'running', 'answered', 'failed', 'stopped'
    ) else 'answered'
    refs = []
    if isinstance(evidence_refs, Iterable) and not isinstance(evidence_refs, (str, bytes)):
        for ref in evidence_refs:
            if isinstance(ref, str) and ref and ref not in refs:
                refs.append(ref[:128])
            if len(refs) >= 16:
                break
    safe_actions = []
    for action in actions:
        if action in ALLOWED_ACTIONS and action not in safe_actions:
            safe_actions.append(action)
    out = {
        'kind': plain(kind, 40) or 'answer',
        'message': plain(message, 600),
        'qualification': plain(qualification, 300),
        'next_step': plain(next_step, 240),
        'source': safe_source,
        'evidence_refs': refs,
        'actions': safe_actions,
        'coverage': safe_coverage,
        'review_required': bool(review_required),
        'outcome': safe_outcome,
        'state': safe_state,
        'retry_allowed': bool(retry_allowed),
    }
    if turn_id:
        out['turn_id'] = plain(turn_id, 64)
    if attempt_id:
        out['attempt_id'] = plain(attempt_id, 64)
    if isinstance(provenance, dict):
        out['provenance'] = {
            'requested_writer': plain(provenance.get('requested_writer', 'off'), 32),
            'actual_writer': plain(provenance.get('actual_writer', 'off'), 32),
            'model': plain(provenance.get('model', ''), 120),
            'retrieval': plain(provenance.get('retrieval', ''), 64),
            'scope': plain(provenance.get('scope', ''), 64),
            'coverage': plain(provenance.get('coverage', safe_coverage), 32),
        }
    if earlier_answer:
        out['earlier_answer'] = plain(earlier_answer, 600)
    return out


def notice(kind, message, *, qualification='', next_step='', actions=(), source='none',
           coverage='none', outcome='local_only', turn_id='', attempt_id='',
           state='clarify', provenance=None, retry_allowed=False, earlier_answer=''):
    return build_reply(kind=kind, message=message, qualification=qualification,
                       next_step=next_step, source=source, actions=actions,
                       coverage=coverage, outcome=outcome, turn_id=turn_id,
                       attempt_id=attempt_id, state=state, provenance=provenance,
                       retry_allowed=retry_allowed, earlier_answer=earlier_answer)


def _place_name(row):
    return display_label(row.content or row.label, 120) if row else ''


def _when_text(at, *, reference_dt=None):
    dt = datetime.fromtimestamp(at)
    clock = dt.strftime('%H:%M')
    if reference_dt is not None and dt.date() != reference_dt.date():
        return f'{dt.strftime("%b %d")} at {clock}'
    return f'at {clock}'


def from_hybrid(*, context, answer, hits, decision=None, duration='', review_ticket=None,
                note='', saved=False):
    """Build the single authoritative view model from service-owned answer data."""
    if context.get('demo'):
        return build_reply(
            kind='demo',
            message='This is a fictional preview. No real activity was used.',
            qualification='Review the exact text before sending to the selected provider.' if review_ticket else '',
            source='demo',
            evidence_refs=[r.ref for r in hits],
            actions=('review_send',) if review_ticket else ('show_sources',),
            coverage='full',
            review_required=bool(review_ticket),
            outcome='review_pending' if review_ticket else 'local_only',
        )

    action = context.get('action', 'search')
    intent = context['query'].intent if context.get('query') else action
    stats = context.get('stats') or {}
    source = 'history' if saved else 'activity'
    partial = bool(context.get('partial') or stats.get('truncated_refs') or
                   stats.get('candidates', 0) > len(context.get('corpus') or hits) or
                   (stats.get('overview') or {}).get('partial'))
    coverage = 'partial' if partial else ('full' if hits or duration or stats.get('overview') else 'none')
    refs = [r.ref for r in hits if getattr(r, 'ref', '')]
    if not refs and context.get('members'):
        refs = [r.ref for r in (context.get('corpus') or ()) if getattr(r, 'ref', '')]
    warning = answer.fallback or context.get('warning', '')
    hosted = context.get('provider') in ('nvidia', 'openrouter', 'custom', 'gemini', 'claude') or context.get('scope', (None,)*7)[-2][1] in ('nvidia', 'openrouter', 'custom', 'gemini', 'claude')
    local_model = bool(context.get('semantic')) or 'minilm' in warning.casefold() or 'bge' in warning.casefold()
    outcome = context.get('outcome') or ('review_pending' if review_ticket else 'valid' if (decision and getattr(decision, 'evidence', ())) else 'local_only')
    qual = friendly_fallback(warning, hosted=hosted, local_model=local_model,
                             outcome=outcome if outcome not in ('local_only', 'review_pending', 'valid') else '')
    next_step = ''
    actions = []
    kind = 'answer'
    message = answer.fact
    ref_dt = context.get('now_dt')

    if context.get('choice'):
        kind = 'clarify'
        message = context['choice']
        qual = ''
        coverage = 'partial'
        actions = ['clarify']
    elif intent in ('main', 'interruptions'):
        kind = intent
        if hits:
            labels = ', '.join(_place_name(r) for r in hits)
            message = (f'You switched to {labels} in between.' if intent == 'interruptions'
                       else f'Your main activity looks like {labels}.')
        elif context.get('trace_group'):
            message = 'I didn’t see any other permitted window between those visits.'
        else:
            message = 'Which activity should I look at?'
        if context.get('trace_uncertain') and not qual:
            qual = 'Some nearby visits stayed unassigned.'
    elif 'related' in context and not decision:
        kind = 'relationship'
        message = ('These visits look related.' if context['related']
                   else 'I can’t tell if these belong to the same task.')
    elif stats.get('overview'):
        kind = 'summary'
        ov = stats['overview']
        if 'days' in ov:
            parts = [f'{day}: {format_duration(secs)}' for day, secs in ov['days'].items()]
            message = ' · '.join(parts)
            qual = qual or 'Measured active window time on separate local days.'
        else:
            visits = ov['visits']
            vword = 'visit' if visits == 1 else 'visits'
            if context.get('context_all') and visits:
                labels = ', '.join(display_label(group['label']) for group in ov['groups'][:3])
                duration_text = (' over ' + format_duration(ov['seconds']) if ov['seconds'] else '')
                message = f'I recorded {visits} {vword}{duration_text}.'
                if labels:
                    message += ' Windows included ' + labels + '.'
            elif visits:
                message = f'You had {visits} {vword} open for {format_duration(ov["seconds"])}.'
            else:
                message = 'I don’t have any saved visits for that time.'
            if ov['groups'] and (ov['seconds'] or not context.get('context_all')):
                top = ', '.join(f'{display_label(g["label"])} ({format_duration(g["seconds"])})'
                                for g in ov['groups'][:2])
                next_step = f'Most time: {top}.'
            if context.get('history_off_day'):
                qual = qual or 'I can only see this session because saved history is off.'
            elif ov.get('partial'):
                qual = qual or 'Some visits were grouped under Other because of the display limit.'
    elif action == 'duration' or ('measurement' in context and (action == 'duration' or duration)):
        kind = 'duration'
        m = context.get('measurement')
        if m is not None:
            secs = m['seconds']
            message = (f'That was your active window for {format_duration(secs)}.'
                       if secs else 'No active window time was recorded for that yet.')
            if m.get('possible'):
                count = len(context['resolution'].possible) if context.get('resolution') else 1
                noun = 'visit' if count == 1 else 'visits'
                qual = qual or f'{count} other {noun} might belong to it ({format_duration(m["possible"])}).'
        else:
            raw_fact = answer.fact.replace(' of recorded foreground time.', '')
            if raw_fact.startswith('No '):
                message = 'No active window time was recorded for that yet.'
            else:
                message = f'That was your active window for {raw_fact}.'
    elif action == 'continue' or (context.get('next') and not note):
        kind = 'next_step'
        saved_note = note or context.get('next', '')
        target = _place_name(hits[-1]) if hits else ''
        if saved_note and target:
            message = f'You saved a reminder to {saved_note} in {target}.'
        elif saved_note:
            message = f'Your saved next step is: {saved_note}.'
        elif hits and hits[-1].marked:
            message = f'You saved {target}, with no next-step note.'
        elif hits:
            message = f'You were last in {target}. No next-step note was saved.'
            next_step = 'Want to pick up there?'
        else:
            message = 'No saved next step yet. Choose Remember this to leave yourself a note.'
            actions = ['clarify']
    elif action == 'previous':
        kind = 'previous'
        if hits:
            message = f'Right before that, you had {_place_name(hits[-1])} open.'
            if note and 'gap' in note.casefold():
                qual = qual or 'There was a gap between these observations.'
        else:
            message = (note if note and 'gap' in note.casefold()
                       else 'I couldn’t find what was open right before that.')
            coverage = 'none'
    elif action == 'after':
        kind = 'after'
        if hits:
            message = f'Right after that, you opened {_place_name(hits[-1])}.'
        else:
            message = 'I couldn’t find what came right after that.'
            coverage = 'none'
    elif action == 'current':
        kind = 'current'
        if hits:
            row = hits[-1]
            name = _place_name(row)
            if context.get('live_active'):
                message = f'You’re currently looking at {name}.'
            else:
                message = f'The last window I saw was {name} {_when_text(row.at, reference_dt=ref_dt)}.'
        else:
            message = 'I don’t see an approved window in focus right now.'
            coverage = 'none'
    elif action in ('last', 'mark', 'object', 'app'):
        kind = 'recall'
        if hits:
            row = hits[-1]
            name = _place_name(row)
            if row.marked and action in ('last', 'mark'):
                message = f'You saved {name}.'
                if note:
                    next_step = f'Next up: {note}.'
                elif saved:
                    qual = qual or 'From earlier history.'
            elif action == 'app':
                message = f'The active app was {name}.'
            else:
                message = f'You had {name} open {_when_text(row.at, reference_dt=ref_dt)}.'
                if saved:
                    qual = qual or 'From earlier history.'
        else:
            message = 'I don’t have a saved visit for that time.'
            coverage = 'none'
    elif action == 'when':
        kind = 'when'
        if hits:
            row = hits[0] if 'first' in context['query'].words else hits[-1]
            when = _when_text(row.at, reference_dt=ref_dt)
            if note == 'partial':
                message = f'I only found a partial match: {_place_name(row)} {when}.'
                qual = qual or 'Some search terms were missing.'
            elif 'first' in context['query'].words:
                prefix = 'The first record I found is' if partial or saved else 'I first saw'
                message = f'{prefix} {_place_name(row)} {when}.'
            else:
                message = f'I last saw {_place_name(row)} {when}.'
        else:
            message = 'I couldn’t find when that appeared in this time range.'
            coverage = 'none'
    elif action == 'apps':
        kind = 'apps'
        apps = context.get('apps') or []
        message = f'You used {", ".join(apps)}.' if apps else 'No permitted apps matched.'
    elif action == 'recent_member':
        kind = 'recall'
        message = f'The latest match was {_place_name(hits[-1])}.' if hits else 'No matching visit found.'
    elif decision and getattr(decision, 'evidence', ()) and answer.interpretation:
        kind = 'answer'
        message = answer.interpretation.replace('\n', ' ')
        next_step = answer.suggestion
    elif context.get('recent_context') and hits:
        names = stats.get('apps', {})
        parts = []
        for row in hits:
            app = names.get(row.ref, '')
            label = _place_name(row)
            parts.append(f'{app} · {label}' if app and row.kind != 'app' else label)
        message = 'Recent windows in order\n' + '\n'.join(parts)
        if intent == 'relationship':
            qual = 'I couldn’t confirm that these windows were related.'
    elif not hits:
        coverage = 'none'
        if context.get('history_off_day'):
            message = 'I can only see this session because saved history is off.'
        else:
            message = 'I couldn’t find a match for that. Try a title or shorter phrase.'
        actions = ['clarify']
    else:
        if answer.interpretation:
            message = answer.interpretation
            next_step = answer.suggestion
        elif 'measurement' in context and context.get('resolution') and context['resolution'].possible:
            m = context['measurement']
            message = f'I found {_place_name(hits[-1])} ({format_duration(m["seconds"])} active).'
            count = len(context['resolution'].possible)
            noun = 'visit' if count == 1 else 'visits'
            qual = qual or f'{count} other {noun} might belong to it.'
        else:
            message = (f'I found {_place_name(hits[0])}.' if len(hits) == 1
                       else f'I found {len(hits)} matching visits.')
            next_step = answer.suggestion

    if (hits or context.get('members') or stats.get('overview')) and 'show_sources' not in actions:
        actions.append('show_sources')
    if review_ticket:
        actions.append('review_send')
    if partial and not qual:
        qual = 'Showing part of this time range.'
    if kind in ('duration', 'summary') and not saved and hits and not qual:
        qual = 'Measured in this live session only.'
    return build_reply(
        kind=kind,
        message=message,
        qualification=qual,
        next_step=next_step,
        source=source,
        evidence_refs=refs,
        actions=actions,
        coverage=coverage,
        review_required=bool(review_ticket),
        outcome=outcome,
    )
