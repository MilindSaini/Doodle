# Doodle Phase 6 · Help me pick up where I left off

**Implementation brief for Codex** · Inspected source **5.8.5 / extension 21** · Ubuntu, GNOME 46 Wayland · English · 22 December 2026

## Start here

Place this file next to `manage.py` at the root of the Doodle checkout. Open that folder in your coding agent and send the following prompt.

> Read `Doodle-Phase-6-Codex-Context.md` and inspect the current checkout. Implement **6.1–6.3 only** in order. Start with a failing fake-clock test for the confirmed return in section 1. Build the Python decision logic, integrate silent evaluation with real accepted observations, then add the optional passive cue and local Review. Run the indicated isolated tests after each step. Preserve my existing work, consent, storage and Phase 5 behavior. Keep the feature off by default. Do not install, update the running app, access my normal desktop, read personal history, download models, use credentials or contact providers. Finish with a changed-file list, test results, remaining live checks and rollback instructions. Use sections 8–10 as acceptance criteria. Report owner-only checks as pending until actually performed. Treat section 11 as future work.

**First deliverable.** After one clearly confirmed return, Doodle quietly offers a saved next step. The user can ignore it, open it or turn it off. The same behavior works with every AI provider disabled. An unsupported app still has the existing manual **Where was I?** action.

| Delivery | First files to work in | Evidence needed before moving on |
|---|---|---|
| 6.1 · Recognize a return | `tests/test_proactive.py`, `companion/proactive.py` | The fake-clock replay fires once for the confirmed tab and stays quiet for a lookalike. |
| 6.2 · Test quietly | `companion/service.py`, `companion/history.py`, `companion/activities.py`, `gnome/extension.js`, `gnome/panel.js` | A label-free counter records one eligible return. No UI, disk record or model call is created by evaluation. |
| 6.3 · Offer help | Character UI, settings, packaging and integration tests | The user intentionally opens a local review. Privacy changes close it immediately. |

## 1. What the user will experience

You are designing a community poster in a permitted editor. You mark the selected tab, add “Check the date before exporting” and switch to another permitted task. Later, you return to that exact tab. Doodle offers the reminder without judging what you did in between.

| Moment | Required behavior |
|---|---|
| Mark poster and save note | Keep the normal marking feedback. Remember a reference to the approved object for this session. |
| Work elsewhere for 599 active seconds | No return suggestion, even if the user comes back now. |
| In a separate replay, work elsewhere for 600 active seconds | Still no prompt while away. |
| Return to the same confirmed tab | Start a five-second stability check after the current selection is verified. |
| Remain there for five seconds | If opted in and safe, show one small, stationary dot on the existing character. Keep the active app focused. |
| Click the dot or choose the corresponding menu item | Ask “Want to see where you left off?” Offer **Review**, **Later**, **Dismiss**. |
| Choose Review | Show “You marked Community poster.” Then “Your next step — Check the date before exporting.” Offer **Why?** and **Close**. |
| Change focus, revoke access or remove the mark | Remove the cue and invalidate its actions immediately. |

If the note is absent, show the permitted marked place and omit the next step. If scope or identity becomes uncertain, show no automatic content. Never claim that someone finished the poster, lost focus, watched a video or needs to return. Never reopen a file, switch a window, click another app, type or control code.

## 2. What is already in this checkout

Treat the local checkout as authoritative if it has advanced. Read `README.md`, `docs/architecture.md`, `docs/verification.md` and `docs/reports/phase-5-8-5.md`. The old `docs/project-context.md` documents the original roadmap. Its milestone numbering and early reminder timings differ from this build plan. Preserve newer code and unrelated working-tree changes.

| Area | Source inspected | Reuse or extend |
|---|---|---|
| Shell observation | `gnome/extension.js`, `gnome/observer.js` | Focus tracking, 450 ms stabilization, privacy ceilings, session window references, invalidation and accepted replies. |
| Trusted backend | `companion/service.py`, `companion/events.py`, `companion/adapters.py` | Caller and envelope validation, registered application checks, permissions, service resets and accepted events. |
| Current object | `companion/timeline.py`, `companion/accessibility.py` | `Timeline.key()`, bounded 100-span timeline, selected tab enrichment, mark, note and explicit corrections. |
| Goals and history | `companion/activities.py`, `companion/history.py` | Active goals, links, revision checks, undo, seven-day retention, local review and existing suggestion limits. |
| Existing Shell scheduler | `gnome/panel.js` | `available()`, `login()`, `suggest()`, `history()`, lifecycle cleanup, current idle/fullscreen and DND checks. |
| Character and controls | `gnome/character/character.js`, `conversation.js`, `bubble.js` and `interaction.js` in that directory | Existing actions, accessibility, interaction revisions, keyboard recovery, character visibility and bubble styling. |
| Preferences and packaging | `companion/settings.py`, `gnome/schemas/org.gnome.shell.extensions.where-was-i.privacy.gschema.xml`, `manage.py` | Extend the existing Desktop preferences and preserve the upgrade path. |
| Manual intelligence | `companion/hybrid.py`, `companion/intelligence.py`, `companion/bge_worker.py`, `doodle_hybrid/discovery.py` | Keep the existing English search, evidence correction, follow-ups and provider review available on request. |

**Why keep the first decision local?** The bundled v21 report records 9/9 default discovery groups and 14/18 automatic short-title answers. Its negative control still linked “Seating chart”, “Day planner” and “Tide charts”. Content similarity can help answer an explicit question. It cannot by itself establish that the user returned to a particular task. Keep BGE, MiniLM, keywords and hosted reasoning out of the automatic path. No model download, new database, vector store, daemon or framework is needed.

**Checks made while preparing this file.** On the extracted source, 34 tests passed across the six Python modules listed in section 9. A separate synthetic timeline replay returned a new event ID with the original window and selected-tab references, and preserved the note. A document-only result had no tab reference. This verifies the existing input behavior. The new Phase 6 feature still needs implementation and live verification.

## 3. Architecture and ownership

```mermaid
flowchart TD
    A["GNOME focus or selection change"] --> B["Existing privacy and stability checks"]
    B -->|Rejected or uncertain| X["Cancel and clear"]
    B -->|Accepted| C["Python timeline and confirmed goals"]
    C --> D["Return state machine"]
    D -->|No verified return| E["Stay quiet"]
    D -->|Verified return| F["One stability deadline"]
    F --> G{"Still current and safe?"}
    G -->|No| X
    G -->|Yes| H{"Reminder mode"}
    H -->|Evaluate| I["In-memory count only"]
    H -->|Enabled| J["Shared prompt budget"]
    J -->|Available| K["Shell recheck and passive dot"]
    J -->|Busy| E
    K -->|User chooses Review| L["Revalidate and show local evidence"]
```

Off bypasses the new decision path. Keep normal Phase 5 recall usable in every mode.

| Component | Owner | Boundary |
|---|---|---|
| Return state and eligibility | New `companion/proactive.py` | Pure Python with an injected monotonic clock, typed values and deterministic transitions. No GI, I/O, threads or model imports. |
| Session lifetime and coordination | `Service` with a narrow adapter in `Archive` | One engine instance per live service session. Validate current timeline, goal and access before every effect. |
| Presentation policy | `Panel` and the existing character | Final check of actual focused window, visibility, user interaction and Shell state. Own one cancellable stability source. |
| Storage | Current GSettings and existing history policy | Save only the user's mode. Hold return state, tokens, aggregate counts and snoozes in RAM. Keep the SQLite schema unchanged. |

**Build order.** In 6.1 write the pure reducer and fixtures. In 6.2 wire permission-filtered transitions and silent evaluation, including the prompt budget. In 6.3 render the dot and implement explicit Review with isolated integration tests. Finish one stage with passing checks before proceeding to the next.

## 4. Phase 6.1 · Recognize a confirmed return

### 4.1 Build the first failing test

Use the `Session` fixture from `tests/test_timeline.py` and the `sample` factory from `tests/test_events.py`. This runnable baseline reproduces the identity issue on v21. It uses invented metadata and fake time. Run from the repository root.

```bash
/usr/bin/python3 -B - <<'PY'
from tests.test_timeline import Session
from tests.test_events import sample

s = Session()
s.setUp()
poster = sample(title='Community poster', pid=111)
s.visit(poster)
assert s.t.enrich(s.t.key(), dict(label='Community poster', ref='a' * 32))
s.mark()
s.do('notes', goal='Community poster', note='Check the date before exporting')
s.now = 3
s.visit(sample('reference', 'Meal plan'))
s.now = 603
s.visit(poster)
assert s.t.current['selection'] == 'pending'
assert s.t.enrich(s.t.key(), dict(label='Community poster', ref='a' * 32))
s.now = 608
v = s.t.view()
a, b = v['mark'], v['current']
assert a['event_id'] != b['event_id']
assert (a['window_ref'], a['tab_ref']) == (b['window_ref'], b['tab_ref'])
assert [r['seconds'] for r in v['recent']] == [5, 600, 3]
assert a['note'] == 'Check the date before exporting'
print('Confirmed return inputs reproduced')
PY
```

Convert that into a test of the **new** reducer. Feed every accepted transition, including invalidate and enrichment. The synthetic second app is a known different permitted window. It has no conflicting goal link. Assert zero eligibility before the deadline, exactly one offer at the deadline, no repeated offer and no automatic provider call. Repeat without a verified tab reference and require zero offers. The fixture demonstrates identity only. In production use the actual accepted service path and current permission checks.

### 4.2 Separate identity, evidence and freshness

| Value | Correct use | Failure to avoid |
|---|---|---|
| `event_id` | Identify an observation, review it, reference a correction. | Demanding that a revisit reuse the original event ID. |
| `window_ref` | Identify a live Shell window in the current session. | Treating one window as one permanent document. |
| `tab_ref` | For a permitted app with a unique AT-SPI selected-tab reference, bind it to the same live window, app and session. | Assuming every editor exposes one, or assuming a tab always contains the same file. |
| `Timeline.key()` | Bind a pending decision to the **current** session, generation, window and event. | Requiring departure and return generations to be equal. Generations advance on invalidation. |
| Explicit goal link | Establish that a user-assigned live item belongs to the current goal. | Applying an old link to a new event just because titles match. |

**Anchor selection.** Prefer the user's current mark. For goal-only use, bind an object while a permitted, strongly identified foreground visit is explicitly linked to the current goal. Require the same confirmed object on return. Keep only one anchor in this first iteration. Conflicting assignment, stale revision or an explicit separation vetoes the match. With multiple equally valid objects, wait for a deliberate mark. A named goal alone provides no object identity. For a goal-only Review, use “You linked this item to your current goal” and its permitted next step. Never say it was marked unless it was.

**Important v21 details.** `companion/events.py` builds `opaque_object_ref` with a fallback to the window reference. Never treat that field alone as proof of a tab. `companion/accessibility.py` can return a document label or selected file without any reference. A freshly verified tab needs `object_kind == 'tab'`, `selection == 'observed'`, a nonempty `tab_ref` and the same currently approved app, window and session. Require fresh enrichment for the current generation and no conflicting content, identity, access or user correction. Treat an unexplained label change as uncertainty. Compare existing authorized records in place, without saving a second label. An accessible ID can be reused. Do not promise exact file identity.

When the app exposes only a title, a document label, or a window, stay manual. Explain this in Settings as “This app doesn’t provide a stable item identifier. You can still use Where was I?” Keep **Why?** and manual marking useful. Never loosen browser restrictions or request broader access to improve coverage.

### 4.3 Implement a small state machine

Proposed pure interface. Adjust names to local conventions while preserving these responsibilities.

```python
# Contract sketch. Implement the types and tests in the repository.
def advance(state, event, now_ms, policy):
    """Return the next immutable state and zero or more bounded effects."""
```

Carry opaque IDs and numeric state only. Suggested fields are session, anchor reference, anchor revision, current focus key, last accepted timestamp, away milliseconds, return sequence, deadline, pending token and mode epoch. Keep separate data for cooldowns, snooze and a single shared reservation. Avoid a duplicate timeline, raw titles, note text, URLs, paths, process IDs or input text in this state.

| Current state | Input | Result |
|---|---|---|
| Inactive | Enabled mode plus an allowed observation session | Observe without assuming a goal. |
| Observing | Explicit valid anchor established in focus | At anchor. Clear any previous departure. |
| At anchor | User-confirmed related item or linked reference | Related. Treat this as work continuity. |
| At anchor or Related | Different stable, permitted, identifiable foreground place with no conflicting link | Away. Begin timing at the accepted boundary. Do not infer distraction. |
| Away | Another eligible different place | Accumulate only closed active intervals. Exclude the transition gap. |
| Away | Explicitly related place | Clear the away run. Returning via a known reference stays quiet. |
| Away | Same verified anchor, under 600,000 ms away | At anchor, no candidate. |
| Away | Same verified anchor, at least 600,000 ms away | Returning. Mint one return ID and schedule a single check for 5,000 ms of verified focus. |
| Returning | Repeated equivalent observations | Preserve the original deadline. Never schedule a second source. |
| Returning | Switch, conflict, uncertainty, veto or stale reply | Cancel. Consume this attempted return. Require a fresh departure before another candidate. |
| Returning | Deadline passed, identities and safety still valid | Evaluate policy once. Record a silent decision or offer a visible reservation. |
| Any | Pause, off, new session, lock, suspend, owner loss, private gap, deletion, revocation, anchor expiry or completion | Clear pending UI, state and stale callbacks. Require fresh eligible evidence. |

**Boundary rule.** `invalidate` is common during an ordinary focus switch. Close the last known active interval at that instant, suspend counting and disarm pending display. Preserve an eligible departure across a normal switch. An explicit `gap`, an uncertain boundary, a failed or rejected focus, or an unresolved selection must never earn away time. Abandon the run on a sensitive or unexplained gap. A pending selection gets no credit while waiting for current enrichment. Handle tab changes within the same window even when the window title stays fixed.

**Time rule.** Use integer monotonic milliseconds from the backend for decisions. Close spans exactly once. Never sum rounded history seconds. Keep the existing history behavior independent. An away interval requires a different, stable permitted foreground object or window. It need not expose a tab ID when a distinct permitted window is sufficient to show the user left the anchor. Exclude ambiguous selections in the same window. Count only verified active foreground time. For the first release, discard an interrupted run on idle, sleep, unknown activity or an untrusted discontinuity. A fresh stable observation is needed to rearm. Ignore duplicate events, cancel on reversed timestamps, and recheck elapsed time after every deadline callback. Explicitly handle suspend and resume. Never decide from wall time, a stale timeout or the age of a database row.

**Bounded work.** Keep one current anchor, one departure accumulator and one outstanding candidate. Use direct lookups or the existing bounded live timeline. No scan of seven-day history on focus. `activities.recent()` is a picker with a 900-active-second budget and item limits. Do not reconstruct a long absence from that picker. If required backing evidence has expired or been evicted, abstain.

## 5. Phase 6.2 · Connect accepted events and evaluate silently

### 5.1 Preferences

Add one string choice `return-assistance` to the existing privacy GSettings schema. Expose it in `Settings.desktop()` under **Desktop → Check-in and suggestions → Help me resume**. Use the existing Adwaita conventions. In the first 6.2 build expose only Off and Test quietly. Enable the Cue option once the UI and cancellation tests are in place.

| Value | Label | Behavior |
|---|---|---|
| `off` | Off | Default on clean installs and upgrades. No new return checks, timers or cues. Preserve previously configured Phase 4 behavior. |
| `evaluate` | Test quietly | Run the same decision rules and maintain temporary counters. No visible Phase 6 action and no consumption of the real prompt budget. |
| `cue` | Show a quiet reminder | An explicitly selected passive cue, subject to all safety checks. |

The existing `mute-suggestions` setting overrides proactive display. The Phase 4 `suggest-activities` toggle remains independent. Changing reminder mode must never authorize observation, titles, accessibility, storage, uploads or model use. Watch this choice separately from the history permission `KEYS` in `companion/history.py` and the permission reload list in `gnome/panel.js`. Those paths can reset the whole observation session. Cancel pending reminders on every mode change, reset evaluation counters and require a fresh departure. Preserve live cooldown across mode toggles.

### 5.2 Integration points

1. In `Service.dispatch()`, project **accepted** results after application registration, permission filtering and timeline mutation. A nominal focus may have become a gap. Handle `start`, `off`, `focus`, `enrich`, `invalidate`, `gap`, `mark`, `unmark`, `notes` and `correct`. Also clear on exceptions, service reset, owner changes and shutdown. Treat `recall` as read-only. Avoid a second call to `Timeline.dispatch()`.
2. In `Service.extra()` and the accepted enrichment path, distinguish fresh successful evidence from pending, inaccessible or failed lookups. `Timeline.enrich()` can replace or merge a row. Read the surviving key. Old asynchronous results must never revive a candidate, even when a similar title reappears.
3. In `Archive.activity_request()`, re-evaluate only after a successful goal mutation, including assign, detach, switch, split, merge, pause, finish, delete and undo. Recheck expiry of both goal and note at review. Cancel on revocation, pending erase, failed save or unresolved revision. Reuse the existing current book without invoking `book.review()` to poll. Avoid altering `self.reviewed`, undo state or a pending Ask ticket during background work.
4. In `gnome/extension.js`, hook accepted focus and enrichment near `_accept()` and immediate cancellation near `_invalidate()`, idle transitions, lock, suspend and teardown. Treat the existing `_returned` / `play('welcome')` branch as cosmetic. Its title fallback is too weak for reminder eligibility. Preserve startup and explicit marking feedback. Prevent an extra return animation when the new path owns that return. Silent evaluation must add no visible feedback.
5. `Panel.pulse()` returns early when history is off. `Panel.watch()` and `scheduleSuggestions()` already have independent responsibilities. Wire Phase 6 to accepted events and current idle and active signals in both history modes. Never depend on the history heartbeat, enable recording or add a recurring timer. Pass an immediate reset for an uncertain boundary even if a history pulse was skipped. Treat missing idle information as unavailable.
6. Use one cancellable Shell deadline for a verified return. The service returns relative time remaining. Shell schedules a one-shot GLib source, then requests a fresh decision. Use an epoch plus current focus key to discard stale responses. Clear the source ID as it fires, remove it on cancellation and disconnect every registered handler on disable.

### 5.3 A small private contract

Prefer the existing `local.wherewasi.Companion2.History` JSON transport for reminder-specific operations. It already handles live activities when disk history is off. Add an isolated `op == 'reminder'` branch in `Archive.request()` before generic history reads, preview cancellation and request ID changes. Keep the original sender verification, challenge restrictions, strict validation and 4,096-byte request ceiling. Use `Panel.history(data, callback)` with an explicit delivery callback. Keep this operation outside arbitrary Settings command forwarding.

**Suggested request after a deadline** using illustrative placeholders. Production uses validated IDs from the current accepted view.

```json
{
  "op": "reminder",
  "action": "check",
  "session": "<current session>",
  "generation": 12,
  "event": "<current event>",
  "candidate": "<opaque return token>"
}
```

| Action | Required behavior |
|---|---|
| `sync` | On a relevant accepted transition, return quiet or a pending candidate with relative delay. Coalesce identical updates. Prefer a small optional hint on the existing view if that avoids a second call per focus. |
| `cancel` | Disarm promptly on a Shell safety boundary. Carry a closed reason code for ordinary transition versus hard reset. Require current scope. |
| `check` | Recompute eligibility, current mode, expiry and policy. Return quiet, a silent decision, or a reservation with an opaque token. |
| `shown` / `abort` | Commit a real display once, or release an unused reservation. Handle duplicates safely. |
| `review` | Only on an explicit action. Revalidate anchor, permissions, expiry and current selection, then project the minimum approved local fields. |
| `later` / `dismiss` | Consume this return. Later also snoozes future returns for this anchor. No timeline or goal edits. |
| `stats` | Return ephemeral aggregate counts and fixed reason codes to an explicit Settings request. Never return personal evidence here. |

Validate allowed fields separately per action, integer types, bounds, opaque token format, session and authorization. A Shell veto may suppress an offer but can never grant eligibility. Never accept a Shell-supplied approval decision, goal text, title, elapsed time, confidence or model result. Bind each opaque token to service owner, session, generation, focus key, return sequence, goal/mark revision, permission epoch and mode. Expire reservations promptly, for example after five seconds. Use a separate short lifetime for an already displayed cue, for example 60 seconds. Late or mismatched calls return a quiet outcome without private details. Old Shell or service builds must continue supporting recall with the new feature disabled.

### 5.4 One shared prompt budget

`Activities.review(..., proactive=True)` currently updates `asked`, `asked_labels`, `count` and `last_prompt` before the Shell callback decides whether it can display the question. A rejected callback can waste a slot. Separate proposal, reservation, presentation and acknowledgement. Preserve Phase 4 label and pair deduplication and its existing opt-ins.

- Share one arbiter for automatic activity suggestions, automatic login check-ins and return reminders when assistance is enabled. Keep one outstanding reservation, one display per 1,800 seconds, at most three per observation session and one per return. The strongest applicable limit wins. Manual recall, Ask, manual check-in and manual Review do not consume slots.
- With assistance off, preserve the previous Phase 4 scheduling and consent. With evaluation enabled, record hypothetical decisions in separate RAM state. Account for real prompts already shown, without delaying or consuming a real Phase 4 slot. Keep the existing once-per-day login rule. Login may occur before an observation session exists. Preserve its separate authorization and carry a recent actual display into the relevant cooldown without starting observation.
- Shell rechecks before rendering. Commit after successful display. Mark the daily check-in date on a successful login prompt only. A veto, render failure or stale result releases the reservation. Repeated acknowledgements are idempotent. If delivery is uncertain after a real display, keep a conservative local cooldown and suppress retries. Clear reservations on teardown.
- **Later** snoozes this anchor for 30 minutes from the click and requires a fresh eligible return. **Dismiss** suppresses this return. Both close the UI. Expiry is an unknown response. Never interpret silence as negative feedback. Do not reuse the Phase 4 `later` action, which expects a group of at least two IDs.
- Compare the actual final display conditions in evaluation mode with the same Shell gates. Keep aggregate counters such as eligible, unsupported identity, unsafe, budget blocked, stale, would show, shown, reviewed, later and dismissed. Avoid per-event logs or persisted personal analytics. Give the owner a small temporary “Test quietly” status in Desktop settings. Show counts and a closed reason code such as `no_anchor`, `weak_identity`, `too_short`, `unsafe`, `cooldown` or `would_show`. Reset counters on session change. Do not print IDs or titles.

## 6. Phase 6.3 · Add the quiet cue and local Review

**Before display**, reuse `Panel.available()` and check the session, focus, app grants, stable selected object, current mode, current goal, reminder token and conversation revision again. Cancel if the actual focus no longer matches the accepted view. Keep the Shell and backend independently able to veto.

| Situation | Behavior |
|---|---|
| Paused, idle, locked, sleeping, overview, anonymous gap, lost service, private or untrusted context | Clear the candidate and any visible reminder immediately. Never replay it on unlock. |
| DND, muted, fullscreen, presenting, supported meeting or sharing indicator, active menu, drag, bubble, input, pending review or busy UI | Suppress the cue. Never replace an existing answer or approval. Require a new meaningful transition. |
| A sensitive condition cannot be evaluated reliably | Keep unsolicited UI suppressed. Offer ordinary recall through a deliberate menu action. Never promise universal detection of meetings, typing or private windows. |
| Character hidden, bubbles disabled or unsupported app | Respect those choices. Keep the existing manual recall route. Do not force the character on. |
| Motion disabled or reduced motion requested | Use a static, accessible indication if otherwise permitted. No blinking, bounce, wiggle or sound. |
| User intentionally opens the cue | Allow the owned interaction only. Preserve the underlying focus identity, validate again before Review and cancel on any unrelated switch. |

**Interaction implementation**

- Add a tiny theme-compatible indicator attached to the existing character actor and an accessible “Review return reminder” action in the existing menu. Keep the character's normal hit area. Do not cover work, move the pointer, grab keyboard focus, steal an existing click or open a notification automatically.
- Use the current conversation card and action routing. Keep reminder Review distinct from **Review AI summary**. Use plain text for evidence and user notes. Support keyboard activation, Escape, outside click, and the current focus recovery behavior.
- Only after an explicit Review show the allowed place, optional saved next step and **Why?** Example explanation — “You marked this tab earlier and returned after at least 10 active minutes elsewhere.” Do not display what happened elsewhere. If evidence changed, close safely with no stale content.
- Keep deliberate menu navigation separate from passive display gating. A menu being open can veto a new unsolicited cue. It must not prevent the owner from opening an existing reminder. The 13-second automatic activity prompt timer in `presentActivity()` should not close an intentionally opened Review.
- Keep the existing **Mute proactive questions** control and add a direct path to **Help me resume → Off**. Never conflate muting assistance with pausing all observation or deleting data.

## 7. Privacy, performance and upgrade rules

**Privacy.** Apply the existing app registry, permission levels and GNOME adapter restrictions before deriving any signal. Browser and terminal app-only ceilings stay in force. A positively identified private or blocked window must not expose a title. An app-only observation cannot prove a document or tab return. Do not use browser URLs, raw paths, clipboard, keystrokes, screenshots, document bodies, web content or window text from an excluded app. Keep the current pause-before-private-browsing guidance. There is no new automatic hosted access. Existing per-app sharing, exact request review, cancellation and expiry remain intact.

**Retention.** Seven-day history and the user's separate save-title and save-note choices remain unchanged. No new schema, embeddings cache, prompt log, personal debug dump or persistent reminder table. Check expiry on use, including notes that expire before a goal. Clear ephemeral state on reset, uninstall/disable, restart, forget and revocation. Saved goals may still appear through their existing approved manual flow. A restart cannot restore a stale cue or rebind an old window.

**Resource goals.** Test against the same v21 machine and inputs. Target under 1% average idle backend CPU over 60 seconds, less than 5 MiB incremental backend RSS, and under 5 ms p95 for the pure decision path on a 100-span fixture. Treat these as proposed targets. Report actual data and hardware. Measure GNOME UI responsiveness separately. No new repeating timer, model worker startup, blocking Shell I/O or repeated full-history reads. A disabled feature must add no reminder traffic. Check memory, handlers and source counts after 1,000 synthetic switches and repeated enable/disable cycles.

**Packaging trap.** The v21 `manage.py` manifest contains 58 runtime files. Before adding runtime modules, freeze the previous set as `V21`. Teach `Installation.validate()` to accept that exact previous set alongside the already supported versions. Retain all existing ownership, file checks and rollback protections.

```python
# Preserve the current manifest first. Add other new runtime paths only if created.
V21 = (*V15, 'companion/bge_worker.py', 'doodle_hybrid/discovery.py')
RUNTIME = (*V21, 'companion/proactive.py')
```

Add `set(V21)` to the known manifest sets. Update `tests/test_management.py`, which presently asserts 58 files. Assert the frozen count, the exact new paths, transitive runtime imports and an upgrade from a real or faithful v21 manifest. With just the single new module the new total is 59. Compile and test both GSettings schemas. If a release bump is appropriate, use **6.0.0 / extension 22** only if still free. Synchronize `gnome/metadata.json`, `companion/service.py`, `gnome/panel.js`, `companion/settings.py`, `tests/dbus_smoke.py` and `tests/shell_smoke.js`. Check other version assertions in the actual checkout. Preserve the UUID, service name, D-Bus interface and existing shell-version declarations.

**Rollback.** Off should immediately disable reminder behavior. For binary rollback, test restoring the pre-change source and manifest in a disposable installation. The old installer may reject a newer manifest. Rehearse a compatible reverse update before documenting live steps. Preserve unrelated files, permissions, saved history and model configuration. Do not apply the bundled 5.8.5-to-5.8.4 patch to undo Phase 6.

## 8. Acceptance tests to implement

Create `tests/test_proactive.py` for pure decisions, extend `tests/test_service_v2.py` and `tests/test_activities.py` for integration, and exercise Shell behavior in `tests/adapter.mjs`, `tests/character.mjs` and the existing private-bus and disposable Shell smoke tests. Use injected clocks and synthetic fixtures. Keep production timings intact.

| ID | Test | Pass condition |
|---|---|---|
| R01 | Same poster sequence in Off, Evaluate, Cue | Off has no reminder traffic. Evaluate records one would-show, zero visible. Cue displays once. Zero automated model calls in all modes. |
| R02 | 599,999 vs 600,000 active ms away | Only the second run can qualify. Zero displays while away. |
| R03 | 4,999 vs 5,000 ms verified return, duplicate callbacks and late callback | Never early. At most one offer with unchanged identity. A stale timer has no effect. |
| R04 | Same title in a different window, different tab in one window, missing reference, reused tab with changed content | All quiet. A fresh legitimate revisit may have a new event ID. |
| R05 | Focus pending, delayed AT-SPI, changed selection during enrichment, out-of-order callback | Wait for verified final selection. Discard stale replies. |
| R06 | Three short switches, monitor move, title refresh, same-window tab switch | No manufactured departure, duplicated time or repeated welcome. |
| R07 | Approved different task versus explicitly linked goal reference | Only eligible foreground away time counts. Related items maintain continuity. |
| R08 | Idle, sleep, lock, DND, recording pause, sensitive gap, overview, fullscreen, active review, lost focus | Inject each before and after eligibility. No leak, delayed burst or unwanted UI takeover. |
| R09 | History off, then on, with title and note saving disabled | Live confirmed returns work where permitted. No new disk writes from the feature and no expanded permissions. |
| R10 | Simultaneous automatic Phase 4 guess, login and return | Exactly one eligible winner, no double render, no date or budget spent for a rejected reservation. |
| R11 | 1,799,999 vs 1,800,000 ms after display, fourth prompt, repeated acknowledgements | Half-hour boundary, three-per-session cap, idempotent accounting. Manual recall remains available. |
| R12 | Later, Dismiss, mute, toggle modes and cancel | No same-return repeat. Snooze requires a future valid return. Real cooldown survives mode changes. |
| R13 | Forget, unmark, delete, switch, finish, undo, revoke, note expiry during Review | Invalidate old action tokens immediately. No stale text, automatic restore or reauthorization. |
| R14 | Wrong D-Bus sender, oversized request, unexpected fields, stale session, guessed action token | Reject safely with no state change or sensitive response. |
| R15 | Private browsing canary, hostile label, link, path, app-only window | No forbidden label in new UI, payloads, storage, logs or provider requests. A browser title cannot qualify. |
| R16 | “Seating chart”, “Toothbrush”, “Tree pruning”, “Day planner”, “Tide charts” and no explicit anchor | Zero proactive prompts regardless of the Phase 5 search result. Repeat with unseen application names. |
| R17 | All models missing, network disabled, model review pending | Local recall survives. No background inference, shortcut around consent or interruption of an active review. |
| R18 | Hidden character, motion off, keyboard-only Review, Escape, outside click, two monitors | Accessible, no focus loss on passive display, correct recovery and no stuck pointer. |
| R19 | Disable/re-enable, backend replacement, login, wall-clock jump, repeated resets, crash during acknowledgement | No stale reminder or resource leak. Only a legitimate new session can reset session counts. |
| R20 | v21 upgrade, mixed service and Shell versions, rollback | Defaults stay off, old preferences survive, mismatched feature stays disabled, recall still works. |

For each veto before display assert **zero displays**. For a veto after display assert immediate removal and no repeat. Every test must have **zero automatic AI calls**. Check the actual character actor and the count of final displays as well as backend decisions. Include at least one genuine positive integration test so an implementation that always stays silent fails.

## 9. How to verify the implementation

### Fast offline loop

These six existing modules passed in the inspected source copy. Run the new module after creating it. Adjust the checkout path if needed.

```bash
cd ~/Programs/Doodle
/usr/bin/python3 -B -m unittest tests.test_timeline tests.test_context tests.test_activities tests.test_events tests.test_accessibility tests.test_adapters
/usr/bin/python3 -B -m unittest -v tests.test_proactive
```

### Existing isolated runners

```bash
cd ~/Programs/Doodle
bash test.sh
bash test.sh --bus
bash test.sh --settings
TMPDIR=/dev/shm bash test.sh --shell
```

Each flag runs the baseline again. Use separate calls because the runner reads the first flag. Check that the selected temporary directory is usable on the test machine. GTK/X11 requires Xvfb and xauth. Report missing dependencies or unsupported environments as skipped or blocked. Check that the simulated Shell tests actually ran. Never redirect an isolated runner at the normal session bus.

### Optional existing local regression checks

Use only an already available test model and disposable test data. These checks protect Phase 5 behavior. They do not measure reminder usefulness.

```bash
cd ~/Programs/Doodle
/usr/bin/python3 -B -m tools.check_bge --synthetic
/usr/bin/python3 -B -m tests.english_acceptance -v
/usr/bin/python3 -B -m tests.short_title_acceptance -v
/usr/bin/python3 -B -m tools.evaluate_english --backend bge --synthetic
/usr/bin/python3 -B -m tests.shell_smoke --switch
/usr/bin/python3 -B -m tests.shell_smoke --capture
```

Keep calibration unchanged. Compare exact and manually corrected results separately. No real NVIDIA or OpenRouter request is required to accept local return assistance.

## 10. Owner verification and delivery

The coding agent stops after isolated development. The following live tests belong to the owner on a deliberately chosen test desktop.

1. Check the installed Shell and service versions using `bash doctor.sh` and `gnome-extensions info where-was-i@companion.local`. A source archive does not establish what is installed. Check the new preference defaults to Off and manual recall still works.
2. Follow the privacy and lifecycle checks in `docs/verification.md` with harmless unique labels. Check regular and private windows, lock, unlock, service restart and revocation. Keep visible cues off until these checks pass. If a protected title appears anywhere, stop observation and treat that as a release blocker.
3. Choose **Test quietly**. Select a permitted non-browser editor whose current selection supplies an actual stable tab reference. Confirm capability through a label-free diagnostic. Mark a fictional poster and add the sample note. Work actively in another approved unrelated window for at least 10 minutes, excluding idle time. Return to the marked tab for at least five stable seconds. Expect one would-show and zero visible reminders.
4. If the editor exposes only a label, record “unsupported identity” and test the manual route. Do not count this as a successful automatic return. If no real app can supply a confirmed reference, keep the feature experimental and prioritize a supported identity adapter before changing thresholds.
5. Choose **Show a quiet reminder** only after the earlier checks. Repeat a fresh sequence. Verify a single dot, unchanged keyboard focus, no spoken or visible content until intentional interaction, correct Review text and Dismiss. Repeat separately with Later, a related reference and DND. Test with history disabled.
6. Use the app over several normal sessions. Track genuine opportunities, useful prompts, unnecessary prompts, missed returns and mistimed prompts separately. Ask the user to classify outcomes voluntarily. No response means unknown. Report supported versus unsupported apps and the denominator for every rate.

**Completion report for Codex**

- Add `docs/reports/phase-6-return-assistance.md`, update the README, architecture and verification checklist, and list every changed or added file.
- Include a before/after example and counts for eligible, suppressed, shown, ignored and reviewed events from synthetic runs. Keep real desktop results separate. Document any unverified privacy, accessibility, focus, performance or hardware case.
- Show the exact commands executed and results, including failures and skips, plus measured CPU, memory, timing and the rollback rehearsal. Mark unmeasured values explicitly.
- Confirm which app settings, models, history, credentials, desktop processes and external endpoints were touched. Give any owner-only update steps separately. Never mark an isolated pass as proof of production readiness.

**Ready for broader testing when** the positive path works end to end, every privacy and stale-action case passes, the old features still work with assistance off, and missed or unsupported returns have a clear reason. **Ready to expand when** a real owner test demonstrates a useful return without interruption or data leakage.

## 11. Remaining Phase 6 roadmap

Keep these changes in follow-up tasks. The first release should answer one question well — “Can Doodle help me resume the work I confirmed?”

| Stage | What to add | Gate before proceeding |
|---|---|---|
| 6.4 · Optional check-in while away | Separate opt-in. Only consider a user-confirmed goal and an explicitly unrelated detour. Offer “Still working”, “Taking a break”, “Where was I?” and Dismiss. No entertainment blacklist or productivity scoring. | Related research, unknown activity, meetings and breaks consistently stay quiet. Use the same shared budget. |
| 6.5 · Personal preferences | Let the user choose longer delays, quieter periods and “Don’t suggest this again”. Start with explicit choices. Keep any durable preference inspectable and resettable. | Corrections behave predictably. Silence never becomes training data. |
| 6.6 · Expressive companion | Reuse existing welcome, curious and resting states. Add restrained, optional feedback after deliberate actions. | No duplicate animation, movement over work, excess idle CPU or focus loss. |
| 6.7 · Optional deeper explanation | Offer **Ask Doodle** from a deliberate Review. Reuse existing local retrieval and hosted request review, per-app eligibility, record exclusion, cancellation and expiry. | No provider call from a timer or automatic cue. Removing a record invalidates the request. |
| 6.8 · Reliability and evaluation | Extend deterministic replays, test previously unseen everyday tasks, run sustained desktop sessions and verify upgrade, reboot, privacy and multi-monitor recovery. | Publish measured false prompts, missed opportunities, supported apps, latency and resource usage with honest scope. |

## 12. Engineering references

- [GNOME Human Interface Guidelines on notifications](https://developer.gnome.org/hig/patterns/feedback/notifications.html) guide the choice to minimize interruptions and leave detail behind a deliberate action.
- [GNOME Shell extension review guidelines](https://gjs.guide/extensions/review-guidelines/review-guidelines.html) cover lifecycle cleanup. Remove sources and disconnect handlers on disable.
- [GLib monotonic time](https://docs.gtk.org/glib/func.get_monotonic_time.html) and [GLib timeout scheduling](https://docs.gtk.org/glib/func.timeout_add.html) explain why the implementation must handle suspend explicitly and recheck deadlines.
- [GJS preferences guidance](https://gjs.guide/extensions/development/preferences.html) covers integrating the new opt-in with the existing schema.

The ten-minute absence, five-second return, thirty-minute cooldown and session cap are initial Doodle product decisions. Test them with users before tuning. The platform does not guarantee that these values are ideal.

