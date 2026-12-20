# Doodle · Phase 5 activity intelligence repair

## Instruction to Codex

Implement and test the repairs below in the existing Doodle repository. Stay in Phase 5. Start with a failing regression, make the smallest coherent changes to the existing service, then rerun the whole suite. Deliver working changes, a short before-and-after report and any remaining limitations. Preserve unrelated edits. Inspect the current branch, local instructions, git status and runtime packaging first. This brief uses version 14 as the reference. If the checkout has moved, trace the equivalent functions before editing.

Doodle is one GNOME Wayland desktop companion. Its animated GJS bubble talks to a Python service via D-Bus. It helps a general user recall and understand authorized observations. It never controls their applications. Preserve the existing UUID, permissions, seven-day retention, app-only mode, user corrections, manual goals, low idle cost, verified local Ollama and optional reviewed hosted reasoning. No browser extensions, screenshots, file contents, automatic hosted requests, new daemon, background LLM, vector database or extra model by default.

Work on the source and fictional test data. Do not touch the installed copy, normal desktop bus, real history, settings, keyring, Ollama configuration or external providers. Do not install, enable, restart or send anything. The optional real loopback diagnostic is for an explicitly chosen local test only. Never weaken consent to improve an accuracy score.

## User outcome

After several related activities across different applications the user should be able to ask “What was I researching about photography?”, “When did I first see it?” and “How long did I spend on it?” without repeating the subject. A direct time question in English or Hinglish should refer to the same set of visits as the conversation, within the same scope and evidence snapshot. The answer must separate a measured interval from the inference that it belonged to a subject.

A good answer for the controlled fixture is “I found four visits that look related to photography. Together they account for 6 min 16 s of recorded foreground time. Two titles explicitly mention photography and account for 3 min 14 s.” Let the user inspect the four visits, exclude a wrong one and see the recalculation. If the relationship is weak, show direct evidence separately and ask whether to include specific candidates. Never claim the user watched a video, read a page, finished a task or paid attention for the entire interval.

## Start with the supplied offline probe

From the Doodle project root on a Linux machine with the existing test dependencies, run the following. The companion file can stay in Downloads. If unavailable, recreate the fixture below using the existing Replay harness.

```bash
git status --short
cat gnome/metadata.json
bash test.sh
/usr/bin/python3 -B -m tools.replay_phase5
/usr/bin/python3 -B ~/Downloads/doodle_phase5_probe.py
/usr/bin/python3 -B ~/Downloads/doodle_phase5_probe.py --json > /tmp/doodle-phase5-before.json
```

The probe is diagnostic. Its exit status alone does not mean the product passed. The default run uses a temporary SQLite database and invented titles, controls the clock, simulates a strong embedding match for four visits, mocks transport and never approves a chat. The harness calls the actual Doodle controller, writer, ranking and rendering logic inline. It does not verify GTK, Shell, an actual MiniLM model or NVIDIA. Port the important cases into normal repository tests, with assertions on membership, scope, numerical results and privacy. Avoid depending on English display text alone.

### Controlled reconstruction

These are invented local times and application IDs. Seconds come from the supplied report. A through D are the intended group. E is unrelated. Only browser titles are eligible for hosted review in these rows. The other two application names are stand-ins for locally permitted apps without individual cloud grants.

| ID | Local start | App | Title | Foreground seconds | Hosted eligible |
|---|---|---|---|---:|---|
| A | 09:00:00 | browser | Best mirrorless cameras for beginners | 51 | yes |
| B | 09:02:00 | browser | Photography exposure tutorial | 75 | yes |
| C | 09:04:00 | viewer | Camera lens comparison | 131 | no |
| D | 09:06:11 | sheets | Photography equipment budget.rtf | 119 | no |
| E | 09:08:10 | browser | Cricket highlights | 60 | yes |

- Whole scope is 436 seconds. The intended topic covers 376 seconds. The two literal title matches B and D cover 194 seconds. The two inferred candidates add 182 seconds. Unrecorded gaps do not count.
- The live report said 199 seconds. This is 5 seconds above B + D. The difference from 376 is 177 seconds. The probe reproduces 194, not 199. Investigate scope, extra visits, rounding, clipping, timing of the snapshot and selected labels. Do not add a five-second adjustment or blame idle without interval evidence. Never open personal history on the basis of this brief.
- On the synthetic day the script adds 15 garden visits of 55 seconds spanning three distinct labels and 400 unrelated visits of 3 seconds each. The total is 420 visits, 408 distinct titles, 2,461 foreground seconds and 825 seconds in the garden activity. These are controlled benchmark numbers. Only the visit count was taken from the live daily test.

### Reproduced version 14 failures

1. In `companion/answers.py`, `keywords("Which activities might be related?")` leaves `be`. `broad()` returns false. “What connects these activities?” leaves no terms and takes the broad route.
2. In `companion/hybrid.py`, `scoped()` hands duration and first-seen directly to `answers.select()`. Named duration uses term overlap and bypasses the semantic grouping path. Both English and Hinglish return 194 seconds in the probe.
3. In `companion/hybrid_worker.py:rank`, a nonempty, distinct provider projection is embedded first. The local branch runs with semantic processing off and reuses the provider subset’s scores. With review off the probe embedded all five labels. With review enabled only A, B and E were embedded. C disappeared from local results. This can happen even before any remote request. Broadening sharing permissions is the wrong fix.
4. In `doodle_hybrid/engine.py:Engine.retrieve`, scores produce a ranked list. In `doodle_hybrid/topics.py:shared`, `companion/answers.py:compose` and `companion/hybrid.py:Hybrid.remember`, a common lexical term, phrase, or existing assignment carries too much weight. Even with all four intended visits in the search result, the simulated answer asks which one the user means. Both follow-ups then fail. The current first-match shortcut can also pick the first literal mention instead of the earliest member of a resolved group.
5. The overview path samples representatives after a bounded shortlist. In the synthetic day it reported 12 of 100 distinct labels, although the whole scope held 408 distinct labels. A sampled card cannot establish day-wide topic duration. Check `doodle_memory/store.py:hybrid_rows`, `companion/answers.py:Shortlist`, `companion/hybrid.py:scoped` and the overview branch of `Engine.retrieve`.

## Implementation order

### 1. Parse the intent once

Produce a small typed query plan with intent, named subject, quoted literal, referent, date and time bounds, selected activity and requested scope. Use the same plan for routing, grouping, chronology and rendering. Keep the original question intact for request review. Preserve quoted words and app names, including meaningful words that sometimes serve as grammar. Handle English and common Hinglish forms locally. Keep the existing clarification for ambiguous “kal”.

Route “Which activities might be related?”, “What connects these activities?” and “What goes together?” to the same relationship operation. Do not send empty subjects or auxiliary verbs to keyword search. Differentiate “When did I first see it?” about a resolved subject from “When did a title first contain ‘photography’?” about a literal. Keep exact-title predecessor lookup, direct visit lookup, goal totals and whole-scope totals fast and model-free. Keep the dedicated How long button's existing scope semantics and label it clearly.

### 2. Separate local evidence from the provider review

Build the authorized local view first. Decide who may see each field before ranking. Keep distinct event IDs and time intervals even when deduplicating normalized strings for embedding. Model-ineligible observations cannot enter either model. Recheck saved permission, current mode and current access at each use. Respect exclusions, title redaction, explicit app-only access and private gaps.

Make the local candidate list, embeddings, group and time invariant to enabling hosted review, choosing a provider, or changing only a hosted grant. Compute a fresh provider selection entirely from individually permitted fields for that provider. A withheld event must not affect the provider's payload, label ranking, aliases, group hints or candidate selection. Do not simply filter the four local results. Do not send local-only summaries, counts, timing, embeddings, identifiers, hidden notes or conversation history. Preserve the exact-byte preview, independent summary consent, four-label maximum, single-use approval, exclusion, expiry, cancellation, credentials and budget checks.

Keep the existing default disclosure limit of 12 distinct labels per local embedding question. A practical initial design is one provider-independent local MiniLM batch and a deterministic independent provider shortlist computed only over authorized provider titles. If the provider shortlist needs its own semantic pass, preserve the consent budget and make any additional processing an explicit option. Do not let the presence of withheld rows influence the provider ranking mode. Keep the provider's separate preview visibly distinct from local evidence. Compare preview bytes before and after inserting 130 local-only distractors. Preserve the protection in `test_withheld_flood_does_not_change_hosted_bytes_or_miniLM`. If restructuring that test, explicitly distinguish provider-only ranking inputs from permitted loopback-only inputs and document any changed assertion. Do not delete leak checks.

### 3. Resolve one subject across applications

Use a shared local resolver for topical search, related activities, first seen, duration and summary. Keep an internal result with scope and revision, seed references, accepted IDs, tentative IDs, excluded IDs, earliest literal and earliest group member, reasons per member, ambiguity and coverage. Keep representative cards and provider aliases separate from group membership. Derive ephemeral display names from approved labels or user-confirmed goals. Do not persist speculative memberships.

1. Honor user-selected goals and corrections first. Distinct confirmed goals and explicit Keep separate are hard boundaries for automatic grouping. Never join a private gap merely because adjacent titles look similar. Distinguish separate sessions on the same topic from continuous work.
2. Scan all permitted records for exact terms, repeated distinctive phrases and confirmed membership. For broad questions use meaningful recent or substantial activity groups. Construct a bounded semantic batch with literal seeds, relevant neighboring labels on both sides, diverse time segments and underrepresented candidates. A low-cost secondary lexical pass can find other visits sharing distinctive terms with strong seeds. Temporal proximity alone cannot prove membership.
3. With verified local MiniLM enabled, compare the subject to each candidate and use candidate-to-seed or candidate-to-centroid similarity from the same vectors. Retain compact match reasons. Avoid unbounded all-pairs comparisons, transitive drift and assigning every nearest neighbor. Evaluate score thresholds and margins on held-out positive and confusing negative examples. Keep ambiguous items separate. Do not turn a raw similarity into a probability.
4. Distinguish confirmed, strongly supported, possible and rejected members. A user-named topic with one coherent group should resolve even without a common word across all titles. Two conflicting groups should yield a targeted choice. A strong camera-related result plus a cricket distraction should not force the entire answer into clarification.
5. Use the same rules for arbitrary apps, languages and professions. No topic dictionaries, app-specific relevance weights, special handling of cameras, photography, solar, cricket, or the synthetic garden labels. Keep fake vectors and expected IDs exclusively in tests.

Never infer that opening a YouTube search means playing a video. Retain the existing distinction between playback signals, app focus and user attention.

### 4. Calculate time from one resolved set

Resolve relevant event IDs before computing topic duration. For saved scope, reuse the existing streaming interval calculation with membership filtering of foreground rows. Keep idle and unknown intervals available for subtraction. Clip intervals to the requested local bounds. Use half-open spans, union overlaps, subtract the union of blocked spans, and round only for display. Retain existing local-day, timezone and midnight tests. For live scope use the existing measured counters and a stable cutoff. Never count time since the last title, gaps, shutdown, or duplicate media signals. A point observation has unknown duration.

For direct named questions first reuse a valid subject or confirmed group. If missing, resolve locally when semantic retrieval is already authorized. Do not call a chat model to calculate time. Continue providing a model-free exact path. When no verified MiniLM or sufficient support exists, show direct measured time and flag limited coverage. Give uncertain candidates a separate subtotal or an Include/Exclude choice. After confirmation, recompute from raw eligible intervals. Never sum overlapping subtotals blindly.

Add an on-demand local Why view with scope, recorded cutoff, evidence, match reasons, included seconds per visit, excluded time, overlap adjustment and total. Keep these details out of persistent logs and provider requests. This view must let a user reconcile the reported five-second difference without exporting sensitive activity.

### 5. Preserve the conversational subject

Store the last resolved subject separately from visible hits, the highlighted event and the chat approval. Keep opaque references and minimal metadata in RAM. Revalidate against the owner, session, permissions, revisions, date scope and seven-day cutoff. Preserve the ten-minute inactivity limit. Reset on lock, suspend, pause, service loss, permission loss, forgotten sources or explicit clear. Recompute or invalidate after corrections. Ordinary Settings focus changes must cancel stale approvals while keeping the permitted subject.

A first-seen reply may display one visit while the next duration reply still refers to all accepted visits. A cancelled, rejected or expired hosted review must not overwrite the valid local subject. An explicit switch replaces it. When a subject is ambiguous, offer two concise choices drawn from current permitted observations. If the subject exceeds the reference budget, rerun the authorized membership scan or explicitly report partial coverage. Never claim an exact total from a truncated set.

For the probe use 09:00 with an inferred-group qualification for the first related visit and 09:02 for the first literal title. Preserve the existing solar test that excludes a weak earlier partial match. Require positive membership evidence for an earlier related visit.

### 6. Summarize a day before selecting display examples

Use the existing SQLite writer to stream the complete authorized range. Compute exact visit counts and foreground union separately from topic inference. Aggregate by confirmed goals and normalized labels, then form conservative topic groups. Keep separate tasks and uncertain minutes visible. Use bounded accumulators or a second authorized pass for selected group IDs. Avoid copying the whole day into the GLib service or the chat worker. Do not perform Ollama I/O inside a SQLite transaction or on the Shell thread.

Rank summaries using measured time, repeated visits, confirmed work and diversity. Show the most meaningful groups with representative examples and an Other/unassigned remainder. A long important session early in the day must compete with many short recent switches. A main card may show only four examples. Its total must use the full permitted scope. If groups overlap, choose one primary attribution per interval for the daily breakdown or clearly label non-additive totals.

Report separate counts for permitted foreground visits, distinct eligible labels across the scope, shortlisted labels, labels actually embedded, group members, visible examples and reviewed records. Use honest lower bounds or explicitly labeled estimates when exact uniqueness is expensive. A local day-wide account must survive a provider failure or a narrower provider response. Show an approved AI interpretation as a separate layer citing only reviewed labels.

### 7. Preserve usability and lightweight operation

Keep the animated character, keyboard navigation, visual style, reduced motion and no-focus-stealing behavior. Under Why, show which activities are included and the alternatives. Inspect `gnome/character/bubble.js`, `conversation.js`, `gnome/panel.js` and `companion/settings.py` for Review and Send once. The current button already has an accessible name and a clicked handler. Verify its role, focus order, actions, Enter/Space activation, dialog lifetime and stale-ticket rejection on a real GNOME session when authorized. A missing automation action alone does not establish a broken mouse button. No auto-click, automatic approval or extended consent. Keep 90-second expiry.

Separate local facts from model wording. Retain validated paraphrases with real supporting aliases. Do not use high semantic similarity to authorize invented details, cross-group claims, commands or unverifiable actions. Treat labels as untrusted. Time and first-seen claims come only from local calculations. Provide specific safe failure reasons.

Use standard-library structures and existing workers. Avoid new always-running processes and persistent vectors. No inference on focus changes. Keep timeouts, response size limits, cancellation checks, local-only verification and keyword fallback. Reuse vectors within one request and release them afterward. Report separate service, worker and Ollama costs. If adding runtime modules, update `manage.py` packaging and migration tests. Do not change database schema without an actual need.

## Required acceptance tests

| ID | Case | Expected |
|---|---|---|
| P01 | Both relationship phrasings, plus a paraphrase | Same semantic operation. No stray be. A quoted title containing Be remains searchable. |
| P02 | Strong simulated evidence for A–D, low for E | Four related visits, cricket excluded. One coherent subject. Preserve exact-only behavior when explicitly requested. |
| P03 | Ask topic, dismiss review, focus Settings, ask first, then how long | First group member A and full 376 seconds. Earliest literal B. No repeated model call for a valid same-scope follow-up. |
| P04 | Direct English and Hinglish duration in fresh independent sessions | Same member IDs and seconds under equivalent evidence. 194 seconds for literal-only and 376 for the strongly supported or confirmed group. Whole scope 436. |
| P05 | Exclude C then undo | 245 seconds then 376. If C is marked separate, even a very high score cannot silently add it back. |
| P06 | Add a separate five-second literal visit inside scope, then move it outside | Direct title total becomes 199 then 194. This demonstrates a hypothesis only. Never alter real observations. |
| P07 | Duplicate or overlapping spans, idle and unknown overlap, zero-duration points, timezone and midnight changes | Compare against a simple independent interval-union reference. No double counting. |
| P08 | Before cricket highlights | D is the predecessor. Never cross a private gap to invent one. |
| P09 | Hosted review off/on, local-only title flood and renamed apps | Same local results with unchanged local permissions. No C/D in review. Identical reviewed bytes after local-only additions, no unapproved outbound request. |
| P10 | Synthetic 420-visit day | 420 visits, 2,461 s foreground, garden 825 s when grouped, 408 distinct labels. Disclose semantic coverage. No inference that all labels were embedded. |
| P11 | Two conflicting confirmed topics with similar titles, e.g. garden poster and concert poster | Ask which topic. A correction fixes the chosen group. A short follow-up never returns the global total by accident. |
| P12 | Verified local model unavailable, cloud mode enabled, timeout or bad vectors | Visible, safe fallback. No hosted substitution, repeated automatic attempts or fabricated total. |
| P13 | Lock, deletion, revoke, restart, expired approval, late worker reply and manual clear | No old references, stale cards, leaked content or reusable tickets. Preserve previous privacy tests. |
| P14 | Generalization | Evaluate at least three unseen everyday domains, two look-alike distractors each, paraphrases, unrelated adjacent windows and renamed apps. Include one dataset where close concepts belong to different user goals. |
| P15 | Real model evaluation | Separate deterministic mock results from optional, consented loopback results. Record group precision/recall, missed seconds, wrong seconds included, first-seen accuracy, clarification behavior and latency. Report unavailable tests honestly. |

## Verification and handoff

Run the offline tests from the root and compare against the baseline. Run supported isolated integration suites separately. Never connect to the normal desktop session for automated tests.

```bash
bash test.sh
/usr/bin/python3 -B -m unittest tests.test_ai_replay tests.test_live_regressions tests.test_phase5_quality -v
/usr/bin/python3 -B -m tools.replay_phase5
/usr/bin/python3 -B -m tools.benchmark_answers
/usr/bin/python3 -B -m tools.benchmark_replay
/usr/bin/python3 -B ~/Downloads/doodle_phase5_probe.py --json > /tmp/doodle-phase5-after.json
diff -u /tmp/doodle-phase5-before.json /tmp/doodle-phase5-after.json
bash test.sh --bus
bash test.sh --settings
bash test.sh --shell
git diff --check
git status --short
```

A diff is expected when behavior improves. If a test cannot run, record why. Return a concise change list, tests added, exact before/after membership and timing results, resource measurements with scope, privacy checks, known mistakes, and manual installation and rollback instructions. Leave installation to the user. Do not claim perfect accuracy or live verification from mocks.

## Optional local model validation by the user

Run only with a trusted, cloud-disabled local Ollama instance. The optional mode also replays fictional questions through the existing loopback embedding code. It does not use NVIDIA or real activity. If the probe falls back to keywords, record that as a failed local-model check. Compare the actual chosen IDs with the controlled high-similarity mock.

```bash
/usr/bin/python3 -B -m tools.check_minilm
/usr/bin/python3 -B ~/Downloads/doodle_phase5_probe.py --local-minilm
```

Reference for bounded array inputs and cosine similarity: [Ollama embeddings](https://docs.ollama.com/capabilities/embeddings). The sample counts, durations and proposed behaviors in this brief are Doodle-specific.
