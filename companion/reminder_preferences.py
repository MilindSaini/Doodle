"""Explicit preferences common to automatic return and away cues.

The owner must still check identity, current permissions, cancellation and
shared prompt limits. This module never authorizes a prompt or runs a timer.
"""
from dataclasses import dataclass, replace
from datetime import datetime

KEY = 'reminder-preferences'
VARIANT = '(uubuu)'
DELAYS = (10, 15, 20, 30, 45, 60)


@dataclass(frozen=True, slots=True)
class Preferences:
    return_minutes: int = 10
    away_minutes: int = 10
    quiet: bool = False
    start: int = 22 * 60
    end: int = 7 * 60

    def __post_init__(self):
        if any(type(t) is not int or t not in DELAYS
               for t in (self.return_minutes, self.away_minutes)):
            raise ValueError('Unsupported reminder interval')
        if type(self.quiet) is not bool or any(
                type(m) is not int or not 0 <= m < 1440 for m in (self.start, self.end)):
            raise ValueError('Invalid quiet hours')
        if self.quiet and self.start == self.end:
            raise ValueError('Choose different times or mute all suggestions.')

    def values(self):
        return (self.return_minutes, self.away_minutes, self.quiet, self.start, self.end)

    def is_quiet(self, local: datetime) -> bool:
        """Start inclusive, end exclusive. Caller supplies current local civil time."""
        if not self.quiet:
            return False
        minute = local.hour * 60 + local.minute
        return ((minute - self.start) % 1440) < ((self.end - self.start) % 1440)

    def longer(self, kind):
        minutes = self.threshold_ms(kind) // 60_000
        next_delay = next((delay for delay in DELAYS if delay > minutes), None)
        if next_delay is None:
            return None
        return replace(self, **{kind + '_minutes': next_delay})

    def threshold_ms(self, kind, *, quick=False):
        if kind not in ('return', 'away') or type(quick) is not bool:
            raise ValueError('Invalid reminder kind or profile')
        if quick:
            return 15_000
        return 60_000 * (self.return_minutes if kind == 'return' else self.away_minutes)


DEFAULT = Preferences()


def read_preferences(settings):
    """Return defaults for a legacy schema and None for damaged or unreadable data."""
    if settings is None:
        return None
    try:
        if not settings.props.settings_schema.has_key(KEY):
            return DEFAULT
        value = settings.get_value(KEY)
        if value.get_type_string() != VARIANT:
            return None
        fields = value.unpack()
        if type(fields) is not tuple or len(fields) != 5:
            return None
        return Preferences(*fields)
    except Exception:
        # This is a storage boundary. Never log preference contents.
        return None


def writable(settings):
    try:
        return settings.props.settings_schema.has_key(KEY) and settings.is_writable(KEY)
    except (AttributeError, TypeError, RuntimeError):
        return False


def apply_preferences(settings, value):
    """Explicit user action only. Save the entire validated schedule in one write."""
    from gi.repository import GLib
    if type(value) is not Preferences:
        raise ValueError('Expected validated reminder preferences')
    if not writable(settings):
        return False
    if read_preferences(settings) == value:
        return True
    return (settings.set_value(KEY, GLib.Variant(VARIANT, value.values()))
            and read_preferences(settings) == value)


def reset_preferences(settings):
    """Reset only this key, respecting any system defaults."""
    if not writable(settings):
        return False
    settings.reset(KEY)
    return (settings.get_user_value(KEY) is None and
            read_preferences(settings) is not None)


def parse_time(text):
    """24-hour HH:MM as displayed in the preferences editor."""
    if (not isinstance(text, str) or len(text) != 5 or text[2] != ':' or
            not text.isascii() or not (text[:2] + text[3:]).isdigit() or
            int(text[:2]) >= 24 or int(text[3:]) >= 60):
        raise ValueError('Enter times as HH:MM, for example 22:00 or 07:00.')
    return int(text[:2]) * 60 + int(text[3:])


def format_time(minutes):
    return f'{minutes // 60:02d}:{minutes % 60:02d}'
