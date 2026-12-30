# Doodle 6.7.6 · extension 35

[Start Context across apps](../../README.md#context-across-apps) from the panel or Memory. The previous Broader observation mode let the panel see filtered browser and terminal titles but removed those titles before Ask. Apps outside the supported category list disappeared completely. The new mode makes live window titles searchable across verified desktop apps without a grant for each one. The optional login setting starts a new session automatically.

## What changed in the answers

| Fictional query | Before the routing repair | After |
|---|---|---|
| What am I doing right now? | No match for the words “right now” | “You’re currently looking at Bucket sorting.” |
| What was I doing earlier? | No matching group | Ordered list of recent windows from a viewer, browser and terminal |
| Summarize this session | Asked which earlier observation was meant | Three visits with their window titles |
| Summarize my activities today | Empty archive result despite live visits | Clearly labeled live result when the implicit date lookup has no saved candidates |

The user still controls when observation starts. Protected and unregistered windows may leave gaps. Browser private-mode detection is imperfect. Titles identify the focused window. They cannot establish what someone read or completed. The user must choose a specific screenshot to ask about visible page contents. Existing SQLite retention and saved scopes are unchanged. A request with an explicit date range stays within saved history.

## Evidence

The first five cross-app cases failed on the incoming build. Testing the real composer flags uncovered additional routing and empty-summary failures. A dedicated regression test covers those questions. Node syntax checks and 43 test groups passed. The private-bus test used real desktop-entry verification, synthetic applications and a real local ranking child. Provider responses and credentials were simulated.

With installed local BGE assets and three fictional titles, “What was I researching about fixing a bike?” returned “Bicycle repair manual” and “How to replace a flat bicycle tire” in 0.321 seconds. “Bread recipe” was excluded. A broad follow-up took 0.290 seconds. This is a small sample without network calls.

The final `bash test.sh --bus` run passed 572 Python tests in 35.265 seconds plus the isolation guard, GJS and private bus scenarios. The first extended desktop test read the bubble body before its asynchronous answer had arrived. After correcting the wait condition, the standalone `tests.shell_smoke` rerun passed on a temporary GNOME Wayland compositor. The test selected Context across apps, focused a synthetic document and verified the current-context answer inside the animated character. The scenario took 63.05 seconds, with 47.75 MiB service RSS and 0.46 seconds service CPU. No live desktop settings, personal titles or hosted services were used.

A temporary install, update and rollback check restored all 64 uncompiled runtime files from version 34 byte for byte. [Owner checks and rollback](../verification.md#roll-back-to-the-incoming-build) include the login setting.

## Files

The runtime changes are in the GNOME observer, panel, extension, metadata and privacy schema, and the Python adapters, event validator, timeline, service, history bridge, Ask engine, answers, replies and GTK settings. The [reverse delta](6.7.6-to-6.7.5.json) lists the exact files. Packaging and tests are in `manage.py`, `tests/test_management.py`, `tests/test_cross_app.py`, `tests/observer.mjs`, `tests/adapter.mjs`, `tests/dbus_smoke.py`, `tests/settings_smoke.py` and `tests/shell_smoke.js`. The README, documentation index, architecture and owner checklist describe the new mode.
