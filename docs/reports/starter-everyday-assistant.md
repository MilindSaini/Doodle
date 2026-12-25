# Doodle 6.6.0 · STARTER everyday assistant

**Extension 27 · 24 December 2026 · TARGET = STARTER (Stages A–C + applicable H checks)**

Built on top of Doodle `6.5.0` (extension `26`, commit `7ce2bc2`). All Phase 1–6.5 features, reminder timing preferences, quiet hours, scoped mutes, saved history and rollback deltas remain intact. The installed desktop application, personal history, credentials and system settings were not modified.

## What works

- **Stage A · Simplified character, panel & first run.**
  - Compact home card near the character with a privacy status badge (`Paused`, `App names`, `Titles`, `Broader`, `Example only`) and up to two contextual actions plus `More`.
  - First-use onboarding displays **Hi, I’m Doodle**, stays paused with zero grants/history/network calls, and offers **Try an example** (purely local, fictional `Balcony Garden` walkthrough) and **Choose what to remember**.
  - Friendly labels across the character and panel (**Remember this**, **Remove marker**, **Different task**, **Part of this task**, **Summarize my day**, **Review summary…**, **How do you know?**, **Technical details**).
  - GTK Settings pages organized around **What Doodle can see**, **History**, **Reminders & look**, **Session** and **Advanced**, preserving all existing controls, routes and the accessible fallback Ask form.
- **Stage B · Inline Ask composer inside Doodle.**
  - Persistent `St.Entry` composer slot separated from the replaceable header, content and footer slots so drafts, cursor position, text selection, IME state and keyboard focus survive ordinary refreshes.
  - `askDoodle()` opens the inline composer when Doodle is active with bubbles enabled outside fullscreen, falling back to GTK Settings otherwise.
  - Unicode code point validation (`1–300` code points, never silently truncated), empty-input error, double-submit guard while pending, `Tab`/`Shift+Tab` cycling, `Escape` dismissal, and safe focus restoration only when Doodle still owns focus and the original window is still focused.
  - Review views hide the composer and never auto-focus **Send once**. Inline follow-ups unsubscribe prior `Ready` signals before re-subscribing to avoid leaks.
- **Stage C · Pure reply contract & everyday routing.**
  - New stdlib-only `companion/replies.py` emits a structured `reply` view model alongside all existing response fields (`kind`, `message`, `qualification`, `next_step`, `source`, `evidence_refs`, `actions`, `coverage`, `review_required`) with a closed action allowlist.
  - `companion/answers.py` and `companion/hybrid.py` route `Where was I?` (marker + note first, then latest permitted visit), `What was I going to check?` (without hijacking summary questions containing “next step”), `right before …` (chronology never overridden by marker, with safe unambiguous substring matching), and `What did it say?` (honest `contents_unavailable` without inventing contents). Ambiguous results return structured `choices` (`[{label, question}]`).
- **Packaging & rollback.**
  - Version bumped to `6.6.0` / extension `27` across service, Shell, Settings, metadata and tests.
  - `V26` freezes the 60-file `6.5.0` package; `RUNTIME` adds `companion/replies.py` (61 files).
  - `docs/reports/6.6.0-to-6.5.0.json` stores a SHA-256-verified reverse delta supporting `rollback-v26` (plus chained `rollback-v25` and `rollback-v24`). No GSettings schema key changed.

## Not implemented in STARTER (disabled / future targets)

- Stage D (`TEXT`): reading highlighted text / visible excerpts from apps.
- Stage E (`AREA`): screenshot portal region capture and OCR.
- Stage F (`TASKS`): extended multi-activity switching beyond existing Phase 6.4/6.5 `activities.py` / `proactive.py` behavior.
- Stage G (`VISION`): image-capable model explanations.
- Attachment menu remains hidden until a source stage is implemented.

## New and modified files

### New
- `companion/replies.py`
- `tests/test_replies.py`
- `docs/reports/6.6.0-to-6.5.0.json`
- `docs/reports/starter-everyday-assistant.md`

### Modified
- `companion/answers.py`
- `companion/hybrid.py`
- `companion/service.py`
- `companion/settings.py`
- `gnome/character/bubble.js`
- `gnome/character/conversation.js`
- `gnome/extension.js`
- `gnome/metadata.json`
- `gnome/panel.js`
- `gnome/stylesheet.css`
- `manage.py`
- `tests/adapter.mjs`
- `tests/character.mjs`
- `tests/dbus_smoke.py`
- `tests/shell_smoke.js`
- `tests/test_english58.py`
- `tests/test_management.py`
- `README.md`
- `docs/README.md`
- `docs/architecture.md`
- `docs/verification.md`

No new dependencies, storage paths, permissions, or schema migrations were added.

## Verification results

| Check | Result |
| --- | --- |
| `bash test.sh --guard` | Passed |
| `bash test.sh --bus` (Python suite + GJS pipe + private D-Bus + headless GJS transport) | Passed — 485 Python tests OK in 20.882 s; all 11 D-Bus/GJS `PASS` checks |
| Node.js v24.18.0 syntax + simulations (`test-player.mjs`, `character.mjs`, `adapter.mjs`, `observer.mjs`) | Passed — 40 `PASS` lines (run separately because `test.sh` limits `PATH` to `/usr/bin:/bin`) |
| `bash test.sh --shell` (headless GNOME Shell 50.1 Wayland, incl. live `St.Entry` inline Ask) | Passed — wall 59.73 s; Shell RSS 239.40 MiB (peak 240.91 MiB, 2.96 s CPU); Service RSS 43.78 MiB (peak 43.78 MiB, 0.27 s CPU) |
| `bash test.sh --away` (headless GNOME Shell 50.1 Wayland away check-in) | Passed — wall 56.50 s; Shell RSS 240.23 MiB (peak 242.33 MiB, 2.89 s CPU); Service RSS 43.66 MiB (peak 43.66 MiB, 0.27 s CPU) |
| `bash test.sh --settings` (GTK4 / Xvfb) | Skipped — `xvfb-run` is not installed in `/usr/bin:/bin` |
| Physical desktop, multi-monitor, IME composition, 60 s idle CPU, 5-participant usability check (`H02`) | Unverified — pending owner desktop testing |

## Install / update & rollback (for the owner to run)

Do not run these with `sudo`. Pause observation while keeping saved history before updating.

```bash
cd ~/Programs/Doodle
bash doctor.sh
bash update.sh
```

Sign out of GNOME and sign back in, then verify:

```bash
cd ~/Programs/Doodle
bash doctor.sh
gnome-extensions info where-was-i@companion.local
```

To roll back to `6.5.0` (extension `26`) with byte-level verification:

```bash
cd ~/Programs/Doodle
/usr/bin/python3 -Bs manage.py rollback-v26
```

Sign out and back in after rollback.
