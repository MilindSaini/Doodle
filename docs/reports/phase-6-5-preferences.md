# Doodle 6.5.0 · Reminder preferences

**Extension 26 · 24 December 2026 · Ready for owner testing**

Built against the uploaded Doodle 6.4.0 source, extension 25. The local installation has not been changed. This release covers the preferences and corrections milestone. Character reactions and reviewed AI explanations remain separate milestones.

## What changed

| Control | Effect | Lifetime |
| --- | --- | --- |
| Minimum time away before a return reminder | Controls the qualifying absence before a stable return | Saved across sessions |
| Check in after separate activity | Controls the delay after explicitly choosing Separate | Saved across sessions |
| Give me longer | Saves the next preset shown on the dot for that reminder type only | Saved across sessions |
| Quiet hours | Suppresses automatic login questions, suggestions, return dots and away dots | Daily local schedule |
| Mute this mark or goal | Silences both dot types for this work | Ends on scope change, explicit unmute or session end |
| Reset timing only | Resets both delays and the quiet schedule | Leaves modes, work mute, breaks, grants and history alone |

Both delays default to 10 active minutes. Each can be 10, 15, 20, 30, 45 or 60 minutes. Quiet hours are initially off. A 22:00–07:00 schedule includes 22:00 and ends at 07:00. Without a valid schedule Doodle suppresses automatic prompts until you repair or reset it. Quick test uses 15 seconds for both delays and hides Give me longer. It still respects quiet hours, work mutes, safety checks and the shared display budget.

The session mute stores one opaque work reference in RAM. An explicit mark takes precedence over a goal. There is no permanent title, app or topic blacklist. Ignored prompts and dismissals never change a setting. Manual recall remains available. Quiet hours leave observation running. Pause before private browsing or other sensitive activity.

## Apply the update

Choose **one** path. Keep the original ZIP or a backup of your working tree. The patch preserves your Git history and is the preferred path for your existing checkout. Adjust the download path if needed.

### A. Existing version 25 checkout

Run from the same source revision you uploaded. The check must pass before applying the patch. If it fails, stop and compare the full ZIP in a separate folder.

```bash
cd ~/Programs/Doodle
git status --short
git apply --check ~/Downloads/Doodle-6.5.0.patch && git apply ~/Downloads/Doodle-6.5.0.patch
```

### B. Clean source folder

The archive contains a Doodle directory without Git history, local environments or caches. Extract into a fresh directory.

```bash
release=$(mktemp -d "$HOME/Doodle-6.5.0.XXXXXX")
unzip -q ~/Downloads/Doodle-6.5.0.zip -d "$release" && cd "$release/Doodle"
pwd
```

### Verify before installing

Stay in the chosen source folder. Run the project tests with the isolated runner. These commands do not update the installed application.

```bash
bash test.sh
bash test.sh --bus
bash test.sh --settings
bash test.sh --away
bash doctor.sh
```

Check the output for failures and skips. The bus check needs a working private session bus. GTK smoke tests need GTK 4, libadwaita, Xvfb and xauth. The last isolated smoke test needs GNOME Shell with headless Wayland. Source comparison should list changed files while the installed copy is still version 25. Investigate other doctor errors before updating. No model download or provider key is needed for reminder testing.

### Update the existing installation

Save open work and choose **Pause · keep saved history**. Updating can restart the running backend and clears live recall. Run as the normal desktop user.

```bash
bash update.sh
```

Sign out of GNOME and sign in again. Return to the chosen source directory and run the following checks.

```bash
bash doctor.sh
gnome-extensions info where-was-i@companion.local
systemctl --user status where-was-i.service --no-pager
```

Expect source comparison to match, extension 26 to be active and the service running. After starting a permitted session, check Settings, Shell and service all show 6.5.0.

## Five checks on your own desktop

1. Open Settings → Desktop → Reminder timing. Set return to 15 minutes and away to 30. Save and reopen. Existing reminder modes, permissions and the current session should stay intact.
2. Use fictional work. Start an approved title session, enable visible away check-ins and start Quick test. Mark a verified tab, switch to another approved app and select Separate from this goal. Stay there for 15 active seconds and pause input for the last three seconds. Open the dot and mute the mark. Check Refresh counts, then Unmute. Your work should remain marked.
3. Schedule a quiet interval covering now. Repeat the quick scenario. Check for the quiet-hours reason and no dot. Manual Where was I? should still work. There should be no old dot when quiet hours end.
4. Stop Quick test. For a normal qualifying return, choose Give me longer to save 20 minutes. The away delay should remain 30 minutes. Try Dismiss on a subsequent eligible dot and check that both saved values stay the same. Allow for the real 30-minute cooldown and three-display session cap.
5. Reset timing only. Check the two 10-minute defaults and quiet hours off. Confirm your grants, history and reminder modes are unchanged. Before routine use, run the Phase 6.4 and 6.5 checks in docs/verification.md, including lock, suspend, input focus, DND and monitors.

## Verification in this workspace

| Check | Result |
| --- | --- |
| Original Python suite | 444 passed |
| First integrated Python run | 458 passed, two stale expectations for the new payload and 60-file package |
| Intermediate regression run | 473 passed after correcting those checks and adding coverage |
| Final Python suite | 475 passed, zero skips |
| Node simulations and syntax | 38 PASS messages across sprite, character, panel and observer runners. Shell and character JavaScript syntax passed |
| Real compiled GSettings schema | Passed with isolated memory storage, including save, reset, malformed data and notification delivery |
| Request handling | Real GLib variants with a simulated caller tested owner rejection and stale unmute commands |
| Packaging | Upgrade and rollback simulations passed, including versions 24 and 25 |
| Private D-Bus process startup | Blocked by the workspace socket restriction |
| GTK window and native headless Shell | GTK smoke test skipped because Xvfb was unavailable. Headless smoke test stopped at the missing GNOME Shell schema |
| Physical desktop | Pending, including actual focus, privacy behavior, suspend and multiple displays |

Node ran separately because the isolated runner limits its executable search path. No personal activity, model download, credential access, external inference, system installation or live desktop observation was required. Controlled tests cannot establish how often real reminders are helpful.

The existing synthetic decision benchmark measured p95 of 0.064 ms for 1,000 return decisions and 0.009 ms for 1,000 away decisions in this workspace. It measures the decision functions only. Full desktop latency, CPU and memory are unmeasured. The new schedule uses a single boundary timer when enabled and the existing focus checks. There is no extra process, model or database migration.

## Roll back the installed version

Use the unchanged 6.5 source folder. Save work and pause observation while keeping history. Run the following command only if you need version 25 back.

```bash
/usr/bin/python3 -Bs manage.py rollback-v25
```

Sign out and back in, then verify extension 25 and service 6.4.0. Source comparison from 6.5 will show differences after rollback. The reverse delta verifies runtime bytes and preserves unowned files. The old build ignores the new timing key. To clear saved timing before rolling back, use Reset timing only while still on 6.5. To revert a patch in your checkout separately, check for local edits first and use git apply -R --check followed by git apply -R on the same patch.

## Changed files

Python owns eligibility, policy, timing, work scope and budgets. The Shell owns the final display checks and existing dot. GTK shows and edits preferences. The installer maintains the package manifest and reverse delta. See docs/architecture.md for the data flow.

- `README.md`
- `companion/history.py`
- `companion/proactive.py`
- `companion/reminder_preferences.py`
- `companion/service.py`
- `companion/settings.py`
- `docs/architecture.md`
- `docs/reports/6.5.0-to-6.4.0.json`
- `docs/reports/phase-6-5-preferences.md`
- `docs/verification.md`
- `gnome/character/conversation.js`
- `gnome/metadata.json`
- `gnome/panel.js`
- `gnome/schemas/org.gnome.shell.extensions.where-was-i.privacy.gschema.xml`
- `manage.py`
- `tests/adapter.mjs`
- `tests/character.mjs`
- `tests/dbus_smoke.py`
- `tests/settings_smoke.py`
- `tests/shell_smoke.js`
- `tests/test_archive.py`
- `tests/test_away.py`
- `tests/test_english58.py`
- `tests/test_management.py`
- `tests/test_reminder_preferences.py`
- `tests/test_reminder_settings.py`
- `tests/test_service_v2.py`
