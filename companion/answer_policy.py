"""Single authoritative writer and route policy for Ask Doodle. Pure stdlib."""
from dataclasses import dataclass
from hashlib import sha256
import json
import re

HOSTED = frozenset({'nvidia', 'openrouter', 'custom', 'gemini', 'claude'})
WRITERS = HOSTED | {'off', 'ollama'}
PERSONAL_TASKS = frozenset({'recall', 'duration', 'when', 'summary', 'activity', 'relationship', 'note_recall'})
TEXT_ONLY_TASKS = frozenset({'general', 'draft', 'plan'})

# Unambiguous explicit note-saving phrasing; never catches ordinary questions.
SAVE_NOTE_RE = re.compile(
    r'^(?:please\s+)?(?:remember(?:\s+that|\s+this|\s+to)?|save\s+(?:a\s+)?note(?:\s*:|\s+that|\s+to)?|'
    r'note\s+(?:that|to\s+self|down)?(?:\s*:)?|make\s+a\s+note(?:\s+to|\s+that)?|don[\'’]t\s+let\s+me\s+forget)\s+(.+)$',
    re.I,
)
NOTE_RECALL_RE = re.compile(
    r'\b(?:my\s+notes?|what\s+(?:did|was)\s+i\s+(?:note|write\s+down|want\s+to\s+check|need\s+to\s+remember|save\s+to\s+check|supposed\s+to\s+check)|'
    r'saved\s+note|session\s+note|did\s+i\s+leave\s+a\s+note)\b',
    re.I,
)
DRAFT_RE = re.compile(
    r'\b(?:turn\s+(?:that|this|it)\s+into|write\s+(?:a|an|me\s+a)\s+(?:short\s+)?(?:message|email|reply|draft|note)|'
    r'draft\s+(?:a|an|me)|rewrite|rephrase|make\s+(?:it|that|this)\s+(?:shorter|longer|warmer|more\s+\w+|clearer|simpler|politer|formal|casual))\b',
    re.I,
)
ALARM_RE = re.compile(
    r'\b(?:remind\s+me\s+(?:at|in|tomorrow|tonight|on)\b|set\s+(?:an?\s+)?(?:alarm|timer|reminder\s+for)\b)',
    re.I,
)
PERSONAL_CUE_RE = re.compile(
    r'\b(?:where\s+was\s+i|where\s+did\s+i|what\s+was\s+i|what\s+am\s+i|what\s+have\s+i\s+been|'
    r'how\s+long|when\s+did\s+i|before\s+|after\s+|previous|latest|last\s+(?:place|tab|window|activity|visit|app)|'
    r'summari[sz]e|summary|overview|my\s+(?:day|session|activity|activities|work|history|goal|mark|notes?)|'
    r'yesterday|today|this\s+(?:morning|afternoon|evening)|interrupted|interruptions|return\s+to|'
    r'leave\s+off|left\s+off|unfinished|continue|resume|connected|related|compare\s+days|marked|'
    r'which\s+(?:app|browser|activity|activities|document|tab|window))\b',
    re.I,
)
GENERAL_START_RE = re.compile(
    r'^(?:why\s+do|why\s+does|why\s+is|why\s+are|what\s+is\s+(?:a|an|the)\s+(?!this|that|it|my\b)|'
    r'what\s+are\s+(?!my\b|these\b|those\b)|how\s+do\s+(?!i\s+(?:pause|delete|clear|save|mark))|'
    r'how\s+does|explain\s+(?:how|why|what|the\s+concept\s+of)\s+|give\s+me\s+a?\s*\d|plan\s+a\s+|'
    r'compare\s+(?!my\b|these\b|those\b|today|yesterday)|help\s+me\s+(?:understand|draft|write|plan))\b',
    re.I,
)
SENSITIVE_REF_RE = re.compile(r'\b(?:it|that|this|those|them|above|earlier)\b', re.I)


@dataclass(frozen=True)
class WriterDecision:
    requested_writer: str
    actual_writer: str
    model: str
    mode: str  # 'builtin' | 'local_auto' | 'review_local' | 'review_hosted' | 'blocked'
    approval: str  # 'none' | 'local_auto' | 'review_required'
    blocked_reason: str = ''
    warning: str = ''
    can_use_builtin_once: bool = False
    policy_rev: str = ''
    mismatch_notice: str = ''
    provider_label: str = 'Built-in'


def provider_display(writer, model=''):
    if writer == 'ollama':
        short = model.split(':')[0].title() if model else 'Local model'
        return f'{short} · On this device'
    if writer == 'nvidia':
        short = model.split('/')[-1].split('-')[0].title() if model else 'NVIDIA'
        return f'{short} · NVIDIA'
    if writer in ('gemini', 'claude'):
        label = 'Google Gemini' if writer == 'gemini' else 'Anthropic Claude'
        return f'{model} · {label}' if model else label
    if writer == 'custom':
        return f'{model} · OpenAI-compatible' if model else 'OpenAI-compatible'
    if writer == 'openrouter':
        short = model.split('/')[-1].split(':')[0].title() if model else 'OpenRouter'
        return f'{short} · OpenRouter'
    return 'Built-in'


def policy_revision(writer, profile, *, sharing, summaries, general_cloud, notes_cloud, local_auto,
                    source_rev='', daily_limit=10, config_ok=True, pending_delete=False):
    payload = dict(
        w=writer,
        p={k: profile.get(k) for k in ('model', 'temperature', 'max_tokens', 'url', 'auth', 'paid')} if profile else None,
        sh=bool(sharing),
        sm=bool(summaries),
        gc=bool(general_cloud),
        nc=bool(notes_cloud),
        la=bool(local_auto),
        sr=str(source_rev),
        dl=int(daily_limit),
        ok=bool(config_ok),
        pd=bool(pending_delete),
    )
    raw = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return sha256(raw).hexdigest()[:16]


def classify_task(text, *, action='search', has_prior_draft=False, has_prior_subject=False,
                  prior_sensitivity='none', explicit_note_target=False):
    """Classify user text before any desktop/archive fetch. Never runs an LLM."""
    q = (text or '').strip()
    if action == 'demo':
        return 'demo'
    if action == 'summary':
        return 'summary'
    if action in ('last', 'mark', 'object', 'current'):
        return 'recall'
    if action == 'duration':
        return 'duration'
    if action == 'compare':
        return 'relationship'
    if not q:
        return 'clarify'
    if ALARM_RE.search(q):
        return 'unsupported_alarm'
    if SAVE_NOTE_RE.match(q) and not q.endswith('?'):
        return 'note_save'
    if re.match(r'^(?:ask|call|buy|bring|pick up|check|book|pack|collect|pay|email|contact)\s+', q, re.I) and not q.endswith('?'):
        return 'note_save'
    if NOTE_RECALL_RE.search(q) and not DRAFT_RE.search(q):
        return 'note_recall'
    if DRAFT_RE.search(q):
        return 'draft'
    if re.search(r'\bwhat (?:did|does) .+ say\b|\bwhat(?:\'s| is) in (?:it|that|this|there)\b|'
                 r'\bwhat is (?:this|that) (?:document|file|pdf|page) about\b|\bread (?:it|that|this|the text|the page)\b', q, re.I):
        return 'contents_unavailable'
    if re.match(r'^(?:explain|expand on|tell me more about|what about|why is|how does)\s+(?:it|this|that|them|those)\b', q, re.I):
        return 'followup'
    if not PERSONAL_CUE_RE.search(q) and not re.search(r'\b(?:my|i|me|this|that|it|these|those|here|there|earlier)\b', q, re.I):
        if re.match(r'^(?:what is|who is|what causes|define|describe|how can|can you explain)\s+', q, re.I):
            return 'general'
    # Explicit general question overrides unrelated prior activity if no pronoun refers back.
    if GENERAL_START_RE.search(q) and not PERSONAL_CUE_RE.search(q) and not explicit_note_target:
        return 'general'
    # Short follow-ups like "Explain that" inherit sensitivity from prior turn.
    if SENSITIVE_REF_RE.search(q) and (has_prior_draft or has_prior_subject) and not PERSONAL_CUE_RE.search(q):
        if prior_sensitivity == 'draft' or has_prior_draft:
            return 'draft'
        if has_prior_subject:
            return 'recall'
    if re.match(r'^(?:give me|create|make|suggest)\s+(?:a |an )?(?:\d+[- ]\w+\s+)?(?:[\w-]+ ){0,3}plan\b', q, re.I) and not re.search(r'\b(?:my|that|this|it|earlier)\b', q, re.I):
        return 'general'
    if PERSONAL_CUE_RE.search(q):
        if re.search(r'\b(?:summari[sz]e|summary|overview)\b', q, re.I):
            return 'summary'
        if re.match(r'^\s*how (?:long|much time)\b|daily total|total time|time spent|foreground time', q, re.I):
            return 'duration'
        if re.match(r'^\s*(?:when |what time |at what time )', q, re.I) or 'first seen' in q.casefold() or 'last seen' in q.casefold():
            return 'when'
        if re.search(r'\b(?:connected|related|interrupted|interruptions|before|after|previous)\b', q, re.I):
            return 'relationship'
        return 'recall'
    return 'activity'


def note_words(text):
    ignore = set('what did want check note notes saved remember session leave write down supposed '
                 'the for about show list was need see please all have any'.split())
    return set(re.findall(r'\w{3,}', text.casefold())) - ignore


def extract_note_text(text):
    m = SAVE_NOTE_RE.match((text or '').strip())
    return m.group(1).strip() if m else (text or '').strip()


def resolve_writer(*, writer_setting, config, config_ok=True, pending_delete=False,
                   task='activity', sharing=False, summaries=False,
                   general_cloud=False, notes_cloud=False, local_auto=False,
                   source_kind='none', has_eligible_evidence=True,
                   broader_only=False, source_rev='', force_builtin_once=False):
    """Resolve the single authoritative writer for this attempt."""
    requested = writer_setting if writer_setting in WRITERS else 'off'
    profiles = (config or {}).get('profiles') or {}
    profile = profiles.get(requested) if requested != 'off' else None
    model = (profile or {}).get('model', '')
    legacy_default = (config or {}).get('default_provider', 'rules')
    mismatch = ''
    if config_ok and legacy_default not in ('rules', requested):
        mismatch = (f'Older default ({legacy_default}) differs from Ask Answers ({requested}). '
                    'Ask keeps using your Answers choice.')
    daily_limit = (config or {}).get('daily_request_limit', 10)
    rev = policy_revision(requested, profile, sharing=sharing, summaries=summaries,
                          general_cloud=general_cloud, notes_cloud=notes_cloud,
                          local_auto=local_auto, source_rev=source_rev,
                          daily_limit=daily_limit, config_ok=config_ok,
                          pending_delete=pending_delete)
    if pending_delete:
        return WriterDecision(requested, 'off', model, 'blocked', 'none',
                              blocked_reason='pending_deletion',
                              warning='A deletion is pending review or completion. Wait until it finishes.',
                              can_use_builtin_once=False, policy_rev=rev, mismatch_notice=mismatch)
    if not config_ok:
        return WriterDecision(requested, 'off', model, 'blocked', 'none',
                              blocked_reason='config_unavailable',
                              warning='Could not read answer settings. Open Answers to check your setup.',
                              can_use_builtin_once=False, policy_rev=rev, mismatch_notice=mismatch)
    if force_builtin_once or requested == 'off':
        return WriterDecision(requested, 'off', '', 'builtin', 'none',
                              policy_rev=rev, mismatch_notice=mismatch,
                              provider_label='Built-in')
    if not profile:
        return WriterDecision(requested, 'off', '', 'blocked', 'none',
                              blocked_reason='profile_missing',
                              warning=f'Finish setting up {requested} under Answers before sending.',
                              can_use_builtin_once=task in PERSONAL_TASKS,
                              policy_rev=rev, mismatch_notice=mismatch,
                              provider_label=provider_display(requested))
    # Explicit per-purpose authorization checks. Never silently swap writers.
    if requested in HOSTED:
        if task == 'summary' and not (sharing and summaries):
            return WriterDecision(requested, 'off', model, 'blocked', 'none',
                                  blocked_reason='summaries_off' if sharing else 'sharing_off',
                                  warning=('Online summaries are off under Answers.'
                                           if sharing else 'Online sharing is off under Answers.'),
                                  can_use_builtin_once=True, policy_rev=rev, mismatch_notice=mismatch,
                                  provider_label=provider_display(requested, model))
        if source_kind == 'note' and not notes_cloud:
            return WriterDecision(requested, 'off', model, 'blocked', 'none',
                                  blocked_reason='notes_cloud_off',
                                  warning=('Sending manual notes online is off. To share this note, turn on Allow manual notes online '
                                           'in Answers, then retry and review the selected text before Send once. '
                                           'You can switch it off again afterward.'),
                                  can_use_builtin_once=True, policy_rev=rev, mismatch_notice=mismatch,
                                  provider_label=provider_display(requested, model))
        if task in ('general', 'draft', 'plan') and source_kind in ('none', 'general', 'draft'):
            if not general_cloud:
                return WriterDecision(requested, 'off', model, 'blocked', 'none',
                                      blocked_reason='general_cloud_off',
                                      warning='Sending general questions online is off. Enable it under Answers.',
                                      can_use_builtin_once=False, policy_rev=rev, mismatch_notice=mismatch,
                                      provider_label=provider_display(requested, model))
        elif source_kind == 'activity' and not sharing:
            return WriterDecision(requested, 'off', model, 'blocked', 'none',
                                  blocked_reason='sharing_off',
                                  warning='Online sharing is off. Enable it under Answers or use Built-in once.',
                                  can_use_builtin_once=True, policy_rev=rev, mismatch_notice=mismatch,
                                  provider_label=provider_display(requested, model))
        if source_kind == 'activity' and broader_only:
            return WriterDecision(requested, 'off', model, 'blocked', 'none',
                                  blocked_reason='broader_excluded',
                                  warning='Broader-session titles stay on this device and cannot be sent online.',
                                  can_use_builtin_once=True, policy_rev=rev, mismatch_notice=mismatch,
                                  provider_label=provider_display(requested, model))
        if source_kind == 'activity' and not has_eligible_evidence:
            return WriterDecision(requested, 'off', model, 'blocked', 'none',
                                  blocked_reason='no_eligible_sources',
                                  warning='No eligible records can be sent online for this question.',
                                  can_use_builtin_once=True, policy_rev=rev, mismatch_notice=mismatch,
                                  provider_label=provider_display(requested, model))
        return WriterDecision(requested, requested, model, 'review_hosted', 'review_required',
                              policy_rev=rev, mismatch_notice=mismatch,
                              provider_label=provider_display(requested, model))

    # Local Ollama path: verified local-only completion model.
    if source_kind == 'activity' and broader_only:
        return WriterDecision(requested, 'off', model, 'blocked', 'none',
                              blocked_reason='broader_excluded',
                              warning='Broader-session titles stay out of model requests.',
                              can_use_builtin_once=True, policy_rev=rev, mismatch_notice=mismatch,
                              provider_label=provider_display(requested, model))
    if source_kind == 'activity' and not has_eligible_evidence:
        return WriterDecision(requested, 'off', model, 'blocked', 'none',
                              blocked_reason='no_eligible_sources',
                              warning='No eligible records for model generation.',
                              can_use_builtin_once=True, policy_rev=rev, mismatch_notice=mismatch,
                              provider_label=provider_display(requested, model))
    if local_auto and source_kind != 'note':
        return WriterDecision(requested, 'ollama', model, 'local_auto', 'local_auto',
                              policy_rev=rev, mismatch_notice=mismatch,
                              provider_label=provider_display('ollama', model))
    return WriterDecision(requested, 'ollama', model, 'review_local', 'review_required',
                          policy_rev=rev, mismatch_notice=mismatch,
                          provider_label=provider_display('ollama', model))
