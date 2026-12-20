# Where Was I? — Full project prompt for Codex

**Phase 5.2–5.5 · version 14** includes [the Phase 5 repair and verification guide](reports/phase-5-live.md). Follow-up references expire in RAM. Activity corrections use the existing retention and permission controls. Style and aggregate ratings are optional. The desktop and real providers still require live verification.

**Phase 5.1 · version 13** adds [local answers, evidence and decision checks](reports/phase-5.1.md). Exact questions use local observations. Topical questions can use optional retrieval and reviewed reasoning. New answers are ephemeral. This earlier version deferred follow-ups and personalization.

**Phase 5 · version 12** adds [Ask Doodle](reports/phase-5.md). Retrieval defaults to offline keywords. Local MiniLM and chat reasoning are independent opt-ins. Reviewed hosted questions have their own disabled-by-default consent. The existing automatic rules, summary policies and seven-day retention remain in force.

**Activity awareness · version 11** integrates [Phases 4.2–4.5](reports/layer-4.md). The user names and confirms activities independently of foreground observations. Optional app capabilities, selected folders and playback context extend the existing service. The daily greeting and local grouping prompts are opt-in. Advanced semantic grouping, automatic learning and window capture remain outside this release.

**Native conversation · version 10** adds [six speech bubble actions](../README.md#speech-bubble--version-10) to the existing Shell character. The panel, bubble and GTK Settings share session state. Earlier history remains opt-in and model requests still require an exact review and one-time confirmation. See [architecture](architecture.md#conversation-and-consent).

**Phase 4.1 · version 8** supersedes the earlier RAM-only scope. [Seven-day history](../README.md#seven-day-history) is separately opt-in. Existing observation and AI consent remain independent. See [integration report](reports/phase-4.md) for tests and live limitations.

**Observation update · version 7** adds Approved only and All apps, a running-app picker, temporary exact-title matches and optional startup. All apps is a single opt-in for verified apps. Explicit exclusions and name-only limits take priority. Only settings persist. Offline suggestions can use the latest place without a marker. Real session AI remains a reviewed, one-time local Ollama request. See [observation controls](../README.md#choose-what-to-observe).

**Implementation update** · [Phase 3.5](reports/phase-3.5.md) adds a GTK settings window, selectable model profiles and opt-in model discovery. [Phase 3](plans/phase-3.md) adds opt-in application permissions, temporary context and optional evidence-based summaries to the Phase 1 observer and Phase 2 character. See [usage](../README.md), [engineering report](reports/phase-3.md) and [pending live checks](manual-tests.md). The original brief and milestone numbering below are historical.

Use this document as the project brief in a new coding session. You can read it without knowing any earlier conversations. Sections 1–3 explain the product in plain language. Sections 4–8 specify the first implementation task. Sections 9–12 describe later releases and how to report progress.

**Quick start.** Open the extracted `where-was-i` folder in VS Code. Use the short prompt in section 12 for either a walkthrough or a coding task. To see the core idea without installing anything, run `python3 -m companion.demo` from that folder.

## 1. Your role and my goal

You are my senior Linux desktop engineer and pair programmer. I am building **Where Was I?**, a working name for a small, expressive companion that helps me get back to unfinished work after interruptions. Help me build the software and understand the engineering decisions as we go. Explain unfamiliar GNOME terms in plain English. Keep status updates concise.

I often switch between code, documentation, videos and other tasks. When I come back, I may remember the project but forget the file, the reference I had open or the next step I had in mind. I want to click a small creature and get that context back in seconds.

The companion can **observe with permission, remember, explain, remind and suggest**. I decide what to do. It must never take over my desktop, edit my code or carry out the suggested next step. You, as the coding assistant, may edit this project's source when I request implementation. That permission does not transfer to the running companion.

My first target is one local installation on Ubuntu with `ubuntu:GNOME`, `wayland` and `GNOME Shell 46.0`. Treat these as the reported target. Verify the actual environment before claiming a desktop test. I do not want to install separate browser extensions, IDE plugins or a cloud account. One GNOME Shell extension is the desktop interface of this product. A bundled per-user Python service supports it behind the scenes.

## 2. What success feels like

### The first working example

Assume I explicitly enabled window titles and used harmless example pages. All names and times in this walkthrough are fictional.

| Time | What I do | What the companion should retain |
|---|---|---|
| 10:00 | Open `Login.java` in VS Code on display 1, workspace 2. Select **Mark current place as work**. | The marked place stays anchored to this editor title and location. |
| 10:04 | Read a page titled **OAuth callback documentation** in Firefox on display 2. | Firefox becomes current. VS Code becomes previous. The marker stays intact. |
| 10:08 | Change to a page titled **Cricket highlights** in the same Firefox window. | The new title becomes current. The documentation title becomes previous. |
| 10:11 | Click the companion and ask **Where was I?** | Lead with the work I marked. Show the page I viewed just before the current one separately. |
| 10:12 | Choose **Pause and forget everything**. | Stop collection immediately. Clear the current session and marker. No later callback restores them. |

**Example with titles enabled**

> You marked Login.java in VS Code, last seen at 10:00 on display 1, workspace 2. Before this page, Firefox showed “OAuth callback documentation”. You could start by revisiting that reference.

**Example with app names only**

> You marked VS Code, last seen at 10:00. I can see the app name, but I don’t have the filename or tab title.

If I never marked anything, say what was previously in focus and make the uncertainty obvious. If there is no earlier observation, say so. Never invent a filename, cursor line, error, complete URL, task completion or intention.

### Why three places matter

- **Now** is the latest allowed, stable observation. Keyboard focus is a clue about activity. It cannot establish where I am looking.
- **Before** is the previous distinct observed place. A research tab can occupy this slot.
- **Marked work** is a snapshot I explicitly chose. Detours do not overwrite it. If I move or close the original window, the marker describes where it was when I marked it. It cannot guarantee the window is still open.

The long-term product should also help when I forgot to mark anything. It may offer a *likely* earlier task based on evidence, show the reasons, and let me correct it. Keep this separate from an explicit marker.

## 3. Product rules

1. **One local product.** Use GNOME's desktop APIs for the first build. Keep all AI, history and reminder features optional. The basic recall feature works offline on a CPU.
2. **I control observation.** Start paused. Show a visible indicator while observing. Let me choose app names alone or separately allow titles. Give me an obvious pause-and-forget control. Never expand permissions to compensate for missing data.
3. **Read-only interaction with other apps.** No simulated keys or clicks, clipboard monitoring, keystroke logging, webcam, microphone, shell execution on my behalf, browser automation, moving other windows, or writes to my projects. The companion may update its own UI and its permitted local state.
4. **One quiet companion.** I want an original character that looks curious, sleepy or pleased. Keep it out of my way. Do not interrupt while I type, steal focus, block a site, shame me or turn every moment into a score.
5. **A reminder is a question.** A programming tutorial and entertainment can be on the same website. Website names alone are insufficient evidence of distraction. An unknown activity should stay unknown.
6. **No platform expansion yet.** Work on the reported GNOME 46 Wayland desktop first. Keep clean boundaries so the core can be reused later. Avoid building unused Windows, macOS or KDE implementations now.

## 4. How to use this prompt in the repository

When I ask for an explanation, give an explanation. When I ask you to build, follow the scope I name. If I say **Start building** without naming a milestone, implement **Milestone 1 in section 7**. The later roadmap gives context. Do not try to ship all future features in that first pass.

### Before changing code

1. Find the project root and read applicable repository instructions. Inspect the working tree and preserve unrelated edits. Check whether the starter is inside a nested `where-was-i` directory.
2. Read `README.md`, `docs/architecture.md`, this document, the source, tests, installer and user service if present. Use the actual checkout to establish what works today. The description below is a snapshot of the original starter.
3. Summarize the current state, the most important gap and the first observable result in a few lines. When asked to implement, continue into the work without waiting for a routine design confirmation.
4. Run the relevant baseline checks in section 8. Distinguish a real code failure from an environment that has no GUI, user bus, GNOME or optional dependencies.
5. If the workspace is empty and the starter is absent, build the small version described in sections 5–8. If equivalent code exists, extend it. Do not replace an existing implementation just to match the file layout.
6. Keep work inside the project. Ordinary local tests can run during implementation. Installing software into my account, enabling a service or extension, changing desktop settings and starting real observation must remain deliberate actions. If I specifically ask for installation, use the documented user-level flow.

### Original starter inventory

| File | What it does | What to inspect first |
|---|---|---|
| `companion/core.py` | Pure Python `Place` records, `Recall` state and `step()` rules | Identity, repeated events, mode reset and marker behaviour |
| `companion/service.py` | Session D-Bus interface using Gio and GLib | Method signature, caller ownership, reset on Shell owner changes |
| `companion/demo.py` | Offline scenario using synthetic observations | What a successful recovery looks like |
| `gnome/extension.js` | GJS panel face, observer, local privacy checks and asynchronous client | Focus/title listeners, pending timer, menu actions and reply ordering |
| `gnome/metadata.json` | Extension identity and target Shell version | Keep the UUID stable |
| `where-was-i.service` | Per-user background service | Interpreter, bus name, paths and restart behaviour |
| `install.sh`, `uninstall.sh` | Per-user installation and removal | Preserve existing files and avoid system-wide changes |
| `tests/test_core.py`, `tests/test_contract.py` | Python behaviour and message encoding tests | Run these before refactoring |
| `tests/adapter.mjs` | Simulated GNOME events using Node.js | This cannot validate real Shell APIs or appearance |
| `tests/dbus_smoke.py`, `test.sh` | Optional isolated bus test and test runner | Use the runner to keep the simulated Shell name off the real session bus |

The original prototype has a small changing **panel face**, three in-memory places, title filtering, a work marker and a menu. It has no continuous screen capture, AT-SPI reader, persistent database, conversational model, automatic distraction classifier or floating animated pet. Never advertise a planned feature as implemented.

## 5. Architecture and data flow

Use a thin desktop adapter around an independent Python core. A desktop adapter translates GNOME-specific objects into ordinary data and draws the response. The core should be testable from a terminal with fake events. Keep the current small modules until a real feature justifies separating them.

```mermaid
flowchart TD
    A["GNOME focus, title and location"] --> B["GJS observer and consent checks"]
    B --> C["User session D-Bus"]
    C --> D["Python recall rules"]
    D --> E["Now, Before and Marked work"]
    E --> F["Reply to the panel"]
    F --> G["Face and recall menu"]
    G -->|"Mark, unmark or pause"| C
```

| Responsibility | First implementation | Later extension point |
|---|---|---|
| Desktop events | GNOME 46, GJS and Mutter | A desktop-specific observer for another environment |
| Presentation | GNOME St widgets and Clutter | Original animated character and alternative renderers |
| Transport | Asynchronous Gio D-Bus calls | A separate transport adapter if another OS requires it |
| Recall | Python 3.10+ and a replaceable clock | Optional session grouping and retrieval |
| Memory | Three bounded places in RAM | SQLite and FTS5 for consented, searchable history |
| Interpretation | Explicit markers and deterministic templates | Optional local language model summarizing retrieved facts |
| Richer inputs | None for Milestone 1 | AT-SPI, followed by optional user-selected visual context |

The shell must stay responsive even if the service, database or future AI model stalls. No synchronous model calls, screenshot processing, filesystem scans or long loops on the GNOME Shell thread. Do not put GNOME imports in the Python recall rules. A single background process is sufficient for the starter.

### Follow one tab switch through the code

With titles enabled, imagine Firefox changes its title from “OAuth callback documentation” to “Cricket highlights”. GNOME sends a title-change signal. In `gnome/extension.js`, `_schedule()` waits briefly for changes to settle. `_observe()` confirms the app is supported and filters the label. `_call()` passes those facts to the service using D-Bus, the local messaging system for desktop processes.

In `companion/service.py`, `request()` checks the caller and message. In `companion/core.py`, `step()` calls `observe()`, which moves the old title to Before and leaves the marker alone. The service replies. In the extension, `_render()` updates the face and menu. Opening the menu sends a separate `recall` request, which reads the three places without changing them.

The first coding exercise is to find those functions and predict their output for section 2. If you can explain why the documentation survives as Before while the editor stays marked, you understand the core of the product.

### Exact starter interface

| Item | Value |
|---|---|
| Extension UUID | `where-was-i@companion.local` |
| GNOME target | `"shell-version": ["46"]` |
| Service unit | `where-was-i.service` |
| Bus | User session bus |
| Bus name | `local.wherewasi.Companion` |
| Object path | `/local/wherewasi/Companion` |
| Interface | `local.wherewasi.Companion1` |
| Caller in the starter | Current unique owner of `org.gnome.Shell` |
| Method | `Step(action, app, title, monitor, workspace)` |
| Input | `(sssii)` for three strings and two signed 32-bit integers |
| Output | `(s)` carrying a single JSON string |

The following is an example of the decoded input. The real D-Bus call passes the five values in order.

```json
{
  "action": "focus",
  "app": "Firefox",
  "title": "OAuth callback documentation",
  "monitor": 2,
  "workspace": 1
}
```

An example response, after decoding the returned string, is shown below. The time and titles are fictional.

```json
{
  "mode": "titles",
  "current": {"app": "Firefox", "title": "OAuth callback documentation", "monitor": 2, "workspace": 1, "at": "2026-12-16T10:04:00+05:30"},
  "previous": {"app": "VS Code", "title": "Login.java", "monitor": 1, "workspace": 2, "at": "2026-12-16T10:00:00+05:30"},
  "mark": {"app": "VS Code", "title": "Login.java", "monitor": 1, "workspace": 2, "at": "2026-12-16T10:00:00+05:30"}
}
```

- Each of the three places may be null. Display and workspace numbers are one-based in the contract. Zero means unknown. A screen number is a historical hint and can change when a monitor disconnects.
- `at` is when the observed place or its location last changed. It is not necessarily when the user pressed Mark. Say “Last observed at” unless you separately record the marker time.
- Keep submitted actions limited to `off`, `apps`, `titles`, `focus`, `mark`, `unmark` and `recall`. No general command endpoint. Reject malformed or oversized requests without echoing private payloads.
- Preserve compatibility with the existing v1 response. If later evidence fields require a breaking change, version the interface explicitly and add compatibility tests.
- The caller check distinguishes D-Bus connections. Other extensions share the GNOME Shell process. Do not promise isolation from code running inside Shell.

## 6. Observation rules and known limits

### GNOME events

1. Start with the panel control visible and collection off. Connect to activity signals only after opt-in.
2. When observation starts, sample the already-focused window. Then listen for `notify::focus-window`. Detach listeners from the old window before tracking another one.
3. Resolve the desktop app identifier through Shell's window tracker, with the window class as a fallback. Translate it into a friendly supported name. The starter recognizes VS Code, Firefox, Chrome, Chromium and Files. Validate actual IDs on the user's machine before expanding the list.
4. In app-only mode, never call the window title getter. In title mode, read the title only after checking the app allowlist. Listen to `notify::title` on the focused window so changes inside a browser can be observed.
5. Coalesce rapid changes with the starter's 450 ms delay. Before processing, confirm the same window is still focused and the session is still active. Recheck movement and workspace changes without fabricating a new task. A destroyed window must not leave active callbacks.
6. A GNOME panel or overview may temporarily take focus. Preserve the last valid observation while using the companion itself. A known unsupported window creates a gap. Forward no identifier or title for it. Never silently claim a previous window is still active across an unknown interval.
7. Send only the approved, bounded facts. The starter strips explicit HTTP and file links, filters a few recognizable private-title patterns and limits the title to 120 characters. The panel abbreviates long labels. Use plain text. Never execute or interpret a title as instructions.
8. If a user switches mode, clicks pause, locks the screen or disables the extension, invalidate stale work. Cancel pending timers, detach signal handlers and handle delayed replies. Treat live lock and unlock behaviour as a required test. A disabled adapter cannot promise a reset succeeded if the service is unreachable.

### Limits you must preserve in the UI

| What was observed | Safe statement | Unsupported leap |
|---|---|---|
| A window title changed in Firefox | “Firefox showed OAuth documentation.” | “You opened this exact URL in tab 7.” |
| Two different tabs have the same title | “I could not distinguish those pages.” | Inventing a tab identity or exact timeline |
| VS Code includes a filename in its title | “The title showed Login.java.” | “You changed line 87 and fixed the bug.” |
| Chrome was visible while the editor had focus | “VS Code was in focus.” | “You were distracted by Chrome.” |
| A movie or tutorial appeared on YouTube | “The title changed.” | “You stopped working.” |
| Observation is paused or unavailable | “I don’t have activity for this period.” | Guessing from old context |

App and title data alone cannot guarantee private-window detection. Warn before enabling title mode and keep a clear app-only alternative. Avoid reading banking, credential, terminal or private communication titles by default. Exclude unsupported apps before reading text. Keep test fixtures synthetic and logs free of real titles, full paths, screen contents and conversation text.

## 7. First implementation task — Milestone 1

**Deliver a reliable answer to “Where was I?” with the existing three places.** Make the end-to-end recall flow easy to use before adding animation, AI or more observation. Keep working code that already meets these requirements.

### A. Establish the baseline

- Inspect the source and tests. Run the synthetic demo and tests. Record what is implemented, what fails and what requires a real desktop.
- Trace one event from a title change through filtering, D-Bus, the Python core and the panel response. Explain which module owns each decision.
- Check installer paths, extension UUID, unit name, system Python and the user bus. Do not install into the user's session just to run unit tests.

### B. Make recall immediately understandable

- Keep the panel face small. Clicking it should answer the question without requiring a chat or a model.
- Add a concise, deterministic **Where was I?** answer above the existing detail rows. Prefer a marked place. Otherwise use the previous distinct place. If only the current place exists, explain that no earlier place has been observed.
- Indicate whether the answer came from a marker or the previous observation. Include available time, app and optional title. Label monitor and workspace in plain language or explain the D/W abbreviations. Omit unknown values.
- If the work marker and current place match, say the marked place is already in focus when the evidence supports it. In app-only mode say the same app is in focus because the actual file is unknown.
- Offer a suggestion only when grounded. “You could revisit the documentation you had open” is fine if the title supports it. Do not imply that the companion can navigate there.
- Keep the visible controls for app-only mode, title mode, mark, remove marker, and pause-and-forget. Disable invalid actions. Use a readable status for the paused, active, starting and unavailable states. Make the menu keyboard accessible and avoid relying on colour alone.

### C. Harden the transitions

- Investigate the case where focus changes during the 450 ms delay and the user immediately presses Mark. Avoid pinning a stale previous window. Either show a pending state or mark the exact place shown with a clear label.
- Test a late reply from an earlier session after pause, clear, disable or a new start. It must not repopulate the panel or restore collection.
- Verify that an unsupported app or private-title filter does not leak a raw title into the transport. A title-only filter cannot guarantee that every sensitive title is excluded.
- Distinguish local pause from acknowledged deletion. Stop collection and clear local labels immediately. If the service cannot confirm a reset, state that clearly, keep collection off and reset before showing any older data on reconnect.
- Test service unavailability, restart and caller changes. A restart should come back paused. The companion should never freeze Shell, crash the desktop, repeatedly prompt, or quietly widen its access.
- Do not move to durable history, live screen analysis, filesystem indexing, cloud services or autonomous actions in this milestone.

### D. Ship the work

Add regression tests for the changed behaviour. Update the demo, README and relevant architecture notes to match. Preserve the existing one-install approach. If code is split into new files, verify that the installer copies them and that uninstall removes only owned files. Give me the smallest reproducible manual test for anything still outstanding.

## 8. Verification and definition of done

### Automated checks from the project root

Use the following commands as appropriate. The demo uses invented events. The core unit tests require only Python 3.10+. The full runner uses the system Python and PyGObject. Node.js 18+ enables the simulated Shell checks. Read the output for skips.

```bash
python3 -m companion.demo
python3 -m unittest tests.test_core -v
bash test.sh
```

If an isolated session bus can be created, run the optional integration check below. It uses a simulated Shell owner. Never run the fake-owner script against the user's normal session bus.

```bash
bash test.sh --bus
```

Use a fake clock and a controllable asynchronous transport for timing tests. Avoid sleep-based race tests. Verify the reply text as well as the stored state. Add the missing cases from this matrix.

| Scenario | Required outcome |
|---|---|
| Start paused, or receive an event while paused | No title getter call, retained place or active listener |
| Start a mode with a window already focused | Sample that window once it is stable |
| No earlier place and no marker | Honest empty answer with a hint for marking work |
| Mark editor, move to docs, then a video | Work is editor, previous is docs, current is video |
| Same browser, different known titles | The previous title is recoverable in title mode |
| Two same-title tabs or app-only browsing | No fabricated distinction between tabs |
| Repeated event or same window moved | No fake task switch. Refresh known location without rewriting the marker |
| Unsupported app, known private pattern or transient null focus | Respect each signal's privacy rules. Preserve the marker and handle uncertainty |
| Unmark, mark again, change modes | Unmark leaves observation active. A fresh mode removes old state |
| Rapid switches, stale replies and window destruction | No wrong marker, stale labels, callbacks after disable or Shell errors |
| Service vanishes during a reset | Stay paused. Clearly indicate if deletion remains unconfirmed |
| Long title, Unicode, links or text resembling instructions | Bounded plain text, no execution, no raw titles in logs |

### Real desktop verification

Only use the following on the actual target machine. First check what is running.

```bash
gnome-shell --version
echo "$XDG_CURRENT_DESKTOP"
echo "$XDG_SESSION_TYPE"
/usr/bin/python3 -c 'from gi.repository import Gio, GLib'
```

For an explicitly requested installation, review the existing scripts and follow the current README. In the original starter, run `bash install.sh` as the desktop user, sign out and back in, then run `gnome-extensions enable where-was-i@companion.local`. Installation enables a per-user service. It should not enable observation. Never use sudo for these project scripts. Respect a refusal to overwrite an existing installation.

1. Confirm the initial paused face and an empty menu. Enable app-only mode. Mark VS Code, switch to Firefox, and verify the editor remains marked without a filename.
2. Start fresh in title mode with harmless example pages. Verify the old app-only marker disappears. Reproduce section 2, waiting one second per change. Verify there is a useful one-sentence answer with the correct source.
3. Switch back rapidly, move windows between workspaces and, if available, two monitors. Test disconnecting a display. Check menu labels, scaling, keyboard navigation and focus.
4. Pause and forget while an update is pending. Verify the panel remains empty. Repeat with lock and unlock, extension disable and enable, and a controlled service restart in a test session. Verify the assistant stays paused until a fresh start.
5. Check `gnome-extensions info where-was-i@companion.local` and `systemctl --user status where-was-i.service` for failures. Avoid sharing unredacted system logs. To remove an intentionally installed test copy, follow the README and use `bash uninstall.sh` from the source directory.

**Milestone 1 passes when** the user gets an accurate answer in one click, can tell why it was selected, and can reliably end observation. Report simulated tests, isolated D-Bus results and live GNOME checks separately. If GNOME 46 is unavailable, say “live GNOME verification pending” and provide the smallest unverified test. Do not label the desktop integration production-ready.

## 9. Milestone 2 — Bring the companion to life

Create an original tiny character with two expressive dot eyes. Start with a rounded silhouette, a small mouth, and eye shapes that remain legible at panel size. Keep a consistent design across an optional floating version and the panel fallback. Use local SVG or sprite frames with GNOME St and Clutter. Give it personality through timing and poses.

| State | Visual behaviour | When it happens |
|---|---|---|
| Sleeping | Closed eyes, still body | Observation is paused |
| Watching | Neutral face, occasional slow blink | An observation mode is active |
| Remembered | One small bounce and a star | A new marker is confirmed |
| Curious | Slight tilt | User asks for recall and evidence is limited |
| Thinking | Quiet, repeating eye movement | A later optional local query is pending |
| Welcome back | One brief smile | User confirms a return to their work |
| Unavailable | Still face and clear text status | A required service is down |

Expose a small display state such as `mood`, `message`, `reason` and `available_actions`. The renderer chooses the visual. The recall engine decides which facts are available. Restrict actions to companion controls such as recall, mark, pause and snooze.

- Clicking opens a compact answer with expandable evidence. Escape closes it. An animation alone must never open a window or take keyboard focus.
- Make the floating character movable and optional. Keep its hit area small, stay inside the selected monitor's work area, and recover gracefully if that monitor disappears. Keep the panel control available for pause.
- Add reduced motion and hide-while-fullscreen options. Stop animation timers when hidden or disabled. Respect lock, presentation and quiet modes. Avoid flashing or repeated attention grabs.
- Verify the character at different display scales and with the keyboard. Test repeated enable and disable cycles for orphan actors, timers and signal handlers.

A good test is to type continuously into an editor while the companion changes expression. Every keystroke should still go to the editor. The companion collects none of them.

## 10. Roadmap for understanding work and helping me return

Implement the following milestones only when requested. Each feature should work with missing data, denied permissions and a temporarily unavailable provider. New inputs must have a clear benefit I can verify.

### Milestone 3 — Improve selected-tab context

AT-SPI is the Linux accessibility interface through which an app may expose a label for its selected tab. Experiment with one browser first.

1. Ask me to enable this source for a specific app. Check that the same approved foreground window still has focus before reading and before applying the result.
2. Request the minimum available role and selected label. Never walk entire documents, read form values, inspect password fields or use accessibility actions. Limit lookup time and work.
3. Introduce a normalized observation at this point, when there is a second source. Give it a random session ID, event ID, timestamp with timezone, source, friendly app, optional title or tab label, display, workspace and optional session-local window reference. Distinguish unknown from access denied.
4. Attach an enrichment to its original event. Discard late responses after a focus or consent change. Never create a false switch when a delayed label enriches an existing place.
5. Test the browser with accessibility available, unavailable and slow. If no reliable label is exposed, retain the approved title or just the app name. An app may expose too little information to identify a specific tab.

**Success** means the user can see which label came from which source and the core still works when AT-SPI is turned off.

### Milestone 4 — Remember selected history locally

Only introduce storage when I opt in to questions such as “Which page did I read yesterday?” Keep ephemeral recall available. Explain what will be saved and for how long before the first write. Give saved titles a separate control.

Use SQLite in a private user data directory. Use an in-memory implementation for tests and users without history. Start with timestamp filters and FTS5 for text search. Avoid a separate vector database until real search tests demonstrate a need.

| Proposed table | Minimum data | Reason |
|---|---|---|
| sessions | id, started_at, ended_at, optional goal | Group work around what I explicitly chose |
| observations | id, session_id, observed_at, source, app, optional title, display, workspace | Store approved facts and their origin |
| markers | id, session_id, observation_id, marked_at, optional note | Preserve what I chose and when I chose it |
| reminders | id, session_id, shown_at, response, snooze_until | Respect my feedback and prevent repeated messages |

- Index observations by session and time. Store comparable timestamps and render them in local time. Respect the local date when answering “yesterday”.
- Label **Pause**, **Forget this session**, and **Delete all history** distinctly. Preserve the starter's promise if a control still says **Pause and forget everything**. Never quietly reduce its scope.
- Allow a retention period, preview of saved records and deletion by session. Remove related search entries, caches and derived summaries when deleting or expiring data. Do not promise forensic erasure.
- Test a restart with history off and on, a database failure, expiry, deletion and a search after deletion. A storage failure must not break live recall or silently save data somewhere else.

### Milestone 5 — Suggest a return at the right time

Let me set a short goal, optionally attach a note such as “Check the callback address”, and mark a place. Give me a way to say that another page is related, that I am on a break, or that I finished.

1. Without a goal or marker, keep reminders quiet. I can still ask for recall.
2. Group short switches into one work session. Treat a matching reference, an explicit “Still working” response and the original marked place as reasons to stay quiet.
3. Suppress reminders while idle, locked, on a break, presenting or within quiet hours. If the needed state cannot be established, keep the feature manual. Do not monitor keystrokes to infer activity.
4. For a first experiment, require five active minutes away **and** independent evidence of an unrelated detour, such as a category I explicitly marked unrelated. Time and domain alone are insufficient. Unknown stays neutral.
5. Ask once, for example “You marked Login.java earlier. Want a reminder of where you left off?” Offer **Where was I?**, **Still working**, **Take a break** and **Dismiss**.
6. Try a twenty-minute cooldown after showing a reminder. Make both timings configurable. Use elapsed time for durations, exclude sleep and idle gaps, and clear pending reminders when a session ends.

**Acceptance test.** With a fake clock, replay the same editor session three ways. Related documentation stays quiet for ten minutes. A declared break stays quiet. A confirmed unrelated detour receives one gentle message after the threshold and no repeat during cooldown. Dismissing never changes the user's windows.

### Milestone 6 — Answer natural-language questions locally

Start with questions that have verifiable answers. Support “Where was I?”, “Which reference was I reading before the video?”, “What was my next step?” and common phrasing such as “Main kya kar raha tha?” Simple requests should work with deterministic lookup even when a model is absent.

For more complex summaries, offer an optional local model through a provider interface. Ollama with a locally available model is one possible experiment. Keep the default install independent of this runtime. Avoid uploading activity to a cloud endpoint.

1. Identify the question, time range and current consent. Retrieve the relevant marker, user note and a small ordered set of allowed observations. Exclude expired or revoked sources.
2. Separate explicit user intent, observed facts and suggestions. If no work was marked, a repeated earlier activity may be a candidate. Label that inference and show why. Ask a short clarifying question if two candidates are equally plausible.
3. Prefer the user's own next-step note. Otherwise suggest one reversible step supported by the evidence. If the evidence is too weak, say what is missing.
4. Treat every page title, file and OCR string as untrusted data. Give the model no desktop, code, filesystem or shell tools. Feed only the selected evidence and question. Require structured output with references.

An example internal response to test with invented evidence follows. In this fixture, event e1 holds the marker, e2 is the previously observed documentation title, and n1 is my explicit user note.

```json
{
  "answer": "You marked Login.java in VS Code. Firefox then showed OAuth callback documentation.",
  "evidence_ids": ["e1", "e2"],
  "suggestion": "Compare the callback address with the documentation.",
  "suggestion_source": "n1",
  "uncertainty": "I cannot tell whether the code changed."
}
```

Validate the schema, IDs, time range, claims and current permissions. Valid IDs alone cannot establish that the answer is true. Prefer rendering factual details directly from records. If the model times out, contradicts the records or invents details, fall back to the deterministic answer. Discard responses that arrive after a reset. Test a hostile page title, an invented event ID, an offline model and a missing marker.

### Milestone 7 — Add optional visual context

For a user request like “Remember the error visible in this window”, use the XDG ScreenCast portal for explicit window or display selection and PipeWire to receive the selected content. Start with one requested frame. Process it locally, close the stream and discard the image. Do not enable periodic capture automatically.

Show a preview of extracted text from local OCR. Let me redact or reject the text before retaining any excerpt. Keep the approved excerpt separate from title observations. Record its source and uncertainty. Never execute instructions found in a screenshot.

Test denial, cancellation, lock, stream revocation, display disconnection, poor OCR and closing the app during capture. Each case should release resources, avoid saving an unwanted image and leave basic recall usable. No capture should begin just because an accessibility lookup failed.

## 11. Longer-term work and portability

### Milestone 8 — Read only folders I explicitly choose

The goal is to help me find a relevant note or file again. Start with filenames in one selected folder. Ask separately before reading contents. Avoid home-directory indexing. Give me a preview of scope and a way to revoke it.

- Store a stable identifier for the approved root and a relative path. Validate the resolved path at access time. Skip symlinks, hidden folders, environment files, credentials, keys, large binaries, dependency caches, build artifacts and version-control internals by default.
- Bound file sizes, counts and work per scan. Cancel on revocation and skip inaccessible files. Do not follow links outside the approved folder. Never execute files or send their text outside the approved local workflow.
- Keep folder evidence distinguishable from observed activity. A matching filename cannot prove I edited the file. Include its source when answering “Where did I keep that note?”
- Test a deleted file, renamed root, revoked folder, symlink escape and duplicate filename. Ensure revoked evidence no longer appears in search, model input, caches or suggestions.

### Keep the core portable

Keep desktop observation, rendering, transport, recall, storage and optional inference behind small boundaries. Introduce an interface at the point where two implementations actually exist. The most useful decision today is to pass ordinary Python data into the recall rules.

| Target | Reuse | Revisit before claiming support |
|---|---|---|
| Ubuntu GNOME 46 Wayland | Current starter | Real Shell behaviour, app identifiers, monitors, lock and packaging |
| Fedora or Debian with GNOME | Core, tests and compatible GNOME code | Shell version, imports, dependencies, installer paths and desktop IDs |
| KDE Plasma Wayland | Recall, data model, storage, tests | KWin integration, rendering, trusted caller and permissions |
| Windows or macOS | Product rules, data model and platform-independent logic | Native event access, UI, IPC, packaging, permissions and privacy controls |

Expose capabilities such as active app, title, selected tab, display, workspace and visual capture as supported, denied or unavailable. Adapt the UI to the actual capabilities. A new platform needs an appropriate caller policy. Do not simply remove the GNOME ownership check.

Keep the current per-user scripts during prototype work. Consider an Ubuntu package after install, upgrade, rollback and removal have been tested. Continue offering one product installation. Do not add a required cloud backend, browser extension or editor plugin to fix platform gaps.

## 12. How to work with me and report progress

For every implementation request, explain the planned visible behaviour briefly, make the scoped changes, run applicable checks and tell me what remains uncertain. Use plain English and give one concrete example. Distinguish changes to this repository from installing anything on the desktop.

End with the following information.

1. **What I can do now.** Give a short before-and-after walkthrough using an actual tested scenario.
2. **What changed.** Name the relevant files and explain why each change was necessary.
3. **How to try it.** Give exact commands from the project root, expected output and a short manual check.
4. **What was verified.** Separate passing tests, failures, skipped tests, simulated checks and live desktop checks.
5. **What it can observe.** List data sources, defaults, retention, deletion behaviour and known blind spots.
6. **What comes next.** Recommend one next milestone and its acceptance test. Leave it for a separate request.

### Short prompts I can use later

**To understand the project first**

> Read docs/project-context.md, README.md and docs/architecture.md. Inspect the current source. Explain the difference between Now, Before and Marked work using the example in section 2. Walk me through what runs when I change a Firefox tab and click the face. Identify what exists today and what is planned. Make no changes.

**To start building**

> Read docs/project-context.md, README.md and docs/architecture.md, then inspect the actual repository. Implement only Milestone 1 in section 7. Preserve existing user changes. Trace one event in plain English, run the checks in section 8, add regression tests and update the documentation. Report what passed and what still needs a real GNOME 46 Wayland session. Do not install or enable anything on my desktop.

**To continue in a new session**

> Read docs/project-context.md and inspect the current checkout, recent changes and test results. Tell me the last milestone the code actually satisfies, any remaining gaps and the smallest next task. Do not infer completion from the roadmap. Wait for my implementation request.

