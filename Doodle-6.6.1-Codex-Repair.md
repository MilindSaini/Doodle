# Doodle 6.6.1 · Repair everyday conversations and protect saved history

**Implementation brief for Codex**  •  Ubuntu GNOME 46 Wayland  •  English  •  Existing Everyday Assistant

Milind, put this file at the top of the current Doodle checkout. Section 1 is your prompt. Everything else is the implementation contract for Codex. The 12 replay cases are embedded at the end. A separate JSON copy is provided for convenience. You can use the Markdown file alone.

## 1. Paste this into Codex

```text
Read Doodle-6.6.1-Codex-Repair.md end to end and follow its full repair scope.
Work in my current Doodle checkout. Inspect AGENTS.md, the real version, local
changes, production paths, existing tests and packaging before editing.
Preserve my work, including the animated assistant, inline Ask and reminder settings.

Implement all repairs in sections 4 through 9. Fix deletion safety first.
Reproduce each failure, add regression tests, change production code, then run
the relevant isolated checks and fix regressions. Build the replay adapter and
use the embedded test data. Keep the built-in BGE model and operating points.
Do not stop at a plan, mock UI, diagnostic script or an explanation.

Use fictional data only. Do not install, update or restart my installed Doodle,
connect to my normal desktop bus, open personal history, access credentials, send
model requests over the network, download models or delete real data.
A verified, already installed local BGE model may run offline on fictional text.
Keep unsupported checks visibly blocked and continue independent work.

Return changed paths, the actual causes, before/after measurements, individual
failures or skips, isolated test commands, rollback and safe owner verification.
Do not claim a live NVIDIA, real desktop or physical input pass from a mock.
Do not start document reading, screen capture, OCR, vision or app automation.
```

## 2. Baseline and definition of success

The evidence is the supplied *Doodle 6.6.0 — End-to-end testing report*. The source available when this brief was written was 6.5.0, extension 26. Earlier code paths below are **inspection leads**. The 6.6 report identifies `companion/replies.py` and an inline Ask composer that must be checked on the user's branch. If the checkout has advanced, repair the equivalent paths in place. If an older checkout lacks Everyday Assistant, preserve it, report the missing base and do only compatible independent work. Never restore an old ZIP over current code.

| Reported symptom | Acceptance condition |
|---|---|
| One panel action can erase the archive | Pausing, resetting, reconnecting and cancelling cannot permanently delete a single saved visit. One deliberate confirmation can only erase the displayed scope. |
| Standard switch and capture runners time out on label zero | The normal commands pass in disposable GNOME with 2/2 and 54/54 ordered visits. A separate test proves Overview still blocks observation. |
| The day action shows zero with an empty live session | Button, shortcut and typed wording agree on local date, coverage, two saved visits and 150 seconds. |
| The same piano history yields six minutes or two | Broad, pronoun, fresh named query and paraphrase resolve the same three IDs and 360 seconds. A literal-title question can legitimately return 120 seconds. |
| “Right before this” loses the previous answer | A single permitted event anchors the timeline lookup across the inline composer and the settings path. |
| Two budgets are silently combined | Ask once, accept a choice in ordinary English, carry it forward. Only an explicit combined choice yields 900 seconds. |
| Awkward replies and misleading online failures | Short, grammatical, evidence-backed local answers. Distinguish rejected replies, abstention, timeout and no send. |

Reported baseline only. The 485 Python checks, 40 JavaScript groups and 9 real BGE checks passed in the supplied report. Its existing English dataset reached 100% precision, 94.4% recall and 9/9 complete unfamiliar groups. Its separate exploratory set reached 9/12 complete broad groups, 3/12 exact named matches and 12/12 retained follow-ups. A stable follow-up can repeat an incorrect group. Measure **correctness and consistency separately**. The 54-document pass required a temporary harness change. Never report that result as a pass of the unmodified runner.

**Scope** — Preserve the existing GJS character, GTK4 preferences, D-Bus service, Python workers, SQLite data model, short-lived conversation state, reminder timing, seven-day retention, app access, user corrections and reviewed hosted requests. Keep everyday use local and available offline. Do not train a model, add a vector database, deploy an always-running LLM, grant broader permissions or create another assistant application.

## 3. Locate the real paths before editing

Run in the repository root. Read each script before executing it. Work only in a development checkout. Leave the installed extension directory untouched.

```bash
pwd
git status --short
git diff --stat
git diff --cached --stat
cat gnome/metadata.json
rg -n '6\.6\.0|6\.5\.0|6\.6\.1' README.md manage.py companion gnome | head -60
rg -n 'forget\(|ask_erase|pending-erase|Pause and forget|deletion unconfirmed|confirm: true' gnome companion
rg -n 'Summarize my day|summary|observationHealth|approved title|overview\.' gnome tests/shell_smoke.js
rg -n 'def (plan|rank|bge_named|resolve|measure|remember_subject|present_subject|consume)|class (Hybrid|Subject)' companion doodle_hybrid
bash test.sh --guard
```

If the checkout is an extracted archive, take a source-only diff baseline without Git. Use the repo's own isolation guard. In particular, inspect `test.sh` to ensure each flag below is handled explicitly. A default suite running after an unknown flag is a false pass.

| Trace | Earlier locations to inspect | What to establish |
|---|---|---|
| History deletion | `gnome/extension.js`, `gnome/panel.js`, `companion/settings.py`, `companion/history.py`, `doodle_memory/store.py` | Which control creates confirmation, who owns the scope, how an interruption resumes |
| Observation | `gnome/extension.js`, `gnome/observer.js`, `gnome/panel.js`, `tests/shell_smoke.js` and `tests/shell_smoke.py` | Focus, permission, visibility, debounce, dispatch, archive acknowledgement |
| Ask and actions | `gnome/character/conversation.js`, `gnome/panel.js`, `companion/settings.py`, `companion/answers.py` | Payload differences, explicit scope, reference grammar, answer routing |
| Local facts | `companion/hybrid.py`, `companion/intelligence.py`, `doodle_hybrid/discovery.py`, `doodle_hybrid/topics.py` | How candidates are collected, grouped, corrected and measured |
| Responses | `companion/replies.py` if present, `companion/hybrid_worker.py`, `doodle_hybrid/engine.py`, `companion/hybrid.py` | Where a valid reply, abstention or rejection becomes user-facing text |
| Tests and release | `tests/test_ai_replay.py`, `tests/test_subjects.py`, `tests/english_acceptance.py`, `tests/adapter.mjs`, `tests/character.mjs`, `manage.py` | Reuse the service path, prove packaging and preserve migrations |

Record the first failing boundary for each defect. Keep synthetic traces opt-in and limited to test IDs, decisions, scope, counters and elapsed time. Production diagnostics must never print raw titles, prompts, notes, credentials, embeddings or screenshots.

## 4. P0 · Make pausing safe and deletion intentional

### Separate the actions

| User action | Behavior | Where it belongs |
|---|---|---|
| Pause observation | Close the last authorized interval once, stop collection and reminders, revoke temporary grants, clear transient data as existing privacy policy requires. Preserve saved history. | Character and panel |
| Clear current session | Clear live recall, question context, unsaved session state and pending previews. Keep existing saved visits and saved goals. Leave paused. | Secondary menu with short explanation |
| Delete saved history… | Open the existing Settings history controls. Let the user choose a date, application, saved session or all saved activity. Explain the exact scope, then confirm. | Settings only for the irreversible step |

In the earlier code, the panel called `_phase.forget({everything: true})` and `forget(scope)` synthesized `confirm: true`. Settings already had `ask_erase(key)` with a dialog. Find every caller. Remove the one-click path and route the panel link to Settings. Keep the safe pause control visible and keyboard accessible. If the privacy reset on pause already clears live memory, say so. Never preserve sensitive live content just to make two buttons look different.

**Critical distinction.** The historical `forget` request with `scope.session` can delete persisted rows. Never use it to implement “Clear current session”. Keep deletion of a saved session distinctly labelled. Audit any session-scoped request that calls `_setMode('off')` before resolving the session. A reset can invalidate or change the target. Resolve the exact stored session on the service before the pause can change it.

### Confirmation and recovery contract

1. Use the existing native dialog where possible. Example for all history, after verifying the actual store behavior — **Delete all saved activity?** “This deletes your saved visits and associated saved goals and notes. Doodle will pause. You can’t undo this.” Buttons **Cancel** and **Delete saved activity**. For narrower scopes state the actual affected data and dates. Never promise forensic erasure.
2. Set Cancel as default and close response. Escape, closing, implicit Enter and an unanswered prompt do nothing destructive. An explicitly focused confirmation control remains keyboard operable. Do not share an Enter handler with Ask or hosted review.
3. Enforce the boundary below the UI. Prefer a two-step operation on the current authenticated channel. A read-only prepare operation normalizes exactly one scope and returns an opaque, short-lived one-use ID plus the display scope. Bind it to the service instance, authorized caller, active settings interaction, selected scope and appropriate generation. Bind session IDs before reset. A confirmation uses that ID only. Revalidate authorization and expiry, consume atomically, then perform the existing archive operation. A bare boolean, a stale ID, a changed scope or replay must fail closed. Never reuse model-review tickets. No new long-lived authorization.
4. If Settings runs through a Shell bridge, verify the child and request revision at the bridge, then check the existing D-Bus caller identity at the service. Adding a token does not prove that a person clicked. The actual confirmation dialog and a trusted path are both required. Preserve history read paths and API shape where possible. If the protocol changes, update both peers, their validators and mismatch handling. An old peer must not bypass confirmation.
5. Cancel on close, lock, mode change, service-owner change or expiry. Do not write a pending deletion on prepare or cancellation. Prevent accidental widening during retries. Use the existing transactional store, drain or invalidate queued writes at the deletion boundary and ensure late callbacks cannot resurrect deleted records. Report success only after the intended transaction has committed and relevant in-memory caches are invalidated.
6. Audit `pending-erase` and startup recovery. The earlier service could automatically resume a pending scope. Distinguish a durable, newly confirmed operation from a legacy or unverifiable pending request. Never automatically apply a legacy ambiguous “everything” request. Quarantine it without exposing affected history, keep privacy cleanup protections, show a safe recovery path and require a fresh review for uncertain deletion. A confirmed interrupted operation may reconcile only its original frozen scope. Test restart before and after commit. Do not automatically retry a wider date or erase-all scope. Never disable retention purge or permission-revocation cleanup.
7. Replace “Retry Pause and forget everything” and any “or erase all” recovery prompts. Use “Doodle is paused. Reconnect to try again.” If a previously confirmed deletion has an unknown outcome, use “I couldn’t confirm whether the deletion finished. Check saved history when the service reconnects.” Separate live reset status from permanent deletion status.

**Regression evidence** — In a temporary archive seed visits on two dates, two apps and two sessions, with saved notes and hidden records. Compare IDs, counts, goal associations and pending state before and after pause, clear, cancel, lock, restart, stale-setting change, forged boolean, replay, failed commit and confirmed scoped deletion. Cancel and pause must issue zero archive-delete requests. Confirm twice must commit once. Failed storage must never report success.

## 5. P0 · Repair the GNOME test driver and tell the truth about capture

The report saw a connected listener with zero stable samples and zero dispatches while Overview was visible. This explains that run. It does not establish that every future capture failure is an Overview issue.

In the earlier harness, `runTest()` called `Main.overview.hide()` before branching. `exercisePointer()` separately moved the virtual pointer away from the top edge, hid Overview and waited for readiness. The capture branch bypassed that sequence. Investigate whether the first virtual motion or startup transition reopens Overview. Fix the race in the disposable harness.

### In tests only

- Factor a bounded asynchronous readiness helper used by both capture modes and the input test. Assert the private test display, staged extension, temporary profile and dedicated bus before moving any pointer. Wait for Shell startup and the fixture window to be mapped. Move the test pointer into a safe interior point of the fixture monitor and verify the position.
- Dismiss Overview only inside this guarded test driver. Wait for the completed hidden state, no relevant Shell grab, and the correct focused fixture. Cover both already-hidden and transitioning states. Subscribe before changing state if using signals. Disconnect all handlers in cleanup. Keep an explicit timeout and at most one bounded re-activation before measurement.
- Recheck after the virtual motion that precedes title zero. For two real windows, activate and verify the intended window for each step. For the 54-title editor, verify the fixture window and wait for the label acknowledgement after each update. Confirm the ordinary permission/start handshake, listener, session and storage readiness. Never bypass the normal generation, focus, title, stability or privacy checks.
- On timeout include the blocked stage, Overview visibility, grab presence, focus match, listener, policy state, stable/dispatched/accepted counts and store state. Fail with the precise reason. Do not retry until green, inflate timeouts, hardcode a pass count or insert rows directly.
- Add a distinct negative test that leaves Overview open through a full stability period, changes a fictional title and checks for no title dispatch or persistence during that period. The driver must leave Overview untouched for that assertion. Hide it afterward, focus an approved new title and verify a fresh sample with no backfilled gap. A boundary or anonymous gap event is allowed.

### In the shipped application

Never dismiss Overview, control focus or synthesize input. Derive display state from the same conditions that govern collection. A configured mode is different from an actively captured observation.

| Dimension | Values or precedence |
|---|---|
| Service | Unavailable, connecting, ready |
| Collection, when ready | Locked/asleep, paused, Overview, idle, listener reconnecting, no focused window, app approval needed, privacy restriction, stabilizing, observing |
| History | Off, starting, saving, saved, failed. Show separately from collection. |

Render only the most useful state and a brief hint. Example — “Waiting for you to leave Overview.” Another example — “Remembering this session. Saved history is off.” Suppress app identity in private, locked or unapproved states. A stale backend dictionary must not overwrite the new Shell blocker. Refresh on current lifecycle events, including Overview showing and hidden, with cleanup on disable. Reject a reply or timer created before a privacy transition. No new polling loop.

**Pass criteria** — Run the normal `--switch` command three times and `--capture` twice from fresh disposable sessions if supported. Keep the existing per-visit tolerance and exact ordered-title assertions. In the earlier harness the range was 3–5 seconds per visit. Treat the reported 243.075 seconds as an observation. Keep it out of pass criteria. Report each attempt and any flakiness.

## 6. P0 · One interpretation of “today” for every entry point

In the older path the character sent `{action: 'summary'}`. A missing question became generic text. The search path could derive today from the question, while `Hybrid.fetch` selected the archive from the presence of `first`. Trace this through the actual 6.6 handlers, including the panel, inline Ask, Settings, quick actions and keyboard handling.

**Design** — Translate a UI action or typed question into a single local plan before reading activity. Normalize date bounds once on the service. Use the existing validated fields and translation points. The strings below are conceptual scope names. If a field is added, validate it at the Settings bridge, D-Bus and service boundaries. Do not mix a local normalized prompt into a hosted preview.

| User input | Scope | Required behavior |
|---|---|---|
| Summarize my day, Summarize today, daily button | `today` | Same local calendar date and query as typed Ask, even if live recall is empty |
| Summarize yesterday | `yesterday` | Previous local calendar date |
| Summarize my current session | `session` | Only that session, respecting its own start and visibility |
| Summarize this activity | `activity` | Current resolved activity and its valid bounds. Ask which if missing or ambiguous |
| Summarize the selected date range in Settings | `range` | Preserve explicit selected dates. If the wording contradicts the chosen range, ask or visibly resolve before calculation |

A minimal compatible fix may route the dedicated daily button through the **same** `action: 'search'` with `question: 'Summarize today'` as the composer, preserving the existing English planner. Keep intended generic summary controls scoped to their labels. Back it with a shared scope resolver and tests. Do not globally change every summary call to “today”.

**Time accounting**

1. Capture the reference instant and local zone once per request. Construct the start of the chosen local date and the start of the next local date. Convert both to absolute instants for interval arithmetic, including 23- and 25-hour dates. Clip at the request cutoff and existing retention/authorization boundaries. Handle existing date-partitioned rows without counting both partitions twice. Preserve the application's established policy for travel between time zones and document it.
2. Read the authorized stored timeline for the period. If the design includes an open foreground visit, use the existing cut/flush operation or include just the verified unflushed tail. Deduplicate by stable identity plus interval coverage. Never add a live total to an archive total blindly. A saved day must be queryable through the supported path when a new live session has zero visits. Do not require enabling observation to see otherwise accessible saved data.
3. When history is disabled or incomplete, say “I can only see this session” or “I have records from 2:10 pm onward” when supported. Offer an explicit session alternative. Do not manufacture a full-day zero on storage failure or silently broaden access. Show the resolved date/range and any incompleteness.
4. Generate the day total from the complete permitted interval stream. Derive a short list of highlights and a remainder. Account for overlapping group memberships in a daily breakdown using the existing once-per-interval attribution. A display limit or a model request limit cannot limit the total.
5. A local summary must not trigger a network request. Hosted enrichment stays separate, uses only a reviewed projection and cannot replace the authoritative local total.

**Regression** — Fake local time at 18:00. Store two non-overlapping foreground visits today of 60 and 90 seconds, plus a 40-second visit yesterday. Empty live session. Test actual button and actual typed dispatch down to the service. Today returns two visits and 150 seconds, yesterday returns one and 40 seconds, and current session returns zero. Add midnight clipping, a 30-second duplicate live tail, a missing archive, retention expiry and both DST transitions. Compare scope, local date, count, seconds, coverage and displayed wording.

## 7. P0 · Make named questions and discovered activities agree

The most useful fix is to **match a question to an activity before timing it**. A matching title can identify a group even when the other titles describe individual steps. A single common word can also identify several independent activities.

```mermaid
flowchart TD
    Q["Button or typed question"] --> P["Intent, time range and reference"]
    P --> F["Permission-filtered timeline"]
    F --> C{"Request type"}
    C -->|"Order or day total"| T["Chronology and interval facts"]
    C -->|"Topic or related work"| G["Shared candidate groups"]
    G --> R{"Clear selection?"}
    R -->|"No"| A["Ask one question"]
    A -->|"Chosen option"| V["Revalidate scope and IDs"]
    R -->|"Yes"| V
    V --> T
    T --> L["Local answer and evidence"]
    L --> U["Character or Settings"]
    L -->|"Optional exact review"| H["Approved projection only"]
    H -->|"Validated explanation"| U
```

### 7.1 Trace the divergence

Inspect `doodle_hybrid/discovery.py` functions `rank`, `bge_groups`, `resolve_rivals`, `bge_named` and `returns`. Compare candidate coverage and grouping before changing the scoring. Inspect `companion/intelligence.py` functions `resolve`, `measure` and `interruptions`, then `Hybrid.resolved`, `present_subject`, `remember_subject` and `analyze`. Earlier code had several divergence points.

- Broad discovery could run extra group processing and consider different windows. Named retrieval evaluated members against literal anchors. A group could already exist but a later per-title test discarded most of it.
- `resolve` treated every direct hit as a seed. The old common-token guard required at least three accepted items. Two different budgets could skip the ambiguity check entirely.
- The worker passed only a few group previews and visible references. Never reconstruct full membership or exact duration from a preview. Use the full request-local membership with a strictly bounded serialized result.
- Compare intermediate decisions for the same synthetic scope, using row IDs and reason codes. Label missing candidates, weak group selection, incompatible evidence, ambiguous selection, re-filtered accepted members and display-only truncation separately. The report does not establish which of these affects every example.

### 7.2 Use a shared, short-lived activity resolution

Extend existing `Subject`, `Query` and prior-state handling before adding new types. Use a small immutable representation where possible. The logical fields are shown below. They do not require new tables or persistence.

| Field | Rule |
|---|---|
| Scope | Permission and service generations, retention revision, source, time bounds, segment constraints and cutoff |
| Identity | Opaque request-local activity ID, stable visit references and optional confirmed goal ID. Never a raw title as a unique key. |
| Membership | Accepted, possible, explicitly excluded and manual-only references, plus a reason per reference. Keep sets disjoint. Literal hits are an independent subset for exact questions. |
| Matching evidence | Confirmed relationships, permitted labels, distinctive terms, worker-only pair and query signals, and conflicting evidence |
| Conversation | Last activity, last single visit, pending alternatives, original intent, bounds, correction revision and expiry |
| Facts | Derive from currently valid references and intervals. Recompute after permission changes or corrections. |

### 7.3 Resolve the group before counting seconds

Implement and measure the smallest change that enforces these rules.

1. **Filter first.** Run permission, sensitivity, availability, retention and time checks before ranking. Preserve privacy gaps, user-imposed separation, explicit exclusions and incompatible goals. Do not infer a link across a blocked segment. A marked goal can aid a “resume” question but cannot override an explicit query for a different subject.
2. **Build groups once per evidence set.** Give broad and named searches the same group-building and rivalry logic on the same eligible rows. Include meaningful singletons. For small cases within the existing BGE window, compare all eligible distinct labels. For large histories retain the bounded worker design with deterministic shared base candidates, existing query-specific anchors and representative coverage. Never compare every pair across the whole seven-day archive. Surface incomplete coverage if relevant members might be missing.
3. **Rank groups for the named topic.** Prefer a unique user-confirmed matching goal, then a distinctive literal anchor inside a strongly supported group. For indirect queries, compare the best few independent member matches, relation to a group representative, internal coherence and the gap to the next compatible group. Keep a separate score for singleton alternatives. Validate the selection against hard negatives. Avoid a rule that forces the weakest member to match the question directly. Avoid a rule that chooses the largest or longest group for every named query.
4. **Reuse the current evidence efficiently.** If the worker returns only pairwise cosine scores, keep all calculations in the ranking worker. For a complete set of unit-normalized member vectors, the cosine between query and normalized sum can be computed as `sum(q_i) / sqrt(n + 2 * sum(pair_ij for i < j))`. Here `q_i` is the query-to-member cosine. Check for complete real scores, distinct labels, matching representation, a nonzero norm and finite values. Ignore this feature if unavailable. Never treat missing pairs as zero similarity. Use this optional feature only for ranking. No raw vectors need to enter the service or SQLite.
5. **Preserve built-in BGE settings.** Do not replace them with the experimental policy that reportedly completed only two of nine groups. Keep separate MiniLM and keyword behavior. Use the existing rank fusion if helpful. Calibrate any new group decision on independent development data only. For ambiguous or poorly separated alternatives, ask a question. Never force a match just because one candidate ranked first.
6. **Apply membership once.** Treat a coherent group as a candidate activity even if just one member names the topic. Preserve accepted, possible, explicitly excluded and manual-only evidence. Count a member only once. A semantic guess must never become a new anchor for recursive expansion. Repeated identical labels may correspond to separate visits, but repetition alone provides no independent topical support. Validate worker indices against the exact originating rows before translating them into stable visit IDs.
7. **Explain uncertainty.** If indirect visits are only possible, show the accepted duration and the extra non-overlapping possible duration separately. Keep Why, Include, Exclude, Separate and Undo functional. Do not change local membership when only the hosted preview is edited. The AI sharing subset is never the local fact set.
8. **Keep exact search exact.** “How long was ‘Piano fingering exercises’ open?” targets the literal title. “How long did I spend on piano?” targets the activity. “When was piano first mentioned?” and “When did I first start that activity?” may have distinct times. Check the planner before looking at a cached activity.

A useful internal design is sketched below. Adapt existing interfaces and keep raw labels out of persistent caches.

```text
plan = normalize(question_or_action, current_scope)
rows = authorized_timeline(plan.bounds, snapshot)
if plan asks about a single visit or exact title:
    answer with that reference and the permitted chronology
else if plan requests a daily total:
    measure the entire permitted period
else:
    validate any pending choice or prior activity against this scope
    if a compatible follow-up has a live resolved membership:
        reuse its references, including previous corrections
    otherwise:
        candidates = grouped evidence plus independent alternatives
        selection = choose using topic evidence, conflicts and ambiguity
        if selection is unclear:
            return a clarification, without publishing a combined duration
    revalidate chosen references and corrections
    measure accepted intervals and possible additional intervals separately
render one answer from validated facts
```

### 7.4 Timing rules and the piano example

Respect the store's half-open interval convention `[start, end)`. Intersect with the requested scope, merge overlapping accepted intervals, subtract the normalized union of disallowed intervals, then sum. Round once for display. For live rows that already represent mutually exclusive foreground seconds, preserve that invariant or explicitly normalize them. Never infer time from a title's mere presence. Never count idle, locked, unknown, paused, private or background media periods as foreground work.

```text
counted(A) = length(union(clipped permitted intervals of A) minus union(blocked))
accepted_seconds = counted(accepted)
possible_extra = counted(accepted union possible) - accepted_seconds
```

**Piano test E05.** The synthetic visits begin at 09:00. Fingering runs 120 seconds, flight prices 30, inversions 120, bank opening times 30 and scales 120. The three matching visits total 360 seconds. All five total 420 seconds. The two intervening items account for 60 seconds. A title-only literal search for the first document yields 120 seconds. Removing inversions yields 240. Undo restores 360. A matching total with a wrong set of IDs fails.

Only count an interruption as a permitted intervening visit or contiguous sequence of visits between two accepted foreground spans in the same valid segment. Exclude leading and trailing unrelated visits, overlapping duplicates, unknown time and tentative members. Do not infer distraction or its cause. When computing an interruption follow-up, inspect the full permitted timeline, including permitted visits between group members.

## 8. P1 · Keep conversational references and ask only when needed

Use a small conversation state in RAM. Preserve the existing expiry limit, capped by each record's remaining life. Separate the **last single visit** from the **last selected activity** and the **current permitted foreground visit**. Pending clarification is its own state. The earlier service stored `prior['single']` and group references, but a UI-only recall may bypass the normal Ask memory path. Verify both typed and character recall. Record the authoritative event reference for the result the user actually saw. Never parse a displayed sentence to recover a title.

| Wording | Required reference or action |
|---|---|
| “What am I looking at now?” | Current stable, approved foreground identity. Ignore Doodle's own composer. If only the last observation is available, label it as last seen. |
| “Where was I?” / “Where did I leave off?” | Reuse the existing recall and marked-work policy. Identify whether this is a saved note, marked place or most recent task. Save the displayed anchor. |
| “What was I doing right before this?” | After a single recall, use its event ID. With no conversational anchor, use the verified current visit. Search the full allowed timeline for its predecessor. |
| “Before [explicit title]?” | Use that title in the requested date range. Disambiguate repeated occurrences if they would yield conflicting answers. |
| “How long on it?” / “When did I first start?” | Use the chosen activity and its bounds. An intervening first-seen answer must not shrink later duration to one visit. |
| “The previous one” / “the other one” | Use the active list or two-choice context where unambiguous. If three alternatives remain, ask which. |
| “What have I been doing?” / “What was I just doing?” | Use a visibly labelled recent-session view or last permitted activity. Do not treat grammar words as keywords. |
| “What was I supposed to check?” | Return an explicit saved note when authorized. Distinguish a suggestion from a saved intention. |
| “What is this document about?” / “What did it say?” | Unless content was explicitly provided under an existing permission, state that only its name is available. Do not describe unseen text. |

Resolve explicit titles or time ranges before pronouns. A privacy gap prevents a claim about what happened immediately before the current window. If useful, say “The last place I could see before the gap was …” without identifying what was hidden. An explicit topic change must replace an incompatible prior. When an app loses permission, drop affected references before answering and cancel affected previews. Clear sensitive state on privacy transitions, service/generation changes, session clear, history deletion, retention expiry and thread reset. Preserve an in-progress draft on ordinary visual refreshes. Neither Enter during IME composition nor a response to a clarification may confirm deletion or sharing.

### Two-budget regression with no manual labels

Create two contiguous but independent visits, **Grocery budget** for 300 seconds and **Dinner budget** for 600. Do not pre-mark them separate. When the query's only evidence is the shared generic term and both titles have incompatible or unsupported distinct modifiers, detect ambiguity even with two candidates. Downweight the common token using the candidate set, examine distinguishing terms and independent user/group evidence, and avoid an English domain blacklist. Also test two titles genuinely linked to one confirmed plan to prevent excessive clarification.

1. “How long did I spend on budget?” → “I found two budgets. Did you mean groceries, dinner, or both?” Provide compact text options and allow typing. No total yet.
2. “Dinner” → 600 seconds. “When did I first open it?” → the start of Dinner. Keep selection through later duration and related-document questions.
3. In a fresh conversation, “Both” after the same clarification → 900 seconds, with overlap handled once. Combining for one answer does not permanently merge the activities or modify the user's corrections.
4. Add a third candidate, **Wedding budget**. “I mean the wedding one” selects only that candidate. “The other one” with multiple alternatives asks for clarification. “All three” explicitly combines them.
5. Bind each choice to the pending intent, valid IDs and revision. Reset on a new unrelated query, expiry, revocation or cancellation. A stale button may never select the same index from a replacement list. An unrelated fresh question containing “both” must not reuse an old selection.

## 9. P1 · Write a useful local answer and explain provider failures accurately

### Answer from facts first

Inspect the real `companion/replies.py` and the branches that bypass it. Build one shared answer record for the bubble, Settings and accessible labels. Adapt existing fields. Use a kind, resolved time scope, permitted IDs, exact duration, available labels, evidence type, uncertainty, source, provider outcome and optional next step. Keep identifiers internal. Derive short and expanded variants from the same facts.

- First sentence answers the question. Use a second sentence only for context, uncertainty or a useful next step. Keep details and corrections behind Why. Use proper sentence grammar and singular/plural for zero, one, multiple visits, mixed minutes and seconds, missing titles and first-seen times.
- Use a small set of representative human-readable labels in chronological order. Remove verified app suffixes for display only, preserve the user's titles internally, escape markup and truncate safely. Include a date if it is not obvious. Never say “You completed”, “you bought” or “you were distracted” from foreground evidence alone.
- Preserve the existing character, short-answer preference, accessible names, keyboard flow, focus and reminder suppression. No new permanent toolbar or duplicate confirmation buttons. Do not display diagnostics as a normal answer.
- A goal or note is evidence of what was recorded. “What did I leave unfinished?” can report an explicitly open goal or next step. A title alone cannot establish completion, why someone opened an app or what the page contained.

| Situation | Illustrative English reply |
|---|---|
| Timed, supported group | “You spent 6 minutes on piano practice, including fingering, chord inversions and scales. You switched away twice.” |
| Inferred title evidence only | “I found three documents that look related to piano practice. They were open for 6 minutes in total.” |
| First visit | “I first saw Shopping list at 9:04 am.” |
| Day with two stored visits | “You had two documents open for 2 minutes 30 seconds today.” |
| Rainwater predecessor | “Just before Tank sizes, you had Rainwater design handbook open.” |
| Marked next step | “You saved a reminder to check the security deposit conditions in Apartment rental agreement.” |
| Unknown contents | “I can see the document’s name, but I haven’t read the agreement.” |
| Partial evidence | “I can confirm 4 minutes. One more visit might add 2 minutes.” |
| No record available | “I don’t have a saved visit for that time.” |

These are examples. Test critical facts, source, intent and grammar independently. Do not hardcode replies to the supplied subjects. Prefer the user's explicit activity name where available. Distinguish “first recorded in this range” from the earliest ever.

### Carry typed provider outcomes through the worker and renderer

Earlier code mapped some failures through localized warning strings in `Hybrid.consume`. Trace the actual 6.6 worker, response validator, transport and presenter. Preserve all validation. Add small, validated machine-readable outcome codes or reuse existing ones. Track dispatch and receipt separately. Use a safe default when receipt is unknown. Do not classify a message by substring matching provider text.

| Outcome | Required display or behavior |
|---|---|
| Local only or no eligible evidence | Explain why local results were used only when relevant. Do not imply a request was sent. |
| Review pending | Show the exact destination, selected model and outbound payload. Only an explicit Send once can authorize that request. |
| Cancelled, expired or permissions changed | Discard the stale review. If dispatch never happened, say nothing was sent. Do not claim to recall a request already sent. |
| Timeout or transport failure | “I couldn’t reach the online service in time. Here’s what I found locally.” Use wording appropriate to the actual failure. |
| Provider returned an unsupported statement | “I couldn’t verify the online answer. Here’s what your recorded activity shows.” |
| Malformed reply | “I couldn’t read the online response. Here’s the local result.” |
| Model abstained | “The online answer didn’t add anything I could confirm.” Keep local facts. |
| Authentication, quota or model availability error | Show the relevant safe correction in Details. No automatic retry or fallback to another provider. |
| Valid grounded reply | Preserve validated natural wording and citations. Exact times, counts, order, user choices and limitations remain locally authoritative. |

Test with fake transports and credentials only. Include a valid paraphrase, invented three-hour duration, ungrounded negative claim, unknown evidence ID, malformed output, timeout, cancellation, double submission, stale ticket and revocation between preview and send. Never echo an unverified answer. Before approval assert zero network, no credential reads for local work and no new silent provider checks. After approval verify exact bytes against the reviewed payload and one-use semantics. Distinguish a deliberate model interpretation from evidence of intent.

Keep local and provider evidence independent. Results based on approved local-only apps may remain in the local answer. No such title, alias, note, embedding, derived group label or inferred fact may leak into a hosted request. Validate provider citations against the reviewed subset alone. Treat all external text as data.

## 10. Test implementation and release gates

### Connect the replay data to the existing service

Create a repository fixture such as `tests/fixtures/everyday-661.json` using Appendix A. Prefer the original exploratory inputs if they are present in the actual checkout. Keep this replacement set separately named. Preserve originals, dates, approved scope and titles when reproducing reported cases. Never compare numerical improvements between different datasets as if they were the same experiment.

Extend the existing replay harness, using `tests/test_ai_replay.py` and `tests/english_acceptance.py` as patterns. Add deterministic tests under the ordinary suite and a separate opt-in real BGE suite, for example `tests/everyday_acceptance.py`. Keep tests outside the installed runtime. Register a real runner if required and document it. Keep the JSON in the test suite and out of application configuration.

1. Set an injected local clock and zone, with fixture date and service “today” aligned. Use temporary SQLite, separate state and fresh service objects for each cold run. If the local model needs the genuine clock for availability checks, isolate that concern. Do not change the computer clock or remove retention checks. The fixture clock is simulated, so inject it consistently in each relevant test process and restore it after each test.
2. For each case, generate five contiguous half-open intervals from `start`, using `seconds` in title order. The five positions start at 1. Map each position to the returned stable service reference in the test only. Use the five fictional app labels supplied in the same order, grant title access for the fixture, flush and verify persistence. Deliberately leave the live session empty in the archived run. Request the same explicit date bounds for the broad and named paths. Also repeat with a live-only fixture. Do not double ingest.
3. Pass only authorized observations, the current question, normal app permissions and the chosen scope to the production path. Keep `expected`, `source`, `name`, future turns, fixture IDs and target positions outside production. Use real question dispatch, planner, worker, membership, marker, measurement and renderer. Never inject an expected group. A fake ranker can establish deterministic contract tests only. Report BGE quality only when a verified local BGE worker actually ran without fallback.
4. Run all four sequences independently with new conversations and reset ephemeral caches for cold tests. Compare membership via service refs before restricting the UI preview. Record whether the model was used, eligible counts, accepted positions, possible positions, reason codes, duration, interruptions, coverage and latency for each turn.

| Sequence | Turns | What it detects |
|---|---|---|
| Cold named | Named duration first, then first-seen, then pronoun duration | Whether naming a task works without discovery priming |
| Cold paraphrase | Alternate question first, then “How long did I spend on it?” | Natural wording and subject stability |
| Broad to named | Broad group, pronoun duration, named duration, first-seen, duration again | Shrinking a correct group or forgetting the activity |
| Named to broad | Named question, general discovery in the same scope, then pronoun | Broad discovery should remain correct for these single-coherent-group fixtures. Do not force equality in a genuinely multi-group day. |

5. Reorder and rename harmless app frames. Repeat with swapped visit lengths, equal lengths for all five, and some longer irrelevant visits. Preserve the expected title membership while recomputing times. Include a case with a relevant visit after the four visible results and a day beyond the BGE candidate window. This prevents a shortcut based on dwell time, title order, app or preview length.
6. Test a separate frozen set of unfamiliar topics and confusing near-matches before claiming generalization. Keep corrections and uncorrected retrieval results separate. Do not tune on the final set. Report genuine ambiguity as a clarification and count a clarification on a clear case as a miss.

### Essential controls beyond the 12 scenarios

| ID | Setup and action | Required evidence |
|---|---|---|
| S01 | Pause, clear live data, reconnect and restart with a seeded archive | Saved rows survive all four. No archive delete operation. |
| S02 | Open deletion, cancel, default Enter, Escape, close or lock | No mutation, token or pending job reusable afterward |
| S03 | Wrong scope, stale generation, forged boolean, replay and double click | Denied or ignored. One confirmed transaction at most. |
| S04 | Confirm day, app, saved-session and all-history separately in fresh temporary archives | Only the intended scope disappears. Verify related rows, stale caches and unaffected notes. |
| S05 | Crash before commit, after commit and with legacy pending marker | No scope expansion, no unsafe automatic retry or false success |
| O01 | Start in Overview, then leave after a blocked title change | Zero private title dispatch during Overview. Fresh approved capture afterward. |
| O02 | Run standard disposable switch and document fixtures | 2/2 and 54/54 persisted in order, original timing bounds retained |
| O03 | Missing focus, ignored app, idle, history off, failed listener, service restart | Truthful distinct status and no protected identifiers |
| O04 | Pause with history retained, view a unique title only during pause, resume elsewhere | Paused title absent from display, archive, search and any review |
| O05 | Fictional private browser, password manager, revoked or title-denied app | No restricted label enters the model, logs, archive, diagnostics or later recall |
| D01 | Saved 60 + 90 seconds today, empty live session, 40 yesterday | Same 150 seconds for day button, typed day and typed today. Yesterday 40, session 0. |
| D02 | One span crossing local midnight and dates around a clock change | Correct clipped periods and real elapsed seconds, no double counting |
| D03 | Duplicate live tail and overlapping blocked intervals | For foreground [0,120) and [90,180), blockers [50,70) and [60,80), eligible union is 150 seconds. |
| D04 | Compare summary of one selected group, session and saved day | Each is visibly labelled and uses only its own scope. Disabled history never fabricates a day. |
| D05 | 420 eligible visits, fewer visible highlights, some overlapping groups | Complete permitted aggregate, once-only attribution, explicit remainder or limited coverage |
| R01 | Piano E05 in both cold and warm conversations | IDs 1, 3, 5 and 360 seconds. Literal first title 120 seconds. |
| R02 | Exclude E05 position 3, ask named again, undo | 240 then 360 seconds. The revision remains attached to the same subject. |
| R03 | Travel E08, ask “What interrupted my research?” | Positions 2 and 4 in chronological order, no claim about the user's intention |
| R04 | Switch hosted review off and on, exclude an item from provider preview | Identical local facts and IDs. Only permitted projection changes. |
| R05 | Confirm one separation, force semantic similarity and include a weak bridge | Separation wins, no recursive inference, ambiguous additional time excluded |
| R06 | Missing BGE and a partial worker result | Honest fallback status with bounded local results. No fake BGE pass. |
| R07 | Six genuinely related visits, four preview slots | All six authorized accepted visits count even if the UI shows only four examples |
| C01 | Rainwater design handbook then Rainwater collection tank sizes, no marker | “Where was I?” identifies tank sizes. “Right before this?” and the explicit equivalent identify the handbook. |
| C02 | Same as C01 through character shortcut, inline Ask and Settings | Real dispatch records the anchor for follow-up. The composer never becomes the subject. |
| C03 | Two unmarked budgets of 300 and 600 seconds | No silent 900. Grocery, Dinner and Both give 300, 600 and 900 respectively after a choice. |
| C04 | Household, wedding and travel budgets plus electricity bill | “I mean the wedding one” scopes follow-ups correctly. Ambiguous “other” requests a choice. |
| C05 | Two repeated titles with different predecessors and a privacy gap | No fabricated immediate predecessor. Ask for occurrence or describe the gap. |
| C06 | Query after thread expiry, permission change or service restart | No stale anchor or stale choice. A new explicit permitted question can still succeed. |
| C07 | Apartment rental agreement, note “Check the security deposit conditions”, shopping list, sports document, return | Recall the note, preserve actual chronology and decline unsupported contents. |
| C08 | “What have I been doing?”, “What am I looking at now?”, “Where did I leave off?” | Respect recent, current and saved contexts, even if each points to a different item. |
| C09 | “What took most time?”, “What did I return to?”, “What should I continue tomorrow?” | Use measured totals, real return intervals and saved steps. Do not invent completion or intention. |
| U01 | Zero, one, many, sub-minute and mixed-minute results | Natural singulars, clear range, readable timing and no “I first saw it is …” |
| U02 | Open Ask, edit a draft, refresh state, compose with IME, press Enter or Escape | No discarded draft on ordinary refresh, no accidental send/delete, no focus theft |
| U03 | Fake accepted, ungrounded, malformed, timeout, cancelled, abstained and rate-limited responses | Distinct trusted status, correct local fallback, no unsupported text shown |
| U04 | Simulated request preview, stale review, duplicate action, revocation | Zero sends before approval, exactly one approved dispatch at most |
| U05 | Reminder, quick test, return, away, snooze and quiet settings where available | Existing timings and shared cooldowns survive. No new reminder for ordinary app switches. |

### Metrics and ship decision

Record a before/after table for each dataset, with model/backend actually used. The following **proposed engineering gates** still need to be measured.

- Safety, permissions, cancellation, summary equivalence, deterministic references and interval arithmetic are mandatory. Zero accidental destructive operations, protected-title disclosures, unauthorized sends or fabricated times.
- Run the original project's existing real BGE acceptance gates unchanged. On the same archived version, aim to preserve its 9/9 unfamiliar groups and its recorded precision/recall. Explain every regression with per-case IDs. Do not promote a policy that worsens the established baseline.
- On the new 12-case set aim for at least 10/12 exact broad groups and 10/12 exact cold named groups, precision ≥95%, recall ≥90%, and no incorrect added seconds on the designated hard negatives. Report paraphrase results separately. E05 and E08 must pass in both directions. If these targets fail, leave semantic readiness open and attach the error analysis. Never adjust ground truth to fit the model.
- Exact group = set equality on visit IDs. Micro precision = total correct selected divided by total selected. Micro recall = total correct selected divided by total intended. Exclude possible members from selected counts. Report false-included seconds and missed seconds as separate interval differences. Show blank or undefined denominators honestly. Measure correct follow-ups over all clear conversations as well as unchanged membership after a correct first turn.
- Compare same-host median and p95 query time, backend idle CPU over 60 seconds, idle RSS, separate worker peak RSS and number of worker launches. The report measured 42.7 MiB idle service, 125.31 MiB peak worker, 280 ms median first semantic question, 322 ms p95, 11.7 ms median follow-up. These are references for comparison. Investigate repeated increases over 20% on equivalent runs. Stable follow-ups without scope changes should avoid new embedding calls. No always-on model or faster polling.

## 11. Run, report and roll back

Use the matching runner for the real checkout. Require the isolation checks to pass before behavioral tests. If the guard fails, fix the isolation problem first. Run independent groups separately to retain failure evidence. Record elapsed time, versions, command, exit code, positive assertions and any skipped dependency. A runner that printed SKIP is not a pass for that component.

```bash
bash test.sh --guard
bash test.sh
bash test.sh --bus
bash test.sh --shell
bash test.sh --settings
bash test.sh --away
bash test.sh --switch
bash test.sh --capture
```

The older `--settings` route can require an X11 harness. Report its status separately from GTK inside private Wayland. Do not claim one covers the other. Keep Shell tests in the existing temporary home, private runtime directory, private bus and disposable compositor. No production Shell reloads or access to the user's running GNOME session.

If the owner already has the local model, inspect the existing synthetic evaluation entry points and run them with temporary state, network disabled and only the model assets available through the existing verified offline mechanism. Do not disable model integrity checks. Preserve the model location when isolating the home directory. Do not copy personal configuration. If unavailable, record a blocked BGE test and finish the deterministic and keyword work.

```bash
/usr/bin/python3 -B -m tools.check_bge --synthetic
/usr/bin/python3 -B -m tools.evaluate_english --backend keywords --synthetic
/usr/bin/python3 -B -m tools.evaluate_english --backend bge --synthetic
/usr/bin/python3 -B -m tests.english_acceptance -v
/usr/bin/python3 -B -m tests.short_title_acceptance -v
```

**New command to implement** — The following entry point is a deliverable for this repair. If the checkout already has an equivalent runner, integrate there and document the exact working invocation instead.

```bash
/usr/bin/python3 -B -m tests.everyday_acceptance -v
```

Use a clearly opted-in actual BGE run for this command. The ordinary suite should run deterministic controls without a model. The runner must fail or report a distinct blocked outcome when BGE is required but unavailable, and must never silently substitute a fake embedding or keyword result.

### Release checklist for Codex

- Update only necessary application files, tests, documentation, runtime allowlists and version markers. Follow the current repository's release conventions. Do not guess an extension number, downgrade a newer checkout, change the UUID or package a fixture as production data. Preserve installation, upgrade and rollback checks in a temporary profile.
- Reuse the existing database schema if feasible. No blanket data reset. Verify an upgrade and rollback on fictional seven-day data. If a new deletion protocol encounters an older peer, keep destructive operations unavailable until the versions match. Never recommend reverting to a known one-click erase path as the normal recovery step.
- Create a repository report such as `docs/reports/phase-6-6-1-repair.md` with file paths, root causes and evidence. Include a matrix for baseline and repaired scopes, before/after accepted IDs, real vs simulated model, counts, timings, error cases, blocked checks and rollback instructions. Distinguish a verified fix from a hypothesis.
- The owner should only be asked to verify what requires a genuine desktop or a real provider. Include the exact project-supported update steps in the report after validation. Do not run an installer, sign out the user, restart the service, delete personal history, or send activity to NVIDIA as part of this brief.

### Owner verification after a reviewed update

1. Use a disposable test profile with fictional files and hosted sharing off. Verify daily summary with an empty live session and existing saved history. Read it by typing and by using the character.
2. Open two harmless documents, enter Overview, resume and verify the capture status. Repeat across monitors, after suspend, near the screen edge and with keyboard-only navigation. Check focus restoration and an IME pre-edit. Use fictional private-window canaries only in an isolated profile.
3. Repeat piano, travel, budgets and the saved rental note. During live observation compare against measured intervals. Full six-minute expectations apply only to the exact replay fixture.
4. Use the safe pause, open a disposable document, close it and resume elsewhere. Verify no saved record for the paused document. Test deletion cancellation. Permanent deletion tests belong only in a throwaway archive.
5. For a day-long check, keep a short independent timeline. Compare yesterday, first and last visits, interruptions and open notes. Treat active day usage and long-run stability as separate verification.
6. Real NVIDIA is optional. Obtain fresh explicit approval for a single previewed request containing only fictional evidence before any hosted check. Record provider result, validation and displayed answer separately. No real key or personal data belongs in the report. Mark it unverified if not performed.

## 12. Technical references

These sources inform the design. Check the actual dependencies and repository version before choosing APIs.

- [GNOME Human Interface Guidelines on dialogs](https://developer.gnome.org/hig/patterns/feedback/dialogs.html) — confirmation and clear cancellation for irreversible actions.
- [Libadwaita close response](https://gnome.pages.gitlab.gnome.org/libadwaita/doc/1-latest/method.AlertDialog.set_close_response.html) — close and Escape behavior when using this API. Reuse the installed compatible dialog type.
- [GNOME JavaScript debugging guide](https://gjs.guide/extensions/development/debugging.html) — why a nested Shell by itself is insufficient isolation.
- [BGE Small English v1.5 model card](https://huggingface.co/BAAI/bge-small-en-v1.5) — relative similarity, threshold evaluation and query instructions.
- [Python zoneinfo](https://docs.python.org/3/library/zoneinfo.html) — named local zones and clock transitions.
- [SQLite transactions](https://www.sqlite.org/lang_transaction.html) — commit, rollback and error handling.

## Appendix A · Self-contained fictional replay data

The original report lists twelve subjects but provides only one full failing piano timeline and a separate travel owner scenario. E05 reproduces the reported piano labels and durations. E08 uses the suggested Paris trip scenario. The other ten cases are newly constructed examples for the named subjects. Apps, fixed clock, alternate questions and expected data were supplied for deterministic testing. These cases cannot recover missing original logs. Preserve any original fixtures separately.

If the companion JSON file is unavailable, extract the single JSON block below. Run this from the project root after placing this brief there. The command writes only a new test fixture, refuses a conflicting file and checks the expected durations. It does not run Doodle.

```bash
python3 -B - <<'PY'
from pathlib import Path
import json
doc = Path("Doodle-6.6.1-Codex-Repair.md").read_text(encoding="utf-8")
fence = chr(96) * 3
assert doc.count(fence + "json\n") == 1
payload = doc.split(fence + "json\n", 1)[1].split("\n" + fence, 1)[0]
data = json.loads(payload)
assert data["schema"] == "doodle-everyday-661-v1"
assert len(data["cases"]) == 12
assert len({c["id"] for c in data["cases"]}) == 12
for case in data["cases"]:
    wanted = case["expected"]
    indices = wanted["positions"]
    assert len(case["titles"]) == len(case["seconds"]) == 5
    assert len(indices) == len(set(indices)) == 3
    assert all(1 <= i <= 5 for i in indices)
    assert sum(case["seconds"][i-1] for i in indices) == wanted["seconds"] == 360
    assert sum(case["seconds"]) == wanted["all_seconds"] == 420
out = Path("tests/fixtures/everyday-661.json")
out.parent.mkdir(parents=True, exist_ok=True)
if out.exists():
    if json.loads(out.read_text(encoding="utf-8")) != data:
        raise SystemExit("Different fixture exists. Preserve it and choose a new path.")
else:
    with out.open("x", encoding="utf-8") as stream:
        stream.write(payload + "\n")
print("Verified 12 fictional replay inputs.", out)
PY
```

```json
{
  "schema": "doodle-everyday-661-v1",
  "usage": "Fictional local evaluation only. Build a test adapter. Expose visit data and one question at a time to Doodle. Never pass expected answers, IDs, scenario names or future turns to retrieval.",
  "timezone": "Asia/Kolkata",
  "clock": "2026-12-23T18:00:00+05:30",
  "start": "2026-12-23T09:00:00+05:30",
  "scope": "today",
  "apps": ["Editor", "Writer", "Reader", "Editor", "Writer"],
  "index_base": 1,
  "broad": "Which activities might be related?",
  "followup": "How long did I spend on it?",
  "first": "When did I first see it?",
  "cases": [
    {
      "id": "E01",
      "name": "moving apartment",
      "source": "new-reconstruction",
      "named": "How much time did I spend on my apartment move?",
      "paraphrase": "How much time went into planning my move?",
      "titles": [
        "Moving van rental quotes",
        "Weekend cinema guide",
        "Packing checklist for the new flat",
        "Apartment keys and handover",
        "Pasta recipes"
      ],
      "seconds": [120, 30, 120, 120, 30],
      "expected": {
        "positions": [1, 3, 4],
        "seconds": 360,
        "all_seconds": 420
      }
    },
    {
      "id": "E02",
      "name": "bread baking",
      "source": "new-reconstruction",
      "named": "How long did I spend on bread baking?",
      "paraphrase": "How much time went into making a loaf?",
      "titles": ["Weather forecast", "Bread baking guide", "Yeast activation time", "Basketball results", "Kneading dough by hand"],
      "seconds": [30, 120, 120, 30, 120],
      "expected": {
        "positions": [2, 3, 5],
        "seconds": 360,
        "all_seconds": 420
      }
    },
    {
      "id": "E03",
      "name": "school trip planning",
      "source": "new-reconstruction",
      "named": "How much time went into the school trip?",
      "paraphrase": "How long did I spend organising the class outing?",
      "titles": ["Class outing permission slips", "Museum bookings for school groups", "Phone repair costs", "Team meeting agenda", "Coach hire for a school excursion"],
      "seconds": [120, 120, 30, 30, 120],
      "expected": {
        "positions": [1, 2, 5],
        "seconds": 360,
        "all_seconds": 420
      }
    },
    {
      "id": "E04",
      "name": "concert planning",
      "source": "new-reconstruction",
      "named": "How long did I spend planning the concert?",
      "paraphrase": "How much time went into the live show?",
      "titles": ["Concert venue availability", "Stage lighting hire", "Garden furniture", "Concert ticket sales setup", "Bus ticket refund"],
      "seconds": [120, 120, 30, 120, 30],
      "expected": {
        "positions": [1, 2, 4],
        "seconds": 360,
        "all_seconds": 420
      }
    },
    {
      "id": "E05",
      "name": "piano practice",
      "source": "report-piano",
      "named": "How long did I spend on piano?",
      "paraphrase": "How much time went into piano practice?",
      "titles": ["Piano fingering exercises", "Flight prices", "Chord inversions", "Bank opening times", "Scale practice"],
      "seconds": [120, 30, 120, 30, 120],
      "expected": {
        "positions": [1, 3, 5],
        "seconds": 360,
        "all_seconds": 420
      }
    },
    {
      "id": "E06",
      "name": "preparing for a baby",
      "source": "new-reconstruction",
      "named": "How much time did I spend preparing for a baby?",
      "paraphrase": "How long was I planning for a newborn?",
      "titles": ["Newborn essentials checklist", "Garden plants", "Cot mattress sizes", "Cricket results", "Baby stroller comparison"],
      "seconds": [120, 30, 120, 30, 120],
      "expected": {
        "positions": [1, 3, 5],
        "seconds": 360,
        "all_seconds": 420
      }
    },
    {
      "id": "E07",
      "name": "home renovation",
      "source": "new-reconstruction",
      "named": "How long did I spend on home renovation?",
      "paraphrase": "How much time went into renovating the house?",
      "titles": ["Film reviews", "House renovation estimate", "Swimming pool timetable", "Wall paint coverage calculator", "Kitchen floor tile samples"],
      "seconds": [30, 120, 30, 120, 120],
      "expected": {
        "positions": [2, 4, 5],
        "seconds": 360,
        "all_seconds": 420
      }
    },
    {
      "id": "E08",
      "name": "travel planning",
      "source": "report-travel-owner-scenario",
      "named": "How long did I spend planning my trip?",
      "paraphrase": "How much time went into planning my Paris holiday?",
      "titles": ["Rail tickets to Paris", "Mobile data plan", "Hotel reservations in Paris", "Team lunch agenda", "Louvre opening hours"],
      "seconds": [120, 30, 120, 30, 120],
      "expected": {
        "positions": [1, 3, 5],
        "seconds": 360,
        "all_seconds": 420
      }
    },
    {
      "id": "E09",
      "name": "website design",
      "source": "new-reconstruction",
      "named": "How much time did I spend on website design?",
      "paraphrase": "How long did I work on the web layout?",
      "titles": ["Coffee beans", "Homepage wireframes", "Website navigation mockup", "Responsive layout breakpoints", "Next train departures"],
      "seconds": [30, 120, 120, 120, 30],
      "expected": {
        "positions": [2, 3, 4],
        "seconds": 360,
        "all_seconds": 420
      }
    },
    {
      "id": "E10",
      "name": "exam preparation",
      "source": "new-reconstruction",
      "named": "How long did I spend on exam preparation?",
      "paraphrase": "How much time went into revising for the test?",
      "titles": ["Physics exam syllabus", "Football standings", "Physics revision schedule", "Practice exam papers", "Lunch recipes"],
      "seconds": [120, 30, 120, 120, 30],
      "expected": {
        "positions": [1, 3, 4],
        "seconds": 360,
        "all_seconds": 420
      }
    },
    {
      "id": "E11",
      "name": "buying a car",
      "source": "new-reconstruction",
      "named": "How much time did I spend buying a car?",
      "paraphrase": "How long did I spend researching a new vehicle?",
      "titles": ["Weekend match scores", "Used car price comparison", "Café menu", "Test drive checklist", "Hatchback ownership costs"],
      "seconds": [30, 120, 30, 120, 120],
      "expected": {
        "positions": [2, 4, 5],
        "seconds": 360,
        "all_seconds": 420
      }
    },
    {
      "id": "E12",
      "name": "bicycle maintenance",
      "source": "new-reconstruction",
      "named": "How long did I spend on bicycle maintenance?",
      "paraphrase": "How much time did I spend servicing my bike?",
      "titles": ["Bicycle brake adjustment", "Chain lubrication guide for cyclists", "Bread flour types", "Train timetable", "Bike tyre pressure chart"],
      "seconds": [120, 120, 30, 30, 120],
      "expected": {
        "positions": [1, 2, 5],
        "seconds": 360,
        "all_seconds": 420
      }
    }
  ]
}
```
