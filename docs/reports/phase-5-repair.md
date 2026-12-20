# Phase 5 activity intelligence repair

Tested on 20 December 2026 against the existing version 14 checkout. The Downloads paths were unavailable in this workspace. I used the supplied `Doodle-Phase-5-Repair-Context.md` and `doodle_phase5_probe.py` in the repository root. Both were left unchanged. All examples are fictional. I used temporary history, private buses and mock transports. The installed copy, normal session, real activity, credentials, Ollama and hosted services were left alone.

## Before and after

The baseline passed 273 Python tests. Running the supplied probe still reproduced the reported problems. The first run of the new 15-case suite had one assertion failure, 13 errors including missing result fields, and one pass for the predecessor. I added further tests for overlapping exclusions, scope, conflicts and grouping before fixing those cases.

| Observation | Before | After |
|---|---|---|
| Which activities might be related? | Searched for “be” and found nothing | Same broad relationship operation as “What connects these activities?” and “What goes together?” |
| Topic search with strong mock evidence, review off | A B C D visible, “I found several possibilities. Which did you mean?” | A B C D accepted, E absent. “4 potentially related visits · 6 min 16 s of recorded foreground time. Direct matches (2) · 3 min 14 s.” |
| Same search, review enabled | Embedded A B E, displayed A B D, previewed A B | Embedded all five locally, displayed A B C D, previewed B only |
| First related visit after dismissal and focus change | “Which observation did you mean? Name a title or activity.” | 09:00 A, qualified as an inferred group |
| First literal title | Keyword result B at 09:02 | Quoted literal B at 09:02 |
| Duration follow-up | Clarification, no measurement | 376 s, with no further embedding |
| Fresh English and Hinglish topic duration | B D, 194 s each | A B C D, 376 s each with strong support. B D, 194 s for a quoted title filter or keyword fallback |
| Exclude C, then include it again | No local group adjustment | 245 s then 376 s. Keep separate prevents automatic re-entry |
| Before cricket highlights | D at 09:06 | D at 09:06. No crossing a segment boundary |
| Whole scope | 436 s | 436 s |
| Synthetic daily summary | 420 visits, examples only, reported 12 of 100 labels | 420 visits, 408 distinct eligible labels, 100 shortlisted, 12 embedded, 2,461 s total. The leading group has 15 visits and 825 s. Other has 1,311 s after the four displayed groups |

A is the beginner camera guide (51 s), B the exposure tutorial (75 s), C the lens comparison (131 s), D the equipment budget (119 s) and E the unrelated highlights (60 s). Only A, B and E qualify for hosted review. The provider keyword search selects B for this question. No local-only item is sent to improve that result.

**The original 199 seconds remain unexplained.** B and D total 194 s. A and C add 182 s. The difference between 199 and 376 is 177 s. P06 adds a separate five-second visit inside the selected date to reach 199, then moves it outside the date in a rebuilt fixture to restore 194. The underlying integer spans need no rounding correction. This proves one possible explanation only. Inspect the selected date, time filter, cutoff, selected labels, recorded seconds, overlap and idle deductions under Why on the original system. No user history was used to infer a cause.

## What changed

| Files changed for this repair | Purpose |
|---|---|
| `companion/answers.py` | Typed plan for local grammar, quoted words, intent, bounds and referents. A bounded shortlist keeps matches, neighboring observations, recent visits and time samples. |
| `companion/intelligence.py` (new) | Ephemeral subject, corrections, per-visit reasons, union arithmetic, direct subtotal and complete day sweep. |
| `companion/hybrid.py` | Policy projection, separate selections, subject references, timing, scope checks, review lifetime, local recalculation and bubble output. |
| `companion/hybrid_worker.py`, `doodle_hybrid/engine.py` | One provider-independent local batch. Compute query and seed similarity from the same vectors. Rank the provider projection separately with keywords. |
| `gnome/character/conversation.js`, `gnome/panel.js`, `companion/settings.py` | Revision-bound local Include and Exclude controls in Why, separate Review controls and clearer How long in scope? label. |
| `manage.py`, `tests/test_management.py` | Package the new module, accept the old 55-file manifest and test the 56-file payload and v14 migration. UUID, metadata version and database schema are unchanged. |
| `tests/test_subjects.py` (new), `tests/test_ai_replay.py`, `tests/character.mjs`, `tests/shell_smoke.js` | Acceptance cases, additional regressions, privacy assertions, stale controls and headless Shell interaction. |
| `tools/benchmark_subjects.py` (new), `README.md`, `docs/architecture.md`, this report | Repeatable evaluation, user instructions and design notes. |

Existing unrelated checkout edits were preserved. The original flood test had required identical local embedding bytes even when 130 additional titles were authorized for local retrieval. Its revised assertion compares the **entire independent provider ranking input and exact preview** before and after insertion. It separately verifies that only the loopback batch expands, stays within 12 labels and uses the expected eight mocked loopback calls for two questions. Existing leak checks, citation validation, privacy resets, approval tests and solar regressions remain in the suite.

## How it works and where it can be wrong

- The verified local path uses one batch of up to 12 distinct eligible labels and the topic or question. Each visit keeps its own ID and measured interval. The resolver checks manual membership, Keep separate, session boundaries and independent direct matches. Automatic expansions need both question similarity and agreement with a seed centroid or strongest anchor. The provisional cutoffs are 0.75 with seeds, 0.82 without seeds, and 0.72 for agreement. Candidates from 0.50 can be offered for inspection. Strong conflicting alternatives within 0.06 of the leading score prompt a choice. These are heuristic cosine comparisons. They have no probability interpretation or real-model calibration.
- Some titles have little semantic information. Weak, unrelated or cross-session evidence can be missed. Generic repeated titles can still be misleading. Legacy keyword searches can show partial matches when a shared topic is uncertain. An earlier weak partial match cannot replace the first full match. The solar chain retains 32 seconds. No activity domain or application gets a fixed priority.
- Saved measurements clip half-open intervals, count overlapping foreground seconds once and remove the union of idle and unknown time. Exclusion reports the net seconds removed, which can be less than a visit's recorded length. Live questions use measured counters. A point supplies no duration. Foreground time does not establish attention, playback, completion or continuous activity.
- A first-seen card can show one item while retaining all group references. The ten-minute RAM record keeps references, match metadata, measured lengths, a subject fingerprint and scope. Policy and retention are rechecked. The review has its own single-use ticket and 90-second limit. Local edits invalidate it. A correction in Why is temporary. Use Activities for lasting goal assignments or separation.
- Search retains up to 100 candidate visits. Topic results from incomplete coverage are qualified and can miss seconds. Narrow the range for inspection. Over 2,048 disjoint timing gaps trigger a request for a shorter scope. The day sweep counts every eligible interval, including overflow. It keeps up to 2,048 label aggregates and reports lower bounds when capped. Daily inference uses confirmed goals, normalized labels and repeated multiword prefixes. The active interval ending latest receives overlapping seconds. The four highest-ranked groups and Other add up to the full measured total. A provider interpretation can cite only the reviewed observations and cannot change the local day total.
- The provider ranking can miss paraphrases that local MiniLM recognizes. The display keeps local evidence and the outbound preview separate. No vectors, speculative links, Why details, time totals or conversation history are added to the provider payload or saved as new history. Existing seven-day retention, app-only restrictions, summary consent, budgets, verified loopback, cancellation and checked model prose remain in effect. No new daemon, dependency or Phase 6 functionality.

## Verification

| Check | Result |
|---|---|
| P01–P05 | Relationship grammar, coherent A–D, memory, independent English and Hinglish timing, direct totals and reversible correction passed |
| P06–P09 | Five-second scope experiment, independent interval reference, predecessor, private boundary, review invariance and withheld flood passed. Existing tests cover points, timezone changes, midnight and renamed apps |
| P10–P13 | Daily totals, abstention and narrow validated wording, conflicting goals, invalid vectors, offline fallback, stale approval and resets passed. Existing tests cover lock, deletion, restart, revoked access and late replies |
| P14 | Cycling, bread and travel each had two relevant visits and two distractors in unfamiliar app IDs. All six intended visits were counted and all six distractors stayed out of the totals. Separate tests cover similar titles under conflicting confirmed goals and a high query score with poor seed agreement |
| P15 | Ten deterministic mock runs selected 4/4 correct visits, precision 1.00, recall 1.00, zero missed or wrongly included seconds, first seen correct 10/10, no unnecessary clarification. Real MiniLM and provider verification were not run |
| `bash test.sh` | 302 Python tests plus reboot, Node and GJS checks passed |
| Targeted replay, live regressions and Phase 5 quality | 55 passed. The separate solar replay passed all six checks with mock responses |
| `bash test.sh --bus` | Private bus, worker, permission changes, restart, shutdown and media checks passed |
| `bash test.sh --settings` | Standalone X11 smoke skipped because the Xvfb and xauth prerequisites were unavailable |
| `bash test.sh --shell` | Private headless Wayland GNOME, character, Why exclusion and restoration, mock reviewed prose and GTK Settings passed |
| Supplied probe and repository checks | Compared before and after JSON with `diff -u`. The behavioral changes above are expected. Ran `git diff --check` and reviewed `git status --short` |

The headless checks exercise the packaged renderer with a fake transport. They do not establish physical mouse or Enter/Space behavior, focus order or assistive technology exposure in the user's live session. The existing native button code has an accessible name, focus handling and clicked handler. No automatic consent or longer approval was added.

## Measurements

These are individual measurements on this workspace. Harnesses include different costs and should not be added together.

| Measurement | Result |
|---|---|
| 50 synthetic queries, GLib polling and inline ranking | Baseline median 6.25 ms, p95 6.71 ms. Repaired median 6.33 ms, p95 6.81 ms. Both retrieved 18/18 relevant visits, zero false groups, unsupported markers, restricted canaries or network calls. Eight held-out simulated top-one and top-four cases passed |
| Ten fictional subject chains, temporary SQLite, mocked MiniLM | Median search 17.11 ms, first seen 11.32 ms, duration 11.44 ms |
| 100-row synthetic semantic benchmark, 384-dimensional fake vectors | First 2.322 ms, subsequent median 2.060 ms. Whole replay harness peak 45.74 MiB |
| Fresh private service without a Shell owner | 40,556 KiB RSS at one and five seconds. Cumulative user plus system CPU stayed at 0.15 s during the four-second idle observation. This is a short idle sample |
| Separate cold keyword worker, 100 local and 100 provider candidates | 25,428 KiB peak RSS, 0.06 s user CPU, 0.01 s system CPU, 0.07 s elapsed including startup |
| Ollama and hosted generation | Unmeasured. No server or account contacted |

## Reproduce offline

Run from the source directory with the existing system dependencies.

```bash
cd ~/Programs/Doodle
bash test.sh
/usr/bin/python3 -B -m unittest tests.test_subjects -v
/usr/bin/python3 -B -m unittest tests.test_ai_replay tests.test_live_regressions tests.test_phase5_quality -v
/usr/bin/python3 -B doodle_phase5_probe.py --json
/usr/bin/python3 -B -m tools.replay_phase5
/usr/bin/python3 -B -m tools.benchmark_answers
/usr/bin/python3 -B -m tools.benchmark_replay
/usr/bin/python3 -B -m tools.benchmark_subjects
bash test.sh --bus
bash test.sh --settings
bash test.sh --shell
```

Only if you choose to evaluate a trusted, already running cloud-disabled local Ollama server, run `/usr/bin/python3 -B -m tools.check_minilm` followed by `/usr/bin/python3 -B -m tools.benchmark_subjects --local-minilm`. This optional test sends fictional inputs to verified loopback. It exits unsuccessfully for keyword fallback or an incorrect controlled result. The supplied probe's `--local-minilm` mode also shows individual fictional scores.

## Manual update and rollback

Keep a trusted copy of the prior version 14 source if you may need to roll back. For an existing installation, save your work and select **Pause · keep saved history** when ready. The update restarts a running backend and clears live recall. Run these commands as your desktop user without sudo.

```bash
cd ~/Programs/Doodle
bash doctor.sh
bash update.sh
```

If the doctor reports a modified or unrecognized installed file, follow [update recovery](../../README.md#update-failed-or-an-installed-file-was-modified) before proceeding. Sign out of GNOME and back in, then run `bash ~/Programs/Doodle/doctor.sh`. For a fresh installation use [Run Doodle](../../README.md#run-doodle).

For a rollback, pause while keeping saved history. Use `bash uninstall.sh` from this repaired checkout to remove the package with the 56-file manifest. Use `bash install.sh` from your trusted prior version 14 checkout, sign out and back in, enable the extension and run its doctor. Keep the history directory and keyring intact. There is no schema downgrade. No install, update or rollback was performed during this work.
