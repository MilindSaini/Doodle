# Phase 5.1 · Ask Doodle · extension version 13

The checkout was updated from version 12. No installed service, desktop setting, personal history, credential or live AI endpoint was used. The existing 53-file manifest can upgrade to the 55-file package. The history schema stays at version 3.

## Reproduction and result

I added two failing service regressions before editing production code. Both the broad learning question and the last-tab question returned zero records. A separate topical replay through a mocked NVIDIA adapter reproduced “NVIDIA Build (direct) selected e1, e2. Shared terms · chrome, google”.

In the three-title replay, the new offline answer reads as follows. The displayed date follows the test clock.

> You may have been exploring “Python Tutorial”.
> I saw a search title at Dec 17 15:37 and a window at Dec 17 15:44.
> Want to revisit the last observation?

The last-tab question returns the window “Cinema listings” at 15:46. The source supplies a window title. Only a confirmed live tab label is called a tab. These observations alone supply no measured foreground time. The suggestion has no associated desktop action.

## What changed and why

1. GTK sends a question through the panel pipe. Shell's authenticated Companion2 History operation invokes the archive and hybrid controller. The service derives current settings, policy and date scope. The original direct router missed last-tab wording. The new router uses ordered visits for last, previous, before, marked and continuation queries. A return to an earlier window retains the intervening visit. A segment break prevents a claim about the immediately preceding focus.
2. Version 12 limited the SQL query to 100 records before matching. Saved queries now stream the permitted range on the existing SQLite writer. Exact timing uses the whole range, clips sub-day intervals and unions foreground time, subtracting idle and unknown coverage. Overlapping eight- and five-minute spans spanning ten minutes with one idle minute returned nine minutes. Background media contributes zero foreground time. Live totals use the existing bounded foreground counters.
3. Version 12 dropped every zero-score label in keyword mode. Broad questions now consider repeated content phrases and representative titles. The service samples by time and retains high-relevance matches when more than 100 records qualify. Specific questions can pull in shared-phrase neighbors. Activity links, explicit separation and confirmed marks constrain or prioritize selections. Only the matching view loses recognized application and search suffixes.
4. Alphabetical sorting affected explanation words independently of candidate ranking. Phrase selection now preserves reading order and considers query terms and inverse document frequency over distinct eligible content. Competing groups can lead to a question. Verified loopback MiniLM can receive one batch of up to 12 distinct eligible labels and the question, with immediate unload. Semantic similarities below 0.45 are discarded. The remaining independent keyword and semantic ranks contribute reciprocal scores with weights 1 and 1.15. These are heuristics. There is no background inference or embedding cache.
5. The old worker deliberately dropped model prose to avoid showing untrusted claims. The new request asks for a bounded decision. Both worker and service validate evidence membership, relation, topic source and next step. Shared browser metadata alone cannot support a topic. The service composes text from permitted records, including times and names. Providers receive the reviewed question and up to four chronological labels with aliases. The adapters do not verify model-specific JSON Schema support, so the request uses a strict JSON instruction, Ollama JSON mode where applicable and local validation. Errors return local evidence. An empty decision admits uncertainty. Legacy summary modes remain separate.
6. The bubble shows a local answer, Why?, Details and an optional Review. Editing, excluding, cancelling, expiry, deletion and permission changes invalidate approvals. Excluding rebuilds the remaining evidence and payload. Only Send once on the exact review allows the confirmed provider request. Displayed latency excludes time spent reading the review. No question, vector or model decision is written into activity history.

## Measurements

The same synthetic script ran against a pre-edit copy of the working tree and the updated checkout. The small ten-question replay measures the fraction of labeled visits present among up to four returned records. It includes exact questions, natural queries and keyword controls. Several fixtures have fewer than four eligible records. One development query exposed a missing “recent” scope word. The eight additional simulated similarity cases were evaluated separately.

| Check | Version 12 | Phase 5.1 |
|---|---:|---:|
| Relevant visits found in top four | 10/18 (55.6%) | 18/18 (100%) |
| Incorrect inclusion of distractor in a positive interpretation | 0 | 0 |
| Unsupported completion or seven-minute markers | 0 | 0 |
| Restricted canary in result or ranking job | 0 | 0 |
| Network calls across 50 offline queries | 0 | 0 |
| Mock hosted calls before approval / after approval | 0 / 2 | 0 / 2 |
| Service replay median / p95, ms | 5.72 / 6.01 | 5.92 / 6.47 |
| Held-out simulated semantic top one / top four | 8/8 · 8/8 | 8/8 · 8/8 |
| Original eight replay top one, keyword / fake embeddings | 4 / 6 | 4 / 6 |
| 100-row keyword rank CPU per query, ms | 1.201 | 1.249 |
| 100-row keyword rank median / p95, ms | 1.186 / 1.283 | 1.231 / 1.330 |
| Benchmark Python peak RSS, MiB | 21.07 | 21.05 |
| Cold child median, ms / peak child RSS, MiB | 70.29 / 22.70 | 72.83 / 22.75 |

The service replay uses five repeats per question and a 5 ms GLib polling harness with worker functions in process. Its median excludes subprocess launch, real inference and rendering. The isolated ranking benchmark uses 200 iterations and ten fresh children in a separate run after the test suites. Cold starts varied across runs. The two mock calls are a catalog check and one completion. The canary and unsupported-claim checks target specific failure patterns. Version 12 often gave no interpretation at all, so zero false interpretations cannot establish quality. There is no demonstrated real-model improvement or speedup.

## Verification

Python discovery ran 218 tests with 217 passes and one skip. Gio could not create a temporary directory monitor, including on a separate retry. The private bus reported inotify exhaustion. System limits were left unchanged. The JavaScript suites, GJS settings pipe, authenticated private D-Bus, GTK/Xvfb and packaged headless GNOME Wayland tests passed. The original standalone reference module also passed its 25 tests. The installed-path test staged schemas in a temporary directory and checked GTK controls against the service settings loader, including offline search, fake verified MiniLM, missing Ollama and an independently approved fictional NVIDIA response. No real key lookup or inference occurred.

Run from the repository root on Linux with the existing test dependencies. Each optional suite repeats the offline tests. The GNOME test uses a disposable home, private bus, temporary settings and synthetic windows.

```bash
TMPDIR=/dev/shm bash test.sh
TMPDIR=/dev/shm bash test.sh --bus
TMPDIR=/dev/shm bash test.sh --settings
TMPDIR=/dev/shm bash test.sh --shell
(cd Doodle-Hybrid && /usr/bin/python3 -B -m unittest discover -s tests)
env -u DISPLAY -u WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS=unix:path=/dev/null \
  GIO_USE_VFS=local GSETTINGS_BACKEND=memory TMPDIR=/dev/shm \
  XDG_CONFIG_HOME=/dev/null/test XDG_STATE_HOME=/dev/null/test XDG_DATA_HOME=/dev/null/test \
  /usr/bin/python3 -B -m tools.benchmark_answers
/usr/bin/python3 -B -m tools.benchmark_hybrid
```

The untouched reference tests run from their own directory. For the paired baseline, run the same benchmark script and the initial two-test fixture against a separate copy of the version 12 working tree. The original checkout contained uncommitted version 12 files.

## Limits and next checks

- English routing uses a small grammar. Unicode titles and keyword queries work. The tested Hindi, Hinglish and English relative-evening prompts ask for a local date and time clarification. Full multilingual interpretation is pending. The selected scope is authoritative. Morning, afternoon and evening filters use local boundaries at 00:00, 12:00 and 18:00.
- An observation does not establish attention, completion or intent. Live retention is limited to 100 visits. Saved searches can sample long intervals. Membership and current-session corrections apply where references survive. Archived selected labels cannot always identify the precise object type. Scope and timing are limited to what was actually recorded.
- Cold and warm Ollama latency, Python and Ollama memory during real inference, live NVIDIA/OpenRouter quality, physical desktop behavior and real tab accessibility remain unverified. Future opt-in measurements should record both processes separately. No new persistence, conversational follow-ups, personalization or proactive actions were introduced.

## Update and manual checks

Only when ready to change your installed copy, save work, pause while keeping saved history and follow the [update instructions](../../README.md#update-an-existing-installation). From the project root run `bash doctor.sh`, check for unexpected installed-file changes, then run `bash update.sh`. Sign out and back in. Run `bash doctor.sh` again. For a fresh installation use the [installation guide](../../README.md#run-doodle). The update clears volatile session state.

1. Use harmless titles in an approved app. Open More → Ask Doodle. Verify the broad question and the exact last question with both AI options off.
2. Check Why? against local observation times. Check Details for retrieval, reasoning and latency. Test Edit, Escape, keyboard focus, reduced motion and expiry.
3. If you already use a trusted local model, test MiniLM and its fallback. Only with explicit provider approval, review the fictional test with real sharing off and inspect the request before sending. Confirm exclusions, cancellation and revocation using disposable data. See the [manual checklist](../manual-tests.md).

## Files for this change

- Service and storage — `companion/answers.py`, `companion/hybrid.py`, `companion/hybrid_worker.py`, `companion/worker.py`, `doodle_memory/store.py`.
- Matching and decisions — `doodle_hybrid/engine.py`, `doodle_hybrid/history.py`, `doodle_hybrid/topics.py`.
- Shell and packaging — `gnome/character/conversation.js`, `gnome/panel.js`, `gnome/metadata.json`, `manage.py`.
- Tests and measurement — `tests/test_answers.py`, `tests/test_hybrid_engine.py`, `tests/test_hybrid_service.py`, `tests/test_management.py`, `tests/character.mjs`, `tests/settings_smoke.py`, `tests/shell_smoke.js`, `tools/benchmark_answers.py`. Old mock success payloads now exercise the decision schema and chronological exclusion order.
- Guides — `README.md`, `docs/README.md`, `docs/architecture.md`, `docs/project-context.md`, `docs/manual-tests.md` and this report.
