# Doodle Phase 6.4 · A quiet check-in while you’re away

**Implementation brief for Codex** · 23 December 2026 · Ubuntu GNOME 46 Wayland · English

**Reported baseline** — Doodle 6.0.2, extension 24. The latest attachment describes the changes through 6.3. The available source archive is older, version 5.8.5 / extension 21. Verify all names, interfaces and defaults against the actual checkout before editing. The timings for the new feature below are proposed starting values.

## Start here

Place this file next to `manage.py`. Open the checkout that already contains **Quick test**, **Help me resume** and **Broader observation**. Paste this instruction into Codex.

> Read `Doodle-Phase-6.4-Codex-Context.md`. Inspect my current source and identify the actual v24 or newer implementation of 6.1–6.3. Implement **6.4 only**, working through sections 1–8 in order. First protect test isolation and add regression tests for the existing return path. Then implement the away check-in as a separate off-by-default option with a silent evaluation mode, followed by the passive dot and explicit actions. Keep ordinary return reminders, observation permissions, existing AI review, Quick test and history intact. Preserve unrelated local changes. Run isolated tests and provide a report with the exact changed files, measured results, failures, skipped cases and owner-only verification still needed. Do not install or restart my real application, use my desktop bus, inspect my history, change personal settings, use credentials, download models or make network requests. Treat section 9 as future work. If this is an older checkout without the Phase 6 foundation, identify the missing pieces and avoid writing a replacement implementation on the wrong version.

**What changes for the user?** Phase 6.3 waits for you to return. Phase 6.4 can offer your saved next step while you are still elsewhere, when you have explicitly said that activity is separate. It makes no judgment about productivity.

## 1. Confirm the baseline and protect the tests

### 1.1 Read the actual repository

Start with read-only source inspection. These commands assume your usual checkout location.

```bash
cd ~/Programs/Doodle
git status --short
cat gnome/metadata.json
find companion gnome tests docs -type f \
  \( -iname '*proactive*' -o -iname '*reminder*' -o -iname '*return*' \)
git grep -n -i -E 'return-assistance|quick.test|broader.observation|would_show|weak_identity|cooldown' \
  -- companion gnome tests docs
```

`git grep` only sees tracked files. Inspect relevant untracked files too. Read `docs/reports/phase-6-return-assistance.md` and `docs/verification.md` if present. Follow one accepted event from Shell to the backend, through reminder evaluation and back to the actual dot. Identify who owns the timer, consent, budget, token, diagnostics and test clock. Reuse those owners.

| Earlier result from the supplied report | What must be preserved or checked |
|---|---|
| 6.0.0 / 22 added confirmed returns, silent evaluation, shared prompt limits and a passive dot | Keep Review, Later, Dismiss, Why, keyboard navigation, cancellation and manual recall. |
| 6.0.1 / 23 added Quick test, more specific diagnostics and a panel countdown | Keep tab changes with unchanged titles, nested accessibility support and re-marking behavior working. |
| 6.0.2 / 24 added session-only Broader observation and window-level returns | Distinguish a verified tab from a window. Preserve explicit ignores, standard privacy ceilings and clearing on opt-out. |
| 418 reported regression tests and an owner-reported working reminder | Record the baseline on this checkout. The report does not show a completed normal-duration, private-window, suspend and multi-monitor verification matrix. |
| An earlier test started the default history writer. A switch test also timed out. | Fix isolation before testing. Keep first-run failures visible even when a retry later passes. |

### 1.2 Prevent accidental access to the normal database

One early test may have triggered normal startup maintenance. Treat the effect on historical records as unknown. Do not open the owner’s database to investigate.

1. Inspect the test runner, service constructors, history factory and any import-time initialization **before** running tests. Set up a private temporary home and absolute XDG data, configuration, state, cache and runtime directories before importing Doodle or GLib. Use an owner-only runtime directory, a memory GSettings backend, no real display, no inherited provider credentials and no real session bus.
2. Make test service construction accept an injected temporary store or an in-memory fake. In test mode, refuse to open a database outside the disposable root even if an environment variable is missing. Check resolved paths before opening. Keep the check separate from production behavior.
3. Add a regression test using a fake home with a sentinel “normal” database and a separate authorized test path. Capture attempted database opens and assert the sentinel was never opened, modified or pruned. Exercise initialization, exceptions, restart and cleanup. Do not point the sentinel at a personal file.
4. Use private D-Bus and disposable GNOME fixtures only. Mock provider and model call boundaries. Record zero calls to embeddings, model services, external providers and key storage during automatic checks. Test the runner’s isolation guard by deliberately removing a required setting in a child fixture.
5. Only after isolation passes, record a clean baseline for the existing tests. Avoid direct service tests with the real user environment.

### 1.3 Owner checklist for the existing 6.3 behavior

These are owner-only checks on an intentionally selected desktop. They can run alongside isolated development. Keep the new visible feature off while they are pending. Use harmless fictional files, stop active sharing, and start with Broader observation off.

| Test | Expected result |
|---|---|
| Standard mode, supported native editor, Quick test | Grant titles and selected labels. Wait for **Tab ready**, mark the tab, move to an approved window for 15 active seconds and return for 3 stable seconds. One dot appears. |
| Short absence and lookalike | Five seconds away produces no dot. Returning to a different window with an identical title cannot prove a tab return. |
| Review and Why | Correct marked item and authorized next step. Keyboard, Escape and focus recovery work. |
| Later and Dismiss | No repeated offer for the same return. Observe the 30-second quick cooldown and three-display cap. |
| Broader observation, only in a disposable session | A **Window ready** result may support a window return. Changing tabs in that window cannot be presented as proof of an exact page return. Turning broader mode off pauses observation and clears live context. |
| Pause, lock, sleep, resume, disable, restart, two monitors, fullscreen and DND | No old dot or answer reappears. Normal input remains responsive. |
| Stop Quick test and repeat normally | At least 10 active minutes away and 5 stable seconds back. Distinguish qualifying time from idle and sleep. |

Inspect aggregate diagnostics **after** a completed attempt. Opening Settings can change focus and cancel the thing being measured. If a previous test consumed the shared budget, record a cooldown or cap result correctly. Do not silently reset production limits.

**Privacy caveat.** The v24 report says broader mode can expose some private browser titles. It also allows terminal titles, which may contain paths or sensitive text. Keep broader mode off for sensitive browsing and pause observation before sensitive activity. Test with invented canary strings only. A positive private signal must clear the current candidate. A failure to recognize a private browser is a limitation to disclose, never a reason to transmit its title. A detected leak of protected content blocks release of the affected path.

## 2. Build one useful behavior

### Example — planning a community workshop

You mark a workshop invitation and save “Confirm the room number before sending.” You open a spreadsheet of attendee counts. It is linked to the same goal, so Doodle stays quiet. You later move to an unrelated activity and explicitly select **Separate from this goal** for that work. Once the configured amount of eligible time passes, a small dot can appear while you are still there.

Clicking the dot opens a neutral question.

> **Want to see where you left off?**
>
> **Review** · **Still working on this** · **Taking a break** · **Dismiss**

The passive dot contains no activity details. Make the task link requirement clear in the panel. For example, show “Choose Separate from this goal to enable a check-in here” when the person opens the menu for an unknown task. **Review** can show the workshop invitation and the saved next step after rechecking permissions. **Why?** can say “You marked an item and identified this activity as separate. You’ve spent 10 active minutes away.” Use the measured value and the real test profile. Never say “You’re distracted” or “You wasted time.”

### Product choices for this first release

- Add a separate **Check in while away** control beside **Help me resume**. Offer **Off** by default, **Test quietly** and **Show a quiet reminder**. The return setting retains its own value. Global mute wins. Leaving the new control off must preserve existing behavior.
- Require a current explicit mark or an explicitly linked active goal with a permitted return point. A named goal with no attributable place is insufficient.
- Require a positive user-declared separation. In the current task menu, offer **Separate from this goal** and **Related to this goal**, with Undo. Reuse a confirmed existing separation only when it clearly refers to this exact goal or mark and the current activity. Explain its scope. Avoid asking about every switch.
- A single visit decision applies to that visit. Capture its current event ID before the menu opens. Confirm it again after closing the menu. If opening a settings page creates a new visit, require a fresh selection or use the explicitly linked activity pair. Never relabel the newly focused app by accident. Let a confirmed relationship between two activities cover their explicitly linked visits for the current session. Never generalize a decision to an entire app, site or folder. Do not turn an old search exclusion into permission to interrupt.
- Unknown work stays quiet. Low embedding similarity, a sports title, YouTube, a browser, a terminal, app category or time of day cannot establish distraction. No hidden content capture or background AI.

**Why this is still automatic.** The user can define the relationship once for a specific activity pair. Doodle then handles time, interruptions, suppression and the reminder without another instruction. If there is no evidence about the relationship, manual recall stays available.

## 3. Extend the existing decision engine

Keep the stack small. Python owns evidence, timing and the shared prompt budget. GJS owns the last check of actual Shell state and the displayed dot. Continue using the existing D-Bus boundary, GTK preferences, GLib sources, GSettings and the existing character. No new database, polling loop, third-party package, daemon or model is required.

```mermaid
flowchart TD
    A["Accepted focus, selection or goal update"] --> B{"Authorized and current?"}
    B -->|No| X["Cancel and clear"]
    B -->|Yes| C["Compare with confirmed work"]
    C -->|Same item| D["Existing 6.3 return logic"]
    C -->|Linked or unknown| E["No away check-in"]
    C -->|Explicitly separate| F["Accumulate eligible foreground time"]
    F --> G{"Threshold and quiet moment?"}
    G -->|No| H["Wait within limits or drop"]
    G -->|Yes| I{"Away mode"}
    I -->|Evaluate| J["Count only"]
    I -->|Visible| K["Shared reservation and Shell recheck"]
    K -->|Safe| L["One passive dot"]
    K -->|Veto| X
```

### 3.1 Keep two meanings of “away” separate

The return feature may count time in another approved place even when the relationship is unknown. The new away check-in has a higher evidence requirement. Keep two counters or equivalent independently derived durations. Reuse the same accepted timing boundaries and one prompt arbiter.

| Relationship to the marked item | 6.4 action | Existing 6.3 behavior |
|---|---|---|
| Same confirmed object | Cancel any away offer immediately. | Evaluate the return using the existing rules. |
| Explicitly related or linked to the same confirmed activity | Stop and clear 6.4 accumulation. | Preserve existing linked-work rules. |
| Explicitly separate and eligible | Accumulate only the verified foreground portion after confirmation. | Keep normal departure behavior. |
| Unknown, unassigned or weak semantic evidence | Stay quiet and clear the 6.4 run. | Preserve current 6.3 rules. No new restriction on ordinary returns. |
| Conflict between a related and separate assertion | Block the check-in until corrected. | Never silently change the user’s goal. |
| Private, ignored, revoked, locked or unreliable identity | Cancel work and invalidate pending UI. | Apply the existing privacy boundary. |

Use the latest **accepted** foreground projection. An old timeline row, folder event, playing song or an unacknowledged focus change cannot authorize a reminder.

**Identity rules**

- Prefer a current verified tab reference bound to the correct app, window and session. An event ID identifies a visit and can change when revisiting the same work.
- Where v24 permits window-level fallback, support an explicit **window-level** decision for that live window. Use generic wording such as “Your marked window.” Never claim a particular browser tab, file or site was identified from a title. Do not infer a separate task from two titles in a single unverified window.
- An observed same-window tab change invalidates any ambiguous item-level action. A reused title, reopened window, new session or a changed marker cannot inherit an earlier classification. Resolve conflicts conservatively. Revalidate identity at click time.
- Broader observation provides no additional authority to save titles, share evidence, use a provider or learn personal habits. New 6.4 state holds opaque session-scoped references, enums, timestamps and counts. Do not copy titles, notes, raw paths, URLs or credentials into the decision engine, logs or diagnostics.

### 3.2 Timing and states

Reuse production and Quick test timing profiles. Keep them separate in counters and candidate tokens. Stop test must cancel accelerated deadlines. Preserve established real cooldowns when changing modes.

| Policy | Normal | Quick test |
|---|---:|---:|
| Existing return absence | 600 s | 15 s |
| Existing stable focus after returning | 5 s | 3 s |
| New continuous eligible separate activity | 600 s | 15 s |
| Proposed short input pause before an away cue | 3 s | 3 s |
| Maximum wait for that pause after eligibility | 60 s | 15 s |
| Dot lifetime | 60 s | 15 s |
| Existing shared cooldown | 1,800 s | 30 s |
| Existing automatic display cap | 3 per observation session | 3 per observation session |

These defaults are product hypotheses. The three-second pause applies to the away check-in only. The user does **not** have to return first. If the input pause is already satisfied at the threshold, no additional delay is needed.

1. **Ready.** A permitted anchor exists. An accepted explicit separation starts the clock no earlier than its confirmation or the first subsequent verified foreground interval. Never backfill prior minutes.
2. **Counting.** Use monotonic milliseconds and confirmed active spans. Charge each interval once. An ordinary switch suspends counting until the next verified observation. Continue only for another explicitly linked member of the same separate activity in the same uninterrupted episode. Time in transit earns zero. A different activity starts a fresh run.
3. **Eligible.** At the threshold, check focus, episode, permissions and safety again. An unchanged foreground window must qualify without another switch. Use the existing deadline mechanism or one cancellable GLib timeout. Recompute from actual elapsed time because callbacks can run late. The entire path must also work with saved history disabled.
4. **Quiet moment.** Use the existing aggregate GNOME idle monitor. A suggested condition is `3000 <= idle_ms < 60000`, honoring any stricter existing limit. A negative value, absent monitor, error, lock or idle state means no automatic display. If input is recent, arm one temporary idle watch with the expiry above. Remove it on fire, expiry, cancellation or disable. At expiry or a safety veto, discard the candidate. Never wait indefinitely for DND or a presentation to end. This pause is a rough indicator of timing, never proof that someone is available.
5. **Offer.** In evaluation, count the hypothetical outcome and leave the real budget untouched. In visible mode, reserve through the existing shared arbiter, recheck on the Shell side and display once. A duplicate reply cannot display a second dot.
6. **Resolved.** A shown or expired offer consumes this away episode. A dismissal or ignored offer must not lead to a second automatic dot when the person returns from this same episode. Manual Where was I? stays available. If a person returns before the away dot was shown, cancel that candidate, release its reservation and allow the usual 6.3 evaluation.

Hard resets include session replacement, permission change, loss of the D-Bus owner, explicit gap, stale identity, privacy boundary, sleep, lock, prolonged idle, removal of the anchor, goal completion, lost access, pause, deletion, disable or expiry. Discard the interrupted run. No catch-up time or replay on resume. Retain valid existing cooldowns. A settings page taking focus must never provide activity evidence.

## 4. Interaction behavior and prompt arbitration

| Action | Result |
|---|---|
| Review | Revalidate scope and show only the currently permitted anchor and user-saved next step. If the note is missing, omit it. No window activation or opening files. |
| Still working on this | Treat the current detour as related for this episode and clear the candidate. Provide Undo. Do not persist a new relationship or merge user goals without a deliberate confirmation. |
| Taking a break | Suspend goal-related away and return prompts for 30 minutes, or 30 seconds in Quick test, with a clear **End break** control. End quietly with a fresh eligible transition required. Explain that observation settings are unchanged and keep Pause observation accessible. |
| Dismiss or Escape | Close immediately. Suppress this episode. Ignoring a dot means no feedback. |
| Why? | State the evidence class, time and reason after intentional interaction. Use “window” for the weaker identity. No details about the intervening content. |
| Mute or disable | Cancel pending and visible automatic cues and disarm watches. Preserve saved permissions and manual recall. |

Maintain one shared budget for the existing automatic suggestions and both types of reminder. A user-initiated action always takes priority. Manual questions and consent dialogs must not be displaced by an automatic prompt. Confirm a successful display only once. A stale reply, aborted render or UI veto spends no slot. A late acknowledgement cannot resurrect an old token. If the actual display is uncertain, avoid repeating it.

Make the new cue use the existing stationary dot and a keyboard-accessible menu action such as **Review check-in**. Keep it visually distinguishable by accessible text and the opened card. Do not use an automatic bubble, sound, forced movement or focus grab. Respect global mute, DND, fullscreen, overview, hidden character, disabled bubbles, current drag, open menus, active questions, pending approvals, lock and known presentation or screen-sharing states. Never claim perfect meeting detection. Do not read keystrokes.

**Diagnostics.** Keep the v24 quick-test countdown and add an explicit cue kind, identity level, relationship, eligible seconds, threshold, last suppression reason and aggregate counts. Examples include `unknown_relation`, `linked_work`, `separate_confirmed`, `too_short`, `waiting_pause`, `idle_unknown`, `muted`, `would_show` and `shown`. Use a test-only countdown or the existing panel mechanism. Normal operation needs no new repeating timer. Use the existing accepted foreground and idle signals even with the history writer disabled. Display a reason after a completed attempt even if opening Settings changes focus. Clear counters at the appropriate session boundary.

## 5. Code changes in implementation order

The paths below are starting points from the earlier checkout and report. Inspect the current code before choosing exact class and function names.

| Order | Files to inspect | Change and completion check |
|---|---|---|
| A · Isolate tests | `test.sh`, `tests/test_service_v2.py`, `tests/test_proactive.py`, test factories | Prove the normal history store stays unreachable. Capture the current return behavior as tests. |
| B · Define evidence | `companion/timeline.py`, `companion/activities.py`, `companion/context.py` | Distinguish explicit related/separate actions from an inferred link or a search-only exclusion. Do not alter historical timing or saved assignments. |
| C · Pure Python decisions | Find the v24 reminder reducer, likely `companion/proactive.py` | Extend it with an away-check-in policy. Inject the clock, timing profile and evidence. No model imports, database access or desktop dependencies. Write failing tests first. |
| D · Integrate silently | `companion/service.py`, `companion/history.py`, `gnome/extension.js`, `gnome/panel.js` | Reuse accepted events, existing lifecycle cancellation, including idle and resume, shared reservations and existing reminder transport. Verify one hypothetical positive and zero new visible prompts in quiet mode. |
| E · Add opt-in and actions | `companion/settings.py`, existing privacy GSettings XML, `gnome/character/conversation.js`, `bubble.js` and `character.js` | Preserve return preferences and v24 diagnostics. Add the new choice and relationship controls. Use existing keyboard, focus recovery, menu and actor patterns. |
| F · Ship safely | `manage.py`, `gnome/metadata.json`, version checks, `tests/test_management.py` and disposable integration fixtures | Keep exact recognition of old manifests when adding files. Test extension 24 upgrade and rollback without touching a user install. Keep UUID, D-Bus interface, existing shell targets and SQLite schema stable. |

**Transport contract.** Extend the existing reminder operation where possible. Add a typed reminder kind such as `return` or `away`. Accept a small, strict set of actions. Check sender, request size, data types, service/session identity, current focus generation, anchor and activity revision, episode, mode, test profile and token freshness. Reject a mismatched kind or stale action. The client cannot grant eligibility, assert elapsed time or supply arbitrary reminder content. The Shell can veto a display. Reuse the actual 6.3 reservation, show, acknowledgement and cancellation protocol. Hide the new option on an incompatible client/service pair while preserving manual recall.

**Bounded resources.** Keep one candidate and one live offer. Use only current references and bounded session decisions. Cancel previous sources before arming replacements. No per-frame decision loop, archive scan on window change, ongoing inference, external service or embedding cache. Do not create a second character, service or database.

## 6. Deterministic acceptance cases

Use fake monotonic time. For each row create a fresh confirmed workshop mark, a known separate activity, enabled observation and valid safety state unless a row overrides this. With an enabled mode, the input pause condition must also pass. Check both the Python result and what actually rendered. Do not speed up tests by changing production constants.

| ID | Setup and stimulus | Expected outcome |
|---|---|---|
| A01 | New installation or upgrade from v24 | Away mode Off. Existing choices preserved. No away checks or timers. |
| A02 | 20 minutes in a linked spreadsheet | No away offer. |
| A03 | 20 minutes in unknown browser activity or a title about entertainment | No offer or automatic classification. |
| A04 | Another task is unclassified for eight minutes, then explicitly separated | Clock starts at confirmation. Two minutes later is too early. |
| A05 | Normal mode at 599,999 ms and 600,000 ms, with a short input pause | Zero before, exactly one eligible decision at the threshold. |
| A06 | Quick test at 14,999 ms and 15,000 ms, no return | Zero before, one eligible decision while still away. |
| A07 | Compare input pauses of 2,999 ms, 3,000 ms, 60,000 ms and −1 | Wait, qualify, suppress, suppress. Verify the unsupported monitor case. |
| A08 | Quick test eligible while input is active, short pause 4 s later | One dot at the safe pause. No polling. If still busy beyond the limit, drop it. |
| A09 | Quick test 8 s active, 2 s in transition, 7 s in a different explicitly linked member of the same separate activity | 15 eligible seconds after 17 elapsed seconds. No double counting. |
| A10 | 14 s separate, switch to linked or unknown work, then 1 s separate | No dot. An interrupted episode cannot borrow time. |
| A11 | Eligible with Test quietly selected | One would-show, zero actual displays, zero real slots consumed. No effect on the 6.3 return. |
| A12 | Return after 15 s before the away dot renders | Pending away candidate cancelled. Usual Quick test return may qualify after 3 stable seconds. |
| A13 | Away dot shown, then dismiss and return to mark | One total automatic display for the episode, even if cooldown later expires. |
| A14 | Still working on this, Undo, switch activity, delayed old action | Immediate suppression. Undo cannot revive a stale prompt or alter a different activity. |
| A15 | Taking a break, end break or expiry | No goal reminder during break. No catch-up dot. Manual recall works. |
| A16 | Concurrent login, Phase 4 proposal, return and away attempts | At most one actual winner. Duplicate acknowledgements count once. Aborted offers do not spend a slot. |
| A17 | Fourth automatic display or second before shared cooldown | Blocked. A mode toggle cannot reset the budget. |
| A18 | Positive private signal, explicit ignore, permission withdrawal, cleanup, unmark, finish or erase while pending or visible | Immediate removal and no surviving details, late response or provider call. |
| A19 | Same-title different window, same window changing tabs, new window after restart | No invented tab identity or inherited relationship. Authorized window-only wording stays generic. |
| A20 | Lock, DND, unsupported idle state, suspend, owner loss, fullscreen, busy Review, hidden character or disable | No new display. Pending UI removed on invalidation. No burst on recovery. |
| A21 | History off, history on with saving details off, offline, BGE absent | Same eligible decision where live permissions allow it. Zero added archive writes or model calls from 6.4. |
| A22 | Keyboard activation, Escape, outside click, lost pointer release, reduced motion, two monitors | Passive display keeps app focus. Intentional interactions recover cleanly. |
| A23 | Stop Quick test during a pending deadline, then start a normal run | No test callback leaks into production. Reaching 15 seconds alone cannot trigger a normal check-in. |
| A24 | Repeat 1,000 cancellations and enable/disable cycles, inspect active handlers, timers and pending requests | No accumulating resources, stale actor or automatic network request. |
| A25 | Default history path sentinel, missing isolation environment and failed startup | Test fails closed before any unauthorized database open. |
| A26 | Upgrade, mixed-version run and rollback | Existing permissions and data preserved. Unsupported feature stays off. |

**Assertions for the new automatic path.** No automatic LLM, embedding, credential or network call. No automatic navigation or file modification. Verify the visible cue count, shared budget delta, active timers, cancellation reason and stale-token outcome. Avoid printing private test payloads on failure.

## 7. Verification and rollout

### Commands for Codex in the repository

After inspecting and hardening the runner in section 1, run each supported mode separately from the repository root. Verify the actual version still supports these flags. If it has renamed them, document the equivalent commands.

```bash
bash test.sh
bash test.sh --bus
bash test.sh --settings
TMPDIR=/dev/shm bash test.sh --shell
```

Use an appropriate private temporary directory if `/dev/shm` is unavailable. Include the new cases in normal test discovery. Run the two-window switch check repeatedly in the isolated harness and show initial failures separately. Do not hide a timeout with a final green retry. Re-run the existing 54-document capture case if observation code changes. A new model download or live NVIDIA call is unnecessary.

### Manual Quick test for the new feature after a deliberate owner update

1. Use a fictional document in a supported native application. Select **Check in while away → Test quietly**, enable Quick test, mark the invitation and set the note. Keep Broader observation off for this first run.
2. Switch to the linked attendance spreadsheet. Wait 15 active seconds. Expect zero check-ins. Repeat with an unclassified task.
3. Switch to the separate activity, choose **Separate from this goal**, and return focus to that task. Stay there for 15 eligible seconds with a short pause in input near the end. Remain in this other task. After the decision, inspect aggregate counts. Expect one would-show and no new dot.
4. Repeat from a fresh departure with **Show a quiet reminder** enabled and available budget. Expect one stationary dot **before returning**. Review the note and check the explanation. Return to the original item. Expect no duplicate.
5. Try Dismiss, Still working on this and Taking a break on separate episodes. Respect cooldowns and the three-display cap. Verify normal 6.3 alone with the new option Off.
6. Stop Quick test. Repeat one actual ten-active-minute case and a related-work negative case. Check that the feature was useful in the moment. Track unnecessary, missed and helpful prompts separately. Ignored prompts provide no evidence of usefulness.

## 8. What Codex should deliver

- Exact changed files and a short explanation of who owns timing, identity, budget and interaction state.
- Updated README, verification checklist and `docs/reports/phase-6-4-away-check-in.md`. Include owner-only update and rollback instructions. Leave the desktop installation untouched.
- Before/after results for the return-only path, new away path, linked-work and unknown-work controls. Separate Python, mocked, private-bus, headless Shell and owner data. Report all skips, retries and failures.
- Performance measurements against the same isolated v24 setup. Proposed goals are under 1% average backend CPU over 60 idle seconds, below 5 MiB incremental service RSS and under 5 ms p95 for pure decisions. Report actual hardware, trial count and delta. Avoid comparing CPU seconds with a percentage.
- State whether the release is ready for owner testing. Leave real desktop claims pending until verified. A false reminder on linked work, protected text exposure, focus theft, duplicate cue, personal history access or a silent grant expansion must be corrected before broad rollout.

## 9. The remaining Phase 6 roadmap

These are separate future changes. Implement one after measuring the preceding behavior.

| Phase | User benefit | Technical approach and gate |
|---|---|---|
| 6.5 · Preferences and corrections | “Give me longer”, quiet hours, reset and “Don’t suggest this again”. | Extend GSettings for explicit timing and preference controls. Keep per-task decisions scoped and erasable. Show exactly what is remembered. No inferred habits from ignored cues. |
| 6.6 · Character reactions | A brief expression acknowledges an intentional response. | Reuse the current sprite player, reaction priority, keyboard handling and reduced-motion path. No duplicate welcome, blocking popup or new always-on animation timer. |
| 6.7 · Reviewed AI explanation | The user can ask “What should I pick up next?” after opening Review. | Route a deliberate action through the existing Ask Doodle pipeline. Show local facts first. Keep local search, provider eligibility, exact request review, exclusions, expiry and cancellation separate. No automatic call on cue creation or click. |
| 6.8 · Evaluation and release | Fewer interruptions and trustworthy recovery over real usage. | Measure supported opportunities, useful displays, false positives, misses, dismissals, timing, active CPU, peak RSS and long-running stability. Test restart, sleep, multiple monitors and both privacy modes. Label sample size and unknown outcomes. |

## Engineering references

- [GNOME notification guidelines](https://developer.gnome.org/hig/patterns/feedback/notifications.html) support frequency controls and withdrawing stale notifications. The Doodle design uses a passive character cue.
- [Iqbal and Bailey, CHI 2008](https://experts.illinois.edu/en/publications/effects-of-intelligent-notification-management-on-users-and-their/) studied scheduling notifications at task breakpoints. That research motivates testing timing. It does not validate a three-second idle heuristic or the chosen Doodle thresholds.
- [Mutter idle time](https://mutter.gnome.org/meta/method.IdleMonitor.get_idletime.html) and [idle watches](https://mutter.gnome.org/meta/method.IdleMonitor.add_idle_watch.html) document millisecond timing and unsupported results. Confirm availability on the actual GNOME version.
- [GLib timeouts](https://docs.gtk.org/glib/func.timeout_add.html) and [monotonic time](https://docs.gtk.org/glib/func.get_monotonic_time.html) explain late callbacks and suspend behavior.
- [GJS lifecycle guidance](https://gjs.guide/extensions/review-guidelines/review-guidelines.html) covers removing handlers and sources. The [XDG directory specification](https://specifications.freedesktop.org/basedir/latest/) explains why tests should use explicit temporary locations.

