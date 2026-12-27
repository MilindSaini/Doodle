"""Service-owned bounded RAM conversation, retry, and session-note state. Pure stdlib."""
from collections import deque
from dataclasses import dataclass, field
import time
from uuid import uuid4

MAX_TURNS = 6
MAX_BYTES = 12288
TURN_TTL = 600
MAX_SESSION_NOTES = 16
MAX_NOTE_LEN = 160


def new_id():
    return str(uuid4())


@dataclass
class SessionNote:
    note_id: str
    text: str
    created_at: float
    activity_ref: str = ''
    sensitivity: str = 'note'

    def to_view(self):
        return {
            'id': self.note_id,
            'text': self.text,
            'created_at': int(self.created_at),
            'storage': 'session',
            'activity_ref': self.activity_ref or None,
        }


@dataclass
class TurnRecord:
    turn_id: str
    attempt_id: str
    question: str
    task: str
    state: str  # 'preparing'|'clarify'|'blocked'|'review'|'running'|'answered'|'failed'|'stopped'
    created_mono: float
    expires_wall: float
    evidence_refs: tuple = ()
    source_kind: str = 'none'  # 'none'|'general'|'note'|'activity'|'draft'
    bounds: dict = field(default_factory=dict)
    exclusions: frozenset = frozenset()
    choices: list = field(default_factory=list)
    source_text: str = ''
    draft_text: str = ''
    last_valid_message: str = ''
    last_valid_reply: dict | None = None
    last_valid_source: dict | None = None
    policy_rev: str = ''
    parent_turn: str = ''
    retryable: bool = False
    is_write_action: bool = False
    requested_writer: str = 'off'
    actual_writer: str = 'off'
    model: str = ''

    def byte_size(self):
        import json
        return len(json.dumps(self.__dict__, default=list, ensure_ascii=False).encode())


class ConversationState:
    """One bounded in-memory store for session notes, turns, and latest retry."""

    def __init__(self, *, wall=time.time, mono=time.monotonic):
        self.wall = wall
        self.mono = mono
        self.notes = deque(maxlen=MAX_SESSION_NOTES)
        self.turns = deque()
        self.active_turn_id = ''
        self.active_attempt_id = ''
        self.revision = new_id()

    def clear(self, *, keep_notes=False):
        self.turns.clear()
        self.active_turn_id = ''
        self.active_attempt_id = ''
        if not keep_notes:
            self.notes.clear()
        self.revision = new_id()

    def clear_notes(self):
        self.notes.clear()
        self.revision = new_id()

    def prune(self):
        now_m = self.mono()
        now_w = self.wall()
        kept = deque()
        for t in self.turns:
            if (now_m - t.created_mono) < TURN_TTL and t.expires_wall > now_w:
                kept.append(t)
        self.turns = kept
        while len(self.turns) > MAX_TURNS or self._bytes() > MAX_BYTES:
            if not self.turns:
                break
            self.turns.popleft()
        if self.active_turn_id and not any(t.turn_id == self.active_turn_id for t in self.turns):
            self.active_turn_id = ''
            self.active_attempt_id = ''

    def _bytes(self):
        return sum(t.byte_size() for t in self.turns)

    def add_session_note(self, text, *, activity_ref=''):
        cleaned = (text or '').strip()
        if not cleaned or len(cleaned) > MAX_NOTE_LEN:
            raise ValueError('Note must be 1 to 160 characters.')
        if len(self.notes) >= MAX_SESSION_NOTES:
            raise ValueError('Session notes are full (16 max). Save or clear one first.')
        note = SessionNote(note_id=new_id(), text=cleaned, created_at=self.wall(),
                           activity_ref=activity_ref or '')
        self.notes.append(note)
        self.revision = new_id()
        return note

    def delete_session_note(self, note_id):
        before = len(self.notes)
        self.notes = deque((n for n in self.notes if n.note_id != note_id), maxlen=MAX_SESSION_NOTES)
        if len(self.notes) != before:
            self.invalidate_sources((note_id,))
            return True
        return False

    def list_notes(self):
        return [n.to_view() for n in reversed(self.notes)]

    def search_notes(self, query=''):
        q = (query or '').casefold().strip()
        if not q:
            return list(reversed(self.notes))
        from .answer_policy import note_words
        words = note_words(q)
        hits = []
        for n in reversed(self.notes):
            low = n.text.casefold()
            if not words or any(w in low for w in words):
                hits.append(n)
        return hits

    def start_turn(self, *, question, task, source_kind='none', evidence_refs=(), bounds=None,
                   exclusions=(), policy_rev='', parent_turn='', expires_wall=None,
                   retryable=False, is_write_action=False, requested_writer='off', model=''):
        self.prune()
        turn = TurnRecord(
            turn_id=new_id(),
            attempt_id=new_id(),
            question=(question or '')[:300],
            task=task,
            state='preparing',
            created_mono=self.mono(),
            expires_wall=min(expires_wall, self.wall()+TURN_TTL) if expires_wall is not None else self.wall()+TURN_TTL,
            evidence_refs=tuple(evidence_refs),
            source_kind=source_kind,
            bounds=dict(bounds or {}),
            exclusions=frozenset(exclusions),
            policy_rev=policy_rev,
            parent_turn=parent_turn,
            retryable=bool(retryable and not is_write_action),
            is_write_action=bool(is_write_action),
            requested_writer=requested_writer,
            model=model,
        )
        for previous in self.turns:
            previous.retryable = False
        self.turns.append(turn)
        self.active_turn_id = turn.turn_id
        self.active_attempt_id = turn.attempt_id
        while len(self.turns) > MAX_TURNS or self._bytes() > MAX_BYTES:
            if len(self.turns) <= 1:
                break
            self.turns.popleft()
        self.revision = new_id()
        return turn

    def get_turn(self, turn_id):
        self.prune()
        return next((t for t in self.turns if t.turn_id == turn_id), None)

    def latest_turn(self):
        self.prune()
        # Losing the referenced turn must not retarget a pronoun to an older note.
        return self.turns[-1] if self.turns and self.turns[-1].turn_id == self.active_turn_id else None

    def latest_draft(self):
        self.prune()
        for t in reversed(self.turns):
            if t.draft_text:
                return t
        return None

    def new_attempt(self, turn_id, *, requested_writer=None, model=None, policy_rev=None):
        turn = self.get_turn(turn_id)
        if not turn or turn.is_write_action or not turn.retryable:
            return None
        turn.attempt_id = new_id()
        turn.state = 'preparing'
        if requested_writer is not None:
            turn.requested_writer = requested_writer
        if model is not None:
            turn.model = model
        if policy_rev is not None:
            turn.policy_rev = policy_rev
        self.active_turn_id = turn.turn_id
        self.active_attempt_id = turn.attempt_id
        self.revision = new_id()
        return turn

    def is_current(self, turn_id, attempt_id):
        self.prune()
        return bool(turn_id and attempt_id and turn_id == self.active_turn_id
                    and attempt_id == self.active_attempt_id)

    def finish_attempt(self, turn_id, attempt_id, *, state, message='', reply=None,
                       source=None, draft_text='', choices=None, actual_writer='off',
                       model='', retryable=None, evidence_refs=None):
        if not self.is_current(turn_id, attempt_id):
            return False
        turn = self.get_turn(turn_id)
        if not turn:
            return False
        turn.state = state
        turn.actual_writer = actual_writer
        if model:
            turn.model = model
        if evidence_refs is not None:
            turn.evidence_refs = tuple(evidence_refs)
        if choices is not None:
            turn.choices = list(choices)
        if retryable is not None:
            turn.retryable = bool(retryable and not turn.is_write_action)
        if state == 'answered':
            if message:
                turn.last_valid_message = message[:1200]
            if reply is not None:
                turn.last_valid_reply = dict(reply)
            if source is not None:
                turn.last_valid_source = dict(source)
            if draft_text:
                turn.draft_text = draft_text[:1200]
        self.revision = new_id()
        self.prune()
        return True

    def invalidate_sources(self, revoked_refs):
        bad = set(revoked_refs)
        if not bad:
            return
        self.turns = deque(
            (t for t in self.turns if not (bad & set(t.evidence_refs))),
        )
        if self.active_turn_id and not any(t.turn_id == self.active_turn_id for t in self.turns):
            self.active_turn_id = ''
            self.active_attempt_id = ''
        self.revision = new_id()
