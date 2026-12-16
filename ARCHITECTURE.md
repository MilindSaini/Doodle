# Doodle · Where Was I? — Linux desktop companion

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
    F -->|"Confirmed moods and requested answers"| G["Doodle on Shell chrome"]
    G -->|"Explicit recall or open controls"| F
    H["Local visual preferences"] --> G
```

The panel and Doodle share one recall engine. The panel stays available when the character is hidden. The extension translates confirmed replies into cosmetic events. The companion has no method for editing code, opening apps, clicking, typing, running commands or switching windows.

| Boundary | Source | Responsibility |
|---|---|---|
| GNOME adapter | `gnome/extension.js` | Observe focus, approved titles and location. Filter before sending. Draw the face and menu. |
| Character | `gnome/character/` | Playback, movement, interaction, native sprites and explicit speech. |
| Preferences | `gnome/schemas/` | Visual settings only, separate from the service session. |
| Shell compatibility | `gnome/metadata.json` | Declare the extension UUID, GNOME 46 and normal user sessions. |
| Transport | `companion/service.py` | Accept requests from the GNOME Shell bus owner. Decode and validate the event. |
| Independent core | `companion/core.py` | Update the three places and answer recall requests. Works without GNOME or a model. |
| Preview | `companion/demo.py` | Exercise the whole recall rule using invented events. |
| Lifetime | `where-was-i.service` | Tie the backend to the graphical session and bound crash retries. |
| Packaging | `manage.py` and the install, update, uninstall and doctor scripts | Manage per-user files, verify ownership and diagnose the installed copy. |
| Tests | `tests/` | Check behaviour, D-Bus message encoding, simulated Shell events and an optional isolated D-Bus session with a simulated Shell owner. |

### Graphical login and logout

Ubuntu's GNOME session binds to `graphical-session.target`. Its shutdown target stops the graphical session and requests a restart of the user message bus. The per-user manager can stay alive across both events. The old `default.target` link therefore missed the next graphical login.

- `WantedBy=graphical-session.target` places a weak dependency in that target's wants directory. The target orders itself after its wanted services by default. Adding the opposite ordering would risk a cycle. The service uses `After=graphical-session-pre.target` for the early session boundary. The [systemd target manual](https://manpages.ubuntu.com/manpages/noble/man5/systemd.target.5.html) describes this ordering.
- `PartOf=graphical-session.target` propagates session shutdown to the backend. `Type=dbus` associates readiness with ownership of `local.wherewasi.Companion`. Shell and the service may appear in either order. Neither waits synchronously for the other to become ready.
- `Restart=on-failure` handles errors and crashes. `RestartForceExitStatus=SIGTERM` also covers unexpected TERM, ordinarily treated as clean. An explicit systemd stop still suppresses restart. Five starts in 30 seconds and a two-second restart interval limit persistent failure. See the [systemd service manual](https://manpages.debian.org/bookworm/systemd/systemd.service.5.en.html).
- The extension watches the name without activating it. A missing owner costs no polling and a deliberate service stop remains effective. D-Bus activation would complicate this guarantee. Once the owner appears, the panel requests only an empty reset. A transient caller-registration race can produce a denial even after the service name exists.

### Installation boundary

The four management wrappers call `manage.py` with system Python. This helper stays in the repository. The 24-file payload includes the seven Phase 1 files plus six character modules, CSS, schema XML, a privately compiled schema and eight PNGs. It maps `assets/Doodle/gnome/doodle/strips/` into the installed extension’s `character/assets/` directory. Development previews, SVGs, rig, test files and the starter renderer stay in the source tree. The app path matches systemd's `%h/.local/share/where-was-i-starter`. The extension and unit respect XDG data and configuration roots.

A fixed set of original SHA-256 digests identifies the pre-manifest release. Later releases store installation hashes in `installed.json` inside the private application directory. They describe package files only. The previous seven-file manifest and current 24-file manifest are accepted. New paths must be unoccupied on upgrade. The manifest cannot extend the removal list. These checks detect accidental changes and do not protect against malicious code already running as the user.

Updates replace individual files atomically and migrate the exact old login link only when it points to the owned unit. They preserve disabled installations, reload the manager and use `try-restart` to respect stopped services. Recovery of prior files and links on caught errors is best effort. Multi-file changes are not atomic across power loss. An enabled extension already loaded by GNOME keeps its old JavaScript until a new session. The [README](README.md) includes diagnostics and recovery commands.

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

### One title change, end to end

1. After opt-in, `_track()` samples the focused window and follows `notify::focus-window` on the display. It disconnects the old window before attaching position, monitor, workspace, fullscreen, minimize, window-class and destruction handlers. The overview pauses sampling and resamples on exit. Only title mode attaches `notify::title`.
2. Firefox changes its window title. `_schedule()` immediately blocks Mark, restarts a 450 ms timer and checks focus again when the timer fires. Mark stays blocked until the service replies or the stable observation matches the acknowledged place. A null focus preserves the snapshot and removes any claim about current focus. If the last observation was stable, the action explicitly targets that displayed place.
3. `_observe()` resolves an approved app via the Shell window tracker or window class when the ID is absent or Shell generated a window ID. A known unsupported ID cannot be overridden by an allowlisted class. It never calls the title getter for unknown apps or in app-only mode. In title mode it normalizes whitespace, checks private patterns before truncation, replaces explicit HTTP(S) and file links and sends at most 120 Unicode code points. Raw titles over 4096 UTF-16 units are treated as gaps to bound filtering work. A filtered title or unsupported app transitioning from a known place sends only an anonymous `focus` with empty strings and zero coordinates.
4. `_call()` sends an asynchronous `Step` with a two-second timeout. `Service.request()` checks the current Shell owner, method and request size. `Recall.step()` and `observe()` apply the Python rules, including a second title filter. Returning to the same app and title across a gap clears the duplicate Before slot. The three slots cannot reconstruct an older, displaced observation.
5. `_accept()` checks the reply shape and mode. `_render()` formats the snapshot as plain text. The panel chooses the marker first, then Before, then a hint. Only the panel can check live focus, so this wording stays with the renderer. Matching titles establish only matching labels. Times refer to changes in the recorded place, including location. The marker keeps its original time. Unknown locations are omitted. The compact rows expand with standard GNOME keyboard actions to display the retained label, local date and known location. Shell handles submenu scrolling and theme colors.
6. Opening the menu immediately shows the cached answer. If active and idle, it also requests a read-only `recall`. It avoids superseding a pending observation or marker request. Standard Shell menu actions provide keyboard navigation. Their sensitivity and the Mark handler both guard against stale choices.

### Session and failure handling

| Event | Local behavior | Service behavior |
|---|---|---|
| Enable or service appears | Show a paused face and disable starts during reset | Send `off` to the unique owner. Require an empty paused reply before allowing opt-in. |
| Start fresh or change mode | Drop old labels, timers and listeners. Show Starting. | `apps` or `titles` resets all three places. Attach listeners only after a matching empty reply. |
| Pause, lock or prepare for sleep | Stop immediately and show deletion as pending | Request `off`. Only an empty paused response confirms deletion. Unlock and resume leave collection off. |
| Timeout, invalid reply or service loss | Clear the panel, stop observing and report unconfirmed deletion | With an owner, retry only off after 250 ms, 1 s and 4 s. Then offer manual Pause retry. Without an owner wait for a name change. |
| Disable | Disconnect session and service watches and destroy the panel | Best-effort `off` if reachable. A disabled panel cannot confirm success. |
| Shell owner changes or Python restarts | A subsequent paused reply ends any active session | The service resets on both loss and acquisition of the Shell name. A new process starts empty. |

The extension uses the bus connection supplied by its name watch and addresses the unique owner so a replacement cannot inherit an old start request. Duplicate owner callbacks and unchanged focus payloads are skipped. The Python service checks the input signature and size. The extension rejects oversized, malformed or out-of-mode snapshots before rendering them. If a previous request is still outstanding when the timer fires, the panel rechecks the window after another 450 ms. This keeps repeated changes from hiding a timeout and avoids queuing private text. Pause and mode changes can interrupt these waits. A request counter survives disable and re-enable. Local clears also advance it, so delayed replies cannot repaint the menu or attach listeners. Ignoring a reply does not cancel an already sent message, which is why a fresh reset is required.

The [offline checks and live checklist](README.md) cover different boundaries. Node runs the extension logic with mocked Shell objects, controlled timers and queued replies. The isolated bus runs the actual Python service and, when GJS is available, exercises the extension’s transport with the UI stubbed out. Neither validates Mutter signals, panel layout, keyboard focus, lock timing or monitor hotplug on GNOME 46.

## 4. Animated desktop companion

### Rendering boundary

`extension.js` owns the single existing D-Bus client. It maps a matching, validated service reply to `setMood`, `play` or the end of a pending recall. The renderer has no window tracker, app classifier or activity cache. It reads only the presentation state needed for layout, visibility and interaction. A user click requests the panel answer, sharing an outstanding snapshot when possible. An explicit request flag is cleared before any permission reset. Panel refreshes alone never emit speech.

`character.js` creates two non-focusable pieces of Shell chrome for the sprite and bubble. They reserve no desktop space. The only mouse targets are the central part of the character and the visible bubble button. The right-click handler opens the actual panel menu. The original controls own all permission changes. The visual layer is optional. Initialization failures leave a diagnostic in the panel when the imported modules themselves load successfully.

### Playback and transitions

`sprites.js` lazily loads the eight fixed atlas names. GNOME's [native texture slicer](https://raw.githubusercontent.com/GNOME/gnome-shell/46.0/src/st/st-texture-cache.c) separates 128 × 192 cells in row order. Ubuntu's installed typelib exposes additional output-size arguments, so the adapter checks the method arity. The loader uses source resolution and Clutter scales the selected frame. No CSS animation support, adjacent-cell clipping or per-frame file reads are needed. An obsolete asynchronous load cannot select a different pose. Destroying the character destroys its atlas actors.

`player.js` derives frame indices from elapsed monotonic time. The resting mood remains independent of a one-shot preview. Manual previews outrank automatic celebrations, greetings and walks. An accepted reaction can interrupt a walk. Repeated equal events preserve the current phase. The controller uses one GLib playback source at a time, approximately 16 frames/s or 8 during sleep. A still one-shot needs only a completion timeout. Hidden, locked, suspended and overview states stop the clock. Animation disablement and system reduced motion prevent movement and looping playback. The separate seven-second bubble timeout is removed on dismissal, reset or teardown.

### Input, placement and preferences

`interaction.js` holds a Clutter grab only for a primary-button gesture. A pointer threshold separates a click from a drag. Release, cancellation, revocation, hide, lock, monitor changes and teardown clear the gesture. It never requests keyboard focus. `movement.js` uses each monitor's work area, including negative origins, and clamps the entire scaled body. Mouse release stores the monitor index and two normalized fractions of the available range. A missing monitor falls back to the primary work area. Indices can be reassigned when displays are rearranged.

Walks use a cosine curve with zero speed at the turn and at rest. Mirroring changes only the image. A 120-second base interval with ±25% variation and a disabled-by-default switch control occasional walks. The playback clock checks the next deadline without a separate polling source. `bubble.js` wraps plain text beside the character and flips above or below it near screen edges. `stylesheet.css` defines light and dark treatments. Only the eight visual settings in the extension-local schema persist. No activity is serialized by this layer.

See [Phase 2 results](PHASE_2_REPORT.md) and the [desktop checklist](MANUAL_TESTS.md) for the test boundary.

## 5. Future roadmap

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
| 1 · Live checks pending | GNOME focus, title change, face, manual marker and recall | Switch editor → docs → video. The marker stays on the editor and the previous label shows the docs. |
| 2 · Live checks pending | Original floating character using St, Clutter and local sprite frames | The face can move between displays, stops animating when hidden and never steals keyboard focus. |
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

## 6. Privacy and portability boundaries

The starter uses an app allowlist, title mode off by default, no network or activity files, and a sender check on the local session bus. Other GNOME extensions share the Shell process. The sender check cannot isolate this extension from other code inside Shell. Private browsing is not reliably identifiable from window titles. Use app-only mode or pause before sensitive work. Before wider distribution, test lock, unlock, disable, service restart, permission changes, error handling and a second monitor on a real machine.

For Fedora or Debian running GNOME, test the Shell version and packaging first. For KDE, implement the window observer with KWin and a separate renderer. Reuse the Python core and the contract. The existing service trusts the GNOME Shell owner specifically, so give each future adapter its own verified caller policy. Recheck AT-SPI and portal availability on each target.

## 7. Engineering references

- [GNOME Shell 46 porting guide](https://gjs.guide/extensions/upgrading/gnome-shell-46.html) and [extension development](https://gjs.guide/extensions/development/creating.html)
- [Mutter window signals](https://mutter.gnome.org/meta/class.Window.html) and [focused window](https://mutter.gnome.org/meta/method.Display.get_focus_window.html)
- [GNOME popup menus](https://gjs.guide/extensions/topics/popup-menu.html) and [debugging](https://gjs.guide/extensions/development/debugging.html)
- [AT-SPI accessible objects](https://gnome.pages.gitlab.gnome.org/at-spi2-core/libatspi/class.Accessible.html)
- [XDG ScreenCast portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html)
- [ActivityWatch's Linux desktop compatibility notes](https://docs.activitywatch.net/en/latest/faq.html) and [KWin scripting](https://develop.kde.org/docs/plasma/kwin/)
