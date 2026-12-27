# Doodle 6.7.0 · Complete Phase 6 everyday assistant

> Historical report for the incoming checkout. Use the [6.7.1 audit and results](phase-6-delivery.md) for current behavior, measurements and limitations.

**Extension 29 · 25 December 2026 · Forward from `6.6.1` (extension `28`, commit `fa196d4`)**

Implements the full **Build now** scope of [Doodle-Phase-6-Complete-Implementation.md](../../Doodle-Phase-6-Complete-Implementation.md) inside the existing GNOME character, panel, GJS, GTK4, Python service, D-Bus contract, activity engine, SQLite store, and provider workers. Stops strictly before Phase 7 (no document/body reading, selections, screenshots, OCR, vision, whole-disk indexing, or app automation).

The owner's installed desktop application, personal history, credentials, system settings, and external AI providers were not touched.

## New user experience

- **First opening, zero observation required.** Clicking Doodle opens **“Hi, I’m Doodle. What would you like to remember?”** with the inline composer ready immediately (`Paused`), **Try an example** (local fictional walkthrough), and **Memory** — no mandatory access wizard and no dedicated Privacy button.
- **Session notes vs saved notes.** Explicit notes (`Remember to …`) ask before saving and offer **Save note · This session** (separate RAM collection, max 16 × 160 chars, zero SQLite/goal writes, never backfilled when history turns on later) or **Save note on this computer** (serialized through `Archive.writer`, preserves all existing goals and the active marker/selection, shows true local expiry, never claims success on writer failure).
- **One authoritative writer (`Answers`).** `hybrid-reasoning` (`off` / `ollama` / `nvidia` / `openrouter`) governs Ask independently of retrieval (`hybrid-backend`). Legacy `default_provider` never overrides Ask; conflicts surface a one-time notice under Answers. Three new opt-in privacy keys default to `false` on upgrades: `general-cloud-text`, `share-notes-cloud`, and `ollama-auto-local`.
- **General chat, drafts, and magic-word removal.** Independent general questions (`What is a terrarium?`, `Why do leaves change colour?`, `Explain how gravity works?`) skip desktop/SQLite lookup entirely. Plain typed activity questions no longer need magic words (`why`, `explain`, `suggest`). Rewrite/draft turns (`Can you turn that into a message?`) inherit their source's sensitivity and refuse silent online sharing when `share-notes-cloud` is off.
- **Safe Retry / Stop & Review → Ask.** Retry creates a new `attempt_id` on the same `turn_id` with original question/exclusions, requires a fresh review ticket online, keeps the prior valid answer visible as **`Earlier answer`** on failure, and never repeats writes/deletions/marks. Reminder review cards add an explicit **Ask about this** action while keeping opening Review zero-AI.
- **Simplified Settings.** Top-level pages organize around **Answers**, **Memory**, **Reminders & Appearance**, and **Session** (preserving all existing controls, routes, and accessible fallback Ask).

## Routing & correctness fixes made during this run

1. **`gnome/panel.js` `confirm-forget` active-mode expiry (P0).** `panel.js` called `this.owner._setMode('off')` *before* dispatching `confirm-forget`, which incremented `archive.epoch` and expired every confirmed deletion triggered while observation was active. Fixed to dispatch `confirm-forget` first (while `history.py` resets the service atomically after writing the v2 pending marker) and call `_setMode('off')` on reply; fixed stale `data.op === 'forget'` response/fallback checks and added reconnect-check wording.
2. **`companion/hybrid_worker.py` `nonlocal outcome`.** `transport()` lacked `outcome` in its `nonlocal` declaration, causing `timeout`, `rate_limited`, `auth_error`, `quota_error`, and `model_missing` to fall through to generic `transport_error`/`unverified`. Fixed.
3. **`companion/answers.py` `"Where did I leave off?"`.** Routed `'where' + {'leave','left'}` to `'when'` and left `'off'` in `keywords()`. Fixed to `'last'`, stripped `'off'` alongside `'leave'`/`'left'`, and extended `prefer_mark` so it matches marker + note first just like `"Where was I?"`.
4. **English magic-word gate removed (`companion/hybrid.py`).** Plain `search` questions now route through the active writer policy without requiring `"why"`, `"explain"`, or `"suggest"`, while keeping excluded items strictly absent from `observations`/`review` and keeping pure `duration`/`when` calculations local.
5. **Multilingual & activity-query protection (`companion/hybrid.py`, `companion/answer_policy.py`).** Removed bare `endswith('?')` general fallback and guarded Devanagari/Hinglish (`Aur kal?`), `contents` (`What is inside …?`), `relationship` (`What connects these?`), and noun-phrase `Explain lecture` so they stay on the activity/multilingual planner instead of being hijacked as general chat.
6. **Pre-dispatch & post-catalogue recheck (`companion/hybrid_worker.py`, `companion/hybrid.py`).** `generate()` re-verifies `authorized()` (config equality + deadline) after slow NVIDIA catalogue lookup before sending, and `_dispatch_gen()` rechecks `policy_rev` and `pending-erase`.
7. **Script & harness hardening.** `test.sh` now exits `2` on unknown flags instead of silently running the default suite; `tests/shell_smoke.js` alternates pointer motion inside active capture and checks `OVERVIEW_BLOCKED_CANARY` is absent from SQLite (`tests/shell_smoke.py`); `tests/everyday_acceptance.py` maps results by exact service refs plus 6 invariance checks.

## Trace table (fictional test requests, mocked/spy transports)

| Input (fictional) | Chosen writer | Actual writer | Approval state | Gen calls | Outcome |
| --- | --- | --- | --- | --- | --- |
| `"Remember to ask the studio whether Saturday clay is included"` (first use, paused) | `off` | `off` | none | 0 | `local_only` (`note_confirm`, then `note-save-session`) |
| `"What did I want to check at the studio?"` (paused) | `off` | `off` | none | 0 | `local_only` (recalled session note) |
| `"What is a terrarium?"` (empty history, `general-cloud-text=true`) | `nvidia` | `off` → `nvidia` | `review_required` → approved once | 0 before, 1 after | `valid` (exact validated prose shown; old ticket expired on retry) |
| `"Why do leaves change colour?"` (`ollama-auto-local=true`, verified) | `ollama` | `ollama` | `local_auto` | 1 | `valid` (zero hosted calls, zero activity fetch) |
| `"Explain how gravity works?"` (`verify_local` fails: cloud enabled) | `ollama` | `off` | `local_auto` blocked | 0 | `auth_error` (zero text sent to inference) |
| `"Can you turn that into a message?"` (local note, `share-notes-cloud=false`) | `nvidia` | `off` | blocked (`notes_cloud_off`) | 0 | `local_only` (no ticket, no leak) |
| `"Remind me at 6 pm to leave"` | any | `off` | none | 0 | `unsupported` (honest response, offers note/activity reminder) |
| Catalogue config changed mid-request (`nvidia`) | `nvidia` | `off` | revoked post-catalogue | 0 | `revoked` |
| Timeout after dispatch (`nvidia`) | `nvidia` | `off` | sent once | 1 | `timeout` / `unknown_dispatch` (no auto-resend) |

## Changed-file inventory (vs `6.6.1` commit `fa196d4`)

### New runtime modules (added to `manage.py` `RUNTIME`, 61 → 64 files)
- `companion/answer_policy.py`
- `companion/conversation_state.py`
- `companion/answer_contracts.py`

### Modified runtime, schema & packaging
- `companion/answers.py`
- `companion/history.py`
- `companion/hybrid.py`
- `companion/hybrid_worker.py`
- `companion/replies.py`
- `companion/service.py`
- `companion/settings.py`
- `gnome/character/conversation.js`
- `gnome/metadata.json` (`28` → `29`)
- `gnome/panel.js`
- `gnome/schemas/org.gnome.shell.extensions.where-was-i.privacy.gschema.xml` (3 new opt-in boolean keys, default `false`)
- `manage.py` (`V28`, `RUNTIME` 64 files, `rollback-v28`)

### Tests & tooling
- `tests/test_phase6_complete.py` (new)
- `test.sh`
- `tests/adapter.mjs`
- `tests/character.mjs`
- `tests/dbus_smoke.py`
- `tests/everyday_acceptance.py`
- `tests/shell_smoke.js`
- `tests/shell_smoke.py`
- `tests/test_english58.py`
- `tests/test_management.py`
- `tests/test_repair_661.py`

### Documentation & rollback deltas
- `README.md`
- `docs/README.md`
- `docs/architecture.md`
- `docs/verification.md`
- `docs/reports/6.6.0-to-6.5.0.json` (synced `fa196d4` → `7ce2bc2`)
- `docs/reports/6.7.0-to-6.6.1.json` (new, 11 entries vs `fa196d4`)
- `docs/reports/phase-6-6-1-repair.md` (new — repairs the previously missing report link)
- `docs/reports/phase-6-complete.md` (this report)

## Saved-data, permission & schema behavior

- **Zero SQLite schema changes** (existing plaintext version 3 database at `$XDG_DATA_HOME/doodle/history/history.sqlite3`, 168-hour retention).
- **Zero `ai.json` format changes** (`allow_cloud_activity=False`, `fallback='local_rules'` preserved).
- **3 new GSettings keys** (all `type="b"`, default `false` on install and upgrade): `general-cloud-text`, `share-notes-cloud`, `ollama-auto-local`.
- **Session notes** stay strictly in RAM (`ConversationState.notes`) and never enter SQLite or backfill when history is enabled.
- **Durable notes** write through `Archive.writer` (`save_goals`), preserve unrelated goals and the active marker/selection, enforce the 32-goal limit, and retain true earliest expiry.

## Measured verification results (real vs simulated)

| Check | Mode | Result | Key metrics / notes |
| --- | --- | --- | --- |
| `bash test.sh --guard` + `! bash test.sh --bogus` | Real isolation guard | **PASS** | Unknown flag exits `2` |
| `bash test.sh --bus` | Real Python + private D-Bus + GJS pipe + mocked providers | **PASS** | **508/508** Python tests OK (incl. `test_phase6_complete`, `test_repair_661` 16/16, `test_management` 27/27 w/ `rollback-v28` + `v26`/`v25`/`v24`) |
| Node.js v24.18.0 syntax + simulations | Simulated Shell/UI | **PASS** | **41/41** PASS (incl. first-use composer, `confirm-forget` ordering, `Ready` cleanup) |
| `tools.check_bge --synthetic` | Real offline local BGE CPU | **PASS** | `ea104dacec62c0de699686887e3f920caeb4f3e3`, 384-dim, scores `[0.55056, 0.6697]` |
| `tools.evaluate_english --backend keywords --synthetic` | Real offline keyword engine (`6.6.1` baseline) | **PASS** | `held-out/service` corrected 2/12 (P=1.0, R=0.111); `discovery` 0/12 |
| `tools.evaluate_english --backend bge --synthetic` | Real offline local BGE CPU (`6.6.1` baseline) | **PASS** | `held-out/service` **12/12** (P=1.0, R=1.0), `held-out/discovery` **12/12** (P=1.0, R=1.0), `default/D1-D9` **9/9** (P=1.0, R=1.0), child peak `130.73 MiB` |
| `tests.english_acceptance -v` | Real offline local BGE CPU | **PASS** | **7/7 OK** (`test_postcard_timing` = `9, 3, 6`) |
| `tests.short_title_acceptance -v` | Real offline local BGE CPU | **PASS** | **2/2 OK** |
| `tests.everyday_acceptance -v` | Real offline local BGE CPU (exact refs + invariances) | **PASS** | `cold_named` **11/12** (P=1.0, R=0.972, p50 `293 ms`), `cold_paraphrase` `9/12`, `broad_to_named` **11/12** (follow `22/24`), `named_to_broad` **11/12**, **6/6** invariances PASS |
| `bash test.sh --shell` | Real headless GNOME Shell 50.1 Wayland | **PASS** | Wall `59.53 s`; Shell RSS `229.39 MiB` (`2.75 s` CPU); Service RSS `45.67 MiB` (**+1.55 MiB** vs `6.6.1`, `0.28 s` CPU) |
| `bash test.sh --away` | Real headless GNOME Shell 50.1 Wayland | **PASS** | Wall `58.52 s`; Shell RSS `228.95 MiB` (`2.76 s` CPU); Service RSS `45.60 MiB` (`0.28 s` CPU) |
| `bash test.sh --switch` | Real headless GNOME Shell 50.1 Wayland | **PASS** | `19 s`; `2/2` ordered foreground titles (`8.997 s`); paused CPU `0.00%` over 5 s; RSS `47,616 kB` |
| `bash test.sh --capture` | Real headless GNOME Shell 50.1 Wayland | **PASS** | `288 s`; **54/54** ordered foreground titles (`254.147 s`); `OVERVIEW_BLOCKED_CANARY` absent from dispatch & SQLite; paused CPU `0.00%`; RSS `47,768 kB`; `committed: 53` before final pause flush commits row 54 |
| `bash test.sh --settings` | GTK4 / Xvfb | **SKIP (blocked)** | `xvfb-run` and `xauth` not installed in `/usr/bin:/bin` |
| Physical desktop, multi-monitor, IME pre-edit, 10-min idle CPU, 5-person usability test, live Ollama chat generation, live NVIDIA/OpenRouter calls | Not run | **UNVERIFIED** | Requires owner desktop / approved real provider |

## Remaining risks & honest limitations

- **`cold_paraphrase` stays `9/12`** and **`E01` (`moving apartment`) places pos 1 in `poss=[1]` (`240 s` vs `360 s`) on `cold_named`/`named_to_broad`** (passing on `broad_to_named`), because built-in `POLICY['bge']` `(0.623, 0.653, 0.055, 0.52)` was preserved untouched.
- **No live chat LLM was executed** (Ollama completion, NVIDIA direct, OpenRouter); all chat generation paths were verified with mocked/spy transports and byte-level contract validators.
- **No GTK4 `--settings` smoke run** (no `xvfb-run` in this environment); GTK changes were validated by Python import/syntax compilation, packaging checks, and pipe-protocol simulations.
- **Owner-side `GNOME Shell` 46 compatibility** is declared in `metadata.json` (`["46", "50"]`), while headless compositor tests ran on the installed **GNOME Shell 50.1**.
- **In-flight `confirm-gen` / `abort` on `generate()`** cannot recall bytes already transmitted over the network; the UI honestly reports `unknown_dispatch` and forbids auto-resend.
- **Broader-session titles** stay strictly excluded from history, activity groups, and model evidence.

## Owner update, verification & rollback commands

Do **not** run with `sudo`. Pause observation first (using **Pause observation**, not **Delete saved history…**).

```bash
cd ~/Programs/Doodle
bash doctor.sh
bash update.sh
```

Sign out of GNOME and sign back in, then verify extension **`29`**, service **`6.7.0`**, and Settings **`6.7.0`**:

```bash
cd ~/Programs/Doodle
bash doctor.sh
gnome-extensions info where-was-i@companion.local
systemctl --user status where-was-i.service --no-pager
```

### Tested rollback to `6.6.1` (extension `28`, preserves saved history)

```bash
cd ~/Programs/Doodle
/usr/bin/python3 -Bs manage.py rollback-v28
```

Sign out and back in after rollback. Note: `rollback-v26` reverts to `6.5.0` (extension `26`), which had legacy one-click panel erase — use only as an emergency downgrade.
