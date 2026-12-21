# Doodle 5.8.1 · owner checklist

**Unverified checkout, extension version 17.** The [version 16 report](reports/phase-5-8-live-2026-12-21.md) recorded zero of 54 controlled documents. Its separate synthetic replay recovered 12 of 27 relevant documents and zero complete groups out of nine. The original session produced no observed focus dispatches during the switches. Its precise failure point is still unknown. The numbers below are acceptance criteria.

## 1. Check the checkout before updating

Run these yourself in a terminal. No API key is needed.

```bash
cd ~/Programs/Doodle
bash test.sh --bus
```

This runs the normal offline regressions and a private bus smoke test. Optional `bash test.sh --settings` and `bash test.sh --shell` exercise the UI harnesses where supported. Check for errors and skipped tests. Stop before updating if a regression fails.

For the existing local BGE installation, run the following separately.

```bash
cd ~/Programs/Doodle
/usr/bin/python3 -B -m tools.check_bge --synthetic
/usr/bin/python3 -B -m tools.evaluate_english --backend bge --synthetic
```

The evaluator uses a temporary database, fictional labels and your existing local model. It measures automatic selection before corrections. Development scores propose numerical thresholds, validation selects a candidate, and the held-out sets score it. The four-document replay uses the **candidate** and reports both prompt wordings. Each D1–D9 set should include positions 1, 3 and 4. Check precision ≥ 0.90, recall ≥ 0.85, at least eight complete sets and nine consistent results. Compare `stable` to `followups`, `corrected_exact` to `positive`, and check `reranked` is zero on follow-ups. Times and peak memory are reported separately.

The default run leaves settings unchanged. To opt into a measured profile after reviewing the output, run the evaluator again with `--save-calibration` appended. It writes only the four thresholds and pinned model identifiers to `$XDG_CONFIG_HOME/where-was-i/bge-policy-v1.json` (normally under `~/.config`) if the held-out precision and recall gates and the D1–D9 gates pass. A failed run preserves any existing profile. Moving this one file aside restores the built-in policy on the next fresh BGE search. Keywords and MiniLM keep their own settings. This small synthetic sample cannot establish accuracy on every subject.

## 2. Update the existing installation when ready

Save your work. Choose **Pause · keep saved history** in the panel. Updating restarts a running service and clears live recall. Avoid the erase action.

```bash
cd ~/Programs/Doodle
bash doctor.sh
```

Differences between the installed release and the checkout are expected. If the doctor reports a modified or unrecognized **installed** file, follow [update recovery](../README.md#update-failed-or-an-installed-file-was-modified) before proceeding. Otherwise run `bash update.sh` as your desktop user. Sign out of GNOME and back in, then run the following.

```bash
cd ~/Programs/Doodle
bash doctor.sh
gnome-extensions info where-was-i@companion.local
systemctl --user is-active where-was-i.service
```

Look for extension version 17, an active extension and service, and matching files. If the extension is disabled, use `gnome-extensions enable where-was-i@companion.local`. After starting observation, check that Settings, Shell and service all show 5.8.1.

## 3. Confirm long and short visits

Use harmless local documents. Keep hosted sharing off and close unrelated windows. Saved title history is plaintext. Reducing an existing permission can delete the affected saved history. Use a separate test account if you need to change existing permissions without affecting that history.

1. Open a fictional `River postcard.txt` in Text Editor and `Summer postcard.rtf` in LibreOffice Writer. Open Settings from the Doodle panel.
2. Under **Observation → Refresh open apps**, set each editor to **Titles**. A temporary panel grant alone permits live observation only.
3. Under **History**, enable **Keep activity on this device for 7 days** and **Save permitted titles and verified labels**. Changes pause capture. Close Settings.
4. Choose **Observation & app access → Start fresh · include titles**. Use the first editor actively for 40 seconds, then switch directly to the second for 40 seconds. Switch to Doodle Settings to finish the second visit.
5. Before pausing, check **Session → Last observed**, **Observation → Refresh health**, then **History → Show day** for today. Expect both fictional titles. Evaluate the newest entries to avoid confusing earlier attempts with this run.
6. Repeat with **two new filenames** for five seconds each. Switch away to finish the last visit. Allow a few seconds for the writer and refresh. Expected duration is measured foreground time after stabilization, rounded down to whole seconds. A five-second display may contribute four seconds. A second fresh observation can save an early checkpoint. The boundary and 30-second checkpoint extend the same interval.

Health is a snapshot of one live session. Pausing or starting fresh resets it. No titles, app identifiers or document paths belong in diagnostics. A focus notification, a stable sample, a service reply and a committed interval are different events. Count distinct eligible documents in History for the 54/54 target, using the [controlled filenames](reports/phase-5-8-live-2026-12-21.md) once each. Ignore the warm-up retry duplicates.

| What you see | What to check |
|---|---|
| Paused or unavailable | Verify the build, service and pause reason. Start fresh after the last settings change. |
| Running with no focus changes | Switch between two separate windows. Check listener status and reconnections. |
| Focus changes but no approvals | Check stable samples, app identification, permission levels and filtering. |
| Dispatches but no service receipts or acknowledgements | Refresh health and inspect service availability and version matching. |
| Live activity but no committed intervals | Check the storage detail, saved grants, title saving, idle status and whether you switched away. |
| Both documents saved but Ask cannot find them | Check the selected day, search scope, actual retrieval backend and Details. |

## 4. Check Ask Doodle in the animated interface

Under **Settings → AI Models → Activity questions**, choose **BGE Small English (local)** and **Check local readiness**. Leave hosted reasoning off. Start a fresh title session after changing permissions. Alternate the two approved editors, using the following new fictional documents in order for about 10 seconds each.

1. Kayak fittings.txt
2. Radio guide.txt
3. Kayaks for two.rtf
4. Train times.txt
5. Paddle sizes.rtf
6. News bulletin.txt

Open **More → Ask Doodle**. Use **Live session** for this sequence. Keep the same scope and ask the questions in order within ten minutes. Compare answers in the animated bubble with **Why?** and the recorded visits.

| Question or action | Expected behavior |
|---|---|
| What was I comparing while researching kayaks? | Look for 1, 3 and 5. Record any misses before corrections. |
| When did I first see it? | Earliest accepted member. |
| What interrupted it? | 2 and 4 if all three members were accepted. Visit 6 comes after the final return. |
| How long on kayak research? | Same accepted intervals. Possible matches contribute zero until included. |
| Include a missed member, exclude one, then undo | Compare the new total to the individual measured contributions. Ask “How long on it?” again. |
| What came before news bulletin? | Visit 5. Repeat with “news bulletin.txt” and expect the same predecessor. |
| Summarize my activities today | Saved-day scope includes all eligible visits today. Compare groups and Other with that day's measured total. |

Use **Pause · keep saved history**, switch to another fictional document and confirm it is absent after restarting. Verify that switching windows during manual pause never resumes observation. Browser and terminal titles remain suppressed. Never use sensitive material for these checks.

For an optional NVIDIA check, use only fictional data and an individually approved app. Ask for an explanation, inspect **Review** and cancel once. Verify the preview contains only intended evidence. Only choose **Send once** on a fresh review if you accept the provider's data handling and any charges. Check the response, citations and provider indicator in the bubble. Local timing should stay unchanged. A local fallback cannot verify hosted generation.

For idle CPU, leave Doodle alone with no active model request. If `pidstat` is already available, run `pidstat -u -r -p "$(systemctl --user show where-was-i.service -p MainPID --value)" 5 12` while the service is active. Aim for average backend CPU below 1%. The short-lived BGE worker has separate memory costs.

If something fails, share only the build numbers, anonymous counters, visible reason and failed fictional step. Keep API keys, personal titles, logs and the database private.
