# Doodle product vision and original roadmap

This historical brief records the original scope and future ideas. For current behavior and privacy rules, use the [user guide](../README.md#privacy) and [architecture](architecture.md). The [report index](README.md) tracks implemented work.

## Product goal

Doodle began as **Where Was I?**, a small, expressive companion that helps me get back to unfinished work after interruptions.

I often switch between code, documentation, videos and other tasks. When I come back, I may remember the project but forget the file, the reference I had open or the next step I had in mind. I want to click a small creature and get that context back in seconds.

The companion can **observe with permission, remember, explain, remind and suggest**. I decide what to do. It must never take over my desktop, edit my code or carry out the suggested next step.

My first target is one local installation on Ubuntu with `ubuntu:GNOME`, `wayland` and `GNOME Shell 46.0`. Treat these as the reported target. Verify the actual environment before claiming a desktop test. I do not want to install separate browser extensions, IDE plugins or a cloud account. One GNOME Shell extension is the desktop interface of this product. A bundled per-user Python service supports it behind the scenes.

## What success feels like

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

## Product rules

1. **One local product.** Use GNOME's desktop APIs for the first build. Keep all AI, history and reminder features optional. The basic recall feature works offline on a CPU.
2. **I control observation.** Start paused. Show a visible indicator while observing. Let me choose app names alone or separately allow titles. Give me an obvious pause-and-forget control. Never expand permissions to compensate for missing data.
3. **Read-only interaction with other apps.** No simulated keys or clicks, clipboard monitoring, keystroke logging, webcam, microphone, shell execution on my behalf, browser automation, moving other windows, or writes to my projects. The companion may update its own UI and its permitted local state.
4. **One quiet companion.** I want an original character that looks curious, sleepy or pleased. Keep it out of my way. Do not interrupt while I type, steal focus, block a site, shame me or turn every moment into a score.
5. **A reminder is a question.** A programming tutorial and entertainment can be on the same website. Website names alone are insufficient evidence of distraction. An unknown activity should stay unknown.
6. **No platform expansion yet.** Work on the reported GNOME 46 Wayland desktop first. Keep clean boundaries so the core can be reused later. Avoid building unused Windows, macOS or KDE implementations now.

## Original milestone roadmap

The first milestone covered focus observation, marking work and recalling the previous place. The [verification checklist](verification.md) covers the current build.

### Milestone 2 — Bring the companion to life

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

## Understanding work and returning to it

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

## Longer-term work and portability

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
