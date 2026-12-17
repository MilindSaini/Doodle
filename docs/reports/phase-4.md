# Doodle Phase 4.1 · version 8

Implemented in the working tree. The existing desktop installation was left untouched. No live bus, real activity, keyring, provider or system settings were used. This report supersedes the RAM-only descriptions of earlier phases.

## What changed

| Files | Responsibility |
|---|---|
| `gnome/extension.js`, `gnome/panel.js`, `gnome/metadata.json`, privacy schema | Consent, idle and focus verification, separate pause and erase actions, stale-reply protection and history commands over the existing settings pipe |
| `companion/service.py`, `companion/history.py`, `companion/timeline.py` | Shell-owner authentication, live-policy checks, one asynchronous writer, startup reconciliation, note edits, capture boundaries, reviewed Ollama topics and SIGTERM verification |
| `doodle_memory/` | Supplied SQLite, worker and tracker library with integration changes for policy cleanup, marker references, edit and deletion scopes. Demo and CLI remain source-only |
| `companion/settings.py` | History consent, collapsed recovery, calendar days, estimated totals, 20-entry cursor pages, literal search, marked-only and bounded recall, deletion confirmations |
| `manage.py`, `systemd/` | Version 7 manifest upgrade, one installed runtime library, schema compilation and optional same-version cleanup. Existing graphical service and five-second stop budget retained |
| `test.sh`, `tests/test_archive.py`, `tests/test_management.py`, `tests/adapter.mjs`, `tests/transport.js`, `tests/dbus_smoke.py`, `tests/settings_smoke.py` | Temporary XDG locations, synthetic fixtures, isolated input, restart, UI, rollback and package checks |
| `README.md`, `docs/architecture.md`, `docs/project-context.md`, `docs/manual-tests.md` | Consent, operation, deletion, deployment, rollback and remaining verification |

## Results

Both `bash test.sh --bus` and `bash test.sh --settings` passed. They repeat the common suite. Counts below are unique checks across those runs.

- 84 main Python tests, 9 replay tests and 32 supplied memory and recovery tests passed (125 total). Coverage includes default-off storage, a failed open with usable live recall, app revocation, stale reads, session deletion, provider isolation, midnight, migration, expiry, forced termination and staged imports after a version 7 upgrade.
- 24 JavaScript simulation groups, the GJS settings pipe and seven private-bus integration groups passed. The private bus used a synthetic Shell owner and real service processes, including a final shutdown challenge, service replacement and reopened marker and note checks.
- GTK4 under Xvfb exercised in-memory settings, plain-text history, recovery and clearing with mock providers. The software renderer reported unavailable DRI3 acceleration.
- The supplied synthetic reboot demo showed 600 seconds in one editor row, 120 seconds foreground plus 480 seconds idle in a browser, and zero time during 12 hours powered off. The separate confirmed-shutdown test recovered 613 seconds after an extra 13-second tail. These used controlled clocks.
- The supplied benchmark run from the project root against the integrated library used 10,000 fictional records. Database size was 4,055,040 bytes (3.87 MiB), insert CPU time 0.735 s, elapsed time 84.582 s, summary 4.8 ms and whole-process peak RSS 21.37 MiB. This measures the synthetic storage process only.

## Limits and verification

- Historical activity is plaintext, optional and restricted to saved access. No backfill. Activity is measured in whole seconds. Short visits and unconfirmed tails can be lost. Quiet reading can appear idle. Unknown time does not count as foreground. An expired segment is removed as a whole. A stopped computer cannot physically erase data until the store runs again.
- Without a responsive Shell at shutdown only committed and queued data survive. History never recreates windows or restores live markers. Notes edited from Settings attach to the corresponding confirmed marked interval. If no whole second of that marker was saved there is no durable row to annotate.
- Only synthetic and isolated tests were run for this release. Actual GNOME 46 install, real login, lock, suspend, idle and monitor transitions, logout/reboot, optional timer, provider inference and power use remain unverified. Follow the [manual checklist](../manual-tests.md).
- See [update instructions](../../README.md#update-an-existing-installation), [first installation](../../README.md#first-installation-and-removal), [privacy and retention](../../README.md#seven-day-history) and [rollback](../../README.md#optional-cleanup-and-rollback). Version 7 does not read history. Keep schema 1 code away from a schema 2 database.
