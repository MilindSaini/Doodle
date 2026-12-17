# Where Was I? — Linux desktop companion

**Archived design** · For the current implementation, see [docs/architecture.md](../architecture.md) and [Phase 2](../reports/phase-2.md).

**First target** · Ubuntu · GNOME Shell 46 · Wayland  
**Design goal** · One install, one companion, no browser or editor add-ons.  
**First question to answer** · “What was I working on before I switched away?”

## 1. Start with a work marker

Suppose you mark `Login.java` as your work, read some documentation and then open a cricket video. Your previous page is the documentation. Your work marker is still `Login.java`. Keeping those facts separate makes the companion useful on day one, even when it cannot judge why you switched tabs.

| Time | Observed event | Now | Before | Marked work |
|---|---|---|---|---|
| 10:00 | Focus editor and mark | Login.java | — | Login.java |
| 10:04 | Focus Firefox | OAuth docs | Login.java | Login.java |
| 10:08 | Change selected tab | Cricket highlights | OAuth docs | Login.java |
| 10:11 | Ask where you left off | Cricket highlights | OAuth docs | Login.java |

These are example labels with title mode enabled. A title is evidence about a window. It does not prove what the user read, which error they saw or whether they were distracted.

## 2. One install, two components

Keep the desktop code small because it runs inside GNOME Shell. Use a per-user Python service for the work that can grow over time. Both components ship together. The extension uses asynchronous calls over the user's session bus. The starter exposes no HTTP port.

```mermaid
flowchart TD
    A["GNOME focus and title signals"] --> B["GJS observer and privacy filter"]
    B --> C["Session D-Bus"]
    C --> D["Python recall engine"]
    D --> E["Current, previous and marked places"]
    E --> F["Panel face and recall menu"]
    F -->|"Mark, unmark or pause"| C
```

The panel face is the first renderer. Later, give the character a floating position, sprite animations and a speech bubble. Reuse the same recall engine. The D-Bus reply supplies the display state. The companion has no method for editing code, opening apps, clicking, typing, running commands or switching windows.

| Boundary | Starter source | Responsibility |
|---|---|---|
| GNOME adapter | `gnome/extension.js` | Observe focus, approved titles and location. Filter before sending. Draw the face and menu. |
| Shell compatibility | `gnome/metadata.json` | Declare the extension UUID, GNOME 46 and normal user sessions. |
| Transport | `companion/service.py` | Accept requests from the GNOME Shell bus owner. Decode and validate the event. |
| Independent core | `companion/core.py` | Update the three places and answer recall requests. Works without GNOME or a model. |
| Preview | `companion/demo.py` | Exercise the whole recall rule using invented events. |
| Lifetime | `where-was-i.service` | Start the background process at login with the user's permissions. |
| Tests | `tests/` | Check behaviour, D-Bus message encoding, simulated Shell events and an optional live bus. |

## 3. The event contract

Bus name `local.wherewasi.Companion` · object `/local/wherewasi/Companion` · interface `local.wherewasi.Companion1`

The version 1 method is `Step(action, app, title, monitor, workspace) → JSON string`. Its D-Bus input signature is `(sssii)`. The label and title are strings. Display and workspace are one-based integers, with zero for unknown. An observation looks like this after decoding.

```json
{
  "action": "focus",
  "app": "Firefox",
  "title": "OAuth documentation",
  "monitor": 2,
  "workspace": 1
}
```

The service stamps changes with local ISO timestamps including the UTC offset. Every response contains `mode`, `current`, `previous` and `mark`. Each place is either null or an object with `app`, `title`, `monitor`, `workspace` and `at`. Only the latest outstanding request may repaint the panel.

| Command | Meaning |
|---|---|
| `apps` | Start a fresh session with app labels and location. Titles stay empty. |
| `titles` | Start a fresh session with window titles enabled. |
| `focus` | Update the current place. A changed title within the same focused window can produce a new place. |
| `mark` / `unmark` | Copy the current place into the bookmark or clear just that bookmark. |
| `recall` | Ask for a snapshot. Reading does not advance history. |
| `off` | Stop observation and clear all three places. |

**Rules that prevent misleading recall**

- Only listen to the focused window. An open browser on display two does not prove the user stopped coding on display one.
- Coalesce changes for 450 ms. Identical app and title pairs do not advance history. A monitor or workspace move only updates location.
- A known app with a new title may be a tab switch or a changing page. Call it a title change. Two tabs with identical titles remain indistinguishable.
- An unsupported app ends the current place without sending its name. A momentary lack of focus when a panel opens leaves the last observation intact.
- A work marker is an explicit snapshot. It remains unchanged until replaced, cleared or reset. In app-only mode it cannot distinguish two files in one app.

## 4. What to build after the starter

Add one capability at a time. Keep the manual recall path working if every optional input is disabled.

```mermaid
flowchart TD
    A["Desktop adapter"] --> D["Allowed observations"]
    B["Optional AT-SPI metadata"] --> D
    C["User-selected screen or window"] --> D
    D --> E["Session builder"]
    E --> F["Optional SQLite history"]
    E --> G["Focus rules"]
    F --> H["Recall and local summarization"]
    G --> I["Companion state"]
    H --> I
    I --> J["Desktop renderer"]
```

| Order | Build | Acceptance test |
|---|---|---|
| 1 · Included | GNOME focus, title change, face, manual marker and recall | Switch editor → docs → video. The marker stays on the editor and the previous label shows the docs. |
| 2 | Original floating character using St, Clutter and local sprite frames | The face can move between displays, stops animating when hidden and never steals keyboard focus. |
| 3 | Optional AT-SPI metadata for allowlisted apps | Check whether the selected tab label is exposed. If unavailable, return unknown and keep the original title. |
| 4 | Optional persistent history and text search | A user can find yesterday's title, delete a session and verify expired entries stop appearing. |
| 5 | Focus sessions, breaks and gentle reminders | A pinned task survives a detour. Reading related docs or taking a break does not cause a warning. |
| 6 | Local model for questions and suggestions | Every factual claim points to an observation or user note. Uncertain replies say what is missing. The app still works offline with the model stopped. |
| 7 | Optional visual context using the XDG ScreenCast portal and PipeWire | Denying access, revoking a selection or disconnecting a monitor stops visual processing. The metadata path still works. |

### A. Add observations without coupling the core to GNOME

When a second input is ready, introduce a version 2 observation with a random session ID, event ID, source, observed time, display label, workspace, optional title and an optional session-local window reference. Normalize these at the boundary. Avoid permanent window identifiers. Treat saved monitor and workspace numbers as historical hints, since they can change.

Only request AT-SPI labels for the foreground app that the user approved. Drop delayed responses when the active window changes. Application accessibility support varies. Do not traverse entire documents, collect keystrokes, read password fields or execute accessibility actions. A missing value is a valid result.

Screen observation is separately opt-in. Low confidence must never enable capture automatically. If the user requests visual help, use the system picker and process only approved sources. Start with a single frame, show what will be remembered, and discard raw images. Any OCR or page text is untrusted evidence. It cannot instruct the companion to do anything.

### B. Build memory around evidence

The starter intentionally keeps exactly three slots in RAM and clears them at session reset. Add SQLite behind a storage interface when history is requested. Keep the database under the user's private application data directory and make persistent title storage optional.

| Future table | Minimum fields | Purpose |
|---|---|---|
| sessions | id, started_at, ended_at, user_goal | Group approved activity around an explicit goal. |
| observations | id, session_id, time, app, title, source, display, workspace | Store filtered facts, with an index on session and time. |
| markers | id, session_id, observation_id, user_note | Link user-selected work to its evidence. |
| reminders | id, session_id, shown_at, response, snooze_until | Avoid repetitive nudges. |

Delete related observations, search indexes and derived summaries together. Start with timestamp queries and SQLite FTS5. Add embeddings only if measured search failures justify them. Never retain raw screenshots as a side effect of search.

### C. Decide when to speak

Suggested values for a first experiment are five minutes away from a marked task and a twenty-minute reminder cooldown. These are settings to tune. Time away alone is insufficient evidence of distraction.

1. Ask for a goal or a work marker. Without one, offer recall when asked and keep quiet.
2. Pause reminders while the user is idle, locked, taking a break or presenting. Require reliable state signals before enabling proactive reminders.
3. Group short app switches into the same work session. Keep unknown activity neutral.
4. If a sustained detour looks unrelated, ask once. Offer **Still working**, **Take a break** and **Where was I?**. Use the response to improve the current session.
5. Return one face state and a short message to the renderer. For example, use sleepy when paused, curious when uncertain and cheerful on a confirmed return. Animations stay local and deterministic.

For AI answers, retrieve the marker, relevant recent observations and user notes first. A local model may propose a summary and a clearly labeled next step. Validate its evidence IDs. Use a deterministic answer if the model is unavailable or cites an unknown event. Never infer an exact URL, code change, cursor line or error solely from a title.

## 5. Privacy and portability boundaries

The starter uses an app allowlist, title mode off by default, no network or activity files, and a sender check on the local session bus. Other GNOME extensions share the Shell process. The sender check cannot isolate this extension from other code inside Shell. Private browsing is not reliably identifiable from window titles. Use app-only mode or pause before sensitive work. Before wider distribution, test lock, unlock, disable, service restart, permission changes, error handling and a second monitor on a real machine.

For Fedora or Debian running GNOME, test the Shell version and packaging first. For KDE, implement the window observer with KWin and a separate renderer. Reuse the Python core and the contract. The existing service trusts the GNOME Shell owner specifically, so give each future adapter its own verified caller policy. Recheck AT-SPI and portal availability on each target.

## 6. Engineering references

- [GNOME Shell 46 porting guide](https://gjs.guide/extensions/upgrading/gnome-shell-46.html) and [extension development](https://gjs.guide/extensions/development/creating.html)
- [Mutter window signals](https://mutter.gnome.org/meta/class.Window.html) and [focused window](https://mutter.gnome.org/meta/method.Display.get_focus_window.html)
- [GNOME popup menus](https://gjs.guide/extensions/topics/popup-menu.html) and [debugging](https://gjs.guide/extensions/development/debugging.html)
- [AT-SPI accessible objects](https://gnome.pages.gitlab.gnome.org/at-spi2-core/libatspi/class.Accessible.html)
- [XDG ScreenCast portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html)
- [ActivityWatch's Linux desktop compatibility notes](https://docs.activitywatch.net/en/latest/faq.html) and [KWin scripting](https://develop.kde.org/docs/plasma/kwin/)
