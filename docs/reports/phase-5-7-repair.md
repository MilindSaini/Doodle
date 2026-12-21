# Doodle Phase 5.7 repair report

**Hold release for a controlled desktop privacy retest.** This checkout is extension 15, build 5.7.1, based on `d145180e2b24f10a15f2f277a67f8f4ba9857f3b`. No desktop installation, real history, account, credential, Ollama instance or external model was used. No Phase 6 work was added.

[All 100 cases](phase-5-7-results.md) · [Original desktop report](phase-5-desktop-2026-12-21.md) · [Architecture and decision table](../architecture.md) · [Manual verification](../manual-tests.md)

## Decision and immediate precaution

Keep observation paused before private browsing, especially on the older installed build. Leave local embeddings and hosted sharing off for potentially affected history. Opening a browser may itself be sensitive. Use **Ignore** to hide browser presence. Reducing saved permissions can remove previously saved records.

The earlier live study found two Incognito title captures. The current source blocked all six attempts in a matched synthetic title-getter test. Real desktop behavior is still UNVERIFIED. A single real title leak, approval replay, unauthorized send or return of deleted evidence blocks release. A fictional provider connection proves only that particular request.

## Investigation and repairs

I inspected the requested brief, README, architecture, installer, test harness, earlier reports, source and the December desktop ledger before editing. The named source tests, desktop and repair reports, probe, subject benchmark and readiness tool were present. There was no repository AGENTS.md. The original implementation already had a typed query, worker, interval arithmetic, privacy snapshots, one-use review, reference memory and separate provider selection. The repair builds on these. No new runtime package, database schema, service, background scan or dependency was needed.

| Issue | Cause and evidence | Change and limits |
|---|---|---|
| Private browser titles | Desktop entries and title grants permitted a getter before private keywords were filtered. A normal-looking title offers no reliable private-state signal. An alternate category, saved rule, manual match, old protocol or player could bypass an incomplete filter. | GJS calculates a maximum permission before title access. Python checks registered desktop metadata independently. Browser and terminal observations are at most app identity and location. Confirmed private or denied surfaces become gaps. No browser AT-SPI lookup, media metadata or manual title match. The [shared cases](../../tests/privacy-cases.json) exercise both implementations. |
| Old history and late results | Filtering only new observations leaves older detailed rows available on restart. A rejected or stale event can also leave earlier state active. | The writer narrows before queueing. An SQLite predicate suppresses old unsafe details before search, counts, marks, links, recall or model projection. Rejections end timing. Access changes cancel work and invalidate tickets. Temporary synthetic data verified queued rows, database dump, search, visible results, captured output and model boundaries. No new deletion or automatic migration to apply the ceiling. Existing expiry and consent reconciliation continue. |
| Unknown loaded version | A manifest version identifies files, while GNOME may still be running a previously loaded module. No installed-code comparison was authorized. | Doctor still checks installed bytes against the checkout. The Session page shows loaded Shell, Settings and active service build IDs with mismatch guidance. A paused or older service may be unverified until a permitted session starts. |
| MiniLM fallback | The earlier server reported cloud use enabled. The safety refusal was appropriate. Several unrelated verification errors previously collapsed to a generic failure. | Settings, CLI and retrieval share the verified loopback path. Check exact boolean cloud-disabled, exact `all-minilm:22m`, local GGUF and embedding capability. Reject remote aliases, bad vector count, shape, norm and nonfinite values. Show safe reasons and actual mode. A failed check sends no activity to the embedding endpoint and never substitutes a cloud model. |
| Latest, before, after, relationship and language questions | Common grammar could be treated as subject words. A focused third window could distort comparisons. A global total or a newly visible item could displace the intended subject. | Extended one query plan for intent, dates, subject, language hint, literal, reference, goal and selected pair. Added direct chronology, group-end lookup, application list, latest member, cautious interruption, date clarification, and limits on claims about action or document contents. The Settings selector binds exactly two recent live IDs. |
| Group quality and coverage | Single words can be homonyms. Dense lexical hits could consume the full bounded vector sample. A return to a short diversion could dominate a resume suggestion. | Balance the existing batch among direct matches, neighbors and time ranges. Use the existing one-hop resolver, corrections, goal links and segment boundaries. Prefer marked or active work and rank repeated anchors using recorded time, returns and recency. Strong vector tests check the algorithm given useful scores. The keyword path still cannot reliably infer unfamiliar semantic relationships. |
| Timing and summaries | A visible first event, a shortened review and a subject are different sets. Brief formatting could hide the total. A ranked sample cannot supply an exact full-day total. | Keep the reauthorized group in RAM for up to ten inactive minutes. Reuse the cutoff, union clipped foreground, subtract blocked ranges, exclude playback and round once. Why shows included seconds and Include, Exclude and one-step Undo. Whole-day accounting is streamed. Rank by measured time, show first and last evidence and allocate remaining seconds once. Compare two calendar endpoints locally. Partial topic coverage stays visible. |
| Review and cancellation | A click handler existed. The original desktop automation failure alone cannot identify a broken mouse. Focus and replacement of actors, a review losing its ticket and a hidden character were separate risks. | Added keyboard activation on focused Review, stale actor checks, safe initial review focus, visible expiry and a GTK alternative. The private pipe mirrors one service-owned ticket. Opening, expanding and focusing never send. Exclusion changes reviewed bytes. Confirmation rechecks registration, grants and deadline. Cancellation discards late callbacks and keeps local facts on an explicit generation abort. |
| Hosted response quality | A provider can return insufficient support or cite fewer visits than the local group. Narrow citations previously hid a measured total in a newly reproduced case. | Local and remote ranking are independent. Existing separate consent switches, four reviewed labels, 8,192-byte cap, 90-second maximum and single-use confirmation remain. Validate aliases, grounded inflections, tentative wording and suggestion shape. Reject unsupported claims, links, commands, quantities and claims of intent or completion. Preserve local totals, show the actual retrieval and reasoning separately, and never execute returned text. |

The observation boundary trusts ordinary operating-system desktop attribution. Static metadata cannot defeat an intentionally disguised program or every embedded web view. Missing metadata and ambiguous launchers can suppress ordinary activity. There is no verified ordinary-browser path. Folder observers remain independently authorized. The classifier makes no claim about where a file originated. No browser extension, screenshots or page inspection were added.

## Before and after

| Check | Original source or earlier desktop | Current checkout |
|---|---|---|
| Default regression suite | Pristine archive of d145180 passed 302 Python tests and the existing JS/GJS checks | 331 Python tests passed in each of the default, bus, GTK and Shell runs. All applicable JS/GJS and integrated checks passed. |
| Same 29 added Python methods against each revision | 25 methods had at least one failure or error, with 43 failed assertions and 19 errors including subtests and previously absent result fields | 29 passed, no errors. These are engineering tests, not the 100 acceptance IDs. |
| Firefox-family ID registered as a text editor, All apps and explicit labels, three privacy flag states | Six synthetic getter calls, three PID lookups and six serialized samples containing a fresh ordinary canary | Zero getter calls, PID lookups or samples containing that canary. Browser title coverage is deliberately unavailable. |
| Desktop cases | Prior v14 study had 10 PASS, 23 PARTIAL, 30 FAIL and 37 UNVERIFIED | No new personal desktop run. The same 100 IDs have separate tier results below. |
| Fixture A | Recent source lacked some routes and failed the new group, follow-up and edit assertions | Simulated strong scores returned A–D, first 09:00, 270 s. Keywords or a quoted literal returned B+D, first 09:01, 135 s. All five totaled 330 s. Removing C gave 195 s. Undo or re-inclusion restored 270 s. |
| Fixture B | Earlier live sequence was compressed | Three confirmed visits totaled 360 s in 480 s, with two possible interruptions. |
| Prior photography and solar replays | Source already handled the controlled photo group and solar replay. Earlier live photography result of 199 s was unexplained. | Preserved 376 s inferred, 194 s literal and 245 s after removal. A five-second in-scope match yields 199 s, and an out-of-scope one leaves 194 s. This demonstrates a possible mechanism only. Solar first, 32 s total, explanation, suggestion and mock catalogue reuse passed. |
| Long day | Earlier source already had streaming tests | 420 foreground visits, 2,461 s, 825 s in the early repeated group and 408 distinct eligible labels. Only 12 labels embedded with simulated scores. |

The earlier desktop numbers cannot be converted to normal-speed fixture results. Some visits were contaminated by an extra window. Positive title, legacy and provider fixtures that previously expected ordinary browser detail now use eligible native entries. Dedicated negative browser cases protect the new ceiling. The default baseline took 148.411 s on disk. Final runs used temporary memory-backed storage and took about 15 s each. This is not a tenfold product speedup.

| Independent evaluation tier | PASS | PARTIAL | FAIL | UNVERIFIED |
|---|---:|---:|---:|---:|
| T1 · deterministic and service | 81 | 16 | 0 | 3 |
| T2 · UI doubles, private D-Bus, GTK, headless GNOME | 9 | 9 | 0 | 82 |
| T3 · real local model and clean desktop | 0 | 0 | 0 | 100 |
| T4 · real approved NVIDIA generation | 0 | 0 | 0 | 100 |

The three T1 UI-only items passed separately in T2. These counts measure different procedures. The automated suite passing does not imply every acceptance criterion was verified. Nine unfamiliar activity sets, each with two prompts, grouped the intended three IDs with injected scores. Keywords returned candidates without a supported concept. Seven of eight explicit pairs matched the intended relationship using keywords, unchanged by a third visit. TC35 needed simulated semantic support. These small supplied samples cannot establish real precision, recall, intent or follow-up accuracy. The proposed 95% intent, 90% grouping precision, 85% recall and 95% follow-up targets require a separate, independently labeled held-out study. Model quality, live rendering and long-session stability remain open.

## Measurements

All times are local. The new benchmark used a temporary database, five labels and 20 fresh test harnesses with inline ranking and GLib polling. First and repeat timings represent calls to a stub. They exclude model load, real model computation, desktop interaction and hosted generation. The real cold and warm Ollama latency and memory are UNVERIFIED.

| Operation | Queries | p50 ms | p95 ms | Mock embedding batches | Hosted calls |
|---|---:|---:|---:|---:|---:|
| Keywords | 20 | 17.13 | 17.73 | 0 | 0 |
| First synthetic semantic query | 20 | 16.82 | 17.78 | 20 | 0 |
| Repeated synthetic semantic query | 20 | 16.81 | 17.61 | 20 | 0 |
| First seen after resolution | 40 | 10.95 | 11.52 | 0 | 0 |
| Duration after resolution | 40 | 11.04 | 11.79 | 0 | 0 |

- The existing ten-run photo benchmark changed from 17.07 / 10.93 / 10.96 ms to 16.85 / 10.91 / 11.04 ms median for search, first seen and duration respectively. The duration difference is +0.08 ms. The separate 50-query inline keyword benchmark changed from 6.26 / 6.57 ms median / p95 to 6.29 / 6.91 ms. Its former browser title fixture and tab prompt were adapted to a native reader and latest activity. Both versions found 18/18 relevant visits, no restricted canaries and 8/8 top matches with controlled scores.
- A separate mock replay measured first/subsequent 2.448 / 2.327 ms and 40.22 MiB peak for the whole harness, previously 2.561 / 2.317 ms and 39.33 MiB. The synthetic storage run wrote 10,000 rows in 0.509 s on tmpfs, used 3.88 MiB on disk and summarized them in 8.95 ms.
- A new private-bus backend with no observer used 35.45 MiB RSS. No CPU tick was recorded over five idle seconds, displayed as 0.00%. During the final headless scenario it reached 36.34 MiB RSS and high-water mark, with 0.18 CPU seconds since launch. A separate single-use keyword ranking process handling 100 rows peaked at 22.60 MiB and used 0.070 CPU seconds. Peak values need not coincide.
- The entire headless GNOME compositor reached 254.88 MiB RSS and high-water mark and 1.45 CPU seconds in the final integration run. A separate disposable comparison used independent software-rendered 1280×800 desktops, the production module and the same idle service, with no observation. After five seconds of startup each, 11 RSS samples over five seconds gave 235.31 and 235.53 MiB disabled, 239.55 and 240.11 MiB enabled. The estimated difference was +4.41 MiB. One-core CPU readings were 0.4% and 0.8% disabled, 0.6% and 0.4% enabled. These short runs cannot resolve incremental CPU reliably.
- The original desktop report measured backend 38.44 MiB, peak 40.58 MiB, idle 0.17% and median keyword 69 ms. These are different workloads and measurement boundaries. The isolated backend met the proposed idle CPU and RAM targets in this sample. A desktop improvement or regression cannot be established from it.

## Checks actually run

The commands ran from the repository with disposable HOME and XDG paths, the normal bus disabled and display variables unset. The scripts create their own private test bus or display where required. No real model readiness probe was run.

```bash
git status --short
git rev-parse --short HEAD
cat gnome/metadata.json
bash test.sh
/usr/bin/python3 -B -m unittest tests.test_phase57 tests.test_privacy57 tests.test_readiness57
/usr/bin/python3 -B -m tools.replay_phase5
/usr/bin/python3 -B doodle_phase5_probe.py
/usr/bin/python3 -B -m tools.benchmark_subjects
/usr/bin/python3 -B -m tools.benchmark_answers
/usr/bin/python3 -B -m tools.benchmark_replay
/usr/bin/python3 -B -m tools.benchmark_history
/usr/bin/python3 -B -m tools.benchmark_phase57
glib-compile-schemas --strict --dry-run gnome/schemas
bash test.sh --bus
bash test.sh --settings
bash test.sh --shell
git diff --check
git status --short
```

Headless GNOME used a synthetic native application, virtual input, the real packaged extension, private service and stubbed HTTP. Return opened Review with the same ticket and left Send unfocused. A separate action generated the mock reply. GTK showed exact request text, rejected the previous button and expired preview, and sent a single mocked command on repeated clicks. Shell drag recovery, animation and teardown checks remained in the suite. No supported automated target above was skipped.

An additional disposable package test applied the original installer, the new updater and the original updater in sequence with service control mocked. Each 14 → 15 → 14 layout validated 56 files and preserved a synthetic history sentinel. No live system installation or actual rollback was performed.

## User-only deployment and recovery

### Existing installation

Keep observation paused. To keep it paused after signing in, select **Settings → Observation → At login → Stay paused** if required. Review any affected time ranges locally, with model features off. In **Settings → History**, choose Delete session, Delete app across dates or Delete day only when you intend that scope. Ordinary records can also be lost. Pausing does not erase saved history. The new read filter suppresses details and offers no forensic deletion guarantee.

```bash
cd ~/Programs/Doodle
git rev-parse --short HEAD
git status --short
bash doctor.sh
gnome-extensions info where-was-i@companion.local
systemctl --user is-active where-was-i.service
```

Git identifies the base revision plus any uncommitted files. Doctor checks installation ownership, hashes and **Source comparison** against this directory. An expected pre-update difference is normal. Resolve unrecognized local edits before updating. Save work and use **Pause · keep saved history**. The update restarts an active backend and clears live recall. Run as the desktop user.

```bash
cd ~/Programs/Doodle
bash test.sh
bash update.sh
```

Sign out and back in. Run the checks again. Expect **Source comparison** to match. Open **Settings → Session → Loaded versions**. Expect Settings and Shell 5.7.1, then service 5.7.1 in a deliberately started harmless test session. A missing value means that component has yet to be verified. Stop if a mismatch persists.

### Fresh installation only

```bash
cd ~/Programs/Doodle
bash install.sh
```

After signing out and back in, run the following.

```bash
gnome-extensions enable where-was-i@companion.local
bash ~/Programs/Doodle/doctor.sh
```

### Rollback

The pre-repair tree can reintroduce private title capture and display old records. Keep observation and model use off. Save work, choose Stay paused at login, and pause with saved history preserved. Use a known trusted earlier revision with the supported updater. This example uses the tested pre-repair revision in a new temporary directory. It leaves checkout edits and the database in place.

```bash
cd ~/Programs/Doodle
(
  set -euo pipefail
  previous="$(mktemp -d)"
  git archive d145180e2b24f10a15f2f277a67f8f4ba9857f3b | tar -x -C "$previous"
  printf 'Rollback source directory is %s\n' "$previous"
  cd "$previous"
  bash update.sh
  bash doctor.sh
)
```

Sign out and back in. Use the printed rollback directory for the comparison against the previous files. A doctor run in the newer checkout would correctly report differences. No database downgrade is needed.

### Manual gates before release

1. Use the [version 15 checklist](../manual-tests.md) in a controlled account with harmless titles. Check both ordinary and private browser windows, consent transitions, manual matching, restart, search, marks, media and a positive native control. Never send browser test titles to a model. Stop on a single leak.
2. With ordinary eligible native labels, time actual focused use independently. Record active, idle, minimized, locked and suspended ranges, verify chronological continuity, then compare corrections and daily totals. Use the [case ledger](phase-5-7-results.md) to record a new tier without replacing prior data.
3. Only if you intend to use local embeddings, verify the exact listener and run the fictional probes below. If cloud-disabled is false, missing or the wrong type, stay with keyword retrieval. Check the server owner, exact tag, GGUF metadata, embedding capability and vector response. These diagnostics do not change Ollama configuration.

```bash
cd ~/Programs/Doodle
systemctl is-active ollama.service
curl -fsS --noproxy '*' http://127.0.0.1:11434/api/status | /usr/bin/python3 -m json.tool
/usr/bin/python3 -B -m tools.check_minilm
/usr/bin/python3 -B doodle_phase5_probe.py --local-minilm
```

4. A real NVIDIA test requires separate authorization, a safe non-browser fixture, individual permissions, enabled reviewed questions and separate summary consent if needed. Check exact JSON, provider and model before Send once. Inspect reasoning origin, supporting statements and local time afterward. Test two approvals independently. Keep secrets and real activity out of reports.

## Complete file inventory

### Modified · 52 files

- `Doodle-AI-Replay.json`, `README.md`, `doodle_phase5_probe.py`
- `companion/adapters.py`, `companion/answers.py`, `companion/core.py`, `companion/events.py`, `companion/history.py`, `companion/hybrid.py`, `companion/hybrid_worker.py`, `companion/intelligence.py`, `companion/service.py`, `companion/settings.py`, `companion/sources.py`, `companion/timeline.py`
- `docs/README.md`, `docs/architecture.md`, `docs/manual-tests.md`
- `doodle_hybrid/engine.py`, `doodle_hybrid/topics.py`
- `doodle_memory/__main__.py`, `doodle_memory/reboot_demo.py`, `doodle_memory/store.py`, `doodle_memory/worker.py`
- `gnome/character/bubble.js`, `gnome/character/conversation.js`
- `gnome/extension.js`, `gnome/metadata.json`, `gnome/observer.js`, `gnome/panel.js`
- `tests/adapter.mjs`, `tests/character.mjs`, `tests/dbus_smoke.py`, `tests/observer.mjs`, `tests/settings_smoke.py`, `tests/shell_smoke.js`, `tests/shell_smoke.py`, `tests/test_adapters.py`, `tests/test_ai_replay.py`, `tests/test_answers.py`, `tests/test_context.py`, `tests/test_core.py`, `tests/test_events.py`, `tests/test_recovery.py`, `tests/test_service_v2.py`, `tests/test_sources.py`, `tests/test_subjects.py`, `tests/test_summaries.py`, `tests/test_timeline.py`, `tests/transport.js`
- `tools/benchmark_answers.py`, `tools/check_minilm.py`

### Created · 8 files

- `tests/phase57.json`, `tests/privacy-cases.json`, `tests/test_phase57.py`, `tests/test_privacy57.py`, `tests/test_readiness57.py`
- `tools/benchmark_phase57.py`
- `docs/reports/phase-5-7-repair.md`, `docs/reports/phase-5-7-results.md`

The supplied brief, original desktop report and phase5-real-results.json were already present and remain unchanged.
