# Doodle 6.6.1 · Stabilization repair report

**Extension 28 · 25 December 2026 · Baseline `6.6.0` (extension `27`) → `6.6.1` (extension `28`, commit `fa196d4`)**

This report records the `6.6.1` stabilization repairs performed before the Phase 6 completion release (`6.7.0`, extension `29`). No installed desktop application, personal history, credentials, or external AI providers were touched during verification.

## Root causes identified & repaired

| Defect | Root cause | Fix in `6.6.1` |
| --- | --- | --- |
| One-click panel erase | `gnome/extension.js` called `_phase.forget({everything: true})` → `panel.js` synthesized `confirm: true` → `history.py` executed bare `confirm: true` and auto-ran legacy `pending-erase`. | Separated **Pause observation**, **Clear current session**, and **Delete saved history…** (opens Settings → History). Enforced two-step `prepare-forget` → `confirm-forget` one-use UUID ticket below the UI, bare `op='forget'` fails safe, legacy `pending-erase` quarantined on startup while retention purge remains active. |
| Panel `confirm-forget` active-mode expiry (found in audit) | `gnome/panel.js` called `this.owner._setMode('off')` *before* sending `confirm-forget`, bumping `archive.epoch` so `confirm-forget` expired every active-mode deletion; `history.py` fallback also checked stale `data.op === 'forget'`. | Fixed in the working tree immediately after `fa196d4` (included in `6.7.0`): send `confirm-forget` first (while `history.py` resets the service atomically), then call `_setMode('off')` on reply; fixed reconnect-check wording and added `quarantined` boolean flag + scope-specific dialog copy in `settings.py`. |
| Overview race in `--capture` | `tests/shell_smoke.js` called `Main.overview.hide()` without waiting for hidden/grab-free/focused state, and kept pointer fixed at `(640, 400)` so Mutter hit its 60 s idle timer after visit 12. | Added guarded `ensureReadyForInput()`, `waitWithDiag()`, `O01` negative Overview canary (`OVERVIEW_BLOCKED_CANARY` checked in SQLite too), and alternating interior pointer motion (`640 ± 10, 400`) inside the active loop. |
| `"Summarize my day"` showed 0 with empty live session | `conversation.js` sent `{action: 'summary'}` with empty question → `answers.py` only added `'today'` for narrow `topic == {'day'}` → fetched empty live session. | Routed daily button through `{action: 'search', question: 'Summarize today', fromBubble: true}` and unified `today`/`yesterday`/`session` scope resolution in `answers.py`. Disabled history refuses to fabricate a zero day. |
| Named vs broad BGE divergence (E01/E02/E03/E05/E06/E08) | `bge_named()` ignored coherent groups already found by `bge_groups()`, demanded `cutoff + margin` on solo-anchor secondary members (E05 piano), skipped `resolve_rivals()` for named queries, and depended on lexical-vs-chronological batch ordering in ONNX float32. | Added `group_query_cosine()` (unit-normalized sum cosine) without modifying built-in `POLICY['bge']` `(0.623, 0.653, 0.055, 0.52)`. Skipped Rule A group expansion on explicit `name.ext` filename queries (`test_postcard_timing` = `9, 3, 6`), ran `resolve_rivals()` on named queries too, and sorted label batches before `matrix()`. |
| Two-budget silent combine & missing `"right before this"` anchor | Common-token ambiguity guard only ran at `len(core) >= 3`; UI-only recall omitted `anchorEvent` and `'right'` stayed in `query.topic`. | Generalized bare-modifier ambiguity check to `len(distinct_core) >= 2` (unique single modifiers per title); resolved `Both`, `all [count]`, `the other one`, and unique modifiers via `pending_choices`; passed validated `anchorEvent` and stripped `'right','just','immediately'`. |
| Awkward replies & lost provider error types | `replies.py` wrote `"I first saw it is ..."`, left app suffixes, and guessed errors from warning text. `hybrid_worker.confirm` missed `nonlocal outcome` (fixed post-`fa196d4` in `6.7.0`). | Rewrote `replies.py` with `VALID_OUTCOMES`, `OUTCOME_MESSAGES`, `display_label()`, date-aware `_when_text()`, and singular/plural fixes; emitted typed `outcome` codes from `hybrid_worker.py`. |
| `"Where did I leave off?"` routed to `'when'` | `answers.py` mapped `'where' + {'leave','left'}` to `'when'` and left `'off'` in `keywords()`. | Fixed post-`fa196d4` (in `6.7.0`): route to `'last'`, strip `'off'` with `'leave'`/`'left'`, and honor `prefer_mark` for `'leave'`/`'left'`. |

## Before-and-after local BGE replay (`tests/fixtures/everyday-661.json`)

Real offline local BGE Small English CPU (`ea104dacec62c0de699686887e3f920caeb4f3e3`, 384-dim, empty live session, temporary SQLite, exact service-ref mapping in `6.6.1+`):

| Sequence | `6.6.0` exact | `6.6.1` exact | P | R | fp_s | fn_s | follow-up | p50 / p95 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `cold_named` | 6/12 | **11/12** | 1.000 | 0.972 | 0 | 120 | 11/12 | 293.0 / 340.2 ms |
| `cold_paraphrase` | 9/12 | 9/12 | 0.968 | 0.833 | 30 | 720 | 9/12 | 294.7 / 325.4 ms |
| `broad_to_named` | 11/12 | **11/12** | 0.972 | 0.972 | 30 | 120 | **22/24** (was 17/24) | 281.7 / 309.4 ms |
| `named_to_broad` | 6/12 | **11/12** | 1.000 | 0.972 | 0 | 120 | 11/12 | 271.2 / 321.5 ms |

E05 (piano) and E08 (travel) pass in both directions. Remaining misses (without altering `POLICY['bge']`): E01 (`moving apartment`) puts pos 1 in `poss=[1]` (`240 s` vs `360 s`) on `cold_named` and `named_to_broad` (passes on `broad_to_named`); `cold_paraphrase` misses E01, E03 (+30 s pos 4), and E04 (empty).

## Headless GNOME & test results (`6.6.1` pre-`6.7.0` run)

- `bash test.sh --guard`: PASS; unknown flag `--bogus` now exits `2`.
- `bash test.sh --bus`: **501/501** Python tests OK + GJS pipe + private D-Bus + headless GJS transport.
- Node.js v24.18.0 suite: **41/41** PASS.
- `tools.check_bge --synthetic`: ready (`CPU · 384 dimensions · [0.55056, 0.6697]`).
- `tests.english_acceptance -v`: **7/7 OK** (`test_postcard_timing` = `9, 3, 6`).
- `tests.short_title_acceptance -v`: **2/2 OK**.
- `tools.evaluate_english --backend bge --synthetic`: `held-out/service` **12/12** (P=1.0, R=1.0), `held-out/discovery` **12/12** (P=1.0, R=1.0), `default/D1-D9` **9/9** (P=1.0, R=1.0).
- `tests.everyday_acceptance` invariances: **6/6 PASS** (renamed apps E05/E08, equal lengths, long irrelevant, swapped lengths, live-only).
- Headless GNOME Shell 50.1 Wayland: `--shell` PASS (`59.93 s`, Shell RSS `231.61 MiB`, Service RSS `44.12 MiB`), `--away` PASS (`56.53 s`), 3× `--switch` PASS (`18–19 s`, `2/2` ordered titles, `8.995 s`, `0.00%` paused CPU), `capture-1` PASS (`289 s`, `54/54` ordered foreground titles, `253.768 s`, `0.00%` paused CPU, `committed: 53` before final pause flush commits row 54). `capture-2` was cancelled when the superseding Phase 6 request began.
- `bash test.sh --settings`: **SKIP** (`xvfb-run` and `xauth` not installed in `/usr/bin:/bin`).

## Rollback warning & owner commands

> [!CAUTION]
> `docs/reports/6.6.0-to-6.5.0.json` supports `manage.py rollback-v26`, which reverts to `6.5.0` (extension `26`). Because `6.5.0` contained the legacy one-click panel erase path, use rollback **only** as an emergency downgrade, never as a normal recovery step. From `6.7.0` (extension `29`), prefer `manage.py rollback-v28` to restore `6.6.1`.

See [phase-6-complete.md](phase-6-complete.md) for current owner update and verification commands.
