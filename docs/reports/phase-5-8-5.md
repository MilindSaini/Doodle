# Doodle 5.8.5 · Short-title repairs

Version 21 is a source update for owner testing. The installed version 20 was left untouched. All model checks used the existing local BGE INT8 runtime, synthetic titles and temporary SQLite histories. No hosted calls, installs, model changes or personal activity reads.

## What changed

Version 20 reproduced all 14 reported membership misses. Eligible titles were embedded, but a generic competitor could win on a single edge, a strong centroid could hide a weak match, and an empty group left no way to select the intended visits within the answer.

The ranker now checks reciprocal evidence and support across large groups. It uses one bounded comparison of competing groups in a short uninterrupted sequence. Confirmed choices take precedence. Operating thresholds are unchanged. When no group wins, a local selection in Why? can establish the subject without adding guessed time. An early test with a fictional provider found that a review could still appear during selection. That path now creates no ticket. The existing two-visit explicit review remains available.

## Results

| Controlled test | Version 20 | Version 21 |
|---|---:|---:|
| Original short-title questions, exact without edits | 6/18 | 14/18 |
| Short replay, pair precision / recall | 68.2% / 55.6% | 100% / 77.8% |
| Short replay, missed / extra seconds | 90 / 30 | 60 / 0 |
| Additional three indirect sets, two prompts each | 4/6 | 6/6 |
| D1–D9 default discovery | 9/9 | 9/9 |
| Held-out discovery visits | 36/36 | 36/36 |
| Held-out named service visits | 34/36 | 34/36 |
| Regression tests | 381 | 387 |

The short replay uses five seconds per fictional title. Pair metrics count unordered pairs of accepted IDs across both prompts. The [40-row comparison](phase-5-8-5-replay.csv) lists automatic and assisted positions separately. Both prompts of Q2, Q4, Q7 and Q8 now match automatically. X5 also recovered its missing visit. Q5, Q6 and X2 each needed selection for both replay prompts. The original checklist counts X2 once and X5 once, while the replay tests two phrasings. **Counting by the original checklist, nine of 14 mismatches are now automatic and five need selection.** The six assisted replay answers returned the intended visits and passed duration and first-seen checks. No numerical confidence is implied.

Five further positive subjects passed both phrasings. A separate negative probe failed under both versions. With Seating chart, Toothbrush, Tree pruning, Day planner and Tide charts, the system grouped the two chart titles with Day planner. Shared terms can still mislead it. The existing negative and one-word abstention probes passed. Development and validation discovery still added 300 and 150 unrelated seconds respectively, unchanged. The controlled gains do not establish general accuracy.

The evaluator measured 448 ms median initial latency, 733 ms p95 and 11.5 ms median follow-up across fictional queries. Child peak RSS was 131.65 MiB. The staged GNOME service used 37.98 MiB RSS during the interaction smoke test. The earlier version 20 p95 varied between 527 and 1,023 ms. These samples do not establish a performance improvement.

## Checks and update

The three offline runners passed, including private D-Bus, simulated privacy and providers, GTK settings and disposable headless GNOME. The seven real BGE regressions and both additional opt-in test methods passed. The assisted checks simulate the user's selections. No live hosted verification or installed interactive tests were performed.

```bash
cd ~/Programs/Doodle
bash test.sh --bus
bash test.sh --settings
TMPDIR=/dev/shm bash test.sh --shell
/usr/bin/python3 -B -m tests.english_acceptance
/usr/bin/python3 -B -m tests.short_title_acceptance
/usr/bin/python3 -B -m tools.closeout
/usr/bin/python3 -B -m tools.evaluate_english --backend bge --synthetic
```

Save work and choose Pause · keep saved history. Check the installed files before updating. Source differences are expected. Stop on an unrecognized or modified installation.

```bash
cd ~/Programs/Doodle
bash doctor.sh
bash update.sh
```

Sign out and back in, run `bash doctor.sh` and verify version 21 with `gnome-extensions info where-was-i@companion.local`. Use the [owner checklist](../verification.md) and [privacy and lifecycle checks](../verification.md#installed-desktop-checks) with version 21. Test the installed bubble, privacy, lock, reboot and extended responsiveness before release. Use the [version 21 manual kit](../../tests/manual/index.html).

## Rollback

The runtime reverse patch applied cleanly to a staging copy and reproduced the prior files. To return to version 20, pause observation and run the following yourself. Sign out and in after the update.

```bash
(
set -eu
cd ~/Programs/Doodle
patchfile="$PWD/docs/reports/5.8.5-to-5.8.4.patch"
stage=$(mktemp -d)
cp -a companion gnome assets doodle_memory doodle_hybrid systemd manage.py *.sh "$stage/"
cd "$stage"
git apply --check "$patchfile"
git apply "$patchfile"
bash update.sh
)
```

## Files

Runtime changes are in companion/configuration.py, companion/hybrid.py, companion/service.py, companion/settings.py, doodle_hybrid/discovery.py, gnome/metadata.json and gnome/panel.js. Tests and tools are tests/dbus_smoke.py, tests/shell_smoke.js, tests/test_short_groups.py, tests/short_title_acceptance.py and tools/closeout.py. Documentation includes README.md, docs/architecture.md, docs/verification.md, this report, phase-5-8-5-replay.csv and 5.8.5-to-5.8.4.patch.
