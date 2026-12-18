"""Projection for already fetched Doodle 4.1 history rows. Never opens a DB."""
from dataclasses import dataclass
from .engine import Evidence, MAX_ROWS, clean


@dataclass(frozen=True)
class Permission:
    local: bool = False
    cloud: bool = False
    title: bool = False
    selection: bool = False


def project(rows, policy):
    """policy(row) returns current effective permissions, checked in trusted service code."""
    count = 0
    for row in rows:
        if row.get("activity") != "foreground" or not row.get("app_id"):
            continue
        p = policy(row)
        if not isinstance(p, Permission) or p.local is not True:
            continue
        label = row.get("app")
        if p.title is True and row.get("source") in ("window_title", "selected_label"):
            label = row.get("title") or label
            if p.selection is True and row.get("source") == "selected_label":
                label = row.get("tab_label") or label
        text = clean(label)
        if text:
            count += 1
            yield Evidence(row["id"], row["start_s"], text, allowed=True,
                           cloud_allowed=p.cloud is True, marked=row.get("marked") == 1)
            if count >= MAX_ROWS:
                break
