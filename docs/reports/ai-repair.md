# Doodle AI repair and verification

Tested on 19 December 2026 with synthetic visits. The comparison baseline is checkout `cacc5b2`. The installed extension, service, personal history, credentials and model installations were left alone. Neither remote AI nor a real Ollama endpoint was contacted.

## What changed for the user

| Synthetic interaction | Original response or behavior | Repaired response or behavior |
|---|---|---|
| Ordinary summary with NVIDIA selected and sharing off | The automatic preview contained the fictional authentication exercise. | The morning overview contains the permitted Rainwater titles and Cinema listings. No send or demo. |
| “What was I doing before I opened the cinema listings?” | “I couldn’t find a permitted observation for that question.” | “I saw the window “Rainwater design handbook” at Dec 19 09:18.” |
| “How long were rainwater-related windows in the foreground?” | “No measured foreground time. Observation times alone don’t show duration.” | “18 min 0 s of recorded foreground time.” |
| Rehearsal windows with overlaps and one idle minute | No measured time for the natural-language question | “9 min 0 s of recorded foreground time.” |
| Rainwater, followed by “When did I first see it?” | No matching observation | “First seen in available history · Dec 19 09:00 · Rainwater design handbook” |
| Approved narration with two references | “I found several possibilities. Which did you mean?” | **AI interpretation** shows “The titles suggest a likely interest in collecting rainwater.” **Local evidence** lists the two timestamped observations. |
| Rainwater after restart and 120 later visits | Correctly found the 09:00 handbook | Still found it. Forgetting removes the match. |

The interpretation is exact text from a controlled response. In the headless GNOME test, an actual GTK window changes title twice. The test clicks the animated companion's summary, Review and Send once, then checks the St.Label text and Why view. Only the disposable provider transport is replaced. This exercises the packaged worker, service, private D-Bus, panel and animated bubble.

## Causes and repair

- The character requested an automatic legacy preview. The legacy gateway deliberately substituted fictional evidence for hosted requests. The old link validator retained topic intersections only. Ask Doodle also accepted just a relationship decision. These safeguards explain the lost prose. Both ordinary entry points now use the authenticated History operation with a summary or question intent. The older local topics interface remains available. Fiction requires an explicit test. Provider options are built without invoking the fixture.
- The original anchor parser required an exact string including “the”. Timing questions included grammar such as “related windows” in the topic filter. The old interval arithmetic and history checkpoints were already useful. The repair adjusts routing and filtering, keeps foreground unions and unavailable-time subtraction local, and preserves points as unknown duration. Background playback stays in its separate RAM channel.
- Saved queries use the existing SQLite writer, retention purge and start-time index. Two local midnights become instants independently. Ordered 64-row pages feed bounded accumulators. Direct lookups can stop when answered. Duration and overview scan the permitted period. Large topical searches keep up to 100 candidates including matches, recent visits and time samples. A visible answer or review has up to four visits. The overview samples distinct title or activity representatives. No unseen events are packed inside them.
- Local and provider candidates are collected separately before reduction. Local markers and goal-name matches cannot promote hosted records. The ranker uses the same policy for unfamiliar apps. It prefers meaningful phrases and query fit, respects explicit separations and never derives a task from an app alone. Where the two views differ, the model-eligible view gets the single optional local embedding batch first. Only matching label scores can flow back to local ranking. Other local visits retain keyword coverage. Scores expire with the worker.
- A separate GSettings switch, `hybrid-summaries`, defaults off. Hosted summaries need it, hosted questions enabled, a saved supported reasoning profile, appropriate individual permissions and a fresh review. The request contains the reviewed question, ordered aliases and labels plus the visible instructions and generation controls. No local IDs, timestamps, activity names, permissions or trace are appended. The same four-event and 8192-byte ceilings apply.
- The service owns the exact request and a single-use ticket valid at most 90 seconds. Removing an event rebuilds dense aliases for the remaining selection. A stale button cannot send or invalidate a newer ticket. The service checks the Shell owner, session, generation, permissions, settings, activity revision and evidence expiry. Cancellations terminate the worker and discard late replies. The worker reconstructs and compares bytes, verifies its fixed destination and rechecks configuration and deadline. A request already transmitted cannot be recalled. The send count refers to generation dispatch, separate from a catalogue check. An interrupted transport cannot establish receipt.
- The worker and service both validate statements against submitted aliases and titles. The validator limits fields, length, references, uncertainty language and content words. A suggestion is plain text and has no execution path. Why maps each statement to numbered visible observations. Details reports scope, sources, counts, access reasons, actual retrieval and reasoning, configured model, elapsed processing time and fallback. The legacy decision format is still understood. Empty narrative responses and rejected prose leave local answers.
- Follow-ups keep only intent, scope, authorization generation and references for up to ten minutes, including the earliest exact match when it falls outside the displayed shortlist. Session and access resets clear them sooner. Ambiguous or missing references need clarification. A direct lookup can offer **Interpret** for one visible item. Ordinary implicit hosted follow-ups require the user to name the topic for a fresh review. No transcript, answer text or embedding cache is added to disk.

## Verification

`tests/test_ai_replay.py` runs all 18 numbered cases from `Doodle-AI-Replay.json` plus eight additional checks. Each starts in a temporary profile with a synthetic clock. The adapter maps document titles to the store's window-title type, selected tabs to selected labels and points to live zero-duration visits. It tests rejection of blocked and non-foreground media ingestion. No media intervals or point durations are invented.

| Checks | Result |
|---|---|
| Python discovery including packaging, schema, recovery, service and replay | 244 passed, 0 failed, 0 skipped |
| Shared Node and GJS checks | 30 PASS groups |
| Private bus additions | 9 PASS groups including the GJS transport |
| Disposable GNOME Wayland and GTK | 1 combined smoke suite |
| Separate Xvfb launcher | Unavailable. The GTK checks run under disposable Wayland instead. |

The initial sandbox could not launch the GdkPixbuf helpers for eight sprite sheets. The full isolated runs outside that restriction used temporary storage and private buses. The two full commands repeat Python discovery. Counts above are unique checks, not the sum of both runs.

For a small paired comparison, the reopened history, predecessor and first-seen probes found 1 of 3 target visits before and 3 of 3 after. The two missing duration answers became correct. The reviewed mock retained 0 of 1 exact explanations before and 1 of 1 after. No false links or incorrect affirmative factual claims appeared in these paired answers. The fixed rejection cases suppressed invented purchases, completion, unsupported subjects, times, links, markup, invalid citations and tool calls. There were zero unexpected provider dispatches or forbidden payload fields in the repaired replay assertions. Adding 130 local-only matches left the reviewed bytes and simulated eligible embedding batch unchanged. These counts apply only to the exercised fixtures.

## Measurements

One paired run on this machine compared a temporary export of the baseline with the repaired checkout. The replay tool and JSON were identical on both sides. Small differences can reflect process startup and machine load.

| Probe | Before | After |
|---|---:|---:|
| Keyword top result on eight synthetic queries | 4/8 | 4/8 |
| Simulated hybrid top result | 6/8 | 6/8 |
| Keyword median / p95 for 100 rows, 200 runs | 1.32 / 2.33 ms | 1.22 / 1.34 ms |
| Median of ten fresh keyword worker processes | 96.61 ms | 75.42 ms |
| Simulated 384-dimensional vectors, first / subsequent median | 7.47 / 2.65 ms | 3.23 / 2.26 ms |
| Peak keyword process / peak worker RSS | 23.31 / 25.04 MiB | 23.52 / 25.00 MiB |
| SQLite size for 10,000 synthetic intervals | 3.88 MiB | 3.88 MiB |
| SQLite summary of 10,000 intervals | 4.81 ms | 4.44 ms |

The repaired idle service on a private bus measured 37.27 MiB RSS at both ends of a five-second window. No CPU tick was recorded in that window. Actual cloud calls and Ollama calls were both zero. No Ollama process was started for this test. Real model cold and warm latency, combined resident memory with a model loaded, provider availability and live answer quality remain unmeasured.

Run from the checkout with system Python and the test dependencies listed in the [README](../../README.md#try-the-demo-and-automated-tests).

```bash
bash test.sh --bus
bash test.sh --shell
/usr/bin/python3 -B -m tools.benchmark_replay
/usr/bin/python3 -B -m tools.benchmark_hybrid
/usr/bin/python3 -B -m tools.benchmark_history
```

## Changed files

- Service and search are in `companion/answers.py`, `companion/hybrid.py`, `companion/hybrid_worker.py`, `companion/inference.py`, `companion/summaries.py`, `doodle_hybrid/engine.py`, `doodle_hybrid/topics.py` and `doodle_memory/store.py`.
- User controls and presentation are in `companion/settings.py`, `gnome/panel.js`, `gnome/character/conversation.js` and `gnome/schemas/org.gnome.shell.extensions.where-was-i.privacy.gschema.xml`.
- Verification uses `tests/test_ai_replay.py`, `tests/test_summaries.py`, `tests/settings_smoke.py`, `tests/shell_smoke.py`, `tests/shell_smoke.js`, `tests/shell_transport.py` and `tools/benchmark_replay.py`. The README and this report document the changes.

## Install, verify and roll back

Use [Update an existing installation](../../README.md#update-an-existing-installation) or [Run Doodle](../../README.md#run-doodle) for a new install. Updating clears live recall and restarts a running backend. Sign out and back in to load the new Shell code and settings schema. No SQLite migration, data import, new service or credential change is required. For a functional rollback, disable both hosted switches, disable MiniLM and set Reasoning to Off. For a code rollback, use the same update procedure from a trusted previous version 13 checkout. The database stays at schema 3. Keep history and avoid erase actions.

Optional installed checks, using only fictional work in a dedicated test profile

1. Enable the character and speech bubbles. Approve titles for two test apps individually. Keep reasoning, MiniLM and both hosted switches off. Open “Rainwater design handbook”, “Rainwater collection tank sizes”, the handbook again and “Cinema listings”. Ask what came before the listings. Expect the second handbook visit. Inspect Why and Details.
2. For history testing, enable seven-day history and title saving before starting a fresh session. Hold each fictional window in the foreground for at least 35 seconds. Choose Today and **AI summary for this scope**. Check timestamps and the earliest matching observation. Repeat after the next login.
3. If you already have a trusted local Ollama installation, use **Check local readiness** before enabling MiniLM. Compare Details with and without it. If unavailable, expect a reason and keyword results.
4. Only if you want to contact a hosted provider, save a profile and use **Test connection · fictional review** first. Then explicitly opt in to reviewed questions and summaries in the test profile. Review the destination and full JSON, remove one item and verify its absence. Cancel to avoid any transmission. Choosing **Send once** can cost money and exposes the reviewed payload to the provider. Check the attribution and numbered evidence. Disable the switches afterward.

## Limits

Question routing and tentative prose checks are conservative and primarily English. Ambiguous Hindi or Hinglish time references ask for clarification. Grounding checks can reject a valid paraphrase and cannot prove that a plausible interpretation is true. Titles alone cannot establish what someone read, completed or intended. A daily overview is sampled, and a single batch of up to 12 labels can miss semantic matches. The permission view shows up to 16 app/field combinations and marks a live visit's disk status unconfirmed. Existing history holds confirmed intervals only. Missing titles, point-only visits after restart and background media duration cannot be reconstructed.
