# Phase 6.4 · A quiet check-in while away

**6.4.0 · extension 25 · 23 December 2026**. Ready for controlled owner testing with fictional material. Keep the new option Off for general use until the [owner checklist](../verification.md#phase-64-owner-checks) passes. No installed application, personal history, settings, keys or models were used for these checks. No Phase 6.5 features are included.

## Baseline and ownership

The starting workspace was 6.0.2, extension 24, with uncommitted work beyond the older Git baseline. It already had Quick test, Broader observation, window fallback, return reminders, an automatic prompt budget and the animated character. The normal store could previously be selected by a test service inheriting the desktop environment. The impact of the earlier incident described in the [previous report](phase-6-return-assistance.md) remains unknown. No personal database was opened to investigate.

The runner now starts with an empty environment, private HOME, XDG and temporary directories, owner-only runtime, memory settings and no inherited bus, display or credentials. A private Shell uses its own temporary settings keyfile for cross-process preferences. An injectable service history root and a resolved-path test guard protect SQLite before open. A sentinel test runs before discovery. Use the runner for service tests.

The [architecture](../architecture.md#phase-64--check-in-while-away) describes the handoff. The existing timeline supplies identity and the activity book supplies explicit links. Python owns monotonic time and the single shared prompt budget. Shell owns last-moment safety checks, cancellation, feedback and the existing stationary dot. The service validates the action and nonce before releasing review details. A separate preference defaults to Off. There are no new grants, database tables, services, model calls, polling loops or package requirements.

## Before and after

| Check | Extension 24 | Extension 25 |
| --- | --- | --- |
| Python discovery | 419 passed after adding the isolation test to the prior 418 | 444 passed including the guard |
| Return-only Quick test | Headless synthetic tab return Review passed | Same path passed with away Off |
| Explicitly separate work | No check-in while away | One quiet evaluation in fake time. One visible dot in headless Shell before returning |
| Linked and unknown work | No away feature | Both yielded zero eligible offers in 20-minute fake-time controls |
| Existing privacy and approval | Broader observation and app grants present | Protected-window, permission, review and stale-reply regressions passed |

All 26 IDs were exercised in isolation. The table identifies the evidence for each pass. A reducer assertion measures eligibility, not rendered pixels. The suite does not run 26 independent desktop sessions. Native GTK and headless tests use disposable profiles and fictional content. Selected-tab references in the headless reminder flows are synthetic. The private GTK notebook accessibility test exercises actual AT-SPI separately.

| Case | Result | Evidence and scope |
| --- | --- | --- |
| A01 | Pass | Python and package fixture. Off by default, no new deadline, existing preferences retained. |
| A02 | Pass | Reducer rejects explicitly linked work. |
| A03 | Pass | Reducer keeps unknown titles silent. |
| A04 | Pass | Confirmation starts timing without credit for earlier work. |
| A05 | Pass | Normal eligibility boundary checked at 599,999 and 600,000 ms. |
| A06 | Pass | Quick boundary at 14,999 and 15,000 ms. Headless Shell also shows a dot before return. |
| A07 | Pass | Simulated Shell checks 2,999, 3,000, 60,000, negative and unavailable idle readings. |
| A08 | Pass | Fake time and Shell idle watch cover delayed pause and expiry. |
| A09 | Pass | Synthetic explicit pair links give 8 + 7 seconds, excluding the 2-second transition. |
| A10 | Pass | Interrupted 14 + 1 seconds cannot qualify. |
| A11 | Pass | One would-show, zero real slots. Last outcome survives focus change. |
| A12 | Pass | Returning before display permits the normal three-second return check. |
| A13 | Pass | Service dismissal suppresses repeat. Headless Review also yields no duplicate on return. |
| A14 | Pass | Service feedback, Undo and stale action checks. |
| A15 | Pass | Simulated break, manual recall, explicit end and expiry without catch-up. |
| A16 | Pass | Shared reservation, competing requests and abort tested deterministically. No desktop race benchmark. |
| A17 | Pass | Simulated cooldown, cap and mode change. |
| A18 | Pass | Synthetic gap, policy loss, unmark, cleanup, revision and owner invalidation reject old tokens. Observer fixtures cover protected windows. |
| A19 | Pass | Synthetic lookalikes, selection changes and session reset. Window identity remains weaker than tab identity. |
| A20 | Pass | Simulated safety vetoes, handler teardown, owner and lifecycle tests. Hardware sleep not exercised. |
| A21 | Pass | History off and titles unsaved. Spies found zero worker starts, credential stores, inference requests, socket connects or writer requests from the tested automatic path. |
| A22 | Pass | Headless focus, keyboard Review and Why. Actor and input fixtures cover cancellation, pointer loss, motion and monitor geometry. |
| A23 | Pass | Stopping Quick test rejects the old candidate and restores the 600-second threshold. |
| A24 | Pass | 1,000 simulated cancellation and mode cycles with resource assertions. Full extension lifecycle covered separately in JS, not 1,000 GNOME launches. |
| A25 | Pass | Fake normal database stayed unopened and unchanged. Missing configuration, symlink escape, exceptions and restart covered. |
| A26 | Pass | Temporary installation and stubbed service manager for upgrade and rollback. Simulated build mismatch hides the feature. |

## Reproduction

Run separately in the checkout. No online model or API key is needed.

```bash
bash test.sh --guard
bash test.sh
bash test.sh --bus
bash test.sh --settings
TMPDIR=/dev/shm bash test.sh --shell
TMPDIR=/dev/shm bash test.sh --away
TMPDIR=/dev/shm bash test.sh --switch
TMPDIR=/dev/shm bash test.sh --switch
TMPDIR=/dev/shm bash test.sh --capture
TMPDIR=/dev/shm bash test.sh --idle
```

The four main modes repeat discovery. They do not multiply the count of distinct tests. Final runs passed Python, Node simulation, GJS pipe, private D-Bus, GTK preferences, provider stubs, AT-SPI and headless GNOME. No final automated skips reported. The capture fixture received, accepted and started all 54 titles in order in 242.956 seconds. The last interval closed on pause, bringing the readback from 53 committed rows to 54.

### Failures and retries

- The first reducer tests lacked the new Away implementation. Initial service fixtures omitted an app grant and an accessibility stub. Both fixture problems were corrected without broadening real permissions.
- A runner edited during execution failed with exit 127 after the Shell assertions passed. Subsequent complete invocations passed.
- The two-window test passed in 8.894 seconds, then timed out waiting for the first approved title. The fixture now waits for mapping, requests activation and verifies focus. Two further runs passed in 8.897 and 8.892 seconds. The exact cause of the original timeout is unconfirmed.
- The first away dot exposed missing card icons. After an initial Review pass, remaining invalid icons and a nested GTK profile outside the test root surfaced. All four actions are now checked, JS errors fail the smoke test, and nested temporary files stay in the disposable root. Both Shell modes subsequently passed.
- A new assertion failed because focus changes could obscure the last outcome. The reducer now keeps the last completed reason separately from current status until reset. The test and subsequent regressions passed.

## Performance

AMD Ryzen 5 5600G. One paired comparison using an isolated service on a private bus, two seconds of startup, 60 seconds idle and 1,000 synthetic decisions per measured path. RSS is a process snapshot. CPU uses process tick deltas, so 0.00% means no measurable ticks in this sample. These are indicative single-run comparisons, not sustained user-session measurements.

| Measure | 6.0.2 | 6.4.0 | Change |
| --- | ---: | ---: | ---: |
| Idle service CPU | 0.00% | 0.00% | 0.00 percentage points |
| Idle service RSS | 37,976 KiB | 38,096 KiB | +120 KiB |
| Return decision p95 | 0.01852 ms | 0.02865 ms | +0.01013 ms |
| Away decision p95 | unavailable | 0.00785 ms | new |

The paired measurements met the proposed 1% idle CPU, 5 MiB incremental RSS and 5 ms decision targets. Another development sample measured 38,212 KiB idle. A 55.90-second headless away scenario used 0.26 CPU seconds for the service and 2.45 CPU seconds for Shell since launch. Their respective RSS readings were 38.23 MiB and 260.98 MiB. These include startup and software rendering. The paired benchmark preceded the final diagnostic label change.

## Owner-only update and rollback

Save work, close Settings and pause observation while keeping saved history. An update restarts a running service and loses live state. Run as your desktop user on supported GNOME Wayland. Investigate any unexpected installed-file warning before proceeding.

```bash
cd ~/Programs/Doodle
bash doctor.sh
bash update.sh
```

Sign out and back in. Run `bash doctor.sh` and `gnome-extensions info where-was-i@companion.local`. Expect extension 25 and build 6.4.0. Follow the [Quick test](../../README.md#check-in-while-away) and [verification checklist](../verification.md#phase-64-owner-checks).

To restore extension 24, first turn the new option Off, pause and close Settings. Keep this checkout and its rollback JSON together.

```bash
cd ~/Programs/Doodle
/usr/bin/python3 -Bs manage.py rollback-v24
```

Sign out and back in. Check `gnome-extensions info where-was-i@companion.local` for version 24 and confirm 6.0.2. Doctor from the newer checkout can report expected differences. The rollback verifies source and restored hashes and rebuilds the private schema. It does not downgrade SQLite, erase history or change saved grants.

## Remaining limits

Real editor identity, user permissions, ten active minutes, real lock and suspend, physical monitors, sharing indicators, live upgrade and usefulness remain owner checks. Three seconds without input cannot establish availability. Meeting detection is incomplete. Keep Broader observation off for sensitive work. Private browser detection can miss windows and terminal titles can expose paths. Pause before handling secrets. A window match cannot distinguish identical titles in the same window. No positive assessment of personal accuracy follows from these fixtures.

## Files changed relative to the starting workspace

### Modified · 26

- `README.md`
- `companion/history.py`
- `companion/proactive.py`
- `companion/service.py`
- `companion/settings.py`
- `docs/README.md`
- `docs/architecture.md`
- `docs/manual-tests.md`
- `docs/verification.md`
- `doodle_memory/store.py`
- `gnome/character/conversation.js`
- `gnome/extension.js`
- `gnome/metadata.json`
- `gnome/panel.js`
- `gnome/schemas/org.gnome.shell.extensions.where-was-i.privacy.gschema.xml`
- `manage.py`
- `test.sh`
- `tests/adapter.mjs`
- `tests/character.mjs`
- `tests/dbus_smoke.py`
- `tests/manual/index.html`
- `tests/settings_smoke.py`
- `tests/shell_smoke.js`
- `tests/shell_smoke.py`
- `tests/test_management.py`
- `tools/benchmark_returns.py`

### Created · 4

- `tests/test_away.py`
- `tests/test_isolation.py`
- `docs/reports/6.4.0-to-6.0.2.json`
- `docs/reports/phase-6-4-away-check-in.md`
