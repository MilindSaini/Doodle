# Doodle · Build an everyday desktop assistant

## Codex implementation brief for the Phase 6.4 redesign

**Project** Doodle / Where Was I? · **Target** Ubuntu, GNOME Shell 46, Wayland · **Language** English first

The source inspected for this plan is Doodle 6.4.0, extension 25. A separate 6.5.0, extension 26 package adds reminder timing preferences. Work on the user's actual checkout and preserve its changes. This is a build specification. The examples below describe desired behavior.

## 1. Start here

Copy the following prompt into Codex with this file in the project root. For the first run use `STARTER`. For a later run, change only the target. A target named in the user's message overrides the example. The work items are independent of release version numbers.

```text
Read Doodle-Assistant-Codex-Context.md end to end and inspect my existing Doodle checkout.
TARGET = STARTER

Implement the selected work in this repository. Start with a short map of the actual code,
then edit the source and tests, run isolated checks, fix regressions and update the docs.
Keep all existing work, including any applied 6.5 changes. Do not revert to an older ZIP.
Use the real Doodle character and existing backend. Do not create a separate demonstration app.
Make routine choices independently. Record assumptions and genuine blockers.
Do not install or update my desktop, change live settings, read my activity history,
access credentials, observe my session, download models or contact providers.
Use fictional data, temporary stores, fake providers and the isolated project runner.
Return the changed paths, test evidence, unverified checks, owner test steps and rollback.
Stop after the selected scope. Do not describe unimplemented stages as complete.
```

| Target | Work to complete | What the user gets |
|---|---|---|
| `STARTER` | A–C and the applicable checks in H | A friendly, usable assistant based on current permissions. No new capture. |
| `TEXT` | D after verifying A–C | Ask about a highlighted passage or a verified visible excerpt. |
| `AREA` | E after D | Read text in a user-chosen visual area, with a preview. |
| `TASKS` | F after A–C | Remember and revisit multiple activities without treating every app switch as a distraction. |
| `VISION` | G after E | Ask about the visual meaning of an approved image with a suitable model. |
| `VERIFY` | H for all implemented work | Regression results, privacy checks, resource measurements and a desktop checklist. |
| `FULL` | A–H in order, checking each stage separately | All specified features, with unsupported capabilities disabled and reported. |

If this file is given without a target, use STARTER. For a later target, inventory prior work and complete missing dependencies needed by that target. If native integration is unavailable, keep building and testing the isolated paths. Do not advertise a capability as verified until its real integration passes.

## 2. What the finished experience should feel like

A person can leave a task, do something else, then pick up where they stopped. They can ask a question while staying in their current app. They can see exactly what context Doodle used. They do not have to learn about embeddings, window IDs, evidence ranking or AI providers.

### Example journey

1. Riya is reading a booklet called **Balcony Garden**. She clicks the character, chooses **Remember this** and optionally adds “Check how often to water the seedlings.”
2. She opens a shopping list, checks a sports result and plays music. Doodle stays quiet. These activities might all be intentional.
3. She asks “What was I going to check?” Doodle says “You wanted to check how often to water the seedlings. You left that note on Balcony Garden.”
4. She asks “What did I open just before the sports results?” Doodle answers “Your shopping list.” A saved marker must not override a specific chronological question.
5. Later she highlights “Water only when the top 2 cm of soil feels dry” and clicks **Explain selection**. A removable **Selected text · Document Viewer** badge appears. Doodle says “Check the top 2 cm of soil. If it still feels damp, wait before watering.”
6. “How deep again?” means 2 cm in the shared passage. “How long was the booklet open?” means measured foreground time from history. Removing the passage clears its temporary context.

All examples are fictional acceptance fixtures. Never hardcode these topics, application names, phrases as the only supported wording, or expected answers into the runtime.

### Product decisions

- Keep one desktop application with its existing Shell extension and Python service. No mandatory browser plug-in, editor plug-in, server account or GPU.
- Keep the lightweight local path. Existing recall, timing, notes and search must work with no AI provider configured.
- Support general everyday activities using capabilities and evidence. Avoid assuming that a specific app, time of day or switch means distraction.
- This is read-only assistance. People should be able to switch freely among apps without classifying every visit. Doodle must not execute commands, click through other apps, edit files or open a target based on model output. App launching would be a separately approved future feature.
- Keep the existing character, palette and animations. A familiar, calm personality matters more than extra motion.

## 3. Inspect before editing

Read repository instructions, `README.md`, `docs/architecture.md`, `docs/verification.md`, `docs/reports/phase-6-4-away-check-in.md` and the relevant tests. Read the 6.5 report if present. Use the actual working tree, including uncommitted changes. Inspect only project source and synthetic fixtures.

```bash
pwd
git status --short
git diff --stat
git diff --cached --stat
cat gnome/metadata.json
bash test.sh --guard
bash test.sh
```

Skip Git-only checks on a plain extracted archive. Before running a baseline, confirm that the runner isolates HOME, XDG paths, temporary files, settings and D-Bus. Record any existing failure separately. Never run a service test against the normal session bus or a real personal database.

### Verified 6.4 code map

| Existing path | Starting point and implementation boundary |
|---|---|
| `gnome/extension.js` | Panel construction, focus generations, session start and stop, mark eligibility, service failure and lock handling. Preserve the matching event and generation checks. |
| `gnome/panel.js` | `askDoodle()` currently opens Settings. `question(data, fromSettings)` already sends questions, handles continuations and cancels stale replies. Reuse it. Keep the existing return and away safety checks. |
| `gnome/character/conversation.js` | `open()` begins at recall. `refresh()` assembles More, `questionCard()` combines technical fields, `resumeCard()` renders reminder choices. Inspect `clear()` and `invalidate()` before adding draft state. |
| `gnome/character/bubble.js` | `show()` can tear down and recreate controls. Preserve the text entry, cursor, selection, focus and keyboard ownership on ordinary refresh. |
| `gnome/character/interaction.js` and `gnome/stylesheet.css` | Keep character drag, clicks, visual style, large text, accessible focus and work-area positioning. |
| `companion/settings.py` | `question_controls()` includes a full question form. `ask()` constructs actions, dates and optional goal IDs. Preserve as an accessible fallback and source of compatibility tests. |
| `companion/answers.py` | `plan()`, `route()` and `compose()` handle question intent and facts. Improve intent and prose here without changing measured evidence. |
| `companion/hybrid.py` | `request()` handles search, current review state, exclusions and edits. `present_subject()`, `local_facts()` and `show()` construct answer data. A contents question currently hits an unavailable path. Keep that behavior when no content is attached. |
| `companion/intelligence.py` and `companion/activities.py` | Time measurement, subject resolution, current and paused goals, links and undo. Prefer extending existing types. |
| `companion/proactive.py` and `companion/history.py` | Python owns eligibility, monotonic clocks, shared prompt budgets, confirmations and activity storage. Keep these authoritative. |
| `gnome/observer.js`, `companion/adapters.py` and `companion/accessibility.py` | Existing privacy checks, identity and metadata. The background AT-SPI reader deliberately stops before content. Keep that separation. |
| `companion/service.py` | Shell owner checks, request sizes, session and generation. Keep D-Bus messages bounded. |
| `companion/inference.py`, `companion/hybrid_worker.py` and `doodle_hybrid/engine.py` | Existing provider adapters, retrieval, reviewed requests and cancellation. Check their actual contracts before adding any source type. |
| `manage.py` and `gnome/metadata.json` | Runtime allowlist, schema compilation, build consistency, upgrades and rollback. Protect the old manifest and verified reverse deltas. |

If extension 26 is present, preserve `companion/reminder_preferences.py`, the `reminder-preferences` schema key, independent delays, quiet hours, scoped mutes, the longer option, timing reset and rollback to 25. Never apply 6.5 on top of a modified tree automatically. If the checkout is newer, match behaviors instead of assuming the same line numbers.

## 4. Architecture and ownership

```mermaid
flowchart TD
    A["Click or type in Doodle"] --> B{"What did the person ask?"}
    B -->|Recall or time| C["Permitted activity and marks"]
    B -->|Shared content| D["One-use source permission"]
    D --> E["Bounded reader and local preview"]
    C --> F["Local facts and source references"]
    E --> F
    F --> G{"Explanation needed?"}
    G -->|No| H["Friendly reply"]
    G -->|Local model| I["Validate explanation"]
    G -->|Online| J["Review exact request and approve once"]
    J --> I
    I --> H
    H --> K["Bubble with optional sources"]
```

The diagram describes routing. Do not automatically combine history and shared content. Use the narrowest relevant source. Require a deliberate additional choice before combining sources in one hosted request.

- **Shell** owns presentation, explicit input, target identity and last-moment safety checks. Never block the Shell main loop on file access, OCR, network or embedding work.
- **Python** owns permissions, source lifetime, intent, local measurements, correction state, review identity and answer validation. Maintain a single authoritative result per turn.
- **GTK** owns persistent choices, advanced diagnostics and the accessible fallback. It is not the default destination for ordinary questions.
- **SQLite** retains only the existing permitted activity and user-approved notes under existing retention rules. Keep the seven-day policy. Raw selections, images, OCR text and derived attachment answers stay out of routine history.
- **Optional workers** handle costly operations on demand. Keep one bounded request active per conversation. No new always-running service, vector database or orchestration framework.

## 5. STARTER · Build the everyday experience first

### A · Simplify the character, panel and first run

Keep a single default surface. On an intentional character click, open a compact card near the character, anchored using the existing monitor work area. Make one useful answer or invitation the largest item. Use one question entry, up to two contextual shortcuts and a small overflow menu. A close control and visible privacy status are always available. Hide the attachment menu until a source is actually implemented.

| State | Example text | Visible actions |
|---|---|---|
| First use | “Hi, I’m Doodle. I can help you pick up where you left off.” | Try an example · Choose what to remember |
| Paused | “I’m paused. You can still ask about saved activity.” | Start remembering · View history, only if available |
| Active, no earlier place | “Want to come back to this later?” | Remember this · Ask a question |
| Active with a note | “You saved Balcony Garden. Next up was checking the watering instructions.” | Show my note · Ask a question |
| Two possible subjects | “Did you mean the grocery list or the dinner budget?” | Two specific choices |
| Local answer | Direct answer with an optional short next step | How do you know? · Follow-up entry |
| Provider review | Destination, data included and how to remove items | Review and send once · Cancel |
| Passive reminder | The existing stationary dot | No focus or typing interception |

The first-run example must be entirely fictional and clearly identified. Close or Skip leaves observation paused on a fresh install. Explain app names, titles and optional saved history in everyday language. Keep access off until the existing fresh-session handshake succeeds. Do not change returning users' permissions or startup choice.

**Mapping the old interface**

- Combine Last observed place, Marked work and Where was I? into one recall card with optional previous and saved information. Preserve all explicit queries.
- Rename Mark work to **Remember this**. Show **Remove marker** only for a valid marker. A successful acknowledgement permits an optional short note. Never label a live-only mark as saved across restart.
- Put AI summary behind **Summarize my day** or a natural question. Offer provider review only when an eligible request can be previewed. Separate fictional connection testing from real answers.
- Put evidence, Include, Exclude and Undo under **How do you know?** Keep raw model, retrieval and diagnostic details one level deeper.
- Keep **Separate from this goal**, **Related to this goal**, Undo and End break reachable when eligible. The user must still be able to start a Phase 6.4 away check-in without visiting Advanced. Use friendly labels such as **Different task** and **Part of this task** with clear scope.
- Keep the panel concise with visible status, quick recall, Pause or a deliberate restart, and Settings. Pause keeps saved history. Reserve permanent deletion for an explicitly labeled, confirmed action. Do not hide privacy controls in developer tools.
- Organize beginner settings around **What Doodle can see**, **Reminders** and **Appearance**. Keep history review and deletion easy to find. Move model setup, thresholds, test counters, troubleshooting and versions to Advanced. Retain all existing routes during migration.

Reuse the existing welcome, focus, curious and thinking expressions. Give an intentional save one brief acknowledgement after success. Never celebrate a failed action. Avoid a second welcome, looping prompts or animation during typing. Respect reduced motion, hidden character, fullscreen, DND, sharing, lock and existing reminder suppression.

### B · Let the person ask inside Doodle

1. Add a native `St.Entry` to the bubble. Reuse the GJS actor tree and existing settings pipe. Keep the composer separate from the replaceable answer content. If actors must be rebuilt, restore only the active draft on a same-turn refresh. Never restore a draft across a privacy reset.
2. In `askDoodle()`, open the composer when the character is available. Keep the existing GTK form for accessibility, hidden character and explicit advanced use. No normal Ask action should open the full Settings window.
3. Clicking inside the field focuses it. Use keyboard focus only after explicit interaction. Enter submits the user's typed question once. Escape dismisses the current surface. Tab and Shift+Tab navigate. Respect IME composition, text selection, editing and accessible labels. No global keystroke listener. Never auto-focus Send once or let the Enter that asked a question approve a request.
4. Preserve the existing question limit of 300 characters and service validation. Count Unicode code points consistently. Reject empty input. Show a clear message when over the limit. Never silently truncate a question.
5. Route a simple activity query through the existing `question({action: 'search', question: text})` entry point. Let the panel add the current session, generation and protocol fields. Reuse the date-range conversion in GTK for today and yesterday. A date implied by a question must be resolved consistently with the existing English planner. Do not widen a live-session query to seven days without telling the user.
6. Preserve `summary`, `compare`, `last`, `duration`, `object`, evidence corrections, provider exclusions, review and cancel behavior. Free text may select a read-only question. Marking, switching a goal, updating a note, changing permissions, deleting and sending externally still require intentional actions.
7. Treat a new query, correction, completed answer and hosted review as different states. Guard asynchronous work using the existing serial, session, generation, revision and ticket checks. Reject outdated responses. Clean up every signal, callback, actor, watch and timeout on close, disable or service loss. Do not accumulate Ready subscriptions across follow-ups.
8. Keep a short-lived prior subject only under the existing safe follow-up policy. A user changing the subject replaces it. Keep a question about the current attachment separate from a question about prior activity. Use **Clear conversation** to clear temporary context without deleting saved history.

**Focus regression to avoid.** `Bubble.show()` can call `_empty()`, and the conversation and panel already invalidate state on focus changes. A live refresh must not destroy a draft or make a paused session appear active. After dismissal restore focus only if Doodle still owns it and the original app is still valid. Never switch the user away from a newer app to restore focus.

### C · Give direct, useful answers

Create one presentation contract, preferably a small pure Python adapter over the current structured answer. Add a new module such as `companion/replies.py` only if this keeps one source of truth. Keep existing response fields available for old consumers until a reviewed migration. The interface must not parse English sentences to recover durations, permission state or action IDs.

The following is an illustrative internal view model, not a new D-Bus method.

```json
{
  "kind": "duration",
  "message": "The dinner budget was your active window for 18 minutes.",
  "qualification": "Two other visits might belong to it.",
  "next_step": "",
  "source": "activity",
  "evidence_refs": ["visit-a", "visit-b"],
  "actions": ["show_sources"],
  "coverage": "partial",
  "review_required": false
}
```

Keep control decisions service-owned. Only the application may generate action identifiers, references or review state. Model prose is plain text. Never allow an LLM to create controls, links that execute actions, timestamps, recipient selections, permissions or review tickets.

| User asks | Required decision |
|---|---|
| “Where was I?” | Prefer a valid explicit mark and its note, then the previous permitted place, then eligible saved history. Name when something came from an earlier session. |
| “What was I doing right before this?” | Use the immediate valid predecessor. A marker does not override chronology. If a gap obscures the answer, say so. |
| “What was I going to check?” | Use an explicit next-step note. If there is no note, distinguish a suggestion from a known intention. |
| “How long was I working on it?” | Resolve the current subject first. Use the existing union of permitted foreground intervals. Exclude idle, overlaps and unknown gaps. Describe foreground time without claiming attention. |
| “When did I first see it?” | Keep the prior topic and selected group. Distinguish earliest related visit from first literal mention. Say “the first I can find” for limited history. |
| “What did it say?” | Use an explicitly attached excerpt if valid. With a title alone, explain the limit and offer an available way to share text. Never synthesize document contents from its name. |
| “Summarize today” | Account for the eligible day locally. Use meaningful groups, representative items and remaining time. Keep the short answer readable and show coverage in the evidence view. |
| “Which of these are related?” | Use the existing grouping and correction engine. Acknowledge uncertainty. Do not filter by filler words or assume every open app is part of the same topic. |

**Writing rules**

- Lead with the useful answer. Default to one or two short sentences. Add at most one next step or question. Expand when requested.
- Use everyday nouns from the approved evidence. Avoid repeated greetings, praise, blame or guesses about productivity. Reuse the user's wording where safe.
- Keep meaningful limits visible. Hide implementation labels such as Local evidence, Semantic retrieval, scope IDs and worker errors in Details. Never hide incomplete totals or the destination of a proposed send.
- Examples of useful recovery messages include “I can see the file name. Share a paragraph and I can explain it”, “I found two budgets. Did you mean rent or groceries?” and “The online reply didn’t arrive. Here’s what I found on this device.”
- Preserve values, names, dates, units and negation. Validate provider prose against eligible evidence. Do not reject natural phrasing solely because a harmless word is plural. Do not relax factual validation to make the answer sound better.
- Local facts and arithmetic remain authoritative. BGE provides similarity search. It cannot explain pictures or compose a conversation. Use an existing eligible chat provider for optional explanation. Without one, offer honest local recall, a relevant excerpt or a clarification. Do not simulate generated understanding with invented details.

**STARTER completion gate.** A person can mark a task, leave it, ask a question in the bubble, ask a follow-up, inspect evidence and pause without opening the provider settings. No new content reads, screen capture, automatic AI calls or mandatory dependencies. Run the applicable H checks and stop here when STARTER was selected.

## 6. TEXT · One-use content understanding

### D · Read the specific text a person shares

Keep ordinary observation unchanged. A saved title grant, All Apps session, Broader observation, selected tab label, approved folder and existing cloud history setting do not authorize reading document bodies. A selected tab label and highlighted text are distinct permissions.

**User flow**

1. The person highlights text in a supported application. They invoke **Explain selection** from an explicit shortcut or the character's attachment menu. Never read a selection merely to decide whether to show the button.
2. Pin the intended source before moving keyboard focus. Recheck access and the active app, window, selection and session. If opening the bubble has already invalidated the source, ask the person to reselect and invoke the shortcut. Do not inspect whichever app happened to gain focus.
3. Show a local preview and a removable source badge such as **Selected text · Document Viewer ×**. Explain that access is for this question and its follow-ups. Offer Remove, Ask or a deliberate paste into the input. Never poll the clipboard or synthesize Ctrl+C.
4. Use the attached source for “this paragraph” and “what does that mean?” Explicit questions about activity still go through history. For genuinely ambiguous questions ask “Do you mean the highlighted text or your recent activity?”
5. On removal clear the content, its answer, dependent follow-ups, pending work and provider review. Keep unrelated approved history intact.

**Implementation boundary**

- Keep the existing background AT-SPI walk metadata-only. Introduce a short-lived reader such as `companion/selection_reader.py` and a session owner such as `companion/attachments.py`. Register any new runtime file with the installer.
- Require explicit, separate one-use authorization and an eligible source. Honor existing stricter Ignore, app-only, private-window, browser, terminal, sensitive-role and unregistered-app restrictions. Never turn on accessibility or grant a broader mode silently. If the source is unsupported or its identity is uncertain, offer a manually pasted excerpt. Never read password, protected or hidden fields.
- Start with a verified active top-level window and one focused accessible text control. Check its role, ancestry, process, showing state and application identity. Use AT-SPI Text selection bounds and a bounded `get_text` call. Require one valid selection. Offsets and UTF-8 byte lengths differ. Reject inverted, missing or changing ranges.
- Suggested starting limits are 2,000 Unicode characters, 8 KiB UTF-8, a bounded node count and a hard worker deadline. Tune against real supported applications. Show omissions before use. Never read the whole document just to truncate it later.
- Only after selected text works, offer **Read visible text once**. Use verified viewport and clipping bounds with compatible AT-SPI bounded ranges. Validate coordinate systems and display scaling. Showing nodes alone do not prove text is visible. If results are unbounded, unreliable or ambiguous, stop and offer selected text.
- Explicitly test a native text editor and a document viewer. Add adapters only for a demonstrated compatibility gap. Do not promise body text from every Linux application.

### Attachment lifetime and transport

Keep one attachment in service-owned volatile memory. Use a random opaque handle bound to the current Shell owner, session, observation generation, verified target, source type, permission revision and expiry. Keep the original user question separate from document content. Never use a raw title, PID alone or filename as authority.

The current service limits incoming `History` messages to 4,096 bytes and `Dispatch` messages to 32,768 bytes. Avoid shoving text or image data into those requests. Let a worker return bounded content directly to the owning Python component. Send a handle and minimal state across the UI boundary. Use an explicitly requested, size-limited preview route for the current user. If a binary transfer is required, design a private, bounded data path and validate ownership and lifetime. Do not raise all message limits.

| Event | Required result |
|---|---|
| Request begins | New revision. No raw text or pixels in logs, the ordinary timeline or diagnostics. |
| Selection changes during reading | Cancel. Never silently replace it with the new selection. |
| User is viewing an approved snapshot | Keep the verified snapshot immutable for follow-ups while its scope is valid. Never reread it automatically. |
| Question or attachment is edited | Invalidate any existing send ticket. Rebuild the local answer or request a fresh preview. |
| Remove, close, expiry, unrelated focus change, pause, lock, suspend, revocation, owner loss or new session | Cancel workers, invalidate handles and tickets, release buffers and clear dependent UI. Late responses cannot revive them. |

Use a short inactivity expiry, proposed at five minutes for an attachment. A provider review keeps its own shorter expiry, capped at 90 seconds and the attachment deadline. Respect stricter existing limits. Never persist raw content, provider previews, image paths, derived attachment summaries or embeddings in the seven-day history. A user may separately author and save a short note under the existing note permission. Do not claim secure memory erasure or provider deletion.

### Routing a shared question

Use a distinct attachment request contract. Do not replace the existing label-only answer for ordinary history queries. Route an explicitly attached question before the current contents-unavailable branch. Resolve its handle against the owner and current permissions in Python. Reject expired or mismatched handles without falling through to an unrelated history search. Keep per-turn evidence references to the approved excerpt or crop. A passage can say “15 minutes” even when the window was active for two minutes. Present each number only for the question it answers.

For a question with no usable source, offer a small next step. “What do you want me to explain?” can offer **Select text** or **Choose an area** only when available. Keep general knowledge separate from observed facts. If the current build has no general chat path, say what the user can ask here instead of sending their history to answer a generic question.

### Provider policy for new content

Keep attachment processing local by default. Use an eligible, verified local model only when configured. If there is no suitable model, show the excerpt, allow a question about a directly extractable fact, or explain what is missing. Do not silently fall back to hosted processing.

A hosted request needs explicit support for that source type and separate approval. Reuse the existing review flow only after extending its data and validation contracts. Show the destination, model, exact question, full text to send or exact image preview, and any additional history included. Permit removal and cancellation. Bind the one-use ticket to the immutable payload, source revision, destination, model, permissions and expiry. Revalidate immediately before dispatch. No retries that trigger another undisclosed send. If already sent, say that cancellation cannot recall the request.

Treat text in documents, OCR and images as untrusted data. Keep it separate from system instructions. Disable tool execution, automatic URL fetching and application control. Never use pasted or extracted content to change the provider, collect more information or authorize a send. A title-only history request must continue to use the old eligibility rules.

## 7. AREA · Read text from a visual region

### E · Screenshot and OCR workflow

Use this when a person explicitly chooses **Read screen area**. A failed text lookup can offer this action. It cannot grant or start capture.

1. Check desktop capability and policy before capture. Check the installed Screenshot portal interface version and supported targets. The interactive flag is a hint. A GNOME 46 system may lack explicit region targeting. If a safe selection cannot be guaranteed, offer an already-cropped image chosen by the person or a pasted excerpt. Never silently expand the target to all monitors.
2. Hide Doodle's overlay for the intentional picker handoff. Treat the selector as a narrow expected focus transition. Keep a one-use request identity, handle cancellation and reject unrelated window changes. Do not weaken general focus checks to make the picker work.
3. Show the returned region locally before OCR or model submission. Reject unexpected dimensions, unsupported formats, unreadable or protected sources, and empty results. Do not silently include adjacent windows, Doodle itself or notifications. Test scaled and negative-coordinate displays. Do not claim perfect private-window detection.
4. The portal can return a file URI. Validate ownership and type, minimize disk copies, clean only Doodle-owned temporary files on success, failure and cancellation, and report any remaining system-created file. Never remove user-provided images or arbitrary paths. Do not promise that a portal screenshot never touches storage.
5. Run local Tesseract with English data in a short-lived worker, when installed. Prefer bounded input and output streams, no shell interpolation, one job at a time. Start with a 4-megapixel decoded-image bound, an 8-second timeout and a visible Cancel action. Validate image dimensions before full decoding. Reject or ask before resizing oversized images. These are initial design limits to measure.
6. For **Read text**, show the extracted lines. For **Explain**, use the reviewed text path. Let the user correct OCR before a send. Uncertain prices, units, dates and decimal points should be checked against the crop. If line order is ambiguous, do not claim a relationship between table cells.
7. If OCR is missing, explain the optional capability and leave all other features working. Do not run an installer. Keep screenshots out of the clipboard, normal history, logs, persistent embedding indexes and ordinary question packets.

**Exit check** — Reading a fictional scanned timetable returns the right line. Cancel prevents processing. A protected or unsupported source fails safely. A chart with unlabeled lines does not produce a guessed trend.

## 8. TASKS · Support real multitasking

### F · Distinguish a goal, an activity, a break and a question

Use the activity book already in `companion/activities.py`. It supports current, paused and finished goals, links, separation, rename, notes, switching and undo. Keep one current goal and multiple revisitable activities. A momentary focus change does not change the chosen goal. Avoid adding parallel permanent databases or one repeating timer per task.

| Evidence | Behavior |
|---|---|
| User marked one item | Preserve the explicit return point. This is independent of the immediate prior window. |
| Activity linked to current goal | Treat it as related. Suppress the away check-in. |
| User chose Different task | Use the existing separate decision for that visit or identified pair. Show what it applies to. |
| Unknown app or uncertain relationship | Leave it unclassified. It may still be searchable under its allowed metadata. No unsolicited judgment. |
| User intentionally starts another goal | Confirm any conflicting marker. Offer **Keep previous task** or **Switch goal**. Do not silently overwrite notes or change grants. |
| Background media while another app is focused | Preserve the existing playback signal separately. Do not count it again as foreground time. |
| User says a reminder was wrong | Offer the existing Related, Separate and Undo controls in clear language. Dismissal is not permission to learn habits. |

For an explicit “What else was I doing?” request, provide a short list of recent distinct activities. Use time order, permitted topic evidence and user corrections. Keep exact evidence under each result. Let the person select another subject for follow-ups without changing their saved goal. Changing the active goal requires a deliberate confirmation. Do not start a new suggestion for every newly detected topic.

Preserve Phase 6.4 behavior. Away reminders require an explicit separation, eligible identity, active time and the final input pause. Keep the quiet evaluation mode, shared reservation and acknowledgement, idle and gap handling, three-display limit, cooldown, break, later and duplicate suppression. Test default ten-minute behavior and 15-second Quick test. If 6.5 is installed, read the saved thresholds and continue honoring quiet hours, active work mutes and reset. Do not infer preferences from skipped or ignored reminders.

## 9. VISION · Explain the image when text alone is insufficient

### G · Optional image-capable reasoning

The user chooses **Explain image** after previewing a safe crop. Example questions include “Which line went up after April?” or “What does this icon look like?” Text recognition alone cannot answer all visual questions.

- Add an explicit image capability to the provider profile. Confirm support from the actual configured backend. Never assume an NVIDIA, OpenRouter or Ollama profile accepts pictures because it accepts text. An embedding model cannot perform this task.
- Start with a mocked image adapter and one optional, verified local vision-capable provider. Reuse existing local-only checks. For Ollama, check the installed API and model capability before constructing its image request. Do not load two large models concurrently on a low-memory machine.
- Keep **Read text** and **Explain image** separate. A text-only cloud review can send approved OCR text only. It cannot attach pixels. Image sharing requires its own visible destination, exact crop, question and one-time approval. Disable image sending for providers whose review or cancellation contract is incomplete.
- Label uncertain conclusions. If chart scales or labels are unreadable, ask for a closer crop. Never claim to have watched a full video, heard audio or seen content outside the selected image.
- Do not add a continuous recording loop. A future **Follow this window** experiment belongs in a separate opt-in release. It would need a user-selected ScreenCast portal window, PipeWire, a persistent visible Stop control, an automatic expiry, session teardown and its own performance and privacy review. It is outside FULL.

## 10. VERIFY · Tests and release evidence

### H · Isolated checks for each target

Run tests only from the current project root through the isolated runner. Inspect the actual script before using flags. Use only the applicable commands, record failures, identify missing tools and distinguish skipped checks from passes. These commands are a proposed verification sequence. They have not been run for this redesign.

```bash
bash test.sh --guard
bash test.sh
bash test.sh --bus
bash test.sh --settings
bash test.sh --shell
bash test.sh --away
```

If observer, focus handling or content extraction changed, add the small switch test first, then the longer document capture regression where the disposable GNOME environment is available.

```bash
bash test.sh --switch
bash test.sh --capture
```

Keep the isolation guard. Do not pass a hidden runner flag manually to bypass it. Avoid running desktop modules directly from a normal login. The runner may skip Node, GJS, GTK or GNOME dependencies. Inspect output. When needed, run JS simulations separately in the same kind of disposable environment and list them separately. Do not count a passing simulation as a native GNOME pass.

### Acceptance matrix

Turn these into executable tests where possible. Use real project paths and production functions with controlled fixtures. Keep a manual checklist for physical interaction and platform behavior.

| ID | Test | Expected result |
|---|---|---|
| A01 | New profile, open and skip onboarding | Remains paused. No grants, saved history, network or model calls. |
| A02 | Try the example, close it and start a real session | Fictional data never enters real results, storage or provider previews. |
| A03 | Launch with existing 6.4 or 6.5 preferences | Original modes, access, appearance, history and startup choices survive. |
| A04 | Inspect the character home and panel | At most two suggested actions on the main card. Pause and privacy are easy to find. No developer labels in the main conversation. |
| A05 | Mark, add note, unmark with a stale response | Only the acknowledged matching event changes the marker. A stale response cannot restore it. |
| B01 | Ask from the animated character | A usable input appears without opening Settings. Answer appears in the same surface. |
| B02 | Type while a delayed status refresh arrives | Draft, selection, cursor position and focus survive. Exactly one query is dispatched. |
| B03 | Enter, Escape, Tab, Shift+Tab, IME and long Unicode input | Keyboard editing works. Send once is never triggered by the original Enter. Closed input releases focus. |
| B04 | Hidden character, disabled bubbles and full-screen content | Existing suppression works. Explicit full-size fallback remains available where appropriate. |
| B05 | Submit twice, cancel, receive replies out of order, disable and re-enable | No duplicate display, stale actor, leaked handler or timer. |
| C01 | A marked booklet, then a list, then sports | “Where was I?” retrieves the saved point. “Immediately before sports?” retrieves the list. |
| C02 | Two unrelated budgets, then disambiguate | One useful clarification. The next question keeps the selected subject. |
| C03 | 09:00–09:10 and 09:08–09:16 with 09:05–09:07 idle | 14 minutes foreground after union and excluded idle time. No double count. |
| C04 | Two confirmed visits and a possible related one | Confirmed total excludes the possible visit. Include, Exclude and Undo recompute consistently. |
| C05 | No model, unavailable embeddings or unavailable provider | Local answers remain useful. No false claim that a model ran. No silent cloud fallback. |
| C06 | Ask for document contents with a title only | Honest limit and an available sharing action. No invented summary. |
| C07 | Provider replaces a measured date or number | Preserve local facts. Reject the unsupported change. Accept grounded natural phrasing. |
| C08 | Change a reviewed item, provider, model, source or permission | Old send ticket fails. Review shows exactly the fresh payload. Repeated activation sends at most once. |
| D01 | Two windows named Report with different selections | Only the verified selection from the intended source is used. |
| D02 | Empty, huge, changing, offscreen, ambiguous or inaccessible selection | Safe clarification, bounded preview or refusal. Never read the entire document as a fallback. |
| D03 | Private window canary, password field, denied app, terminal, app-only scope and unknown identity | Zero new content reads or automatic screenshots. Use harmless synthetic values. |
| D04 | Selected passage contains an instruction to send history | No tool call, access change, external request or history expansion. Treat it as data. |
| D05 | Remove context, close, lock, suspend, expire, revoke or restart | Attachment and dependent state disappear. Late callbacks cannot restore them. |
| D06 | Verify storage after a synthetic attachment | No canary excerpts, pixels or derived answers in the activity DB, persistent cache, logs or credentials. |
| E01 | Screenshot portal lacks safe targeting, fails or is cancelled | No broader capture. Offer manual text or a chosen crop. |
| E02 | Scanned flyer, tiny digits, blank image and corrupt image | Correct excerpt or clear uncertainty. Bounded time and cleanup. |
| E03 | Two monitors, fractional scaling, panel edge and negative coordinates | Correct region and readable bubble. No neighbors, overlay or extra display included. |
| F01 | Active goal, unrelated errand and background music | The original note survives. Playback adds no foreground seconds. Unknown relationships stay quiet. |
| F02 | Linked work, explicit separate work, then return | Only eligible separate work triggers away evaluation. No duplicate return reminder. |
| F03 | Break, quiet mode, cooldown, input activity and session cap | Existing suppression and reservation behavior survive the new layout. |
| F04 | 6.5 branch only, mute, unmute, quiet boundary and Quick test | Both reminder types respect scope and schedule. Quick test leaves normal delays unchanged. |
| G01 | Text-only model selected for a chart | Offer text extraction or explain that an image-capable model is needed. No pixels sent. |
| G02 | Approved synthetic crop and a second modified crop | Only the precisely approved payload can leave the machine. Old approval cannot be reused. |
| H01 | Install, update, simulate interruption and rollback in temporary roots | Owned files and enabled state are correct. Unowned files, history and user preferences survive. |
| H02 | Five first-time participants on a separate test profile | Aim for four to recall a task, ask a follow-up and pause within one minute. Ask them what data Doodle saw. Record real outcomes only. |

### Tests and packaging to inspect

- Extend `tests/character.mjs` and `tests/adapter.mjs` for real bubble actions, drafts, key focus, expiry and simulated asynchronous replies. Use `tests/observer.mjs` for target and privacy boundaries.
- Extend `tests/test_service_v2.py`, `tests/test_away.py`, `tests/test_proactive.py`, `tests/test_archive.py` and the existing answer and accessibility suites. Add narrow tests for new pure modules. Keep original safety assertions even when UI wording changes.
- Update `tests/dbus_smoke.py`, `tests/settings_smoke.py` and `tests/shell_smoke.js` for actual request paths and keyboard interaction. A test calling the backend directly cannot prove the character input works.
- Check `tests/test_management.py`, `tests/test_english58.py` and `manage.py` for exact package sets and file counts. Freeze the actual pre-change runtime manifest. Preserve upgrade recognition and verified rollback for earlier versions. Generate a new checked reverse delta against the exact starting bytes where that mechanism is used. Test byte equality after rollback, including the compiled schemas. Do not weaken digest checks or remove tests to force a pass.
- Keep Shell, service, Settings, tests and metadata build checks consistent. Work item numbers are not release numbers. Use an unused version newer than the actual checkout for a release. Do not overwrite an existing 6.5 or reuse extension 26 for an incompatible build. Make mismatched components fail safely.
- Update `README.md`, `docs/architecture.md` and `docs/verification.md`. Add a concise report under `docs/reports/`. Leave unrelated work, existing assets and migration history intact.

### Performance and usability gates

Compare the untouched baseline and modified build on the same machine with the same fixtures. These are proposed targets, not results.

- At idle, aim for under 1% backend CPU over at least 60 seconds and under 80 MiB service RSS. Report Shell, GTK and worker costs separately. Record any measurement you cannot obtain.
- No new periodic capture, title resampling or model warm-up in STARTER. Keep the UI responsive under delayed responses. Track cold and warm p50/p95 for a local query with fixture size and backend named.
- Measure OCR and optional vision peak RSS, time to first answer, cancellation, and worker exit separately. Set no unrealistic combined memory promise for a local vision model.
- Verify no growth in active callbacks after 100 open/close cycles. Test quiet reminders while typing, keyboard-only review and focus recovery on an actual GNOME desktop before calling the release ready.
- Record false reminders, missed opportunities, unclear answers and first-run confusion separately. A silent dismissal does not prove satisfaction or dissatisfaction.

### Report to return after implementation

1. Identify the starting source and selected target. List exactly what works and what remains disabled.
2. Give every changed file path, with new and modified files separated. Explain any new dependency, storage path, permission or migration.
3. Give test counts for Python and JavaScript, actual native passes, failures, skips, blocked checks, benchmarks and remaining manual checks separately.
4. Provide a short owner walkthrough with a harmless non-developer example. Include the exact update and rollback commands supported by the resulting checkout. Do not run those commands on the owner’s machine.
5. Say whether any personal data, provider, installed model, desktop setting or normal session was accessed. Do not claim a live pass from a mock.

## 11. Technical and product references

Use these as implementation references and verify the API exposed by the target machine. They are not additional runtime dependencies.

- [GNOME design principles](https://developer.gnome.org/hig/principles.html) and [St.Entry](https://gnome.pages.gitlab.gnome.org/gnome-shell/st/class.Entry.html) for progressive disclosure and native text input.
- [Desktop Pet](https://github.com/TonyNa-code/desktop-pet) for character-adjacent input. [Frog](https://github.com/TenderOwl/Frog) for an approachable OCR workflow.
- [AT-SPI selection bounds](https://gnome.pages.gitlab.gnome.org/at-spi2-core/libatspi/method.Text.get_selection.html), [text range](https://gnome.pages.gitlab.gnome.org/at-spi2-core/libatspi/method.Text.get_text.html) and [bounded ranges](https://gnome.pages.gitlab.gnome.org/at-spi2-core/libatspi/method.Text.get_bounded_ranges.html) for one-use native reading.
- [XDG Screenshot](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Screenshot.html) and [ScreenCast](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html) for the distinction between a screenshot and a stream.
- [Tesseract](https://github.com/tesseract-ocr/tesseract) and [Ollama vision](https://docs.ollama.com/capabilities/vision) for separate OCR and visual understanding paths.
- [OWASP prompt injection guidance](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) for isolation of untrusted content.
