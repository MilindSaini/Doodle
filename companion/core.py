"""Pure Python recall logic. No desktop, network, model or file dependencies."""
from dataclasses import asdict, dataclass
from datetime import datetime
import re
from typing import Callable
from .adapters import WEB

# Only the GNOME adapter knows how to translate desktop IDs into these names.
APPS = frozenset({"VS Code", "Chrome", "Chromium", "Firefox", "Files"})
PRIVATE = re.compile(r"incognito|inprivate|private (window|browsing|tab)|password|keyring|"
                     r"(?a:\b(?:(?:nvapi|sk)-|AIza|AQ\.)[\w.-]{16,})", re.I)
LINK = re.compile(r"(?:https?|file)://\S+", re.I)


def clean_title(title: str) -> str | None:
    """None signals a private gap. An empty title still allows the app name."""
    text = " ".join("".join(c if c.isprintable() else " " for c in title).split())
    if PRIVATE.search(text):
        return None
    return LINK.sub("[link]", text)[:120]


@dataclass(frozen=True)
class Place:
    app: str
    title: str
    monitor: int      # 1-based for display, 0 if unknown
    workspace: int    # 1-based for display, 0 if unknown
    at: str           # local time when this place last changed


def local_time() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class Recall:
    """Keep at most three places. A user mark survives temporary detours."""

    def __init__(self, clock: Callable[[], str] = local_time):
        self.clock = clock
        self.reset()

    def reset(self, mode: str = "off") -> None:
        self.mode = mode
        self.current: Place | None = None
        self.previous: Place | None = None
        self.mark: Place | None = None

    def observe(self, app: str, title: str, monitor: int, workspace: int) -> None:
        if self.mode == "off":
            return
        allowed = app in APPS
        title = clean_title(title) if allowed and self.mode == "titles" else ""
        if not allowed or title is None:
            if self.current:
                self.previous = self.current
            self.current = None
            return
        if WEB.search(app):
            title = ''
        old = self.current
        location = (max(0, monitor), max(0, workspace))
        if old and (old.app, old.title) == (app, title):
            if (old.monitor, old.workspace) == location:
                return
            # Moving a window is not a new task.
        elif old:
            self.previous = old
        elif self.previous and (self.previous.app, self.previous.title) == (app, title):
            # Returning across an anonymous gap cannot establish a distinct task.
            self.previous = None
        self.current = Place(app, title, *location, self.clock())

    def step(self, action: str, app: str = "", title: str = "",
             monitor: int = 0, workspace: int = 0) -> dict:
        if action in ("off", "apps", "titles"):
            self.reset(action)  # Also purges when reducing permissions.
        elif action == "focus":
            self.observe(app, title, monitor, workspace)
        elif action == "mark":
            if self.current:
                self.mark = self.current
        elif action == "unmark":
            self.mark = None
        elif action != "recall":
            raise ValueError("Unknown action")
        return {
            "mode": self.mode,
            "current": asdict(self.current) if self.current else None,
            "previous": asdict(self.previous) if self.previous else None,
            "mark": asdict(self.mark) if self.mark else None,
        }
