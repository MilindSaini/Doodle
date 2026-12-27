# Doodle 6.7.1 · extension 30

26 December 2026 · Checkout implementation and verification

**Ready for isolated evaluation.** The main assistant paths have automated evidence. Live inference quality, real browser privacy behavior and physical desktop accessibility remain unverified. In particular, default keyword matching missed most indirectly related activities on the held-out replay.

The starting point was the working 6.7.0 tree with extension 29 and existing local edits, including untracked files. I used that tree as the baseline. No ZIP, new dependencies, new desktop integration, personal records, credentials, screen captures, model downloads or external requests were used. The tests used temporary profiles, private session buses, fictional activity and mock HTTP boundaries. The real application was left alone. The [Build now brief](../../Doodle-Phase-6-Complete-Implementation.md) defines the scope. Phase 7 is excluded.

## What changed for the person asking

Start with the character or **More → Ask Doodle** in the panel. Saving a temporary note while paused takes no model setup. Ask “Show my notes” or identify a note by keyword. Ordered selections refer to the items actually shown. Under **Answers**, choose Built-in, local Ollama, NVIDIA or OpenRouter. Search settings remain separate. Online requests always need review. Inspect the exact body, then cancel or approve once. Retry uses a fresh attempt. A failed replacement can show the last permitted answer under **Earlier answer**.

| Fictional input | Incoming 6.7.0 behavior observed or found in code | 6.7.1 result |
|---|---|---|
| Ask the venue whether tables are included. | No note preview for the direct imperative | Offers a note and storage choices. Confirmation precedes the receipt. |
| How long on orchard inventory? | A local duration ended the request before the writer | An eligible writer gets a title-only review. The local interval measurement stays authoritative. |
| The second one | The displayed order was lost | Selects the displayed budget. A predecessor question can walk back from that selection. |
| What is a delta? → Explain that | Follow-up omitted the preceding answer | A reviewed follow-up can refer to that answer. An independent question about evaporation starts without it. |
| Retry a draft | The replacement could reuse the generated output as its original source | Retry uses the frozen source. “Make it shorter” starts a child turn using the valid draft. |
| Retry during a generation | A second request could displace work | The service refuses overlapping work and checks the current attempt. |
| Mark another window after leaving a session note | A mark edit could clear the note | Mark and unmark invalidate activity references and keep the session note. |
| Save a note after renaming an activity | Undo could disappear or erase the later note | Undo restores the name and keeps the new note in SQLite. |
| Turn the reviewed reminder into a message | Could miss the reviewed next step | Only the reviewed, eligible note enters the draft preview. Unmarking revokes it. |
| Read the same answer in Settings | GTK used the older answer fields and confirmation command | GTK uses the same typed reply, model and attempt as the bubble. |

The original suite passed 508 tests in 25.774 s. Five new tests initially produced two failures and three errors. They covered timing, choices, note preview, follow-up and concurrent Retry. Further tests exposed note retargeting after deletion, loss during mark changes, missing explicit promotion, a reminder draft missing its source and lost Undo after a separate note. An intermediate change also allowed withheld evidence to influence a hosted preview. The independent projection regression caught that and the final suite passed it.

## Dispatch and display proof

The Shell tests run the actual GJS extension, character, Python service, private D-Bus, ranking and generation child processes with a staged fake transport. A test-only spy records the serialized body and process high-water mark in the temporary profile. Each generation is compared to the visible frozen body. A valid first answer is followed by a second deliberate confirmation with an unsupported response. GTK receives the same three successful reply snapshots in the disposable harness. It checks text, source and double-click Retry dispatch. This is a replay of those packets into the real widget, separate from the live Shell interaction.

| Request | Selected writer | Actual accepted writer | Approval | Fake completion calls | Observed result |
|---|---|---|---|---:|---|
| Leave and list a note | Built-in | Built-in | Local confirmation | 0 | Works paused |
| What is a terrarium? | Ollama fixture:1b | Ollama, then none | Two separate approvals | 2 | “A terrarium is a miniature garden in glass.” once. Invented personal claim rejected. |
| Summarize today | Ollama fixture:1b | Ollama, then none | Two separate approvals | 2 | “The titles suggest a likely interest in collecting rainwater.” once. Unsupported replacement blocked. |
| How long on rainwater? | Ollama fixture:1b | Ollama, then none | Two separate approvals | 2 | Same supported sentence plus unchanged service measurement. Bad Retry retained the earlier answer. |
| Extra general retry and reminder review | Ollama fixture:1b | None | Cancelled | 0 | The reminder preview refers to Community poster and excludes Away item. |
| Orchard search after excluding a source | NVIDIA vendor/local | NVIDIA, then none | Two separate approvals | 2 | Initial valid interpretation, then an invented booking rejected. Omitted source and earlier prose absent from Retry. |
| Hosted summary with summaries switched off | NVIDIA | None | Blocked | 0 | Neither typed nor button route generated a request. |

The first six fake chat calls are **per** full Shell or away run. The NVIDIA case runs separately in the service suite. Catalogue checks are distinct from completions. Actual hosted calls, actual local model calls and owner approvals used for development were all **zero**. The spy is added only in the disposable package.

## Decisions and boundaries

- One profile selection in GSettings determines the Ask writer. Saving a connection never selects a different writer. Search may use permitted keywords or an optional local embedding backend. A catalogue listing cannot certify inference. A model with no supported local completion capability cannot receive the text.
- The service checks permissions, ownership, scope, policy revision and expiry. The worker reconstructs the immutable bytes. After discovery it requests a one-use authorization from the service over its private input and output pipes. Missing or changed access, expired references and stale attempts fail closed. A possible send is reported as uncertain. Cancellation cannot retract bytes.
- Local generation keeps the verified loopback and cloud-disabled checks. The opt-in to skip ordinary local preview is scoped to the saved model tag. A selected note still needs review. Generation limits are capped at 400 output tokens locally and 640 online or the lower saved limit. OpenRouter keeps price and fallback restrictions. The NVIDIA short-lived receipt remains credential and model specific.
- Service-owned calendar bounds, interval union and corrections determine durations. A separate projection contains up to four permitted labels. No local duration or withheld total is added to that payload. With a writer selected, unsupported or unavailable evidence gives a clear blocker or a local no-evidence answer. An explicit one-time Built-in answer leaves the writer selection intact.
- Reviews expire within 90 seconds and can end sooner. A live focus change can require a fresh activity question. General requests can survive an unrelated focus transition. Attempt IDs and edit revisions are checked in the service. Earlier replies and derived notes lose authority when their source is removed.
- The local store remains plaintext SQLite at `$XDG_DATA_HOME/doodle/history/history.sqlite3`. It keeps its 168-hour limit. A standalone saved note is a paused, unlinked goal. The writer preserves current work, stages the complete book and acknowledges durable success. A successful standalone save adds the new note to a compatible activity Undo snapshot without extending its deadline. A full pre-merge snapshot cannot hold a 33rd goal and loses Undo. Remove a saved note through its activity or the appropriate confirmed History deletion. Reducing permissions can remove stored data.
- Session notes are separate, with a 16-note limit and 160 characters per note. List results show up to three at once. Use a keyword to narrow them. Session notes can be saved for up to seven days or removed one at a time. Enabling saving never copies earlier notes. Clear conversation keeps notes. Session resets, locking and sign-out clear volatile work. The thread is bounded to six turns and 12 KiB of serialized records with a ten-minute upper lifetime. Earlier source expiry wins.
- The two added preference strings are `credential-revision` and `ollama-auto-model`. They contain an opaque revision and model tag. No new activity table, token store or chat transcript is created. Remove keys through Answers and disable automatic local use there. The old default profile remains compatible and cannot override Ask.
- The original artwork, UUID, unit, storage layout and independent reminder schedules are preserved. The panel keeps Pause and a keyboard route. Settings opens four primary rows. Session, History and Help remain reachable. See [architecture and entry points](../architecture.md#delivery-in-671).

## Acceptance coverage

The IDs below refer to the current brief. Older files sometimes number their cases differently. A row summarizes the checks and their scope. It does not certify an untested physical or hosted environment.

| IDs | Evidence |
|---|---|
| A01, A02 | First use, preview, session save, list, reset and missing note in test_phase6_complete, the paused bus test and the character. |
| A03, A04, A05 | Two existing goals, selected goal retained, reopened writer and SQLite, no automatic promotion, unavailable writer and no false success. The test simulates a failed writer. A physical disk was never filled. |
| A06 | test_phase6_delivery crosses 167 h 59 min to 168 h with a retry at the preceding second, reopens SQLite and rejects the expired turn. test_memory checks purge and restart. |
| B01, B02, B03 | Local auto and reviewed spies, catalogues, typed timing, frozen bytes, no activity fetch or note lookup for general questions. |
| B04, B05, B06 | Empty personal evidence, retrieval independent of writer, conflicting legacy profile and enabled history in the migration test. |
| B07, B08, B09, B10 | Authentication, unavailable model, summary grants, wrong capability, unavailable status, rejected output and no false provider attribution. |
| C01, C02, C03 | Same turn with new attempts, cancelled previews, exclusion and exact-body replay. Old tickets cannot authorize another send. |
| C04, C05, C06, C07, C08 | Duplicate requests, revoked final authorization, configuration change during catalogue lookup, uncertain dispatch, late callback and non-retryable writes. GTK duplicate clicks and service concurrency use separate deterministic tests. |
| D01, D02, D03, D04, D05 | Subject and chronology tests, ordinal choices, stale selections, note → draft → shorter, topic change, time bounds, owner loss and source revocation. |
| D06, D07 | Predecessor versus mark, ordered predecessor, overlapping bicycle intervals and correction arithmetic at 150, 210 and 150 seconds. |
| D08, D09, D10 | 420 visits and 4,200 seconds, a separate 120-visit mixed-access day and 1,200 seconds, unsupported second response, local midnight and day-scope tests. |
| E01, E02, E03 | Observer and adapter fixtures, restricted titles, private gaps, broader-session reset, masked filenames, instruction-like data and no tool channel. Live browser differences remain an owner check. |
| E04, E05 | Ticketed deletion, cancellation, pending quarantine and revocation, note-derived draft authorization. |
| F01, F02, F03, F04 | Return and away state machine tests, private Shell with synthetic tab identity, one quiet dot, keyboard review, explicit anchored Ask, no duplicate return, separate delays, suppression and shared budget. |
| F05, F06 | GTK and GJS reply rendering, hidden route simulation, keyboard controls, large-text widget checks, pointer recovery, disabled and re-enabled extension, owner loss and restart. Physical IME, screen reader, sleep and monitor verification remain open. |
| F07 | Temporary installed packages, manifests, strict schema compilation, ownership, symlink protection, unrelated files, preserved grants, readback and reverse delta. |

## Verification results

The isolation guard passed. All test runs used temporary HOME and XDG directories. The packaged Wayland desktop ran on a private bus with a virtual display, a synthetic test editor and simulated tab references. No screen image was taken. The baseline and specialized commands overlap, so their counts should not be added.

| Command or check | Result |
|---|---|
| `bash test.sh` | 528 passed in 28.836 seconds, up from 508. Includes packaging, synthetic providers, policies, SQLite, history, reminders, a reboot example and the GJS pipe test. |
| `bash test.sh --bus` | 528 tests in 30.701 seconds, followed by the settings pipe test and 10 private transport and service checks. These include the actual Python service, real GJS, fixture bus owners, denial, recovery, confirmed history and worker startup. |
| `bash test.sh --settings` | 528 passed in 31.906 seconds and the pipe test passed. X11 Settings and accessibility smoke tests skipped because xvfb-run is absent. xauth is available. The Wayland harness exercised the GTK Settings widgets separately. |
| `bash test.sh --shell` | 528 tests in 30.994 seconds, GJS pipe and headless GNOME passed in a further 63.04 seconds. Includes lost release recovery, drag after a pause, click, local note, marking, check-in, six fake completions, reply rendering and keyboard Review followed by explicit Ask. |
| `bash test.sh --away` | Headless GNOME passed in 59.54 seconds. Includes keyboard Review and Why, suppression of the duplicate return and a separate set of six fake completions. |
| `bash test.sh --switch` | 2/2 fictional titles persisted in the correct order, 8.994 foreground seconds. |
| `bash test.sh --capture` | 54/54 fictional titles persisted in order, 253.906 foreground seconds. The Overview canary was absent. Both observation runs preceded final note and Undo edits, which did not change the observer. |
| Node and GJS | The script's restricted PATH skipped Node. Explicitly passing the installed Node v24.18.0 executable to the same checks in an isolated profile passed module syntax checks and 41 tests across the sprite player, character, adapter and observer. GJS snapshot and purge passed in the standard script. |
| Package and rollback | Both manifests contain 64 entries. All 64 restored files matched the preserved 6.7.0 package by SHA-256, including the compiled schema. `git diff --check` passed. |

An intermittent Gio directory monitor skip in an earlier concurrent run did not recur in the final private bus and Shell suites. GLib, asyncio and Gio emitted deprecation warnings. No live bus or external provider was needed.

### Search quality

The service replay used the real keyword logic with an in-process worker harness. [71 fictional scenarios](6.7.1-keywords.csv) list results by subject, variant and question. Blank precision means no positive predictions. The clarified column records an explicit ambiguity or choice. A stable result means identical membership on immediate repeat, which includes identical empty sets. The two variants use different visits. Corrected exact measures the total after available adjustments.

| Held-out task | 6.7.0 and 6.7.1 automatic results | Implication |
|---|---|---|
| Named topic, 12 cases | 4 correct inclusions, 0 false, 32 missed. Precision 100%, recall 11.1%. 2,130 seconds missed, 0 extra. | No complete group. 10 clarifications. 2 exact totals after correction. Membership repeated consistently in all 12. |
| Broad topic, 12 cases | 0 correct inclusions, 0 false, 36 missed. Precision undefined, recall 0%. 2,430 seconds missed, 0 extra. | No complete group. A separate check with two phrasings found 0/18 exact and 0/9 nonempty agreement. |
| Negative and ambiguous | Both negatives had no false inclusions. “Draft” prompted clarification. | No inference from a generic label alone. |

For example, a fictional photography replay counted 194 seconds automatically and 376 after available corrections. Bread counted 135 then 270. Laptop counted 240 then 360. The held-out retrieval pool contained all 36 expected items, yet keyword grouping accepted only four for named queries. Changing the chat writer cannot recover evidence left out before generation. Use distinctive words, explicit activities and corrections for now. Keep the semantic acceptance gate open pending a real local embedding test.

Real BGE was missing in the isolated profile. `tools.check_bge --synthetic` and `tools.evaluate_english --backend bge --synthetic` each exited 1. `tests.everyday_acceptance -v` exited 2. The separate `unittest -v tests.everyday_acceptance.EverydayBGE` assertion failed at the same explicit prerequisite. These are blocked checks. There were no downloads or fake embedding scores substituted for them. The keyword command completed successfully. The existing BGE gates of at least 10 exact matches, 95% precision and 90% recall remain unchanged.

## Performance

The host ran Ubuntu 26.04.1 LTS with GNOME Shell 50.1, Python 3.14.4 and an Intel Core i5-1135G7 with 7,290,132 KiB of system memory. Shell used a 1280 × 800 headless Wayland display and software rendering. The chat fixture was `fixture:1b`. Its name describes a mock. No model was loaded. Time readings include host scheduling noise.

| Workload | Incoming | Updated |
|---|---:|---:|
| Quiet service, 60 s idle check with bash test.sh --idle, CPU and RSS | 0.0%, 45,460 KiB | 0.0%, 47,132 KiB |
| Return and away decision p95, 1,000 each | 0.0322 / 0.0176 ms | 0.0265 / 0.0150 ms |
| Note lookup, first / median / p95 | 1.981 / 0.119 / 0.192 ms | 3.378 / 0.530 / 0.777 ms |
| “Where was I?”, first / median / p95 | 7.024 / 0.921 / 1.565 ms | 10.225 / 1.969 / 3.018 ms |
| Keyword ranking subprocess, first / median / p95 | 137.11 / 136.49 / 158.58 ms | 137.11 / 139.20 / 162.06 ms |
| Ranking child maximum RSS and summed CPU | 46,268 KiB / 4.288 s | 47,740 KiB / 4.355 s |
| 71 keyword questions, median / p95 | 18.610 / 22.066 ms | 19.384 / 21.126 ms |
| 71 immediate repeats, median / p95 | 18.794 / 20.511 ms | 19.422 / 22.019 ms |

The two service questions used one initial request and 50 subsequent calls per build, without desktop IPC. Combined harness peak RSS rose from 51,672 to 54,940 KiB. The ranking trial used five labels and one initial child followed by 30 fresh processes, including interpreter startup and shutdown. The keyword evaluation includes fixture handling and peaked at 52.49 and 64.87 MiB respectively. These measurements describe different processes and must not be added together.

An earlier paired ten-minute run used a temporary copy of the idle benchmark with a 600-second sampling window and extended timeout. Both builds recorded 0.0% CPU at the available resolution. End RSS was 18,524 KiB for the baseline and 18,320 KiB for an intermediate revision. The 60-second figures above are the comparable short runs. The final short run added 1,672 KiB (1.63 MiB), within the 5 MiB target. The ten-minute measurement predates the final edits. No evidence of idle inference appeared in the isolated runs.

| Disposable desktop measurement | Return | Away |
|---|---:|---:|
| Pending card after submit | 4.447 ms | 4.345 ms |
| GNOME Shell RSS / peak / CPU | 236.70 / 242.13 MiB / 4.51 s | 239.90 / 240.73 MiB / 4.14 s |
| Service RSS / peak / CPU | 46.84 / 46.84 MiB / 0.46 s | 47.27 / 47.27 MiB / 0.46 s |
| GTK harness peak / CPU | 114,360 KiB / 1.575 s | 113,952 KiB / 1.394 s |
| Chat worker high-water mark at mock dispatch | 29,000 KiB | 29,012 KiB |

The pending measurement ends when the Shell card state changes. It excludes the next frame and full answer latency. The real display target of 150 ms, actual inference latency, model-resident memory, slow network behavior, paid accounting and long-term cleanup on a physical session remain unverified. Simulations include 50 reload cycles and 1,000 reminder cancellations. The service tests check simultaneous requests, invalidated callbacks and worker cancellation.

## Changed files

The inventory compares the source, tests, tools and documentation with the preserved baseline, including files already untracked at the start. It covers 37 paths. The source brief, preexisting assets and unrelated local edits were left in place.

| Area | Exact paths |
|---|---|
| Service and memory | `companion/service.py`, `companion/history.py`, `companion/conversation_state.py` |
| Policy, requests and replies | `companion/answer_policy.py`, `companion/answer_contracts.py`, `companion/hybrid.py`, `companion/hybrid_worker.py`, `companion/worker.py`, `companion/replies.py` |
| Desktop | `companion/settings.py`, `gnome/extension.js`, `gnome/panel.js`, `gnome/character/conversation.js` |
| Package and preferences | `manage.py`, `gnome/metadata.json`, `gnome/schemas/org.gnome.shell.extensions.where-was-i.privacy.gschema.xml`, [docs/reports/6.7.1-to-6.7.0.json](6.7.1-to-6.7.0.json) |
| Desktop test harnesses | `tests/adapter.mjs`, `tests/dbus_smoke.py`, `tests/settings_smoke.py`, `tests/shell_smoke.js`, `tests/shell_smoke.py`, `tests/shell_transport.py` |
| Regression and evaluation | `tests/test_management.py`, `tests/test_phase57.py`, `tests/test_phase6_complete.py`, `tests/test_phase6_delivery.py`, `tests/test_redacted_documents.py`, `tests/test_subjects.py`, `tools/evaluate_english.py`, `docs/reports/6.7.1-keywords.csv` |
| Documentation | `README.md`, `docs/README.md`, `docs/architecture.md`, `docs/verification.md`, `docs/reports/phase-6-complete.md`, `docs/reports/phase-6-delivery.md` |

The existing subject and Phase 5.7 assertions now expect a review when an eligible writer is selected. They retain the checks on locally calculated facts. The redacted-document case now makes an explicit selection after ambiguity. Phase 6 tests bind Retry to an attempt and local automatic use to a model, and reopen the saved book. The adapter expects the new build. The disposable Shell timeout accommodates the extra generation rounds. The transport fixture identifies the intended evidence alias by label so a different ordering cannot invalidate a supported result.

## Limits and owner action

- The classifier is conservative about uncertain personal references. A broad or unfamiliar phrasing can ask for clarification. A note or draft does not prove an outcome. Grounding checks can still reject a good paraphrase or miss a subtle unsupported claim. Review a draft before using it.
- Hosted and local inference quality, billing, actual model capability and real credential handling are unverified. The local automatic permission binds to a saved tag. Replacing the underlying model under the same tag is a residual risk. Changing settings or source access can require a fresh question.
- The disposable GNOME 50.1 run does not certify Shell 46, live browser privacy, hardware input, IME, physical text scaling, assistive technology, monitor changes, suspend or a full real session. GTK tested selectable wrapped text and focusable Retry at three simulated DPI values. A screen reader and the five-person first-use target remain owner checks.
- The temporary installation test exercised 29 → 30 → 29 with mocked service management. It retained the active NVIDIA selection alongside a conflicting legacy Ollama default, history enabled and sharing disabled. Separate installed interpreters read a fictional SQLite entry after upgrade, added another, then read both after rollback.

Keep this checkout and its reverse delta together. Follow the [owner checklist](../verification.md#phase-6-owner-checks) to pause while retaining history, run `bash doctor.sh` and, only for a recognized installation, `bash update.sh` from the project directory. Save session-only work first. Sign out and back in and check for 6.7.1 and extension 30. For [rollback](../verification.md#roll-back-to-the-incoming-build), run `/usr/bin/python3 -Bs manage.py rollback-v29` from the same checkout, then sign out and in. Expect 6.7.0 and extension 29. Both operations can restart the service. Rollback cannot restore deleted or expired data. No owner update or rollback was run during development.
