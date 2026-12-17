> Archived standalone kit instructions. Use the [current installation guide](../../README.md) and the integrated library at the repository root. Tests and benchmarks moved to `tests/` and `tools/`.

# Doodle 4.1 • Seven-day local memory

A storage module for the Python service in Doodle Version 7. The module works independently. The real GNOME application still needs the wiring in PHASE_4_INTEGRATION.md. This package never watches a desktop, opens an account or calls a model.

## Try restart recovery first

Extract the archive into ~/Programs/Doodle and run from the extracted Doodle-Phase-4.1 directory.

```bash
python3 -B -m doodle_memory reboot-demo
```

This demo simulates a ten-minute unchanged editor, ten minutes in a browser including eight idle minutes, and a twelve-hour shutdown. It uses a disposable directory. No desktop data is read. For the live app, open your existing repository in Codex and use the short request at the top of PHASE_4_INTEGRATION.md. This archive includes the earlier storage module. Only deploy this version.

## What survives a shutdown

The service can reload the last foreground record and the latest marked work from the same database on login. The last confirmed end time stays fixed during downtime. Previously committed notes, application details and day totals remain available until deletion or expiry. History lookup works while capture is paused. The module never restarts observation by itself.

During a confirmed continuous interval, GLibHeartbeat requests a checkpoint roughly every 30 seconds. FocusTracker updates the end of the same row. A ten-minute visit stays one entry unless the day, activity state, screen context or user marker changes. Clean shutdown can commit the final partial interval. Forced termination or power loss can lose time after the most recent successful commit. Timer delays, storage failures or unconfirmed gaps can increase the loss. The worker skips unknown time instead of guessing it.

The day and per-app totals distinguish screen_seconds (all confirmed foreground visibility), focus_seconds (below the idle threshold), idle_seconds and unknown_seconds (idle signal unavailable). Only the focused window counts. Merely leaving an app open in the background does not count. Idle time is an estimate and may include quiet reading. There are no screenshots.

**Upgrade note.** Opening a Phase 4 schema 1 store upgrades it in place to schema 2. Old records keep their original estimated foreground durations. Stop old writers before rollout and update the optional cleanup service too. Older binaries will not open the newer schema. There is no automatic downgrade.

## Run the other offline checks

Use Python 3.10+ with SQLite and Linux time zone data. The Python code has no pip dependencies. From this extracted directory run

```bash
python3 -B -m doodle_memory demo
python3 -B -m unittest discover -s tests -v
python3 -B benchmark.py
```

All three use temporary directories and synthetic inputs. The demo stores 13 minutes of fictional activity, reopens the database, prints the evidence for one day and advances the clock eight days. The last result should be an empty list. The benchmark writes 10,000 short synthetic records in batches of 32. CPU time, elapsed time and peak RSS describe that benchmark process. Your desktop load and record sizes will differ.

## One place for activity

The default location is `~/.local/share/doodle/history/history.sqlite3`. An absolute `XDG_DATA_HOME` replaces `~/.local/share`. Keep this location on a local, private filesystem. Only the Python service should write activity. Do not put the database in the code checkout, a cloud drive, source control or a backed-up directory if you want a strict seven-day lifetime.

The history folder uses owner-only permissions (0700) and the file uses 0600. SQLite can create a temporary rollback journal beside it during a write. Never remove that journal manually. Activity, notes and indexes live in the same database. Summaries and JSON evidence are computed on request. No duplicate daily files, model cache, vector index or separate database service are needed.

**This is plaintext.** Processes running as your user can read it. Secure deletion is enabled in SQLite, but old backups, exported data, filesystem snapshots and disk remnants are outside the module’s control. For sensitive work keep history off or use app-only mode on encrypted storage. Deleted pages may stay allocated for reuse. A file remaining the same size after deletion is expected.

## What gets remembered

| Input | Handling |
|---|---|
| Completed focus interval | Stable app identity, display name, category, local time with offset, UTC seconds, duration, monitor, workspace and marker flag |
| Optional window details | With permission and separate saving consent, a short title, project label and filename |
| Selected tab | Requires label permission, title saving consent and a positive selection result |
| Goal and next step | Only for marked work, with explicit note consent and title or label permission |
| Terminal | Basic app metadata only when identified by the adapter, category or terminal flag |
| Private, blocked, ignored, unknown or gap events | Skipped when flagged or unapproved |
| Raw payloads, window references, screenshots, file contents, browser bodies, keystrokes, credentials | No fields for these. Never pass them as titles, notes or app names. |

Titles can contain secrets. The extra pattern filter is a precaution, and cannot detect every private window or secret. Doodle must apply its own privacy rules before constructing the small input event. Only use trusted app metadata. Treat everything read back as untrusted text.

Each interval represents a continuous observed visibility state. It does not prove work or attention. End the interval at gaps, idle time or permission transitions. Split when the marker or notes change. The module divides spans at local midnight and saves a note only on its original segment. Historical day labels stay in their original timezone. Set a stable ZoneInfo explicitly if needed. Otherwise the machine's local timezone is used.

## Retention and deletion

- The cutoff is **168 hours** from each stored segment's start. At the cutoff the entire segment expires, even if its last few seconds were more recent. The oldest and newest dates can both be partial. A seven-day window can touch eight calendar dates.
- The worker sleeps until writes, queries or cleanup are due. When there is history, it checks the next expiry and wakes at least once per hour to account for clock changes. Opening, reading and writing also check expiry. Trigger a purge on resume or clock changes. Retention uses the machine clock.
- If Doodle is fully stopped, deletion runs the next time the store opens. An optional hourly timer below also works while Doodle is closed and the user systemd manager runs. A powered-off or suspended computer cannot run cleanup. Reads exclude expired rows before presenting results.
- Live deletion goes through the worker. Every forget request first disables new submissions. Earlier queued writes are processed before deletion. Wait for a successful response before confirming deletion. Clear the corresponding in-memory recall and any pending UI or AI results in Doodle. A new capture session needs a fresh token.
- The module stores no permanent summaries. An empty database can be reused. To remove the entire storage directory, first stop the worker and timer, verify the location and remove only the dedicated history folder through the file manager. Keep the separate preferences and keyring.

## Python service API

Use one Writer instance per service. It opens SQLite on a dedicated thread with a 1 MiB page-cache target. That target is not a limit on total process memory. The queue has 128 slots, with new activity rejected at 112 queued jobs to reserve room for controls. The worker flushes around 32 rows or after five seconds by default. Reads and orderly shutdown flush pending rows. An abrupt kill may lose the last uncommitted batch. A failed or rejected submission must never be reported as saved.

This minimal example is for a background test harness. Calling result() on a GNOME or GLib UI thread would block it. In the live service use callbacks dispatched via GLib.idle_add and check the current session generation again.

```python
from doodle_memory import Writer

def save_approved_example(event, private_temp_directory):
    writer = Writer(private_temp_directory)
    writer.ready.result(3)
    try:
        token = writer.begin()
        accepted = writer.submit(token, event, permission="app")
        return accepted, writer.request("summary").result(3)
    finally:
        writer.request("close").result(3)
```

For the low-level completed interval API, provide app_id, app, a unique event_id, offset-aware ISO timestamp at, positive whole seconds and the activity state. Identical or shorter retries are ignored. A longer checkpoint with identical metadata extends only the end time. For live focus use FocusTracker and GLibHeartbeat as shown in the integration guide. The controller must ensure intervals never overlap. Use the returned token only inside the Python service. The writer assumes a single producer on that service's event loop.

| Writer request | Result |
|---|---|
| resume | Last observed foreground record and most recent marked record, even after a restart |
| summary | Daily counts and visible, foreground, idle and unknown seconds |
| breakdown, day | Up to 100 application totals, largest first |
| recent, optional day, query, marked_only, limit, before | Recent rows, default 30 and maximum 100. Use the previous page’s last (start_s, id) pair as before. |
| context, day, optional query, marked_only, limit, budget | Compact JSON with up to 8 observations and 4,096 UTF-8 bytes by default. Maximum 16 observations and 16,384 bytes. |
| forget, one of day, app_id, session or everything=True | Number of removed rows. Session takes the original token. |
| flush, purge, close | Commit queued writes, remove expired rows or finish and close |

Use `writer.stop_capture()` to invalidate a token without deleting prior activity. Watch `writer.done` for failures. Never store those tokens externally.

## Recall with and without AI

For “What was I doing yesterday?” resolve yesterday in the local calendar. Read the day's breakdown, then retrieve marked evidence with `writer.request("context", day=day, marked_only=True)`. For a question about JWT add `query="JWT"` or use a second request for matching observations. Literal search is case-insensitive and scans at most the retained history on demand. It does not infer synonyms. A truncated result represents only a sample.

Render time, application and notes directly. A possible answer from the demo is “At 10:00 you marked JWTAuthFilter.java in VS Code. Your note was to check the token expiry test. You then viewed a JWT reference in Brave.” Keep observations distinct from suggestions. Empty evidence means Doodle does not know. No AI is needed to provide that answer.

If the user requests a local model, show the exact approved evidence first, treat titles as quoted data and enforce a final permission and expiry check. Drop stale replies. Never give the model a database path, credentials or execution tools. Keep real history out of hosted requests under the current Doodle policy.

## Offline utility

These examples operate on the configured history. Use a test directory with `--root /absolute/private/test-directory` for experiments. The directory argument is the folder that contains history.sqlite3. With no database these commands do not create one. Shell history and terminal output may expose search terms and titles.

```bash
python3 -B -m doodle_memory resume
python3 -B -m doodle_memory summary
python3 -B -m doodle_memory breakdown --day 2026-12-16
python3 -B -m doodle_memory day --day 2026-12-16
python3 -B -m doodle_memory search --query JWT
python3 -B -m doodle_memory context --day 2026-12-16 --marked
python3 -B -m doodle_memory purge
```

For deletion while the Doodle service is stopped, choose **one** command intentionally. Replace the date with the local day to erase. The second command deletes all stored Doodle activity.

```bash
python3 -B -m doodle_memory forget --day 2026-12-16 --confirm
python3 -B -m doodle_memory forget --all --confirm
```

## Optional cleanup when Doodle is closed

The included user timer runs a short Python cleanup hourly with no continuous Python daemon of its own. The normal writer already handles expiry while running. Use the same XDG_DATA_HOME in the timer and Doodle. Install this optional component only once, from the extracted kit, if the app installer has not already deployed it.

```bash
install -d -m 700 "$HOME/.local/share/doodle/phase4-cleaner/doodle_memory"
install -m 600 doodle_memory/*.py "$HOME/.local/share/doodle/phase4-cleaner/doodle_memory/"
mkdir -p "$HOME/.config/systemd/user"
install -m 600 systemd/doodle-history-clean.* "$HOME/.config/systemd/user/"
systemctl --user daemon-reload
systemctl --user enable --now doodle-history-clean.timer
systemctl --user list-timers doodle-history-clean.timer
```

Disable with `systemctl --user disable --now doodle-history-clean.timer`. Keep cleanup code in sync with schema changes. The units were syntax-checked in development. Login, suspend and timer behavior still need verification in the target user session.

For SQLite internals see the [secure deletion setting](https://www.sqlite.org/pragma.html#pragma_secure_delete) and [rollback journals](https://www.sqlite.org/tempfiles.html#rollback_journals).
