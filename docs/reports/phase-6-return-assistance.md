# Phase 6.1–6.3 · Local return assistance

**6.0.2 · extension 24 · experimental checkout · 23 December 2026.** [Quick test instructions](../verification.md#quick-test). Keep assistance Off on personal desktops until the [owner checks](../verification.md#return-assistance) pass. No Phase 6.4 or later work was added.

## Version 24

[Broader observation](../../README.md#broader-observation) is opt-in for one session. It allows filtered browser and terminal window titles and an explicitly marked window without a tab ID. A private window with no detectable private signal can expose its title. The switch starts fresh. Turning it off pauses and clears live observations. It never authorizes page content, terminal text, credentials, extra history or external sharing.

The headless test uses two GTK windows for the window return and synthetic tab identities for the strict return path. Separate service tests cover a fictional browser and terminal, changed titles, denied PID access, restricted projections and reset. Live application coverage remains unverified.

## Version 23

The installed 6.0.0 desktop code listed only Off and Test quietly in Settings. The service and schema supported cue mode. Earlier tests wrote the setting directly, bypassing the missing dropdown entry. Settings now exposes all three modes. Quiet evaluation deliberately shows no reminder. The GTK regression changes each option through the dropdown and clicks the three test buttons.

Quick test is an explicit temporary operation. It keeps the current observation permissions and the shared display budget. The panel displays verified capability, then elapsed time during departure and return. Desktop shows the most recent label-free capability and a reason for suppression. A diagnostic check itself cannot authorize a cue. The service retains no extra activity text. See [architecture](../architecture.md#return-diagnostics-and-quick-timing).

Two failing tests reproduced a missed tab nested inside presentation containers and a tab switch without a window-title change. The accessibility scan now handles bounded wrappers. For a verified switch the service distinguishes a different reference from changed content under the old reference. The latter still cancels the match. Saving notes while Settings owns focus preserves an existing valid binding and cannot create one.

The new GTK accessibility check uses a private bus, Xvfb and a synthetic native notebook. Plain GTK tabs exposed a readable selection without a stable identifier. Adding explicit accessible IDs to the fixture produced a repeatable reference. No conclusion about support in a specific installed app follows from that check. Browser, protected and title-only items remain manual.

A third failing regression covered re-marking a tab that gained an identifier after the user marked its label. An explicit re-mark can confirm the ID on the same event with the same app, window, title and label. The note and original mark time survive. Background enrichment alone cannot upgrade the marker.

### Verification for version 23

The four suite variants each ran the same 413 Python tests successfully. The commands below use disposable data. The GTK 3 notebook check uses a separate accessibility bus. The headless GNOME 46 test uses synthetic selected-tab data and a simulated provider. It waits for the actual 15-second panel countdown and three-second stability check, then checks the dot, retained focus, keyboard Review, Why and cancellation. The regular ten-minute path uses a simulated clock. No installer, model, user history, keyring or desktop configuration change is required to test these fixes.

```bash
TMPDIR=/dev/shm bash test.sh
TMPDIR=/dev/shm bash test.sh --settings
TMPDIR=/dev/shm bash test.sh --bus
TMPDIR=/dev/shm bash test.sh --shell
/usr/bin/python3 -B -m tools.benchmark_returns
```

One repeat of the isolated desktop timed out at the outer test deadline. That run did not record a stage. The runner now records the last check, bounds its activity requests and allows for compositor startup and real-time countdowns. The cause of the earlier timeout remains unconfirmed. Subsequent isolated runs passed. In one run the GNOME scenario took 38.38 seconds. The service used 38.23 MiB RSS and 0.20 CPU seconds since launch. The entire compositor used 260.14 MiB RSS and 1.83 CPU seconds, including software rendering. A separate synthetic 1,000-decision run measured 0.0207 ms at the 95th percentile.

Real app support and real-session safety remain [owner checks](../verification.md#return-assistance). The old generic unsafe counter cannot identify which safety check failed in a previous session.

## Version 22 baseline

The following baseline results describe the earlier implementation and its disposable fixtures. The service tests selected cue mode directly.

### Safety and test isolation

One early direct run of the new service fixture mocked history preferences but omitted an isolated data root. Archive checks for an existing database even with recording disabled. Its Writer started against the default history location and the assertion expecting no writer failed. Startup can open SQLite, check the schema and purge expired rows. The test made no request for personal records. I did not inspect the database or its contents and cannot establish whether startup changed it. The corrected fixture sets temporary configuration and data roots and fails on any attempt to create a writer. The full runners use disposable profiles.

No installer, updater, systemd action, settings change or observation was directed at the installed desktop. No credentials or hosted services were used. The only real model used was the already available local BGE worker on fictional inputs. No downloads, calibration saves or Ollama changes. Headless Shell, GTK, D-Bus, synthetic editor and backend processes ran in separate test environments.

### Before and after

Version 21 could revisit a live window and tab with a new event ID. Manual recall and the marker survived, but the cosmetic welcome had no confirmed absence decision. The first two fake-clock tests failed because the new decision module was absent. Version 22 requires strong selected-tab evidence, a live anchor and 600,000 ms of permitted active absence followed by 5,000 ms of stable return. The shell retains manual recall when automatic evidence is insufficient. Review reads permitted local fields only.

Independent synthetic service runs using the return_sequence fixture produced the following counts. Shown in this table means an injected successful display acknowledgement. The separate compositor test verified a mapped actor.

| Scenario | Eligible | Would show | Blocked by budget | Shown | Ignored | Reviewed |
|---|---:|---:|---:|---:|---:|---:|
| Off | 0 | 0 | 0 | 0 | 0 | 0 |
| Test quietly | 1 | 1 | 0 | 0 | 0 | 0 |
| Cue with Review | 1 | 0 | 0 | 1 | 0 | 1 |
| Cue with expiry | 1 | 0 | 0 | 1 | 1 | 0 |
| Session limit reached | 1 | 0 | 1 | 0 | 0 | 0 |

Expiry is an unknown response. A short absence, lookalike, missing identifier or conflicting label never became a candidate. No model dispatch was required.

### Verification

Commands ran from the checkout. The four full runners repeated the same 404 Python tests and included the Node and GJS simulations. All four passed on the final run. The first baseline had one stale 58-file assertion in test_english58. The first private bus run exposed an incomplete Panel double in transport.js. Both were corrected. The service fixture also needed a permissions mock before the data-root correction above.

```bash
/usr/bin/python3 -B -m unittest tests.test_timeline tests.test_context tests.test_activities tests.test_events tests.test_accessibility tests.test_adapters
/usr/bin/python3 -B -m unittest -v tests.test_proactive
TMPDIR=/dev/shm bash test.sh
TMPDIR=/dev/shm bash test.sh --bus
TMPDIR=/dev/shm bash test.sh --settings
TMPDIR=/dev/shm bash test.sh --shell
/usr/bin/python3 -B -m tools.check_bge --synthetic
/usr/bin/python3 -B -m tests.english_acceptance -v
/usr/bin/python3 -B -m tests.short_title_acceptance -v
/usr/bin/python3 -B -m tools.evaluate_english --backend bge --synthetic
TMPDIR=/dev/shm /usr/bin/python3 -B -m tests.shell_smoke --switch
TMPDIR=/dev/shm /usr/bin/python3 -B -m tests.shell_smoke --capture
TMPDIR=/dev/shm /usr/bin/python3 -B -m tools.benchmark_returns --idle
git diff --check
```

- The six existing modules passed 34 tests before the extra activity test and 35 after it. All seven reducer tests passed. The final baseline took 19.32 seconds for Python. Both schemas compiled. GTK ran under Xvfb. No requested runner was skipped.
- The existing BGE model returned 384-dimensional vectors. Seven English and two short-title acceptance tests passed. Default discovery remained 9/9 complete groups. The original broad replay remained 14/18 exact automatically with agreement on 7/9 sets. Separate correction tests passed. The three duration examples were 376, 270 and 360 seconds both before and after available corrections. No claim of perfect retrieval.
- The separate 54-title capture passed in order with 242.803 seconds total during integration. The first two-window switch run timed out on the first approved title. A rerun passed both in 8.895 seconds. The initial timeout remains unexplained. These are observation regressions, not 54 reminders.
- The final headless Wayland run used a GTK fixture, injected AT-SPI results and a 600-second offset only in the disposable service. The actual service dispatch, D-Bus traffic, five-second timer, mapped dot, editor focus, panel action, keyboard Review and cancellation by Off ran together. It used menu activation programmatically. Physical dot targeting and native accessibility IDs still need owner testing.

### Coverage and limits

| Acceptance | Evidence and remaining checks |
|---|---|
| R01–R03 | Off, evaluation and cue service tests, 599999/600000 and 4999/5000 ms, duplicate and expired calls. |
| R04–R07 | Wrong window, same-window tab switch, missing and changed labels, stale enrichment, explicit links, goal-only Review and conflicting assignments. Actual accessibility ID reuse and rapid monitor changes need live verification. |
| R08–R09 | Simulated unsafe conditions, sharing cancellation, private gaps, history-off positive, existing history permission and persistence tests. Verify each safety condition during a visible cue and title/note saving disabled on a real desktop. |
| R10–R12 | Shared login/return contention, deferred activity commit, abort, idempotence, session cap, cooldown, expiry, snooze and mode reset. A simultaneous real login and group suggestion needs live testing. |
| R13–R15 | Unmark, goal finish, revocation, policy and registry loss, busy model, wrong caller, oversized and extra fields, guessed token and forbidden labels. Exercise expiry during an open real Review, private browser variants and destructive lifecycle cases only in a disposable account. |
| R16–R18 | No-anchor negatives, isolated offline path, static indication, keyboard, Escape, input recovery and simulated monitor tests. No universal meeting, private-window or typing detection. Verify screen readers and physical multi-monitor input separately. |
| R19–R20 | 1,000 cancellations with timer and signal counts returning to baseline, 50 reloads, service replacement and disposable upgrade/rollback. Real crash during acknowledgement, mixed running builds, suspend, reboot and wall-clock changes remain owner checks. |

### Resources

AMD Ryzen 5 5600G. Separate private session buses ran the frozen v21 and development services idle for 60 seconds each. Process CPU measured 0.00% for both at process tick resolution. RSS was 37,808 and 38,208 KiB respectively, a 400 KiB increase. This samples idle services with no active reminder. It does not bound peak usage during everyday work. The synthetic 100-span decision benchmark measured 0.0262 ms p95 across 1,000 cycles and 0.0194 ms on repeat. It times final acceptance and decision only. Shell rendering and IPC are outside that timing.

The final disposable Shell reported 262.70 MiB RSS and 1.86 CPU seconds since launch. The service reported 38.11 MiB and 0.23 CPU seconds. Input, drag recovery, focus and keyboard checks passed. Frame latency, full-day memory drift and real reminder usefulness remain unmeasured.

## Owner update and recovery

Save work and pause observation while keeping saved history. Review [the checklist](../verification.md). For an existing installation run the following as the desktop user.

```bash
cd ~/Programs/Doodle
bash doctor.sh
bash update.sh
```

Sign out and back in, then run `bash doctor.sh` and `gnome-extensions info where-was-i@companion.local`. Confirm version 24 and select Off before checking access. An upgrade keeps the saved mode. Follow the [owner sequence](../verification.md#return-assistance).

Choose **Desktop → Check-in and suggestions → Help me resume → Off** to cancel reminders immediately. For a binary rollback, pause first. From the version 22, 23 or 24 checkout with the original Git history available, run the following.

```bash
cd ~/Programs/Doodle
git cat-file -e 63304940020d246ab1851ee47ac5cf54f4635b80^{commit}
/usr/bin/python3 -Bs manage.py rollback-v21
```

Sign out and back in. Verify extension 21. The newer checkout will differ from the restored installation. The old 5.8.5-to-5.8.4 patch is unrelated to this downgrade.

The first temporary uninstall/reinstall rehearsal refused an existing directory containing an unrelated file. The dedicated reverse update reads the frozen Git blobs and checks the installed manifest before changing owned files. A temporary harness ran the original v21 installer, v22 update and reverse update with desktop commands mocked. The original 58-file manifest matched exactly after the 59-file package was reversed. Unrelated files and synthetic history/configuration sentinels survived. The development command was `PYTHONPATH=. /usr/bin/python3 -B /tmp/rehearse6.py` using a temporary pre-edit source snapshot. The retained management tests also cover version sets, extra files and rollback ownership. No live rollback was performed.

## Files changed

Combined checkout changes since version 21, excluding the supplied project brief.

- README.md
- companion/accessibility.py
- companion/activities.py
- companion/events.py
- companion/history.py
- companion/hybrid.py
- companion/proactive.py
- companion/service.py
- companion/settings.py
- companion/summaries.py
- companion/timeline.py
- docs/README.md
- docs/architecture.md
- docs/manual-tests.md
- docs/reports/phase-6-return-assistance.md
- docs/verification.md
- gnome/character/bubble.js
- gnome/character/character.js
- gnome/character/conversation.js
- gnome/character/interaction.js
- gnome/extension.js
- gnome/metadata.json
- gnome/observer.js
- gnome/panel.js
- gnome/schemas/org.gnome.shell.extensions.where-was-i.privacy.gschema.xml
- manage.py
- test.sh
- tests/accessibility_smoke.py
- tests/adapter.mjs
- tests/character.mjs
- tests/dbus_smoke.py
- tests/manual/index.html
- tests/observer.mjs
- tests/settings_smoke.py
- tests/shell_smoke.js
- tests/shell_smoke.py
- tests/test_accessibility.py
- tests/test_activities.py
- tests/test_english58.py
- tests/test_management.py
- tests/test_proactive.py
- tests/test_service_v2.py
- tests/transport.js
- tools/benchmark_returns.py
