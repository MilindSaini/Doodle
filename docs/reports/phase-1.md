# Where Was I? — Phase 1 audit

**Historical audit** · This records the Phase 1 build. The [Phase 2 report](phase-2.md) covers the floating character and updated package.

**16 December 2026 · Repository changes tested · Live release verification pending**

The updated build has not been installed. The live panel, user service, GNOME settings and enablement links were left in place. No real observation was started. The existing desktop was inspected through read-only diagnostics. The [manual checklist](../manual-tests.md) is the remaining release gate.

## Why the service was dead after login

The installed unit matched the original repository file and had one link from `default.target.wants`. A user manager can outlive a graphical session. The systemd user journal and target activation timestamps on this machine establish the following sequence, in local time.

| Time | Evidence |
|---|---|
| 14:05:13 | The manager reached default.target. |
| 16:17:28 | The companion first started. |
| 16:21:05 | The graphical target stopped. GNOME ran gnome-session-restart-dbus.service and the user bus stopped and restarted. |
| 16:21:14 | The same manager reached graphical-session.target again. The default target still had its original activation time. No companion start occurred here. |
| 16:24:49 | The next service start corresponds to the reported manual recovery. |

The missing login trigger is confirmed. The reported SIGTERM is consistent with GNOME's logout and bus teardown. The available records do not identify the exact signal sender. The installed `gnome-session-shutdown.target` explicitly requests the bus restart to terminate session clients. Ordinary SIGTERM is treated as a clean service exit under the original restart policy. A watcher waiting for the service name cannot start a backend with no login job. See [systemd service restart rules](https://manpages.debian.org/bookworm/systemd/systemd.service.5.en.html).

## Findings and fixes

| Finding | Change |
|---|---|
| The original service followed the lifetime of the user manager. | Enable under graphical-session.target and use PartOf for stops. Order after graphical-session-pre.target. Keep Type=dbus and explicit per-user paths. |
| A clean external TERM or unexpected name loss could leave no provider. | Keep on-failure, additionally recover external TERM, return failure on bus-name loss, bound starts to five per 30 seconds with a two-second restart interval. A systemd stop remains intentional. |
| Initial Shell caller discovery can lag behind service name acquisition. A transient reset failure needed manual intervention. | Watch the unique owner and retry only the reset after 250 ms, 1 s and 4 s. Wait without polling if absent. Provide manual reset retry on exhaustion. Never replay a start request. |
| Old callbacks, incomplete resets and out-of-mode data could mislead the panel. | Retain serial invalidation, guard old watches, validate reply size, timestamp, type, permissions and all three places. Stop immediately on failures. Require empty paused state before reporting deletion. Validate request signature in Python. |
| Same-place signals repeated work and location changes could be missed. | Coalesce for 450 ms and skip acknowledged duplicates. Watch explicit monitor, workspace, minimize, fullscreen and class signals. Resample after overview. Serialize a close behind an outstanding call. |
| A known unsupported desktop ID could fall back to an allowed window class. | Only use class fallback for absent or synthetic window IDs. Check the allowlist before getting a title. Add private-tab filtering. Treat raw titles longer than 4096 UTF-16 units as gaps. Only 120 sanitized code points can be retained. |
| Sleep without lock could leave observation enabled. | Watch GNOME's prepare-for-sleep signal, detach activity listeners and reset. Resume and unlock stay paused. |
| Long labels lost detail and the failure status could imply an earlier session at first startup. | Use compact native submenus with wrapped details and theme colors. Distinguish connecting, unavailable, retry, reset, paused and observing states. Show deletion uncertainty when a session might still hold data. |
| No updater existed. Removal relied on two substring checks and installation copied a wildcard. | Use an explicit file list, original release checksums, subsequent installation manifest, atomic file replacement, link validation, failure rollback and read-only diagnostics. Preserve unrelated files and intentional disablement. |

The [architecture](../architecture.md) explains event ordering, privacy and packaging. The panel handles consent, observation, presentation and asynchronous transport. Python trusts the current Shell bus connection, applies deterministic recall rules and stores three bounded places in memory. The v1 method, UUID, service name and package paths are unchanged. No Phase 2 features were added.

## Verification

| Check | Result and scope |
|---|---|
| Baseline | Original demo, 15 Python tests and six simulated Shell groups passed. |
| Final Python suite | 25 passed, comprising 13 recall, 4 wire/dispatch and 8 packaging tests. Packaging used temporary paths and mocked desktop commands. |
| JavaScript | Syntax check and nine simulated groups passed. These included retries, malformed responses, two startup orders, overview, lock, suspend, long titles, movement, pending events and 50 enable/disable cycles. No tracked timers or signal handlers remained after those cycles. |
| Isolated D-Bus | Three groups passed. Real Python service processes, a simulated Shell owner, sender denial, owner change, forced termination of a test child, harness-launched replacement, backend-first startup, and real headless GJS transport to Python. The GJS check uses the extension's call and reply code with presentation stubbed. No systemd restart was simulated as a live success. |
| Recall scenario | The isolated test returned YouTube as current, Documentation as previous and Login.java as marked work. Removing the marker preserved both observations in the core test. |
| Unit and packaging | Shell script syntax and systemd-analyze --user verify passed. A second verification with a temporary graphical target link and the installed Ubuntu target definitions showed the target wants the service and is ordered after it. No dependency cycle was reported. Original installation hashes matched. |
| Real read-only checks | GNOME 46.0, ubuntu:GNOME, Wayland, system Python 3.12.3, extension enabled and active, existing service active and bus name owned. The pre-update doctor correctly flagged the legacy link and five differing package files. |
| Final automated failures and skips | Zero failures and zero skips. During test development the mock legacy directory was missing and was added. A private-bus GVfs startup warning was resolved by restricting tests to local GIO and in-memory settings. The final run was clean. |

Desktop entries for Google Chrome, com.google.Chrome, firefox_firefox and org.gnome.Nautilus were present. Native, Snap and Flatpak ID variants were simulated where applicable. Desktop entries alone do not establish the runtime app identity. The user previously verified Chrome activity and basic recall on the original build. Live support for each variant, the new UI and repeated session changes remains unverified.

### Measurements

- The existing installed backend's systemd counters at inspection were 9,424,896 bytes of current memory and 55,965,000 ns of cumulative CPU time. This snapshot covers only the original service. No idle rate or whole-product cost was measured.
- Using system Python, the revised core processed 10,000 alternating synthetic Chrome titles in 0.0986 CPU seconds after 1,000 warm-up changes. Separate tracemalloc samples after 10,000 and 20,000 changes showed 1,181 and 1,384 bytes of current traced allocations. The peak at the second sample was 2,048 bytes. Tracing started after warm-up and excludes interpreter startup, the bus and GNOME.
- These short checks did not show unbounded queues or retained simulated handlers. They cannot rule out leaks in native widgets or measure actual GNOME Shell overhead. A longer live session is still needed.

## Files

- **New** — `update.sh`, `doctor.sh`, `manage.py`, `tests/test_management.py`, `tests/transport.js`, `docs/manual-tests.md`, `docs/reports/phase-1.md`.
- **Modified** — `where-was-i.service`, `gnome/extension.js`, `gnome/metadata.json`, `companion/core.py`, `companion/service.py`, `install.sh`, `uninstall.sh`, `test.sh`, `tests/adapter.mjs`, `tests/dbus_smoke.py`, `tests/test_contract.py`, `tests/test_core.py`, `README.md`, `docs/architecture.md`.
- The demo and project brief remain unchanged. The separate original architecture copy was left alone.

## Applying and verifying the update

Review the [README troubleshooting guide](../../README.md#troubleshooting-commands) first. When ready, pause and forget in the menu, then run as the desktop user.

```bash
cd ~/Programs/Doodle
bash update.sh
```

Sign out of GNOME and back in. Before any manual restart, run the following.

```bash
cd ~/Programs/Doodle
bash doctor.sh
systemctl --user is-enabled where-was-i.service
systemctl --user is-active graphical-session.target where-was-i.service
gnome-extensions info where-was-i@companion.local
```

Expect an enabled service, two active states, an active extension and an empty paused menu. Complete the [live checklist](../manual-tests.md) before signing off Phase 1.

## Remaining limitations

Private-title filtering is best effort. Similar labels and truncated titles can coincide. Observation indicates focus. It cannot establish intent or continued window existence. Shell extensions share the caller's D-Bus connection. The disabled extension cannot confirm a reset while unreachable. Recovery is bounded and persistent faults need diagnosis. File rollback cannot guarantee recovery from power loss. Actual updating, installation, removal, login, crash recovery under systemd, reboot, lock, resume, monitor hotplug, keyboard behavior, theme sizing and long-session resource use still require deliberate live checks.
