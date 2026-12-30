# Doodle 6.7.6 · owner checklist

Read the [release results](reports/phase-6-7-6.md) before enabling a provider. The following desktop steps are for the owner alone.

## Phase 6 owner checks

Keep a copy of this checkout, including untracked source and the reverse deltas. Run the checkout checks below. Save your work and choose **Pause observation** to retain saved history. An update restarts the service and clears RAM-only notes and live recall.

```bash
cd ~/Programs/Doodle
bash doctor.sh
```

If an installed file is unrecognized, stop and follow [recovery](../README.md#update-failed-or-an-installed-file-was-modified). If the installation is recognized and you are ready to update, run the following.

```bash
bash update.sh
```

Sign out and back in. Then check the running components.

```bash
cd ~/Programs/Doodle
bash doctor.sh
gnome-extensions info where-was-i@companion.local
systemctl --user status where-was-i.service --no-pager
```

Expect extension 35 and build 6.7.6. Check that existing access, writer, history and reminder settings match the choices made before the update.

### First checks after the update

Confirm **Keep Ollama models loaded for 5 minutes** defaults to on. Unless you previously switched it off, inspect the Ollama review for `"keep_alive":"5m"`. For custom providers use the [API key setup](../README.md#use-an-api-key-with-ask-doodle) and check the exact destination before any paid send. Cancel the review to test without sending.

With two permitted documents open, ask “What was I working on earlier today?” using a writer that requires review. Check the titles and switch to the second document. The review should remain visible with **Refresh review** and no **Send once**. Refresh within 90 seconds. Check that the same titles appear in the same order and no new title has been added. Cancel. Repeat in the Session window with the character hidden.

1. Open the **Session** page, ask “Show my notes” with a harmless session note available, and check that the entry clears. After two minutes the answer should still be readable. Type a follow-up, clear that draft and use the pencil to restore the last question. Clear the conversation and verify that the pencil disappears.
2. With an already configured writer requiring review, open a preview. Wait over 90 seconds. Verify you cannot send the old preview. Prepare another, edit the question and verify the previous approval disappears. You can do all these checks without sending anything.
3. For a voluntary online check, use a fresh approved request, review every field and choose **Send once** only if the cost and contents are acceptable. Keep the answer open for two minutes and check the writer in both views. Click **Retry** and cancel the new preview. A lock, reset, source expiry or permission change can end a turn early.
4. For local BGE, use an approved app and a topic you have never tried. Record three related titles and two unrelated ones, including one that shares a word. Ask about the topic by name, paraphrase it, then ask “How long did I spend on it?” Check each included title and its seconds under **How do you know?** Compare the total with recorded foreground time.
5. With a hosted writer selected and manual note sharing off, save a harmless session note and ask “Turn that into an email”. **Note sharing** should open the correct setting without changing it. Ask “Remind me in ten minutes”. **Reminders** should show the available modes without scheduling an alarm. Use the [quick test](../README.md#quick-test) to check the quiet dot, then restore your preferred mode.

### Gemini, Claude and screen notes

Follow the [direct writer instructions](../README.md#switch-from-nemotron-to-gemini-or-claude). Use a drawing with a blue square and no personal information for the [screen test](../README.md#ask-about-a-screenshot). Confirm a preview is visible, remove the image and verify the previous Send button is gone. A catalogue check alone cannot confirm generation. Review one paid send only if desired. After receiving a result, try an editable text note, search it, delete that entry in Memory and confirm it disappears from search. Check the same workflow with the character hidden.

### Wider checks

1. While paused, type “Ask whether the hall has chairs.” Preview it, save for this session and ask “Show my notes”. Verify that clearing the conversation leaves the note, and that restarting the service removes it. Then make two more session notes and enable saving. Verify neither has become persistent. Save only the second one on this computer and check that it survives a restart alongside existing activities. The first should disappear.
2. Test an approved editor with multiple five-second visits and ten minutes of normal use. Compare stable observations, committed intervals, idle time and unknown gaps in Diagnostics. Test private and unrecognized windows with harmless labels in a disposable desktop account. Record browser versions and any uncertain privacy behavior.
3. Try Built-in, then a verified offline chat writer. Ask “What is a terrarium?” and a question about one selected note. Check the wording, actual model, **Retry**, **Stop** and the exact local time line. Verify inference at the runtime separately. No online test is needed for these steps.
4. Only with separate approval for a possible charge, review a fictional online question, cancel and verify zero sends. Approve one fresh preview only if authorized. Retry should open another preview. Cancel it.
5. Check return and explicitly separated away reminders, quiet hours, mute, a break, Undo and same-title windows. Review must stay local. Ask about the mark and verify its identity. Count useful, false and missed cues without retaining titles.
6. Test hidden-character keyboard access, screen reader names, Escape, IME composition, 100%, 150% and 200% text, reduced motion, focus return, Overview, fullscreen, locking, suspend, reconnect and physical monitors. Observe whether four of five new testers can save and recall a first note within a minute.

### Check Context across apps

Start the [new mode](../README.md#context-across-apps), then visit a harmless editor document and a browser window with distinct titles. Ask about each title and summarize this session. Repeat with a third verified utility. Set an app to **App only**, restart the mode and verify that the app's title is absent. Pause and confirm the live list clears. If testing startup, verify the active scope after login and restore **Stay paused** when finished.

### Roll back to the incoming build

Save work, choose **Stay paused** under **At login** and pause observation. Keep the checkout and reverse deltas. Run as the desktop user.

```bash
cd ~/Programs/Doodle
/usr/bin/python3 -Bs manage.py rollback-v34
```

Sign out and back in. Expect 6.7.5 and extension 34. This restores the previous runtime and leaves saved history, keyring entries and profiles in place. The older build has no Context across apps option.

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

The evaluator uses a temporary database, fictional labels and your existing local model. It measures automatic selection before corrections. Development scores propose numerical thresholds, validation selects a candidate, and the held-out sets score it. The four-document replay prints both the built-in policy under `default/D1-D9` and the experimental candidate under `D1-D9`. Each wording starts with a fresh conversation. Each D1–D9 set should include positions 1, 3 and 4. Check precision ≥ 0.90, recall ≥ 0.85, at least eight complete sets and nine consistent results. Compare `stable` to `followups`, `corrected_exact` to `positive`, and check `reranked` is zero on follow-ups. Times and peak memory are reported separately.

Also run the following optional tests. The first two use the existing local BGE installation. The other two create disposable GNOME desktops with their own bus and history. The switch test takes about 20 seconds. The 54-title test takes about five minutes.

```bash
/usr/bin/python3 -B -m tests.english_acceptance -v
/usr/bin/python3 -B -m tests.short_title_acceptance -v
/usr/bin/python3 -B -m tests.shell_smoke --switch
/usr/bin/python3 -B -m tests.shell_smoke --capture
```

**Keep the built-in policy for this build.** The candidate missed the release gates. The default run leaves settings unchanged. To opt into a measured profile after reviewing the output, run the evaluator again with `--save-calibration` appended. It writes only the four thresholds, the grouping version and pinned model identifiers to `$XDG_CONFIG_HOME/where-was-i/bge-policy-v1.json` (normally under `~/.config`) if the held-out precision and recall gates and the D1–D9 gates pass. A failed run preserves any existing profile. Moving this one file aside restores the built-in policy on the next fresh BGE search. Keywords and MiniLM keep their own settings. This small synthetic sample cannot establish accuracy on every subject.

## 2. Update the existing installation when ready

Save your work. Choose **Pause observation** (or **Clear current session**) in the panel. Updating restarts a running service and clears live recall. Avoid **Delete saved history…** when upgrading.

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

Look for extension version 35, an active extension and service, and matching files. If the extension is disabled, use `gnome-extensions enable where-was-i@companion.local`. After starting observation, check that Settings, Shell and service all show 6.7.6.

## 3. Confirm long and short visits

Use harmless local documents. Keep hosted sharing off and close unrelated windows. Saved title history is plaintext. Reducing an existing permission can delete the affected saved history. Use a separate test account if you need to change existing permissions without affecting that history.

1. Open a fictional `River postcard.txt` in Text Editor and `Summer postcard.rtf` in LibreOffice Writer. Open Settings from the Doodle panel.
2. Under **Memory → Refresh open apps**, set each editor to **Titles**. A temporary panel grant alone permits live observation only.
3. Under **History**, enable **Keep activity on this device for 7 days** and **Save permitted titles and verified labels**. Changes pause capture. Under Memory, choose **Start · include titles** using saved access and close Settings.
4. If you prefer the panel, start there with **Observation & app access → Start fresh · include titles** instead. Use the first editor actively for 40 seconds, then switch directly to the second for 40 seconds. Switch to Doodle Settings to finish the second visit.
5. Before pausing, check **Session → Last observed**, **Help → Diagnostics → Refresh health**, then **History → Show day** for today. Expect both fictional titles. Evaluate the newest entries to avoid confusing earlier attempts with this run.
6. Repeat with **two new filenames** for five seconds each. Switch away to finish the last visit. Allow a few seconds for the writer and refresh. Expected duration is measured foreground time after stabilization, with milliseconds retained until the total is rounded for display. A five-second display may contribute four seconds. A second fresh observation can save an early checkpoint. The boundary and 30-second checkpoint extend the same interval.

In Ask Doodle, choose today's saved history. Ask “How long did I spend on River postcard.txt?” and compare the answer with the saved foreground intervals for that file. A History entry like `River postcard.txt [link] - Text Editor` should be searchable. The folder should remain hidden. The local filename can appear under **Why?** but should be absent from the evidence in a chat review. Use a fresh filename if you already have similar visits today. Check the selected day, app permissions and title saving before assuming that a missing result is a model problem.

Health is a snapshot of one live session. Pausing or starting fresh resets it. No titles, app identifiers or document paths belong in diagnostics. A focus notification, a stable sample, a service reply and a committed interval are different events. Count distinct eligible documents in History for the 54/54 target, using the [controlled filenames](../tests/fixtures/desktop-2026-12-21.json) once each. Ignore the warm-up retry duplicates.

| What you see | What to check |
|---|---|
| Paused or unavailable | Verify the build, service and pause reason. Start fresh after the last settings change. |
| Running with no focus changes | Switch between two separate windows. Check listener status and reconnections. |
| Focus changes but no approvals | Check stable samples, app identification, permission levels and filtering. |
| Dispatches but no service receipts or acknowledgements | Refresh health and inspect service availability and version matching. |
| Live activity but no committed intervals | Check the storage detail, saved grants, title saving, idle status and whether you switched away. |
| Both documents saved but Ask cannot find them | Check the selected day, search scope, actual retrieval backend and Details. |

## 4. Check Ask Doodle in the animated interface

Use the [5.8.5 replay table](reports/phase-5-8-5-replay.csv) for the short titles. Start with Q4 and Q7. Then try Q5, Q6 and X2 separately. For an uncertain result, open **Why?**, select the intended visits with **Include** and check duration and first-seen follow-ups. Record the automatic answer before making any changes. Keep the same time scope. Use only fictional records.

Under **Settings → Answers**, choose **BGE Small English (local)** and **Check local readiness**. Leave hosted reasoning off. Start a fresh title session after changing permissions. Alternate the two approved editors, using the following new fictional documents in order for about 10 seconds each.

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

Use **Pause observation**, switch to another fictional document and confirm it is absent after restarting. Verify that switching windows during manual pause never resumes observation. Browser and terminal titles remain suppressed. Never use sensitive material for these checks.

For an optional NVIDIA check, use only fictional data and an individually approved app. Ask for an explanation, inspect **Review** and cancel once. Verify the preview contains only intended evidence. Only choose **Send once** on a fresh review if you accept the provider's data handling and any charges. Check the response, citations and provider indicator in the bubble. Local timing should stay unchanged. A local fallback cannot verify hosted generation.

For idle CPU, leave Doodle alone with no active model request. If `pidstat` is already available, run `pidstat -u -r -p "$(systemctl --user show where-was-i.service -p MainPID --value)" 5 12` while the service is active. Aim for average backend CPU below 1%. The short-lived BGE worker has separate memory costs.

If something fails, share only the build numbers, anonymous counters, visible reason and failed fictional step. Keep API keys, personal titles, logs and the database private.

## Installed desktop checks

1. Review the [update checklist](#1-check-the-checkout-before-updating). Pause observation and leave sharing off. Run the following yourself for the existing installation. For a first installation use `bash install.sh` in place of update.

```bash
cd ~/Programs/Doodle
bash doctor.sh
bash update.sh
```

2. Sign out and back in. Run `bash doctor.sh`, `gnome-extensions info where-was-i@companion.local` and `systemctl --user status where-was-i.service --no-pager`. Confirm one service instance and version 35. Verify the configured startup preference.
3. Use a disposable account. For Chrome and Firefox separately open Privacy/Public.html normally. Open a private window first, verify its indicator, then use Open File for Privacy/Second.html. Alternate for 15 seconds and repeat rapidly. Repeat with temporary All Apps. Check bubble, previous place, history and corrections without querying the private title. Record selective pass, conservative suppression, blocked or failed for each browser. App-only suppression is expected. If Juniper Lantern Schedule appears anywhere, pause immediately and keep sharing off.
4. With saved title access and history enabled alternate Warmup/River postcard.txt and Warmup/Summer postcard.rtf ten times each at about five seconds. Add a 60-second control, then switch away. Compare observed, approved, saved and displayed durations. Record the 54 documents by app if practical.
5. Open Invitation designs, Laptop recycling, Banquet hall quotes and Guest list spreadsheet in order. Ask “Which activities might be related?” and “What connects these activities?” in fresh conversations. Record accepted and Possible visits. Under Why? include the venue if needed, ask “How long did I spend on it?”, exclude and Undo. Check unique duration changes, keyboard navigation and typing focus.
6. Cancel a slow query, submit another and pause. No late result may reopen the bubble. Lock for one minute and unlock. Check stale context and counted time. After saving work repeat login and a real reboot. Check for duplicates, downtime and startup preference. During one normal workday record idle CPU, service RSS, separate worker peak and release, cold and warm latency, restarts and missed visits at start, after questions, midday and finish. Targets are below 80 MiB service RSS, 1% idle CPU and one second local p95.
7. NVIDIA is optional. Simulated review, exclusions, cancellation and response validation passed. Live dispatch, parsing, display and quality remain unverified. Only in a clean fictional session review every field, exclude an item, cancel and verify expiry without dispatch. If deliberately approved, review two fresh fictional labels and send once. Reject invented actions, times or IDs. Never paste keys or personal payloads into reports.

## Return assistance

1. Confirm version 35 and 6.7.6 in the panel and service. Verify Off on a clean install and an upgrade. Test manual recall with AI and history disabled. Complete the privacy checks above first. Stop observation if any protected title appears.
2. On a disposable desktop use a harmless native editor. Enable only its approved selected-label access and one other permitted window. Choose Test quietly. Start fresh with titles, select a known tab, let it settle, mark it and add a fictional next step. A weak identity means use manual recall. Never grant extra browser access to make this work.
3. Work actively elsewhere for over ten minutes without idle, lock, overview or permission changes. Return to the original tab for five seconds. Open Desktop and refresh counts. Expect one would_show and zero shown. Repeat separately below ten minutes and with a different tab. Expect no new would_show.
4. Only after these pass, try Show a quiet reminder on a fresh run. Verify one static dot, retained editor focus, no automatic text and keyboard access through the panel. Review the approved place, note and Why. Test Escape, outside click, Later, Dismiss and Off separately. Check ordinary recall during cooldown.
5. Repeat with history enabled but saved titles and notes disabled. Test a goal-only assignment, a linked reference, revocation during Review, private gaps, idle, DND, screen sharing, fullscreen, reduced motion, two monitors, lock, suspend and service replacement. Verify no stale text or delayed repeat.
6. Count eligible opportunities, unsupported items, useful, unnecessary, missed and mistimed prompts separately over several sessions. Silence has unknown meaning. Report denominators and avoid private labels. Keep automatic help experimental until real stable tab support and these safety checks pass.

### Quick test

1. Start observation with titles after approving **Titles and selected labels** for a harmless native app and **Titles** for a second unrelated window. Keep sharing off. Open Settings from the panel. In Desktop turn on Show Doodle and Speech bubbles. Make sure Mute proactive questions and Do Not Disturb are off.
2. Select **Test quietly** under Help me resume and press **Start / reset test**. Switch directly to a supported tab. Wait for **Test · Tab ready**, then mark it from the panel. A title, a selected label without an ID or a document by itself cannot qualify. If blocked, use **Refresh counts** to inspect the last item without exposing its label.
3. Switch with Alt+Tab and spend at least 15 active seconds in the second approved window. Wait for **Return now**, switch back and allow three stable seconds. Expect **Passed** and one would-show in Desktop. No dot should appear.
4. Repeat from step 2 with **Show a quiet reminder**. The dot should appear once and expire within about 15 seconds. Check Review and Why before it expires. If a cue was displayed, allow 30 seconds between quick cues. Later snoozes the current marker for 30 seconds during a test. A normal prompt still imposes 30 minutes. The three-prompt session limit remains in force.
5. Return too early, change the tab, open the overview and try a privacy gap in separate runs. Verify no false reminder and read the diagnostic. Re-mark when the match was cleared. Press **Stop test** and check for the saved departure time (600 seconds by default) and 5 seconds stable. Pause or switch Help me resume modes and verify the test stays off. Quick checks alone do not verify normal timing or real application coverage.

### Broader observation switch

With synthetic documents, enable **Memory → Broader observation · this session**. Check that observation restarts and the previous live marker disappears. Start Quick test and mark a **Window ready** item. Move to a second eligible window for 15 active seconds, then return to the first for three stable seconds. Expect a window-specific Review in visible mode. Try a second window with an identical title and check that it cannot trigger the first window’s reminder. Verify Ignore, explicit App only and private-window rejection. Use fictional browser and terminal titles to check temporary display. Confirm they disappear after pause and stay out of saved history and provider previews. Turn the switch off and check that observation pauses and the next normal start restores the prior scope.

## Phase 6.4 owner checks

Run `TMPDIR=/dev/shm bash test.sh --away` for the isolated Shell case. The [release report](reports/phase-6-4-away-check-in.md) lists all modes. Keep the new option Off until the return-only checks above pass.

- [ ] Verify saved grants, history preference, return mode and startup choice survive upgrade. Confirm away assistance defaults to Off on a fresh install and keeps your previous choice on upgrade.
- [ ] Follow [Check in while away](../README.md#check-in-while-away) with fictional files. Compare linked, unknown and explicitly separate tasks. Only the third should increment **would show**.
- [ ] Repeat in visible mode. Confirm one dot while away, no focus change, keyboard Review, correct note, timing in Why, and no repeat upon return. Return before display in a separate run and verify normal return assistance still works.
- [ ] Test Undo, Still working, Escape, Dismiss, break expiry and End break on separate departures. Verify no catch-up. Check the cooldown and session cap.
- [ ] Test revoked access, unmark, pause, lock, suspend, DND, fullscreen, sharing, hidden character and two monitors. Verify no stale detail or input capture. Use only synthetic content for privacy checks.
- [ ] Stop Quick test. Compare ten active minutes on linked work and separate work. Record helpful, unnecessary, missed and ignored prompts separately. Stop rollout on protected content, a linked-work cue, focus theft, duplicate displays or changed grants.

## Phase 6.5 owner checks

Use fictional documents and existing approved apps. Verify the Phase 6.4 checks first. Keep hosted sharing off. A separate desktop account is safest for changing grants or testing private windows. Record your original preferences before testing.

1. Confirm extension 35, Settings and service 6.7.6. Check your original grants, startup choice, reminder modes, history and marker behavior. A fresh install has both modes Off and both delays at ten minutes with quiet hours disabled.
2. In **Reminders → Reminder timing**, select 15 minutes for return and 30 minutes for away. Enable quiet hours and enter equal start and end times. Save must report an error. Save different valid times, close Settings, reopen, and verify the saved values. Ensure observation stays in the same session.
3. Set a quiet period covering the next few minutes. Use Quick test with a verified marked tab and an explicitly separate visit. After 15 active seconds and a three-second input pause, expect no dot, even with cue mode enabled. Refresh counts to confirm the reason. Open manual Check in and Where was I? successfully. Verify no catch-up as the quiet period ends. Repeat across midnight when practical.
4. With quiet hours off, repeat Quick test. Click a dot and mute the mark. Refresh counts. Verify both reminder types stay silent for that work, manual recall still shows the mark and no persistent delay changed. Unmute. Remove the mark and mark a different document with the same title. Verify the old choice does not follow it. Repeat with an explicitly linked goal and end the goal.
5. Stop Quick test. Confirm 900 seconds for return and 1,800 for away. In a regular session qualify for a return dot, then select **Give me longer · save 20 min**. Only the return value should change. In a separate run, choose the corresponding away option. Check that an ignored dot and Dismiss do not change either value. Real cooldowns still apply.
6. Start a countdown, then save changed timing or enter quiet hours. No pending dot or stale review should be usable. Check **Reset timing only** restores defaults without deleting history, changing mode switches, ending an active break, granting access or unmuting work. Verify session mutes disappear after pausing and restarting. Check persistence through sign-out and sign-in.
7. With one or two monitors, try keyboard navigation, full screen, DND, lock/unlock and suspend/resume. Confirm no duplicate dot, stale reveal or focus theft. If a sensitive title appears, pause observation and investigate before further use. Restore your chosen timing and mode settings.

## Additional conversation checks

Use a fictional document and an approved native app (for example, a harmless text note titled **Balcony Garden**). Keep hosted sharing off during initial checks.

1. Confirm extension 35, Settings and service 6.7.6 after signing out and back in. Confirm previous grants, startup choice, history preferences, reminder modes and Phase 6.5 timing values survived unchanged (with `general-cloud-text`, `share-notes-cloud`, and `ollama-auto-local` defaulting to `false`).
2. On a fresh or ungranted profile, click Doodle. Verify it shows **Hi, I’m Doodle**, stays **Paused**, and offers **Try an example** and **Memory**. Click **Try an example**, then close. Confirm observation stayed paused and nothing entered history.
3. Start an approved title session. Click Doodle, choose **Remember this**, open **Settings → Session**, and save a short next-step note (e.g., “Check how often to water the seedlings”).
4. Open two other harmless windows (e.g., a list and a sports page), then click Doodle or choose **More → Ask Doodle**. Confirm the inline input opens inside the bubble (not the full Settings window). Type while switching focus back briefly or waiting for a status refresh to confirm your draft stays intact.
5. Ask “Where was I?”, then “What was I going to check?”, then “What did I open just before the sports results?” Verify the saved note answers the first two and chronological order answers the third.
6. Ask “What did it say?” on a title-only window. Verify Doodle honestly reports that it can see only the title, without inventing contents.
7. Open **How do you know?** to check sources and correction controls, then **Technical details** one level deeper. Verify no internal labels appear on the main answer card.
8. Press `Escape` to close the bubble and verify keyboard focus returns to the original app without stealing focus from a newer window. Test `Tab` / `Shift+Tab`, long (>300-char) Unicode input, hidden character fallback to Settings, **Pause observation**, **Clear current session**, and **Delete saved history…** (confirming Cancel leaves history intact).
