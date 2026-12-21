# Phase 5.8 English retrieval · version 16 · build 5.8.0

**Evaluation build. Keep the previous backend choice.** There is no real BGE quality result yet. Live private-window protection remains a release blocker. No changes were made to the installed desktop, personal history, credentials, Ollama or model files.

## Baseline and failure analysis

The working tree started at `d145180e2b24f10a15f2f277a67f8f4ba9857f3b` with 52 modified and 12 untracked files, including version 15 work, prior reports and the new brief. No AGENTS.md was present. I compared against a snapshot of those files. Git HEAD alone does not reproduce that baseline. The isolated baseline passed 331 Python tests plus the default JS and GJS checks. Two new regressions initially failed because uncertain duration and Undo after a follow-up were missing.

The previous live readiness result and MiniLM comparisons are historical evidence. Their numbers cannot establish current BGE quality. The previous ranker scanned up to 100 candidates, embedded 12 distinct eligible labels and applied 0.45 to the semantic ranking list. The resolver received the scores separately. It required 0.75 query similarity plus 0.72 seed agreement for a seeded inference. Without a seed it required 0.82 query similarity. Four visible examples were a different limit. Those gates explain why an embedded row could contribute no time. Broad questions also relied on a topic-free question embedding.

In the five-visit photography reproduction, all five titles passed the fictional gate, pool and batch. The two literal matches survived. The camera titles at 0.345 and 0.452 both missed the old membership threshold. A replay using reconstructed vectors now keeps their combined 182 seconds possible. This checks decision plumbing only. Pair scores cannot be reconstructed from the five historical query scores. Excluding the 131-second visit after confirmation gives 245 seconds. Undo restores 376, including through an intervening duration question. The old approval and citation validator already handled the plural “topics” in this checkout. A targeted regression and the simulated solar replay confirmed it.

The [architecture](../architecture.md#phase-58--english-retrieval-version-16) explains the versioned English route, bounds and worker. Retrieval and review are independent. No change to SQLite schema 3 or observation permissions was needed. Browser titles and selected labels remain suppressed even for ordinary windows. Old detailed rows stay hidden. The new model accepts only eligible labels after filtering. A failed model cannot select a different model. The private BGE pipe carries ordinals and compact scores. The ranking child returns references and decisions. No vectors are kept across questions.

## Offline results

The [machine-readable pilot](phase-5-8-keywords.json) covers 34 positive sessions across 17 subjects, two negatives and one ambiguous case. Development has six subjects, validation five and held-out six. Each subject has two related sessions kept together. Timing used temporary SQLite, a fixed fictional clock, normal GLib callbacks and inline ranking. Tests of actual subprocess transport and rendering ran separately. These are small, deliberately structured fixtures. Held-out results measure these subjects only.

| Fictional sequence | Automatic keyword seconds | After scripted user corrections | Target |
|---|---:|---:|---:|
| Photography | 194 | 376 | 376 |
| Bread preparation | 135 | 270 | 270 |
| Laptop with a notebook synonym | 240 | 360 | 360 |

The original laptop wording retained 360 seconds and two interruptions in the controlled test. In the revised fixture the synonym requires confirmation with keywords. Both interruptions appeared after confirmation. Nearby controls let people add missing visits. Time proximity alone adds no seconds. The 420-visit test retained 2,461 seconds, including 825 seconds for the early repeated activity, and 408 distinct eligible labels. Mock BGE used three batches of at most 16. Daily totals are exhaustive for the eligible interval. Semantic grouping is bounded.

| Held-out named metric | Service keywords | TF-IDF top four | FTS5 BM25 top four |
|---|---:|---:|---:|
| Eligible / embedded | 60 / 0 | 60 / 0 | 60 / 0 |
| Pool recall / recall at four | 1 / 0.667 | 1 / 0.667 | 1 / 0.667 |
| Precision / recall / F1 | 1 / 0.667 / 0.8 | 1 / 0.667 / 0.8 | 1 / 0.667 / 0.8 |
| Missed / extra seconds | 630 / 0 | 630 / 0 | 630 / 0 |

The service recovered 24 of 36 intended visits. All 12 named follow-ups preserved the automatic group with zero reranking. All 12 corrected totals matched. No named query required a clarification. Both negative sessions returned no accepted members. The ambiguous session withheld a combined total. Broad keyword discovery recovered none of the 36 held-out pairs and merged no false pairs. Pairwise F1 was zero. All 12 broad sessions lacked a usable group. The original nine subjects gave zero exact groups in 18 prompts and zero nonempty paraphrase agreements. This is a genuine offline limitation. Abstention is counted as a clarification in the pilot. None of these results proves improvement in real semantic retrieval.

| Timing boundary | n | Median ms | p95 ms |
|---|---:|---:|---:|
| First keyword service call | 71 | 17.292 | 17.930 |
| Repeat | 71 | 17.274 | 17.915 |
| Named follow-up | 34 | 11.527 | 12.191 |
| Sparse ranking alone | 37 | 0.052 | 0.078 |
| Build and query transient FTS5 | 37 | 0.431 | 0.523 |

FTS5 gave the same held-out named recall and cost more on five-label scopes. It remains an evaluation option. The prior 5.7 benchmark reported 17.13 ms median keywords, 35.45 MiB backend RSS and no recorded CPU tick over five seconds. The same compatibility benchmark here measured 16.74 ms, 35.83 MiB and no recorded idle tick over five seconds. A temporary 100-row keyword worker peaked at 22.61 MiB and used 0.09 CPU seconds. The English evaluation harness peaked at 48.84 MiB. These measurements exclude real model inference. The short idle sample cannot establish sustained CPU usage.

## Verification commands and gaps

Run in the checkout. The automated runs used disposable HOME and XDG paths, memory settings, a disabled normal bus and temporary storage. The UI tests start their own displays. The initial Shell run caught a missing local evidence label. Restoring that label fixed the display. A GTK test initially targeted the standalone preferences window. The corrected test checks the connected Session page and rejects a second click.

```bash
git status --short
git rev-parse HEAD
bash test.sh
/usr/bin/python3 -B -m unittest tests.test_english58 tests.test_privacy57
/usr/bin/python3 -B -m unittest tests.test_management tests.test_english58.Runtime
/usr/bin/python3 -B -m tools.replay_phase5
/usr/bin/python3 -B doodle_phase5_probe.py
/usr/bin/python3 -B -m tools.benchmark_phase57
/usr/bin/python3 -B -m tools.evaluate_english --backend keywords --synthetic
glib-compile-schemas --strict --dry-run gnome/schemas
bash test.sh --bus
bash test.sh --settings
bash test.sh --shell
git diff --check
```

All four final test modes passed 352 Python tests each, including 21 additions. The JS, GJS, private D-Bus, GTK and headless GNOME checks passed. The headless compositor peaked at 257.96 MiB RSS with 1.44 CPU seconds since launch. Its backend reached 36.76 MiB with 0.17 CPU seconds. These are whole process samples on a disposable desktop.

The targeted tests use controlled similarities and fake provider transports. A separate temporary monkeypatch exercised the evaluator's BGE comparison branches with artificial scores. No validation choice from these scores is used. The packaged child was also run from a temporary installed layout without the optional runtime. The disposable installer sequence verified 56 → 58 → removal → 56 files with a preserved history sentinel and mocked service management.

Both BGE commands below reported missing files. Complete [Section 12](../../Doodle-Phase-5.8-English-Codex-Context.md#12-owner-run-downloads-and-local-checks) yourself if desired. No dependencies were fetched. Run outside test.sh so the tool sees the owner-prepared model. MiniLM is a separate owner-only loopback comparison.

```bash
/usr/bin/python3 -B -m tools.check_bge --synthetic
/usr/bin/python3 -B -m tools.evaluate_english --backend bge --synthetic --trace
/usr/bin/python3 -B -m tools.evaluate_english --backend minilm --synthetic --trace
```

The optional comparison evaluates plain topic versus full question, score-only ranking, equal and weighted fusion, and group support. Development scores generate candidate breakpoints. Validation penalizes extra seconds threefold and pair errors separately. The evaluator freezes a candidate before the held-out split and leaves production settings unchanged. The two provisional policies in discovery.py are engineering starting points. The BGE configuration is Xenova INT8 revision `ea104dacec62c0de699686887e3f920caeb4f3e3`, 128-token matching tokenizer, CLS or named sentence output and L2 normalization. Tokenizer integrity relies on the owner's initial record. A distribution lock, real tokenizer and model checks, actual cold/repeat latency, whole-process cost, MiniLM comparison, private-window retest and authorized hosted generation are pending. No speed or reliability claim applies to those environments. No persistent cache was introduced.

## Owner-only rollout and rollback

Keep the previous trusted source directory available. This checkout had uncommitted changes, so do not assume an earlier commit is the same as your previous installation. Pause while keeping history, select Stay paused at login, save work and review the [manual checklist](../manual-tests.md). An update clears live recall and may restart the service.

```bash
cd ~/Programs/Doodle
bash doctor.sh
bash test.sh
bash update.sh
```

For a fresh installation use `bash install.sh` instead of update. Sign out and back in. On a fresh installation run `gnome-extensions enable where-was-i@companion.local`. Run `bash doctor.sh` again and check source equality. Confirm build 5.8.0 in Settings → Session when the service is active. Leave sharing off during verification. Changing Local search back to Keywords or MiniLM is the easiest rollback.

For full rollback the old updater cannot validate the larger manifest. Use the new uninstaller first only after verifying a trusted complete old source directory. This removes owned runtime files and the service link. History and optional model files stay separate. Keep observation paused.

```bash
cd ~/Programs/Doodle
previous="$HOME/Programs/Doodle-v15"
test -f "$previous/manage.py" && test -f "$previous/install.sh" && bash uninstall.sh && (cd "$previous" && bash install.sh)
```

Replace the example directory with your actual previous source location. After signing out and back in, enable the extension and run doctor from the previous directory. Keep private browsing paused until separately verified.

## Phase 5.8 file inventory

### Modified · 20

- `README.md`
- `companion/answers.py`
- `companion/hybrid.py`
- `companion/hybrid_worker.py`
- `companion/intelligence.py`
- `companion/service.py`
- `companion/settings.py`
- `docs/README.md`
- `docs/architecture.md`
- `docs/manual-tests.md`
- `doodle_hybrid/engine.py`
- `gnome/character/conversation.js`
- `gnome/metadata.json`
- `gnome/panel.js`
- `gnome/schemas/org.gnome.shell.extensions.where-was-i.privacy.gschema.xml`
- `manage.py`
- `tests/dbus_smoke.py`
- `tests/settings_smoke.py`
- `tests/shell_smoke.js`
- `tests/test_management.py`

### Created · 8

- `companion/bge_worker.py`
- `docs/reports/phase-5-8-keywords.json`
- `docs/reports/phase-5-8.md`
- `doodle_hybrid/discovery.py`
- `tests/english_sessions.json`
- `tests/test_english58.py`
- `tools/check_bge.py`
- `tools/evaluate_english.py`
