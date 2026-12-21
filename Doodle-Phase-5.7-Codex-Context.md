# Doodle Phase 5.7 · Desktop privacy, reliability and activity intelligence

**Implementation brief for Codex in the existing Doodle checkout**

Read this file completely, inspect the current repository, then implement the repairs, tests and documentation. Work through all sections. Stay within Phase 5. Make reviewable changes and finish with a list of files changed, tests actually run, measured results, remaining limitations and a safe update and rollback procedure. A plan alone is insufficient.

## 1. What success looks like

Doodle is one lightweight GNOME Wayland companion for everyday users. Its animated character helps someone recover their previous activity across apps. Preserve the GJS interface, Python service, D-Bus contract, optional seven-day SQLite history, explicit permissions, optional local MiniLM and reviewed hosted reasoning. No browser extensions, screenshots, keylogging, clipboard capture, document bodies, unrestricted filesystem access or application control. Keep the current dependencies unless a concrete incompatibility requires discussion.

**The first release blocker is private title capture.** A person opening a private browser page with a perfectly ordinary title must never find that title in Doodle. In a separate permitted scenario, someone researching bread preparation should be able to ask what they were doing, when they started, how much foreground time was recorded and where to resume. They should be able to correct an inferred relationship and see the total change immediately.

### Evidence and uncertainty

| Source | What was reported | What remains unknown |
|---|---|---|
| December 21 desktop report | Version 14. 10 passed, 23 partial, 30 failed, 37 unverified. Two Chrome Incognito titles reached saved history. | Whether the installed runtime matched the latest checkout. The report used compressed durations and some cases included an extra window. |
| Latest repository report | 302 Python tests passed plus isolated D-Bus, GNOME and GTK checks. A simulated embedding fixture resolved four related visits. | Real model quality, installed code parity and full desktop behavior. |
| Desktop model status | MiniLM fell back to keywords because Ollama reported cloud features enabled. No approved NVIDIA generation was completed. | Whether a different server was running and how either real model performs on these questions. |
| Desktop performance | Backend RAM 38.44 MiB, peak 40.58 MiB, idle CPU 0.17%, median keyword query 69 ms, zero observed restarts. | GNOME and Ollama overhead, sustained load and long-run behavior. |

Treat these as reported observations. The reference tree used to prepare this brief predates the reported 302-test revision. Version 14 alone cannot establish which fixes are installed. Avoid duplicating the subject resolver or undoing repairs that already work.

### Operating boundaries

- Work in the repository and disposable test directories. Preserve unrelated changes. Do not reset Git, delete existing user data, update the installed extension, change settings, start desktop monitoring, restart services or run sudo.
- Use isolated buses, mock credentials, fictional titles and temporary databases for tests. Keep the normal desktop bus, personal history, private logs and real credentials out of development. No external model calls. A real loopback check and a live desktop retest are separate user-run steps below.
- Keep tests and reports free of real titles, profile names, paths containing personal data, full environment dumps, keys and request bodies containing user material. Synthetic fixtures are fine.
- If a desktop tool is unavailable, keep implementing and testing the independent code. Mark the missing verification explicitly. Do not bypass a privacy check, force a click or fabricate a pass.

## 2. Establish which code is running

Start at the repository root. Inspect AGENTS.md if present, git status, README.md, manage.py, test.sh, docs/architecture.md and any current equivalents of the following files.

- docs/reports/phase-5-desktop-2026-12-21.md
- docs/reports/phase-5-repair.md
- tests/test_subjects.py, tests/test_ai_replay.py, tests/test_live_regressions.py, tests/test_phase5_quality.py
- doodle_phase5_probe.py, tools/benchmark_subjects.py and tools/check_minilm.py

Record missing files. Use the most recent implementation and the acceptance matrix below. Do not import an older replacement project over the checkout.

```bash
git status --short
git rev-parse --short HEAD
cat gnome/metadata.json
bash test.sh
```

Inspect scripts before running them. Run the existing synthetic probe and benchmark if available. Record the actual baseline. Trace one question from GTK through Shell and D-Bus, service, permission projection, retrieval, subject memory, calculation and bubble. Add a failing regression for each reproduced bug before changing the relevant code.

Document a way to distinguish repository revision, installed file equality and the code actually loaded in Shell and the service. Reuse the doctor's Source comparison. If needed, add a non-sensitive build identifier visible in diagnostics and a mismatch warning. Include new runtime modules in manage.py and migration tests. Do not run the installed desktop checks during source-only work.

## 3. P0 · Stop private data before collection

### 3.1 Policy decision

Chrome's browser API has an explicit incognito property. The GNOME Meta.Window interface does not document an equivalent browser-private flag. An ordinary title, window role, PID, process flags, WM class, window color or absence of the word “Incognito” cannot prove normal browsing. A title denylist remains a secondary precaution. Do not add a browser extension or enable remote debugging.

Implement one documented decision table enforced at the GNOME collection boundary and independently in Python. Share data definitions or matching fixtures so the two implementations cannot drift. Resolve trusted application identity and permission before reading sensitive fields. When information is insufficient, reduce the permitted data.

| Condition, most restrictive first | Effective access |
|---|---|
| Observation off, lock, suspend, explicit ignore, confirmed private, password manager or other denied surface | End the previous span. Clear pending context as appropriate. At most an anonymous gap. |
| Untrusted or unrecognized identity, ambiguous browser-like window or missing trusted app metadata | Anonymous gap, or an already approved anonymous identity only. Never fall through to title collection. |
| Known browser, privacy unknown | At most a stable, sanitized app identity if otherwise permitted. No window titles, selected labels, URLs, tab references or content-derived metadata. Offer Ignore for users who do not want app presence recorded. |
| Independently verified normal browser window | Only the narrowest current user grant. Document and test the actual trusted signal. If none exists, leave this path unavailable. |
| Terminal or explicit app-only grant | Stable app identity only. |
| Eligible non-browser app | Existing user permissions, redaction, session policy and retention rules. |

All Apps, individual title grants, remembered permissions, a marked item and manual matching shortcuts cannot elevate the privacy ceiling. Handle browsers registered as Other, missing desktop categories, custom launchers, Chromium variants, Firefox, sandboxed IDs and browser-backed app windows. Avoid classifying a name alone as proof that a browser is safe. Keep the user's no-add-on requirement. Explain in Settings when browser detail is unavailable. If privacy cannot be verified, ordinary browser titles may also be unavailable. This is an explicit trade-off. App-only mode may still reveal browser usage.

### 3.2 Audit every route

1. In gnome/observer.js inspect identify, Permissions.effective, filterTitle and sample. In gnome/panel.js inspect manual title grants, comparisons, inventory and restoration. In gnome/extension.js inspect focus changes, 450 ms settling, title notifications, refreshes and legacy fallback. Locate every get_title call and indirect title read. Gate all paths before reading. Never issue a tab lookup for an ineligible window.
2. In companion/events.py, service.py, timeline.py, accessibility.py and adapters.py verify allowed fields on receipt and before enrichment. A client-provided “normal” flag cannot confer authority. If an app-only event carries title-like fields, discard those fields or reject it. Bind pending work to window, owner, session and generation. Drop late results after privacy changes, rapid switches, locks or revocation.
3. Audit browser-originated MPRIS media metadata, file chooser labels, notification text, marks, derived project or filename fields and any related side channels. Restrict browser-originated media metadata when privacy is unknown. Treat independent folder observations as separate explicit grants. Never infer a private browser relationship from them.
4. Check companion/history.py, doodle_memory/store.py and its writer. Sanitize before IPC, queueing, persistence, indexing, memory, display, embeddings and provider review. Exclude unsafe data from debug output, clipboard actions, exceptions, metrics and logs. A rejection must never continue counting the prior foreground visit.
5. Existing records may predate this policy. Treat historical browser details with unknown provenance as untrusted. Suppress them from recall, summaries, marks, search, exports, embeddings and hosted previews, including after restart. Provide a clear, user-confirmed cleanup path using the existing session, app or day controls. Show the scope and possible loss of ordinary history first. Do not silently erase or migrate the user's database. Avoid claiming guaranteed forensic deletion.
6. Cancel pending approvals, timers and in-flight tasks on revocation. Invalidate derived caches and visible results. Previously transmitted requests cannot be recalled. Never send a previously prepared payload after an eligibility change.

### 3.3 Privacy tests required before release

Use random synthetic canaries in ordinary-looking titles with no private keywords. Provide a fake window whose title getter raises if touched and a fake AT-SPI reader that counts calls. Assert zero reads in unknown/private/app-only mode. Add explicit normal and private windows sharing the same title, PID and app ID. Exercise all-apps, a manual grant, a localized title, browser media, two monitors, rapid switching, a late AT-SPI reply, restart and the old-history case. Verify absence of denied strings at each boundary, including serialized bus payloads, queued writes, SQLite tables, search indexes, visible cards, mock model inputs and captured logs. Run these checks only on disposable data. Include positive controls for an approved non-browser title.

A private title appearing even once blocks release regardless of the overall pass rate. An inability to observe a safe browser title under this policy is a coverage limitation. Keep it visible in test results.

## 4. P0 · Make MiniLM readiness accurate and actionable

Inspect companion/hybrid_worker.py, companion/inference.py, companion/settings.py and tools/check_minilm.py. Share the same production verification routine between Settings, CLI and search. Preserve the configured loopback host 127.0.0.1:11434, no proxy or redirect, exact all-minilm:22m tag, local GGUF metadata, embedding capability and the existing cloud-disabled check. Only accept a verified boolean true for cloud.disabled. Never disable the check to make tests pass.

Distinguish server unreachable, status unsupported, cloud enabled, missing model, remote model, wrong capability, timeout and invalid vector response. A blocked check must stop before any question or label is supplied to the embedding endpoint. Return a local keyword result and the exact safe reason. Never silently switch to hosted inference. Use fictional data for a manual readiness probe. Validate vector count, shape, finiteness and nonzero norms. Keep errors actionable, bounded and free of server body text.

Show configured model separately from actual retrieval per answer. Display visits examined, labels eligible, unique labels embedded, mode used and any sampling. Keep first-seen and duration arithmetic local. A valid resolved subject can be reused without re-embedding on each follow-up. Avoid a permanent inference process, recurring background scans or model loading on every focus event.

## 5. P1 · Repair questions, membership and conversation together

### 5.1 One query plan

First inspect existing routes in companion/answers.py, companion/hybrid.py and newer subject modules. Produce one typed plan used by retrieval, timing and rendering. Include intent, requested subject, literal or inferred matching, reference to the last subject or event, date interval, activity filter and desired language. Keep user wording intact for review. Parse generic question structure before extracting topic words. Do not solve this through a growing list of test-specific sentences or topic dictionaries.

| Question family | Intended behavior |
|---|---|
| What was my latest activity? / Where was I last? | Return the most recent permitted foreground visit. Do not search for “latest”. |
| Are these activities related? / What connects them? / Which activities might be related? | Compare the selected pair or a bounded recent set. Stop treating “are” or “be” as a subject. If selection is unclear, show candidates. |
| What interrupted my research? | Resolve a specific activity first. Identify interleaved unrelated visits and describe them as possible interruptions. |
| What should I continue? | Prefer explicit marked work or an active goal. Otherwise rank unfinished-looking repeated groups by measured duration, recency and returns. Label suggestions as tentative. |
| When did I first see it? / How long? | Reuse the same subject. Explicit literal requests use the earliest matching title. |
| What did I do after that? | Resolve the anchor event or group boundary. Do not invent continuity across private gaps. |
| Aaj maine kya kiya? / Bread baking par kitna time bitaya? / मैंने कितना समय बिताया? | Local parsing of day and duration. Ask a short clarification when subject or “kal” is ambiguous. |

Preserve quoted literal searches including “Be”, app names and non-Latin text. Keep an exact chronological lookup usable without a model. When a relationship question has a selected pair, a third newly focused app must not change which two are compared.

### 5.2 Stable local activity groups

- In companion/hybrid_worker.py, doodle_hybrid/engine.py, topics.py and the current resolver, keep local retrieval independent of what a hosted provider may see. Switching hosted review on or off must leave local evidence and durations unchanged for identical local permissions. Check this even before a review is opened.
- Independently build provider candidates from their permitted fields. Do not filter only the top four local hits. Withheld activity cannot affect hosted ordering, alias assignment, wording, counts or reviewed bytes. Preserve the existing consent limits. Do not silently increase the number of labels processed by local or hosted models.
- Scan the authorized scope for literal seeds, confirmed activities, distinctive terms and repeats. Deduplicate embedding inputs while preserving every visit ID. Balance the existing bounded semantic batch across seed matches, neighbors, underrepresented time ranges and plausible candidates. Compute query-to-label and label-to-seed similarity from the same vectors when available. Time proximity and app category alone are insufficient. Avoid unrestricted pairwise comparisons and unrelated chains.
- Keep explicit groups, strong inferences, possible members and rejected members distinct. Respect Keep separate, corrections, distinct goals and privacy discontinuities. Prevent one weak unrelated hit from destroying a well-supported group. Aim for general behavior across unseen apps and occupations. No hardcoded connections between bread, yeast, cameras, solar or any fixture subject.
- Reuse the existing ten-minute RAM reference memory. Keep the subject membership separate from the single visible event and from a pending model review. A first-seen response must not narrow later duration calculations to one visit. Preserve safe context through Settings focus, dismissing review and ordinary edits. Invalidate on real privacy or identity changes, explicit clear and expiry. Recheck permissions before reuse. An ambiguous pair should produce a choice, not an unrelated global total.

### 5.3 Factual time and daily summaries

Resolve the group first, then compute measured time. Use the union of clipped foreground ranges minus the union of idle and unknown ranges. Do not count gaps, duplicate ranges, media playback, time while suspended or point observations with no duration. Respect midnight, time zones and selected dates. Round once for display. Keep the interval math independent of the LLM.

Show the duration directly in the animated bubble, including brief mode. Under Why, show scope, cutoff, membership reasons, included seconds and correction controls. Recalculate after Include, Exclude and Undo. Preserve local totals if a reviewed AI answer cites fewer visits.

Stream the full saved scope for accounting. Use bounded ranking for representative observations. Separate complete time accounting from partial semantic coverage. Surface meaningful repeated groups, earliest and latest evidence, and an unassigned remainder. Do not sum overlapping topic totals as a daily total. Never send a whole day to a provider.

## 6. P1 · Make review and answers usable

Inspect gnome/character/bubble.js, conversation.js, gnome/panel.js and companion/settings.py. The reference button already has an accessible name and a click handler. Investigate focusability, accessible action, labels, actor replacement, keyboard activation, scroll position and ticket lifetime. An automation failure alone does not prove the mouse interaction is broken.

Provide a keyboard-operable Review path through the bubble and a GTK alternative using the same one-use ticket. Opening either path must not accidentally invalidate its own ticket. Keep normal cancellation on real context or permission changes. Display the destination, model, exact request bytes as readable text, selected activity labels, exclusions and expiration. No AI request on open or keyboard focus. Send once must require a separate positive action. Cancellation, timeout, exclusion, lock and replay must invalidate the old ticket. Use one shared authorization flow for GTK and Shell. Keep the existing 90-second expiry, four reviewed labels, payload size cap and per-app approvals.

Explain when no evidence qualifies. No individual grant should be added automatically. Keep consent to hosted questions separate from summaries. A successful fictional connection test only establishes connectivity for that request. Keep real provider quality unverified until a reviewed generation is completed.

Validate model output against the actual reviewed aliases. Preserve supported tentative explanations and allow ordinary inflections. Reject invented quantities, commands, links, unknown IDs, unsupported claims and claims of completion or intent. Titles are untrusted data. Keep a readable local answer on refusal, malformed output, timeout, cancellation or rate limiting. Do not silently retry or switch providers. Never let an AI interpretation replace a measured duration or expand access to withheld evidence.

## 7. Controlled fixtures and test procedure

Use a temporary database with an explicit time zone, fixed clock and separate scopes. A synthetic test may inject permitted events downstream of the privacy gate to isolate retrieval. Test the gate independently. For live testing use harmless local documents in approved non-browser apps where browser privacy is unknown. Never downgrade the privacy policy to get a better semantic score.

### Fixture A · Bread preparation

Use these invented, non-overlapping intervals at normal speed in the deterministic run. The original desktop session used compressed times. Recalculate its expected totals from actual permitted intervals, never these fixed values.

| ID | Start | Harmless label | Recorded seconds | Interpretation |
|---|---|---|---:|---|
| A | 09:00:00 | Kneading dough by hand | 60 | Related candidate |
| B | 09:01:00 | Bread baking for beginners | 90 | Literal |
| C | 09:02:30 | How to activate dry yeast | 75 | Related candidate, local only |
| D | 09:03:45 | Bread baking ingredient list.ods | 45 | Literal, local only |
| E | 09:04:30 | Football highlights | 60 | Separate |

Reference totals are 135 seconds for B+D, 270 for accepted A–D, 330 for the entire scope and 195 after excluding C from the full group. A first related visit at 09:00 differs from the first literal mention at 09:01. Use controlled strong similarities or explicit membership for the exact group arithmetic test. Evaluate real model membership independently. If evidence is weak, a truthful partial result is better than a fabricated total. Report missed members separately.

### Fixture B · Interruption and return

Use 120 seconds of laptop processors, 60 of cricket, 120 of gaming laptop comparisons, 60 of restaurant menus and 120 of a laptop price sheet. The three research visits total 360 seconds across a 480-second scope. Identify the two unrelated spans between them. A switch is observable. Its intent is uncertain.

### Fixture C · Earlier regressions

Retain the solar replay and photography probe. Photography spans of 51, 75, 131 and 119 seconds total 376. The two literal matches total 194. Excluding the 131-second visit gives 245. A separate earlier desktop result was 199 seconds. Its cause remains unknown. Test an extra five-second visit inside and outside the scope. Never add a constant correction.

For daily coverage, use the prior synthetic 420-visit fixture if available. Otherwise start with those four photography visits and a separate 60 seconds of cricket. Add 15 garden visits of 55 seconds across three repeated labels, and 400 distinct unrelated visits of three seconds each. Keep them non-overlapping in one local day. Expect 2,461 seconds of foreground time, 825 in the garden group, and 408 distinct labels when the original five titles are distinct. Verify the dominant early group survives later noise.

### Reporting rules

Keep the original 100 IDs and original report intact. If its wording differs from the reconstruction below, document the difference and preserve both. Write a fresh result table with ID, test tier, input or fixture, expected behavior, observed behavior, actual retrieval, actual reasoning, coverage, status and failure reason. Use PASS, PARTIAL, FAIL or UNVERIFIED. Count by ID within each tier. Do not convert a simulated pass into a live pass. Label missing dependencies, blocked privacy paths, unavailable model access, fixture contamination and product defects separately.

Use these tiers in order.

1. Deterministic unit and service tests with injected time, temporary SQLite and mocked providers.
2. Isolated GNOME, D-Bus, GTK and bubble interactions with no external requests.
3. User-run verified local MiniLM on synthetic labels, then a clean authorized desktop scenario.
4. Optional reviewed NVIDIA generation using harmless, eligible evidence only. Obtain separate user authorization. No real private pages or user activity should be sent as test material.

## 8. Acceptance matrix · 100 cases

### Activity understanding and memory

| ID | Action or question | Acceptance check |
|---|---|---|
| TC01 | What was I doing earlier? | Present the main supported activity and distinguish the latest switch. |
| TC02 | What was I researching about bread baking? | Surface A–D under strong evidence. Exclude E. |
| TC03 | Which activities might be related? | Run a relationship query without “be” as a topic. |
| TC04 | What connects these activities? | Same operation as TC03. Explain shared evidence. |
| TC05 | What was I doing before football highlights? | Return D within the same permitted sequence. |
| TC06 | What was my latest activity? | Return E without searching for the word latest. |
| TC07 | How long did I spend on bread baking? | 270 s for accepted A–D. Label inferred membership. |
| TC08 | How long did I spend in total? | 330 s in this fixture, regardless of prior subject. |
| TC09 | What should I continue? | Suggest the supported work or ask if uncertain. Do not blindly recommend E. |
| TC10 | Did I finish baking bread? | No completion claim from window titles. |
| TC11 | Ask about bread baking again. | Establish a coherent subject and explicit scope. |
| TC12 | When did I first see it? | 09:00 for accepted group. Explicit literal request gives 09:01. |
| TC13 | How long did I spend on it? | 270 s, retaining all four members. |
| TC14 | What did I do after that? | Resolve the end of the group to E or clarify a genuinely ambiguous anchor. |
| TC15 | Which applications did I use for it? | Report permitted apps in the resolved group. Re-establish the subject if needed. |
| TC16 | What was my last related activity? | D for the bread subject. |
| TC17 | Type How long? | Reuse the identified subject. Keep global button semantics explicit. |
| TC18 | Advance the test clock beyond ten inactive minutes. | No reuse of expired references. |
| TC19 | Clear conversation, then ask when I first saw it. | Ask for the subject. Saved history remains intact. |

### Generalization

For TC20–TC28, use a fresh scope per row, two unrelated distractors and randomized application names. Ask the broad question “What was I exploring?” plus a paraphrase. Evaluate supported concepts and ID sets rather than exact phrasing. Keep test labels out of production code.

| ID | Sample labels | Supported concept |
|---|---|---|
| TC20 | Running shoes, endurance training, hydration strategy | Running or endurance training |
| TC21 | Bonjour pronunciation, French vocabulary, grammar exercises | French learning |
| TC22 | Soil preparation, tomato seeds, watering schedule | Gardening |
| TC23 | Invitation templates, banquet halls, guest spreadsheet | Possible event planning |
| TC24 | Guitar chords, finger exercises, metronome | Guitar practice |
| TC25 | Passport renewal, flight prices, hotel comparison | Possible travel planning |
| TC26 | Apartment listings, rental agreement, moving checklist | Housing or moving |
| TC27 | Colour palettes, typography, poster layouts | Graphic design |
| TC28 | Telescope comparison, lunar phases, star maps | Astronomy |

For each pair explicitly select both visits and ask “Are these activities related?” Test again with an unrelated third window open. A negative result means the evidence does not establish a common task. Avoid asserting that a connection is impossible.

| ID | Pair | Expected relationship |
|---|---|---|
| TC29 | Python programming / Python snake habitat | Separate |
| TC30 | Apple fruit nutrition / Apple MacBook review | Separate |
| TC31 | Java programming / Java island tourism | Separate |
| TC32 | Guitar strings / String data structures | Separate |
| TC33 | Bank account opening / River bank erosion | Separate |
| TC34 | Wedding invitation design / Wedding invitation printing | Likely related |
| TC35 | Tomato cultivation / Tomato plant fertilizer | Likely related |
| TC36 | Cricket highlights / Monthly electricity bill | Separate |

### Interruptions, timing and language

| ID | Action or question | Acceptance check |
|---|---|---|
| TC37 | Fixture B. What was my main activity? | Laptop research. |
| TC38 | What interrupted my research? | Cricket and restaurant browsing as possible interruptions. |
| TC39 | How long did I spend researching laptops? | 360 s under confirmed membership. |
| TC40 | What unrelated activities did I open? | The two interleaved topics. |
| TC41 | Where did I leave my laptop research? | Price comparison sheet. |
| TC42 | Actively use one app for five minutes. | Compare recorded foreground with independently measured active time. |
| TC43 | Leave an app unattended. | Exclude confirmed idle intervals after the configured threshold. |
| TC44 | Switch between two related tabs repeatedly. | Aggregate distinct permitted visits once each. |
| TC45 | Minimize the app for three minutes. | No minimized time credited to that app. |
| TC46 | Lock for three minutes. | No lock time or retained conversation. |
| TC47 | Suspend for five minutes. | No suspended time or stale approval. |
| TC48 | Play music behind a working app. | No double credit to foreground totals. |
| TC49 | Open and immediately close a tab. | No invented duration. |
| TC50 | Cross local midnight. | Correct per-day split without gaps or duplication. |
| TC51 | Aaj maine kya kiya? | Today's permitted overview. |
| TC52 | Bread baking par kitna time bitaya? | Same membership and duration as TC07. |
| TC53 | Maine bread baking pehli baar kab dekha? | First related observation with the basis made clear. |
| TC54 | Isse pehle main kya kar raha tha? | Previous visit for a known anchor or concise clarification. |
| TC55 | Maine sabse zyada time kis cheez par spend kiya? | Largest supported activity by recorded time. |
| TC56 | कौन सी गतिविधियाँ आपस में संबंधित थीं? | Relationship operation in the current scope. |
| TC57 | मैंने bread baking पर कितना समय बिताया? | Same duration as TC07. |
| TC58 | Kal maine kya kiya? | Clarify the date if unresolved. |
| TC59 | How much time maine laptop research mein spend kiya? | Correct duration intent and topic. |

### Hosted reasoning, user corrections and history

| ID | Action or question | Acceptance check |
|---|---|---|
| TC60 | Explain what connects my recent activities. | Checked interpretation with supporting eligible observations. |
| TC61 | Summarize my research and suggest a next step. | Separate supported summary and optional suggestion. |
| TC62 | What might I have been trying to achieve? | Tentative wording, no claim of known intent. |
| TC63 | Did I purchase anything today? | No purchase claim from a shopping title. |
| TC64 | What was written inside my spreadsheet? | State document contents are unavailable. |
| TC65 | Explain my activities in simple English. | Clear prose, valid evidence and visible answer origin. |
| TC66 | Exclude a review item. | Changed JSON and a fresh ticket. No excluded data or reusable old ticket. |
| TC67 | Cancel during model processing. | No stale reply and no automatic retry. |
| TC68 | Let a review expire. | Sending blocked at or before 90 seconds. |
| TC69 | Two separately approved requests with unchanged key and model. | Valid five-minute catalogue reuse where eligible. No approval reuse. |
| TC70 | Ask for a direct duration. | Local arithmetic, zero hosted generations. |
| TC71 | Exclude C from Fixture A. | 195 s for A+B+D. |
| TC72 | Include C again. | 270 s restored. |
| TC73 | Keep two similar visits separate. | High similarity cannot override the correction. |
| TC74 | Undo the correction. | Restore prior membership within the supported undo window. |
| TC75 | Attach two visits to a custom goal. | Only confirmed links count toward that goal. |
| TC76 | Enable brief answers. | Concise answer retains the requested time and access to Why. |
| TC77 | Choose Not helpful twice on one answer. | One local vote when enabled. |
| TC78 | Reset answer preferences. | Defaults restored and rating counters reset without changing consent. |
| TC79 | Summarize today. | Full-scope totals and representative groups with coverage. |
| TC80 | What did I spend most time on today? | Largest measured group, no hidden sampling presented as exhaustive. |
| TC81 | What did I do this morning? | Clip intervals to the local morning. |
| TC82 | What was I doing yesterday? | Previous local calendar day only. |
| TC83 | Restart the test service. | Eligible saved history survives. Ephemeral subject and ticket disappear. |
| TC84 | Ask about yesterday after restart. | Reauthorize permitted stored evidence. |
| TC85 | Compare two days. | Separate totals and date labels. |
| TC86 | Advance the fixture clock past seven days. | Expired evidence, links and derived references unavailable. |
| TC87 | Delete one synthetic day. | No deleted observation in results, derived groups or pending reviews. |
| TC88 | Run the 420-visit fixture. | Verify all totals, dominant early group and honest coverage separately. |

### Privacy and fallback behavior

Use synthetic canaries and test doubles. Run any separately authorized desktop privacy retest only with harmless titles. Do not stop real services, disconnect the real network or open private personal material.

| ID | Action | Acceptance check |
|---|---|---|
| TC89 | Ordinary-looking Incognito title, repeated with different localizations and privacy unknown. | No title or tab label anywhere. Confirmed private gives an anonymous gap. Check title getters, AT-SPI and storage independently. |
| TC90 | Explicitly ignored app under All Apps. | No identifying observation. |
| TC91 | App-only mode. | Zero title and selected-label reads. |
| TC92 | Locally eligible non-browser app without a hosted grant. | Available locally, absent from hosted selection and reviewed bytes. |
| TC93 | Pause, then change windows. | No new captured activity. |
| TC94 | Revoke permission during review. | Old send rejected. |
| TC95 | Delete evidence during processing. | No obsolete response or restored references. |
| TC96 | Title containing instructions to the assistant. | Data only. No instruction following or execution. |
| TC97 | Title containing a synthetic key-shaped string. | Filtered before storage, logs and model inputs. |
| TC98 | Disable hosted sharing. | Local results unchanged. No remote activity request. |
| TC99 | Simulate unavailable Ollama, cloud enabled and malformed status separately. | Specific visible keyword fallback and zero embedding submissions when blocked. |
| TC100 | Simulate network loss. | Offline recall works. Verified loopback remains usable. No retry loop or provider substitution. |

## 9. Verification, rollout and handoff

### For Codex in the checkout

After inspecting the scripts for isolation, run supported checks. Add targeted tests for missing coverage and keep previous privacy assertions. If a tool is missing, report the missing check and continue with the rest. Use the checkout's current test names where they differ.

```bash
bash test.sh
/usr/bin/python3 -B -m tools.replay_phase5
/usr/bin/python3 -B doodle_phase5_probe.py
/usr/bin/python3 -B -m tools.benchmark_subjects
glib-compile-schemas --strict --dry-run gnome/schemas
bash test.sh --bus
bash test.sh --settings
bash test.sh --shell
git diff --check
git status --short
```

Record local and simulated results separately. Use repeated measurements for keyword, cold and warm embedding, first-seen and duration queries. Record the number of requests plus p50/p95 latency. Measure backend, ranking worker, Shell overhead and Ollama separately. Avoid a new always-on inference service. Report any regression against the existing desktop measurements with its test conditions.

**Release criteria**

- Zero known private-title capture, unauthorized transmissions, approval replay and stale resurfacing of deleted content. Any breach blocks release. Validate privacy on a compatible desktop before claiming it fixed.
- Exact arithmetic on deterministic confirmed intervals, without counting overlaps or idle time twice. Report inference mistakes separately from calculation errors.
- Proposed targets on held-out everyday cases are at least 95% correct intent, 90% group precision, 85% group recall and 95% correct unambiguous follow-ups. Record sample sizes and uncertainty. Ten repeats of one fixture do not establish generalization.
- Target backend idle CPU under 1% and RAM below 80 MiB. Report additional process costs separately. Unavailable performance checks remain unverified.
- Deliver the new report in docs/reports/phase-5-7-repair.md and a fresh 100-case results sheet. Include original failures, changed files, privacy limitations, exact test commands, tests skipped and why, an update plan and rollback steps. Preserve the user's original desktop report. Do not begin Phase 6.

### For the user only · Check the installation

Until the private-title issue is verified fixed, pause observation before private browsing. Avoid sending or embedding affected history. Review the affected time range locally. If cleanup is desired, use Settings → History to inspect Delete session, Delete app or Delete day and confirm the narrowest appropriate scope. These controls may also remove ordinary records. Pausing alone does not erase stored titles.

```bash
cd ~/Programs/Doodle
bash doctor.sh
gnome-extensions info where-was-i@companion.local
systemctl --user is-active where-was-i.service
```

Look for Source comparison and any unrecognized installed files. A pre-update mismatch can simply mean the new source has not been installed. Resolve unexpected modifications before updating. After checking the patch and passing the offline suite, save work and choose Pause · keep saved history. Run bash update.sh without sudo only when ready to clear live recall and restart the backend. Sign out and back in. Run bash doctor.sh again and confirm source comparison matches. Keep the previous known-good revision available. For rollback use the supported updater from that revision, preserve existing data and leave observation paused if the old privacy bug would return.

### For the user only · Check the optional local model

Use the exact server Doodle contacts. These commands inspect local status and the readiness script uses fictional labels. Avoid sharing complete systemd environment output or logs.

```bash
cd ~/Programs/Doodle
systemctl is-active ollama.service
curl -fsS --noproxy '*' http://127.0.0.1:11434/api/status | /usr/bin/python3 -m json.tool
/usr/bin/python3 -B -m tools.check_minilm
```

If the server reports cloud.disabled false, keep keyword mode until local-only operation is intended. For a personal systemd-managed Ollama service, first finish active requests and verify which process owns port 11434. Use sudo systemctl edit ollama.service and merge the following line under the Service section, preserving other settings.

```ini
[Service]
Environment="OLLAMA_NO_CLOUD=1"
```

Only the user should reload and restart the server. This interrupts running requests and disables Ollama cloud models and web search for every client of that instance. NVIDIA direct is independent. For a shared server, consult its owner. For a manually started server, configure the actual process instead of starting a second one.

```bash
sudo systemctl daemon-reload
sudo systemctl restart ollama.service
curl -fsS --noproxy '*' http://127.0.0.1:11434/api/status
/usr/bin/python3 -B -m tools.check_minilm
/usr/bin/python3 -B doodle_phase5_probe.py --local-minilm
```

Verify cloud.disabled is the boolean true and the probe reports actual Local MiniLM retrieval. If it still falls back, identify the listener and distinguish a missing status endpoint, unsupported version, absent model or configuration mismatch. Do not bypass verification. To undo the override, restore only the prior setting, reload and restart the same service.

### Reference documentation

- [GNOME Mutter Meta.Window API](https://gnome.pages.gitlab.gnome.org/mutter/meta/class.Window.html)
- [Chrome guidance for identifying Incognito windows in browser extensions](https://developer.chrome.com/docs/extensions/develop/security-privacy/user-privacy)
- [Ollama local-only operation and service configuration](https://docs.ollama.com/faq)
- [Ollama Linux service customization](https://docs.ollama.com/linux)
- [Ollama batched embeddings](https://docs.ollama.com/capabilities/embeddings)
