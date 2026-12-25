# Doodle · Where Was I?

Doodle is an animated, full-body desktop companion for Ubuntu GNOME Shell 46 or 50 on Wayland. Click Doodle to recall a previous place, or use the original panel face to mark work and manage privacy. Both share one extension and one local Python service. **Observation starts paused by default.** You can opt into starting a fresh session at login.

**Doodle 6.6.1 · extension 28** is the stabilization release for STARTER: it removes one-click saved-history deletion from the panel in favor of two-step ticketed confirmation in Settings, unifies **Summarize my day** across button/shortcut/typed wording, aligns named and broad local BGE discovery, fixes conversational references and ambiguous budget selection, makes observation/history health truthful, and adds typed provider error outcomes. Existing Phase 1–6.5 features, reminder timing preferences, quiet hours, scoped mutes and saved history remain intact. [6.6.1 repair report](docs/reports/phase-6-6-1-repair.md) · [STARTER release report](docs/reports/starter-everyday-assistant.md) · [Desktop checklist](docs/verification.md#starter-owner-checks) · [Return reminders](#help-me-resume)

## Reminder timing

Open **Settings → Desktop → Reminder timing**. Set a minimum absence for a reminder after returning and a separate delay for a check-in while away. Both start at 10 active minutes. Choose 10, 15, 20, 30, 45 or 60 minutes. Press **Save timing**. Enabling the reminders themselves is a separate choice in **Check-in and suggestions**.

- **Quiet hours** silence automatic check-ins, group suggestions and reminder dots. Enter 24-hour local times. For example, 22:00 through 07:00 includes 22:00 and ends at 07:00. Both times must differ when enabled. Manual questions and recall still work. Quiet hours do not pause observation. Use Pause before sensitive work.
- **Give me longer** on a normal dot saves the displayed delay for that reminder type across all work. This choice is hidden in Quick test, at 60 minutes or when the key is locked. Dismissing or ignoring a dot never changes your timing.
- **Mute this mark** or **Mute this goal** silences both reminder types for the current mark or goal until it changes or the observation session ends. Open Desktop, press **Refresh counts**, then use **Unmute** in Reminder timing. The mute uses an opaque reference in memory. It never matches by title.
- **Reset timing only** restores the timing defaults. Mutes, mode switches, breaks, cooldowns, permissions, marks and saved history are separate. A timing change discards any pending reminder. Start a fresh departure and, for an isolated visit, explicitly select Separate again.

## Check in while away

This option starts **Off**. It works without history or AI. Doodle only starts counting after you explicitly identify separate work. Unknown and linked work stay quiet.

1. Start an approved title session. Keep Broader observation off. Open **Settings → Desktop → Check-in and suggestions** with matching Shell and service builds. Set **Check in while away** to **Test quietly**. Leave **Help me resume** off to test the new behavior alone. Press **Start / reset test**.
2. In a permitted native editor with **Titles and selected labels**, wait for **Tab ready**. Mark the tab as work. Optionally save a next step.
3. Switch to another approved task. In the Doodle panel choose **Separate from this goal**. Check the scope shown on the button. A visit applies only here. Linked activities cover explicit members of that pair while the anchor and links remain valid. **Related to this goal** and **Undo** let you correct a choice.
4. Stay in the separate task for 15 active seconds. Pause input for three seconds near the end. Then check **Refresh counts** in Desktop. Expect one **would show** with no dot. Opening Settings early can interrupt the test.
5. Select **Show a quiet reminder**, start a fresh Quick test and repeat from the mark. Stay away. Click the stationary dot or use **Review check-in** in the panel. **Review** shows the permitted place and any saved next step. **Why?** explains the timing. You can also choose **Still working on this**, **Taking a break** or **Dismiss**. A break leaves observation unchanged. Use **End break** in the panel to end it early.
6. Stop Quick test. Normal timing defaults to ten active minutes. The input pause can occur at the threshold or within the next minute (15 seconds in Quick test). A break and the shared cooldown each last 30 minutes (30 seconds in Quick test). At most three automatic displays are allowed per observation session. A displayed check-in suppresses a second automatic reminder on that return.

If the option is missing, check the active title session and both build numbers. If the dot is missing, check the last attempt, mute, Do Not Disturb, fullscreen, character and bubble visibility, and the shared budget. Manual **Where was I?** remains available.

## Broader observation

Open Settings from the Doodle panel. Under **Observation → Observation scope**, turn on **Broader observation · this session**. This starts a fresh session immediately and clears live visits and your marker. It includes permitted titles for newly opened eligible apps. Existing Ignore and app-only limits still apply. **Browser and terminal titles become visible in live recall.** GNOME can miss private windows. Pause before sensitive work. The extra titles are excluded from model evidence, activity groups and saved history. Selected labels still require a separate grant. History, AI sharing and login settings do not change.

Without a stable tab ID, Quick test can now say **Window ready**. Mark the window, switch to a different window, then return to the original window with the same unmasked title. Review identifies a window match. Two tabs with identical titles in that window may be indistinguishable. A different window with the same title cannot stand in for it.

Turn the switch off to pause and clear the live session. The next ordinary start uses your previous scope. Choose **Approved only** under Saved app scope if you want future starts limited to approved apps. The switch resets on pause and does not delete saved history.

## Help me resume

Choose **Settings → Desktop → Check-in and suggestions → Help me resume**. Off is the default. Test quietly counts opportunities in memory. Show a quiet reminder enables a static dot. The setting grants no observation, history or AI access. Mute proactive questions overrides reminders.

1. Use a permitted native app with selected-label access and a verified tab identifier. Mark that tab after selection settles. Optionally save a next step in Session.
2. Spend the configured minimum time in other permitted work (ten active minutes by default). Return to the same tab for five stable seconds. Idle, uncertain selections and sensitive gaps can invalidate the run. A title by itself cannot qualify.
3. In Test quietly, use **Refresh counts** in Desktop. In cue mode, click the dot or choose **Review return reminder** in the panel. Only **Review** reveals the approved place and optional note. **Why?** explains the match. **Later** snoozes the anchor for 30 minutes. **Dismiss** closes this return. Both require a fresh departure to qualify again.

### Quick test

After starting title observation with the necessary app grants, open **Settings → Desktop → Help me resume**. Choose **Test quietly** to check eligibility or **Show a quiet reminder** to test the dot. Press **Start / reset test**. Return to a permitted tab and watch the top panel.

| Panel | What to do |
| --- | --- |
| Window ready | In broader observation, mark this window and leave its title unchanged. |
| Tab ready | Mark this tab as work now, even if you marked it before starting the test. |
| Marked | Switch directly to a different approved, unrelated window with an allowed title. |
| Away | Keep using that window until **Return now** appears at 15 active seconds. |
| Back | Stay on the original tab for 3 seconds with menus closed. |
| Passed or Dot ready | Quiet mode records one would-show. Visible mode shows a dot for up to 15 seconds. Click it and select **Review**. |
| No tab ID or Check access | Open Desktop and press **Refresh counts** for the last observation and reason. An app can expose a label without a stable ID. |

Use **Stop test** to restore normal timing. Quick test resets the temporary match and counters. Your work marker, saved history, access rules and the actual prompt budget are retained. Pausing or changing the reminder mode ends the test. See [timing and safety checks](docs/verification.md#quick-test).

Manual **Where was I?** still works without stable identifiers. Keep observation paused before private browsing. [Run the verification sequence](docs/verification.md#return-assistance).

Ask Doodle can find approved documents when an editor adds a masked folder to the window title. Search uses only the recognized filename locally. The folder stays hidden and the recovered filename stays out of chat requests.

After editing permissions, use Settings → Observation → Start with saved app access. Choose app names or permitted titles. Refresh health after switching windows to check the last successful observation and committed intervals. Pause before private browsing. Leave embeddings and sharing off for affected history.

[Update](#update-an-existing-installation) · [Verify your setup](docs/verification.md) · [Troubleshoot](#troubleshooting-commands) · [Privacy](#privacy) · [Documentation and reports](docs/README.md)

## Run Doodle

Use a terminal in your Ubuntu GNOME Wayland desktop session. GNOME Shell 50.1 is supported. Run these commands as your regular desktop user.

**1. Install once.** If the installer already printed `Files installed`, go straight to step 2. For a fresh installation, run:

```bash
cd ~/Programs/Doodle
bash install.sh
```

The installer starts the companion service and enables it for future graphical logins. To upgrade an existing installation, follow [Update an existing installation](#update-an-existing-installation).

**2. Sign out of GNOME and sign back in.** This lets GNOME Shell discover the extension. If you tried enabling it immediately after installing and saw `Extension “where-was-i@companion.local” does not exist`, complete this sign-out and sign-in first.

**3. Enable Doodle and verify it.** Open a terminal in the new session and run:

```bash
gnome-extensions enable where-was-i@companion.local
bash ~/Programs/Doodle/doctor.sh
```

Look for `OK  Extension active  True` and `OK  where-was-i.service  active`. Click the Doodle character to open its menu, or click the panel face to manage observation. Observation starts paused.

## Repository layout

Run commands from the project root. Keep the management scripts here so existing install and update commands continue to work.

| Directory | Contents |
|---|---|
| `gnome/` | GNOME Shell extension, character controller, styles and settings schemas |
| `companion/` | Python service, privacy checks, context recovery, model integrations and GTK settings |
| `doodle_hybrid/` | Keyword and semantic ranking, topic checks and reviewed decisions |
| `doodle_memory/` | Integrated SQLite history, tracker and background writer |
| `systemd/` | Main service and optional history cleanup units |
| `assets/doodle/` | Character artwork, sprite sheets and [offline playroom](assets/doodle/playroom.html) |
| `assets/design/` | Original bubble, everyday interface and motion references |
| `systemd/legacy/` | Previous cleanup service definition retained for updater migration checks |
| `tests/` | Automated Python, JavaScript, GTK and private D-Bus tests |
| `tests/fixtures/` | Replay inputs and expected results for automated checks |
| [tests/manual/](tests/manual/index.html) | Offline manual test page and sample documents |
| `tools/` | Diagnostics, replay tools and benchmarks |
| [docs/](docs/README.md) | Setup, verification, architecture and release reports |

Open the manual test page with `xdg-open tests/manual/index.html`. For a fictional activity replay, run `/usr/bin/python3 -B -m tools.phase5_probe`.

| Laptop | Curious | Welcome | Sleep |
|:--:|:--:|:--:|:--:|
| ![Doodle writing code](assets/doodle/artwork/focus.png) | ![Curious Doodle](assets/doodle/artwork/curious.png) | ![Doodle waving](assets/doodle/artwork/welcome.png) | ![Sleeping Doodle](assets/doodle/artwork/sleep.png) |
| Think | Pout | Celebrate | Walk |
| ![Doodle thinking](assets/doodle/artwork/think.png) | ![Doodle pouting](assets/doodle/artwork/pout.png) | ![Doodle celebrating](assets/doodle/artwork/celebrate.png) | ![Doodle walking](assets/doodle/artwork/walk.png) |

The images above are original kit thumbnails. [preview.html](assets/doodle/preview.html) shows the browser artwork offline. The desktop uses the supplied transparent PNG sprite sheets.

## Ask Doodle · Phase 5

**Ask Doodle accepts English questions.** A question can contain a Unicode title or filename. For a unique document, try “What came before River postcard?” with or without the filename extension. Try “What was I working on?”, “What interrupted it?”, “How long did I spend on it?” and “Which apps did I use for that?”. Quote an exact phrase or add “excluding” and a phrase to omit. Open **Why?** in Settings or the bubble to see elapsed seconds, uncertainty and correction controls. A suggested addition shows the change in total after accounting for overlap. Nearby observations remain outside the total until you include them.

**Choose a retrieval backend** under **Settings → AI Models → Activity questions → Local search**. Existing MiniLM users stay on MiniLM. New users start on Keywords. BGE Small English (local) is optional and experimental. It uses a separate CPU worker. No model is installed or downloaded by Doodle. Use [Section 12 of the BGE setup guide](docs/bge-setup.md#12-owner-run-downloads-and-local-checks) for the pinned model, tokenizer, checksums and dedicated virtual environment. Keep the system Python service unchanged. Run these from the checkout after setup, outside the disposable test wrapper.

```bash
/usr/bin/python3 -B -m tools.check_bge --synthetic
/usr/bin/python3 -B -m tools.evaluate_english --backend bge --synthetic
/usr/bin/python3 -B -m tools.evaluate_english --backend keywords --synthetic
```

The optional MiniLM comparison uses the existing verified loopback server. Run `/usr/bin/python3 -B -m tools.evaluate_english --backend minilm --synthetic` only when you want to contact that local instance. Add `--trace` for synthetic decision details. A readiness pass verifies inference, while the evaluation checks membership separately. See [results, limits and rollback](docs/reports/phase-5-8-5.md) before updating.

**For a reviewed explanation**, ask “Explain my recent activities” or explicitly request AI summary. Ordinary searches and direct timing questions stay local. Check the provider, model and exact request before choosing **Send once**. Excluding a review item replaces the approval. Including or excluding a local member cancels it.

To replay the fictional examples without any model, run `/usr/bin/python3 -B -m tools.phase5_probe` and `/usr/bin/python3 -B -m tools.benchmark_subjects` from this checkout. The simulated scores demonstrate how the app handles evidence. Accuracy with your local model may differ.

Run `/usr/bin/python3 -B -m tools.replay_phase5` for the offline solar example. The separate `/usr/bin/python3 -B -m tools.check_minilm` probe uses fictional labels and contacts only the local Ollama server. Under **AI Models → Activity questions**, you can choose brief answers or opt into local rating counters. Reset both there. **Session → Clear conversation** forgets the last subject and cancels pending approval without erasing history.

**AI summary and Ask Doodle share one local-first search.** Use the [existing update steps](#update-an-existing-installation) to load both the Python and GNOME changes. No new dependency, model download or database migration is required.

For a live overview, choose **More → AI summary** on Doodle. For a saved day or activity, open **Settings → Session → Ask Doodle**, choose **Search in**, optionally select an activity, then choose **AI summary for this scope**. The scope appears above the answer. The overview counts the full permitted interval, shows up to four leading groups with examples, and puts remaining time under Other. Group names come from permitted labels. Confirmed activities and repeated titles help determine the breakdown. Use **Why?** for the titles and **Details** for coverage, field permissions, configured model, actual retrieval and answer origin. A missing or empty scope never supplies fictional history.

Open the character → **More → Ask Doodle** or the panel → **More → Ask Doodle…**. This opens the native question field in **Settings → Session**. Enable the character and speech bubbles under Desktop to see results. No account, inference runtime, key, model or network access is needed for keyword search.

1. Choose **Live session** or one of the saved date ranges. Saved dates require History to be enabled and already populated. For a specific activity, refresh **Activities**, select an activity and enable **Only the selected activity**. A goal does not automatically own every window opened since you named it.
2. Choose **Search or review**. For chronological recall try “What was I doing before I opened the cinema listings?” For a single eligible result **Interpret** offers a separate review when a reasoning profile is selected. Ask about a topic and then “When did I first see it?” within ten minutes. Doodle keeps references in memory only and can ask you to name the topic again after a reset, access change or ambiguous match. Try “What was I learning earlier?” and then “What was my latest activity?” The first asks about a possible topic. The second looks up the latest matching observation. A window title alone only establishes a window. Suggestions do not switch windows.
3. **Why?** shows original permitted observations in local time order. **Details** separates actual retrieval, reasoning, elapsed processing time and fallback reasons. Keyword search works offline. Local MiniLM uses the optional verified loopback model. Local history covers direct questions without AI.
4. **Last place**, **How long in scope?** and **Selected recent item** bypass models. Select a live item under Recent activity before using the last of those buttons. The live buffer contains up to 100 visits. The scope button totals the selected interval or confirmed activity. For a subject, type a question and use **Search or review**. Gaps between titles never measure time spent. **Compare selected activity** restricts the search to the chosen activity.
5. With reasoning enabled, choose **Review** to inspect the destination, model, question, eligible records and complete JSON. Use Tab and Enter on **Review** in the bubble or expand **Review exact request** under **Settings → Session → Ask Doodle**. Both share one ticket, including when the bubble is hidden and Settings handles the question. Only **Send once** authorizes a request. Excluding an item creates a new review. Editing, cancelling or changing access invalidates the old one. A review expires within 90 seconds. Sending cannot be undone. Doodle checks the proposed relationship locally and never executes a suggestion.

**Compare two visits.** In **Settings → Session → Activities**, select **Refresh**, expand **Choose observations** and select exactly two live visits from Recent. Choose **Compare two selected live visits**. A single common word may be inconclusive. A third focused window cannot replace the selection. A real focus change still cancels a pending request.

**Compare days.** With saved history enabled, ask “Compare today and yesterday”. Both numbers use local calendar days. Zero means no measured time. For a longer range, “Compare two days” uses the first and last dates of the chosen range. For a single morning use “What did I do this morning?”. Open Details to check full visit counts against the number of distinct labels embedded.

**Check a topic.** Ask “What was I researching about cycling?”, then “When did I first see it?” and “How long did I spend on it?” Quoting a phrase in a timing question like `How long on "cycling"?` limits the answer to literal title or selected label matches. Unquoted topic questions can use verified local embeddings when enabled. The time comes from foreground measurements. Whether a visit belongs to the topic can be uncertain.

**Check the calculation.** Open **Why?** for the local cutoff, visits, match reasons and seconds. Select **Exclude** on a visit to recompute the union. Select **Include** to restore it or accept a possible match. **Undo last change** restores one edit while that answer is active. These edits affect the current conversation, close pending reviews and leave history intact. A partial result calls for a narrower scope. A provider review has its own **Exclude** controls for the outbound request.

**Troubleshooting.** If nothing matches, verify the selected day, activity filter, approved apps and title access. Saved dates cannot reconstruct unrecorded history. If **Review** is missing, check whether the question was a direct lookup, the provider profile was saved and any titles qualify. If MiniLM falls back, check **Details** and use **Check local readiness** only with your own trusted local server. You can keep reasoning off.

### Optional retrieval and reasoning

Under **Settings → AI Models → Activity questions**, the model controls below apply immediately. The existing **Save Configuration** button still saves a model profile for the selected provider. Choose **Reasoning** separately to use that profile for questions and summaries.

| Control | Behavior |
|---|---|
| Local search → Keywords | Default for a new profile. No model process. |
| Local search → BGE Small English (local) | Requires the [Section 12 files](docs/bge-setup.md). Up to 16 distinct eligible titles per batch. Long discovery can use two time windows and a comparison batch. Missing or invalid files give a keyword answer. |
| Local search → MiniLM (Ollama) | Optional. Enabling it permits a local batch of the question and up to 12 eligible labels for search, topic timing, first seen or summaries, before reviewing any chat request. Requires a trusted Ollama server on 127.0.0.1 port 11434 with cloud disabled and an already installed `all-minilm:22m`. Choose **Check local readiness** to check the server and selected local models without sending activity. Unavailable embeddings fall back to keywords. |
| Reasoning | Off by default. Choose **Local Ollama**, **NVIDIA direct** or **OpenRouter**. Doodle uses that provider's saved profile and never switches providers on failure. A local server must report cloud disabled and local model capabilities. Avoid tunnels, proxies and untrusted runtimes. |
| Allow reviewed hosted questions | Off by default. Enabling it allows a separate review of a real question and up to four projected labels from individually approved apps. Each chat still requires **Send once**. Saved history, a key, All apps and temporary title grants alone cannot authorize sharing. |
| Also allow reviewed hosted summaries | Off by default. Requires the hosted questions switch too. Enabling both allows review of a real summary for the selected scope. The same four-record, 8 KiB and single-use limits apply. |

For local retrieval with NVIDIA reasoning, first save the NVIDIA profile using the [provider setup](#connect-a-provider). Enable MiniLM and choose NVIDIA direct. Keep hosted sharing off for **Test connection · fictional review**. That test reconstructs a fixed fictional question and observations. Choose **Review** in the bubble to inspect it. It ignores the contents of your question field. Confirming it contacts the selected provider and can cost credits. Each approved send checks current access. For real NVIDIA questions a successful model lookup may be reused for up to five minutes with the same key and model. Enable reviewed sharing only if your provider's terms permit the data and you want to review real questions. No models are installed by Doodle.

The separate **History → Preview local Ollama topics** action stays local. The legacy custom endpoint remains limited to a fictional connection test. To disable all question and summary model use, select Keywords, turn off both hosted switches and set **Reasoning** to **Off**. The legacy topic and test profiles have their own default.

## Activity awareness · version 11

**Try it while paused.** Open the panel face → **More → Check in → Name a goal**. In **Settings → Session → Activities**, type a short goal in your own language and choose **Name a goal**. No app selection, folder, account, key or model is required. The check-in closes after 13 seconds if ignored. Skip leaves your existing observation choice alone.

- **Current activity** is available in the character's **More** menu and the panel. Use **Switch activity** to return to an unfinished goal. Switching pauses the previous activity. **Where was I?** shows the current or most recently paused goal, permitted place and saved next step when available.
- In **Session → Activities**, **Refresh** loads the current choices. Select an activity, type into **Goal name or next step**, then choose **Rename** or **Save next step**. Expand **Choose observations** to review each item before adding, removing or splitting a selection. For a merge, select the destination under **Activity** and the source under **Merge from**. The destination keeps its name and note. **Undo** reverses one edit in this session for up to ten minutes. Confirmed deletion is final. Deleting an activity removes its links and leaves the underlying history subject to its own deletion controls.
- Under **Settings → Desktop → Check-in and suggestions**, opt into **Ask about goals at login** and **Suggest groups during observation** separately. Both default off. **Mute proactive questions** silences both. Pausing an activity leaves observation running. Use the panel's observation pause control to stop collection.
- A suggestion is a question. Inspect **Why this guess? → Edit selection** before deciding. **Keep separate** rejects this evidence pairing in this session. **Decide later** leaves it available for manual review. Only confirmation changes membership. A goal never assigns future windows or sends anything to AI.

### Optional evidence

In **Settings → Observation**, configure only the sources you want. Changes pause observation. Start a fresh **include titles** session to use these sources. App names only mode disables all three. **Session → Background evidence → Refresh evidence** shows the latest folder and playback changes.

| Source | What is required and what you can see |
|---|---|
| Selected items | Allow titles and selected labels for an individual app. An accessible selected tab, visible document, page number or selected filename may be available. If the app has no verified desktop entry, use **Allow this unregistered window · identity only** in the panel for a temporary anonymous session without titles or disk capture. |
| Folder changes | **Add folder** approves direct file changes in one visible local directory. Up to 12 directories are allowed. Save comma-separated filename exclusion patterns as needed. Hidden paths, symlinks, home and the filesystem root are excluded. Filenames can be selected manually. No file contents or recursive scan. |
| Playback context | **Refresh players**, select the running MPRIS name and choose **Allow**. Explicitly approve the player's desktop app too. Up to eight exact player names are allowed. **Include playing title** also requires app title permission. A player without a matching desktop ID stays unavailable. Paused and playing states add zero focus time. |

Approved folder paths, exclusions, player names and the last greeting date are local preferences. Folder and playback events stay in RAM. A folder grant covers file changes from any program, including background programs. Revoke it before working with sensitive files. If **Folder monitoring unavailable** appears, check that the directory still exists, reselect it and restart observation. If the system has exhausted file monitors, close unused programs and try again later. Doodle never changes system limits.

**Saving goals** requires both **History → Keep activity on this device for 7 days** and **Save confirmed activities, marked goals and next steps**. These existing preferences also apply after an update. Otherwise goals are temporary and can disappear on permission changes or service restart. Only eligible saved foreground intervals can become durable links. Renaming refreshes the goal's retention period. Switching does not renew the goal or its next step. See the [verification checklist](docs/manual-tests.md).

## Seven-day history

**Version 8 · Phase 4.1** adds a separate, optional local History page. No database or history worker is created by default. Updating preserves existing saved data. The new switches default to off. Selecting automatic observation at login does not enable saving.

1. Open **Doodle → Settings → Observation**. Use **Refresh open apps** and save access for a harmless test app. Temporary permissions and individual title matches alone cannot authorize storage. In All apps, the saved default applies to verified apps except exclusions.
2. In **History**, enable **Keep activity on this device for 7 days**. Separately choose whether to save permitted titles and verified labels, and whether to save confirmed activities, marked goals and next steps. Window details and marker notes require at least title permission. Terminals retain app metadata only. Changes pause observation. Reducing app permission removes that app's saved rows. Reducing detail consent removes rows containing the withdrawn details. Turning **only** the main switch off leaves earlier history to expire. Choose **Erase all** to delete it now.
3. From the panel choose **Observation & app access → Start fresh** with the desired detail level. Look for **Recording history** while an eligible window has focus. Prior RAM observations are never imported. Stay in the window for at least 35 seconds. Mark it and let a marked interval accumulate before editing its note. Opening Settings ends the foreground interval.
4. Open **Settings → History** from the panel. Expand **Pick up where you left off** for the last confirmed foreground interval and latest marked work. Neither reopens windows nor restores a live marker. If prior details are protected by the current app-only mode, choose **Pause observation** before inspecting them.
5. Select Today, Yesterday or one of the other local dates in the rolling interval. **Show day** displays totals, per-app estimates and up to 20 rows. **Older entries** moves back one page. Search is a literal, case-insensitive substring. **Marked work only** restricts matches. **Recall up to 8** returns at most eight observations within 4,096 bytes. Partial results are labeled. Day totals remain unfiltered.
6. **Preview local Ollama topics** is optional. With local Ollama selected and two eligible titles or labels, inspect the exact topic request and confirm once within 60 seconds. The first matching title is the reference. Only validated relationships are shown. No notes, raw history or session identifiers go into this request. This History action never sends archived evidence to a hosted provider. Use Show day again to cancel a preview.

### Storage and deletion

The private plaintext SQLite file is `${XDG_DATA_HOME:-$HOME/.local/share}/doodle/history/history.sqlite3` (directory 0700, database 0600). Keep this path local and outside cloud sync. The service, settings and optional cleanup unit must use the same absolute XDG data home. Other programs running as your account can read plaintext. Filters cannot guarantee that titles or notes are free of secrets. Avoid sensitive apps. Backups can outlive retention.

**Pause observation** stops capture and preserves saved history. **Clear current session** clears the live session and card while preserving saved history. **Delete saved history…** opens **Settings → History** without deleting anything immediately. Every permanent deletion (one day, current capture session, one app across dates, or everything) uses a two-step confirmation dialog in Settings with **Cancel** as the default and Escape choice, backed by a one-use opaque ticket. Deletion stops observation. Wait for **Deletion confirmed · paused**. **Deletion unconfirmed** means data may remain. If an older unverifiable `pending-erase` flag exists on upgrade, Doodle quarantines it without auto-deleting and shows **Clear legacy pending deletion** in Settings so you can review safely. Check disk space and directory ownership, restore access and restart the service to retry a confirmed pending deletion. Start a new observation session only after cleanup. The RAM reset message alone never confirms disk deletion.

One focused window counts at a time. Visible seconds equal foreground plus idle plus unknown. Quiet reading can count as idle after 60 seconds. Missing idle signals count as unknown. Durations are estimates in whole seconds. A checkpoint extends one row about every 30 seconds. Interruption, clock jumps and power loss can lose the unconfirmed tail. Local midnight splits a row. Each segment expires 168 hours after its start, so eight calendar dates can overlap. Cleanup runs while the writer is active and on opening and accessing the database. When powered off, cleanup waits for the next run.

### Optional cleanup and rollback

The main service handles expiry. No extra timer is required or enabled by installation. The updater recognizes the kit's original optional service and redirects it to the integrated package. Do not install a second library from the standalone kit. If you specifically want hourly expiry while the service is stopped and your user manager is running, use these commands only after installation and after checking for existing customized units.

```bash
cd ~/Programs/Doodle
units="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
mkdir -p "$units"
install -m 600 systemd/doodle-history-clean.service systemd/doodle-history-clean.timer "$units/"
systemctl --user daemon-reload
systemctl --user enable --now doodle-history-clean.timer
```

Before uninstall or rollback, disable the optional timer if installed with `systemctl --user disable --now doodle-history-clean.timer`. Remove only those two optional unit files from the user unit directory and run `systemctl --user daemon-reload`. The main uninstaller leaves the history directory and keyring intact. To remove the database itself, stop the service and optional cleaner first, verify the path and remove only the dedicated `doodle/history` directory in Files.

For a functional rollback, turn off history, choose Stay paused at login and continue using live recall. To return to a trusted version 7 checkout, use this version's `bash uninstall.sh`, then run `bash install.sh` from that checkout and follow the [login and enable steps](#run-doodle). Version 7 does not access the database. Version 11 migrates schemas 1 and 2 to schema 3 on open. Never point an older writer or cleaner at a migrated store. No downgrade is performed.

## Update an existing installation

Use a terminal inside your GNOME session as the desktop user. Never use sudo for these scripts. Start with the read-only check.

```bash
cd ~/Programs/Doodle
bash doctor.sh
```

Before migration, expect `CHECK` for files that differ from the repository and, on the original build, the login link. Keep the full `assets/doodle` directory in the checkout. The updater needs `glib-compile-schemas` to build a private settings schema. The doctor exits 1 if any check needs attention. If it reports an unrecognized or modified **installed file**, see [update recovery](#update-failed-or-an-installed-file-was-modified).

When ready, save your work and choose **Pause observation** (or **Clear current session**) if available. Avoid **Delete saved history…** when upgrading. Updating restarts a running backend and clears its in-memory session. Run the following from the project directory.

```bash
bash update.sh
```

**Sign out of GNOME and sign back in.** This loads the new JavaScript and exercises the new login dependency. An already enabled extension stays enabled. An intentionally stopped backend stays stopped during update. An enabled one starts on the next graphical login.

Verify after login without restarting anything first.

```bash
cd ~/Programs/Doodle
bash doctor.sh
systemctl --user is-enabled where-was-i.service
systemctl --user is-active graphical-session.target where-was-i.service
gnome-extensions info where-was-i@companion.local
```

Expect required doctor rows to say `OK`. Optional bindings are reported as `INFO`. Check the installation, including `graphical=True legacy=False` and matching files. Look for `enabled`, two `active` lines and extension state `ACTIVE`. With default settings the panel should be **paused** with empty memory. On first use, look for a wave followed by a sleeping character near the bottom right. On-disk checks cannot prove which JavaScript Shell has loaded.

## Speech bubble · version 10

See the [six-action menu](docs/images/bubble-menu.png) and [scrolled request review](docs/images/bubble-review.png) on an isolated GNOME 46 Wayland display with synthetic windows. These screenshots stay in the documentation.

Click Doodle’s face or torso. The answer stays open while you read. Click the answer to finish the text reveal, **More** for six actions, the back arrow to return, or **×** to close. The character stays in place. Dragging moves the character and dismisses the conversation. Right-click opens the panel.

| Action | What to expect |
|---|---|
| Last observed place | The latest permitted observation with the time and known display or workspace. A privacy gap can leave this empty. |
| Marked work | The current marker, any saved goal and your next step. Add or change notes in **Settings → Session**. |
| Where was I? | The live marker, then the previous distinct observation. With history enabled and neither available, Doodle can show an earlier saved marker or foreground observation, even while paused. Current privacy and retention rules still apply. |
| Mark work or Remove work | Available once the observation is stable. Wait for the service acknowledgement. Removing the marker preserves ordinary history. Closing the bubble leaves the marker alone. |
| AI summary | Builds a live local overview. The chosen local retrieval model can run if enabled. Chat always requires review. |
| Review AI summary… | Opens the same scoped answer. Choose **Review**, inspect each row and the complete request, then **Cancel** or **Send once**. |

Local search works offline. A reviewed response can add an **AI interpretation** and a **Possible next step**. The labels are observations. They cannot establish page contents, intent or completion. If validation fails, Doodle shows local evidence and a reason. No suggestion is executed.

Keep the context stable during review. Switching places or changing the model invalidates the ticket. Cancelling while waiting stops local processing and discards late results. It cannot retract a request already sent. Doodle never saves a separate chat log.

Click the answer to focus it deliberately. Use Tab or Shift+Tab to move, Enter to activate, arrows in the menu, Page Up or Page Down to scroll and Escape to go back or dismiss. Turn off animation in **Settings → Desktop** for immediate answers.

## Compact panel

Right-click Doodle or click the top-bar face. The panel shares the bubble’s marker and session. Its **More** submenu also offers recall and opens the detailed Settings review. The separate **Connection test and legacy local topics** section supports **Preview fictional test** and **Preview Ollama suggestion**. Expand **Review exact request** before confirming. NVIDIA generation allows 60 seconds. Catalogue checks allow 10 seconds.

The panel shows status, the recall answer, a contextual mark or remove action, **Observation & app access**, **Pause observation**, **Clear current session**, **Delete saved history…** (opens Settings → History), and **Settings…**. Opening Settings from the panel gives you five pages.

- **History** manages [seven-day history](#seven-day-history) and previous work.
- **Session** shows places, marker notes, recent activity, corrections and optional summaries. It is available only through the panel. Opening this window suspends focus timing and preserves the last observed place.
- **AI Models** manages providers, credentials and generation limits.
- **Desktop** manages appearance, position and animation previews.
- **Observation** manages scope, saved access and startup.

## Choose what to observe

**Browser detail is disabled in ordinary sessions.** GNOME does not give Doodle a trusted indication that a browser window is ordinary. A permitted browser can show its app name and location even during private browsing. Choose **Ignore** to hide its presence. Only the explicit Broader observation switch allows filtered browser window titles. It cannot enumerate tabs or read page content. Missing or ambiguous application metadata can leave a gap. Use a verified native editor or office application for title tests. Use caution with launchers that misrepresent their identity.

**Earlier records.** The updated reader suppresses unsafe details. The original rows may still exist. **Pause observation** preserves the database. To remove records deliberately, open **Settings → History**, choose a date, load the day and review **Delete session**, **Delete app** (all dates) or **Delete day**. The app picker also offers saved permission IDs. A day can be deleted even when hidden records have no visible entry. Review the scope before confirming in the Settings dialog. Ordinary records in that scope are also removed and forensic erasure cannot be guaranteed. Reducing saved permissions also invokes the existing deletion policy.

**One-click test.** In the panel face → **Observation & app access**, choose **Start fresh · all apps and titles this session**. This starts a new live session, clearing previous live observations. Open another verified app and use it for a moment. In **Settings → Observation**, the open-app list updates automatically as apps open and close during All apps observation. Check **Settings → Session → Last observed** to verify what was actually recorded in memory. An app appearing in the list only means GNOME identified it.

**Pause observation** ends the temporary scope. Starting a normal session also returns to **Saved app scope**. The shortcut preserves Ignore and App only restrictions, terminal protection, private-title filtering and existing permissions for accessibility, folders, media, saving and AI. An app covered only by temporary access does not gain permission to save history. To use All apps across sessions, select it under **Saved app scope** and choose your login preference separately.

Open **Settings → Observation** from the panel. Both modes observe only the focused, verified application after it settles for about 450 ms. Neither collects background window contents.

| Scope | What happens |
|---|---|
| **Approved only** (default) | Choose **Refresh open apps**. Set each app to **App only**, **Titles** or **Titles and selected labels**. The list shows names and desktop IDs without window titles. Closed apps with saved access remain editable. |
| **All apps** | Newly focused apps are automatically included. Use **Ignore** for exclusions or **App only** for stricter access. Selected labels still need individual approval. |

The list saves changes immediately. **Default** removes an override and follows the current scope. Changing scope or access pauses and clears recall. When done, select **Observation & app access → Start fresh · app names only** or **Start fresh · include titles** in the panel. The first limits every app to its name and window metadata. Titles can expose sensitive information.

**At login** defaults to **Stay paused**. Choose **Start with app names** or **Start with titles** to begin once at the next Shell login using the saved scope. This does not start the current session. Lock, suspend, manual pause and service replacement leave observation off until you restart it or log in again. To disable future starts, choose **Stay paused**.

**Add a title from an eligible non-browser app** in Approved only mode by leaving the app at **Default**, focusing the tab and choosing **Observation & app access → Add current tab title · restart with titles**. This starts a fresh title session, clearing earlier activity and keeping previous title choices (up to 16) and approved apps. Doodle checks the focused title of that window locally and accepts only an exact match. Identical titles in that window can match different tabs. A changed title stops matching. Private, filtered and shortened titles are ineligible. There is no background tab list. Pause or start fresh normally to clear these temporary choices.

**Suggestions** appear under **Settings → Session → Recent activity**. Offline rules look for evidence of related work using your marker or latest place. No model runs automatically. See [optional summaries](#optional-summaries) for local AI.

## First Phase 3 session

1. Focus an app with a harmless title. Open the panel face → **Observation & app access → Manage current app**. Check its localized name and exact desktop ID. Unknown or ambiguous identities stay ignored. No title is needed to open this control.
2. Choose **App only**, **Allow titles** or **Allow titles and selected labels**. The last choice includes title permission. Choose **Ignore** to revoke. Changing access ends the session, so approve each test app before starting. An approval lasts until the extension reloads. To keep it across logins, reopen the submenu and choose **Save permission for this app**. To clear approvals, use **Remove all saved and temporary permissions**.
3. Choose **Start fresh · app names only**. Even with label permission, this mode reads neither titles nor accessibility labels. Open **Settings → Session** and compare the short Window codes for two windows with identical names. A workspace move should preserve the code.
4. Start fresh with titles. Let each window settle for about a second. In the editor choose **More → Mark current place as work**, then **Settings → Session → Marked work**. Enter an optional goal and note, up to 120 characters each, and select **Save on marker**. Keep sensitive information out of both fields.
5. Visit two approved native documents and a different document. Open the panel. The answer leads with the marker and goal. In **Settings → Session**, check your next-step note. **Last observed** and **Before** show the latest two distinct observations. Check source, window, event reference, observed focus time and selection status.
6. Under **Recent activity** choose an event. Inspect **Why related?** and use **Related**, **Separate task** or **Undo**. References are historical. A guess never establishes what you did. Removing a marker removes its attachments and corrections. **Clear current session** stops observation and clears live session data while keeping saved history. **Delete saved history…** opens **Settings → History** for confirmed permanent deletion. Preferences and credentials have separate controls.

For the exact fictional JWT story, run the following from the checkout. This uses the real Phase 3 rules with a fake clock and synthetic input. The original demo below still exercises version 1.

```bash
/usr/bin/python3 -B -m unittest -v tests.test_context tests.test_timeline
```

## Optional summaries

**Doodle starts with local rules.** No key, model or internet connection is needed. After deploying Phase 3.5, open the panel → **Settings → AI Models**. You can also launch the window from the checkout using the following commands. Opening it does not start observation, fetch models or retrieve credentials.

```bash
cd ~/Programs/Doodle
/usr/bin/python3 -Bs -m companion.settings
```

The standalone window can edit saved access in **Observation**. Open Settings from the panel for the live session and open-app picker.

### Connect a provider

1. Select **Ollama**, **NVIDIA Build (direct)**, **OpenRouter** or **OpenAI-compatible**. Doodle remembers one profile per provider. Select **Local rules · offline** and save to disable the legacy default without removing profiles. Ask Doodle and AI summary share separate controls under **Activity questions**.
2. For a hosted provider, enter a new key only in the masked **New API key** field and click **Store key**. The key goes to GNOME Keyring through libsecret. The eye reveals only what you just typed. Previously stored keys are never displayed. Do not put keys in chat, model IDs, URLs, configuration files or shell commands.
3. **Refresh models** contacts the selected service. Search by name, model ID or vendor. Expand the filters to narrow by pricing, context length, text, reasoning, vision or structured output. Filters use reported capabilities. Missing metadata can exclude a model. Doodle sends text only.
4. Choose a match or enter an exact model ID. **Test connection** checks the endpoint and, when a model is selected, checks the listing. A successful check does not guarantee inference rights, credits or output quality. No chat generation occurs during these checks.
5. Set temperature (0–2), maximum output tokens (64–8192) and a shared daily attempt limit (1–100). Defaults are 0.3, 1024 and 10. **Save Configuration** makes this profile the default. Switching providers before saving discards unsaved form changes. Saving performs no inference.

| Provider | How to choose a model | What may leave Doodle |
|---|---|---|
| Ollama | Use a trusted, running local server at 127.0.0.1 port 11434. Pick an installed GGUF `name:tag`. The list uses [local tags](https://docs.ollama.com/api/tags). Test checks [model details](https://docs.ollama.com/api/show). | Fictional tests, opted-in local embeddings and reviewed local chat or topics. Doodle rejects cloud tags and remote metadata, never downloads models and cannot audit the runtime. Review [Ollama's cloud controls](https://docs.ollama.com/faq) for strict offline use. |
| NVIDIA Build (direct) | Store a new key in the masked field. Refresh the catalogue and select a chat model such as `nvidia/nemotron-3.5-lightning-30b-a3b`. Test connection checks the listing. Use Preview fictional test to review a generation request. | Fictional tests and separately opted-in, reviewed questions and summaries. NVIDIA credits may apply. |
| OpenRouter | Refresh uses the [public model catalogue](https://openrouter.ai/docs/api/api-reference/models/get-models). Test verifies the stored key via [current key information](https://openrouter.ai/docs/api/api-reference/api-keys/get-current-key). Search for a vendor or an exact ID. | Fictional tests and separately opted-in, reviewed questions and summaries. Paid routing is disabled unless explicitly allowed for the chosen model. Free variants stay capped at zero. A model can disappear or require credits. |
| OpenAI-compatible | Enter the trusted HTTPS API prefix, for example `https://api.openai.com/v1`. The adapter appends `/models` and `/chat/completions`. Turn off bearer authentication only for a server that needs no key. If listing is unsupported, enter the ID manually. | Fixed fictional demo only. Charges may apply. Use the exact same base URL to retrieve or remove that endpoint's separate credential. |

For the NVIDIA trial, check [current availability and disclosure](https://openrouter.ai/nvidia/nemotron-3.5-lightning:free) and [trial terms](https://assets.ngc.nvidia.com/products/api-catalog/legal/NVIDIA%20API%20Trial%20Terms%20of%20Service.pdf) first. The free endpoint warns about logging and excludes personal or confidential data. Hosted connections can reveal network and account metadata even with fictional evidence.

### Use the saved model

Start a session explicitly. For the fictional test, leave apps ignored. Open **Settings → Session → Connection test and legacy local topics → Preview fictional test**. **Preview · not sent** means no inference has occurred. Expand **Review exact request**, inspect the destination, cost warning, model and chat body, then choose **Confirm and send once** only if you want a real request. Credentials are excluded from the preview. Stay on the same window until the result arrives. **Model responded** indicates a validated reply. **No verified response** means Doodle could not use a reply.

For real summaries and questions use [Activity questions](#optional-retrieval-and-reasoning). For the older local topic check choose **Ollama** as the saved default. Mark work or visit two related places with at least two shared topic words in approved titles. Choose **Preview Ollama suggestion**. Without a marker, the latest observation serves as a temporary reference. Review the aliases, categories and topic words carefully. They can still be sensitive. Doodle keeps your goal and note local and never sends their text. Only supported relationships pass validation. The Session page displays the source, references, reported token total when available and attempts today. Local recall always remains available.

**Cancel and use local rules** clears the current request. Changing the saved configuration, focus, marker or permission also cancels pending work. No cancellation can retract a completed send. There are no automatic retries or provider substitutions.

### Credentials, limits and recovery

The private preferences file is `${XDG_CONFIG_HOME:-$HOME/.config}/where-was-i/ai.json`. It contains non-secret settings, including the custom API prefix. Only date and count are stored in `${XDG_STATE_HOME:-$HOME/.local/state}/where-was-i/attempts.json`. Failed generation attempts count across restarts. Listing and connection checks do not count. No token history is saved.

- If the settings window is unavailable, run `bash doctor.sh` and check the GTK4 and Adwaita rows. Ubuntu package names are `gir1.2-gtk-4.0`, `gir1.2-adw-1` and `gir1.2-secret-1` for the keyring. An unavailable keyring leaves local rules and Ollama usable.
- For missing models, clear all filters, refresh and check the exact ID. Ollama may only report capabilities after testing a selection. For hosted errors check key access, pricing and quota. Doodle will not switch to a paid alternative.
- If the panel lacks **Settings…**, follow the [update instructions](#update-an-existing-installation) and sign out and back in. Running the settings module from source does not upgrade an older service.
- Before removal, use **Remove saved key** for each configured endpoint. Preferences and protected keys can survive uninstall. The older terminal helper remains available for OpenRouter through `/usr/bin/python3 -Bs -m companion.credentials set` or `/usr/bin/python3 -Bs -m companion.credentials remove`. The set command prompts without echo.

## Try the demo and automated tests

These use synthetic activity. The first two commands require only Python 3.10+. The full suite uses system Python with PyGObject and GdkPixbuf, glib-compile-schemas, Node.js 18+ for the Shell simulation, dbus-run-session for the private bus and GJS for the optional headless transport check.

```bash
cd ~/Programs/Doodle
python3 -B -m companion.demo
python3 -B -m unittest tests.test_core -v
/usr/bin/python3 -B -m tools.replay
bash test.sh
bash test.sh --settings
bash test.sh --bus
bash test.sh --shell
/usr/bin/python3 -B -m doodle_memory reboot-demo
/usr/bin/python3 -B -m tools.benchmark_history
/usr/bin/python3 -B -m tools.benchmark_phase57
/usr/bin/python3 -B -m tools.benchmark_replay
/usr/bin/python3 -B -m tools.benchmark_hybrid
```

The settings option exercises the GTK window under Xvfb using temporary files, memory settings and mock services. It needs GTK4, Libadwaita, Xvfb and xauth. The bus command repeats the suite and adds isolated service tests. Look for `OK`, `PASS` and any skips. Never run the fake Shell script directly on your desktop bus.

The `--shell` option launches a headless GNOME Wayland desktop with a temporary profile and private D-Bus session. It uses a virtual pointer and keyboard inside the disposable session to verify independent input after a missed release. It checks the packaged character, paused answer, app-only and title observation, marking, pause and GTK settings using a synthetic editor. It also confirms a reviewed summary against a simulated transport and checks the exact text on the animated character. It requires GNOME Shell with virtual monitor support, GTK4 and Libadwaita.

## Using Doodle

| Gesture or control | Result |
|---|---|
| Click the center of the face or torso | Open [speech and actions](#speech-bubble--version-10). Use **×** to dismiss the answer. |
| Right-click the character | Open the shared panel menu with Where was I?, Mark, Remove, observation and Pause controls. Open **Settings → Desktop** for visual preferences and previews. |
| Drag from the face or torso | Move across monitors. Release to save the monitor index and relative position. Right-click during a drag to cancel. |
| Panel face → Settings → Desktop → Show Doodle | Hide or restore the character independently of observation. **Reset position** returns it to the primary work area. |
| Size | Cycle through Small (72 × 108), Medium (96 × 144) and Large (128 × 192) logical pixels. |
| Animate Doodle | Switch between animation and still poses. System reduced motion takes precedence. |
| Occasional walks | Opt into an occasional short round trip during active observation. The default interval varies around two minutes. **Walk** in the preview list also works on demand. |
| Speech bubbles | Disable floating answers. A character click then opens the panel. |
| Hide in fullscreen | On by default. Turning it off leaves a still character on its fullscreen monitor. |
| Preview animations | Choose any of the eight poses. A preview plays once and returns to the current mood. |

Doodle sleeps while paused, works at a laptop for confirmed VS Code observations and looks curious for other active observations. Marking work produces one celebration. Returning from a different known place to the same marked app and title can produce a wave. A browser does not imply distraction. Pout is manual only.

## Using the menu

Choose **Start fresh · app names only** or explicitly opt in to **Start fresh · include titles**. Each fresh start clears all places. After the current window settles for 450 ms and the service responds, you can mark your work. A star indicates a marker.

| Row | Example with titles | Meaning |
|---|---|---|
| Now | Browser app name only | Latest stable, allowed observation |
| Before | Document viewer “Documentation” | Previous distinct observation |
| Marked work | VS Code “Login.java” | The snapshot you chose |

The answer leads with the marker. Removing it reveals Documentation and keeps both observations. With no earlier place, the menu suggests marking work. Open **Settings → Session** to inspect the retained label, local date, time and known display/workspace. Use Up and Down to navigate, Enter to activate and Escape to close.

**Last observed** means live focus is uncertain. A marker keeps its original location and observation time even after a move or close. It does not guarantee that a window is open. App-only mode cannot distinguish files. Two windows have different Window codes. Two tabs with identical titles can still look alike without reliable accessibility identity.

**Pause observation** stops observation immediately without deleting saved history. **Clear current session** clears live recall and keeps saved history. Permanent deletion requires **Delete saved history… → Settings → History** confirmation. If the service cannot confirm a live reset, Doodle shows **Doodle is paused · live memory reset pending** and **Doodle is paused. Reconnect to try again.** If a previously confirmed deletion has an unknown outcome, wait for confirmation after reconnecting before assuming deletion finished. Locking or preparing to suspend also requests a live reset. A reconnect or wake never opts you back in.

## Troubleshooting commands

### Optional MiniLM setup

MiniLM requires a trusted Ollama instance on 127.0.0.1 port 11434. If your existing server is shared or you rely on Ollama cloud models, leave it alone and use keyword retrieval. NVIDIA direct is independent of Ollama cloud. Do not publish this loopback service through a tunnel.

Run this from the repository root on the machine that runs Ollama. Only synthetic labels go to the local embedding endpoint. Doodle verifies cloud status, model listing, local GGUF details and the embedding capability before trying the vectors. The check does not read your database or API key. The probe exits with status 1 if it falls back to keywords.

```bash
/usr/bin/python3 -B -m tools.check_minilm
```

If the message includes `OLLAMA_NO_CLOUD`, the server still permits cloud features. On a personal Linux machine using the system service, finish any active requests and run `sudo systemctl edit ollama.service`. Add this above the editor's discard marker while keeping any unrelated settings.

```ini
[Service]
Environment="OLLAMA_NO_CLOUD=1"
```

Save the override. This disables Ollama cloud models and web search for **all clients on that server**. Restarting interrupts active Ollama requests.

```bash
sudo systemctl daemon-reload
sudo systemctl restart ollama.service
curl -fsS --noproxy '*' http://127.0.0.1:11434/api/status
/usr/bin/python3 -B -m tools.check_minilm
```

Look for `cloud.disabled` set to the JSON boolean `true` and then **Local MiniLM ready**. If you start Ollama manually, stop that instance and start it with `OLLAMA_NO_CLOUD=1 ollama serve` instead of editing the system service. Do not run two servers on port 11434. To reverse the change, remove only the added environment line and reload and restart the service, or relaunch your manual server with its previous environment. If you see a missing model error, check `ollama list` and the exact `all-minilm:22m` tag. A missing or malformed status response leaves embeddings blocked.

Open **Settings → AI Models → Activity questions**, turn on MiniLM and choose **Check local readiness**. Use **Details** after a topical question to verify actual retrieval. Direct time questions use Local history by design. Read [Ollama’s cloud settings](https://docs.ollama.com/faq) and [Linux instructions](https://docs.ollama.com/linux) before changing a shared configuration.

### Desktop diagnostics

### Read-only checks first

```bash
cd ~/Programs/Doodle
bash doctor.sh
gnome-shell --version
printf '%s / %s\n' "$XDG_CURRENT_DESKTOP" "$XDG_SESSION_TYPE"
/usr/bin/python3 -Bs -c 'from gi.repository import Gio, GLib; print("Gio and GLib OK")'
command -v node dbus-run-session gjs
```

A missing Gio import usually requires Ubuntu's `python3-gi` package. The private bus runner comes from `dbus-daemon`. Node is optional for desktop use. If the session bus is unreachable, open a terminal in your logged-in GNOME desktop as the same user. Avoid sudo, SSH and separate private buses for desktop diagnosis.

### Pointer moves but clicks or typing stop after pressing Doodle

Release the primary mouse button and try a secondary click on the character to cancel the gesture. If a terminal is available, you can temporarily turn off only the extension with `gnome-extensions disable where-was-i@companion.local`. Save your work before signing out. Follow the [update steps](#update-an-existing-installation) and sign back in to load the fix. If you disabled Doodle, use `gnome-extensions enable where-was-i@companion.local` after signing back in.

You can pause while holding the primary mouse button and continue dragging. If Doodle misses a release, it checks the button state after five seconds of inactivity and cancels the unfinished gesture. If the problem recurs with the extension disabled, investigate the wider desktop session before enabling Doodle again.

### Doodle missing, stuck, too large or outside the screen

Use **panel face → Settings → Desktop → Show Doodle** and **Reset position**. Leave fullscreen and the overview. Check both animation switches before testing Walk. Lock, sleep, hide and overview stop playback. If the updated menu is missing, sign out and back in after the update. Never apply the starter example patch on top of this build.

The following checks only read files and preferences. Run them in a terminal after deployment. The installed extension should contain eight PNGs, six character modules and a compiled schema.

```bash
cd ~/Programs/Doodle
bash doctor.sh
command -v glib-compile-schemas
glib-compile-schemas --strict --dry-run gnome/schemas
addon="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/where-was-i@companion.local"
ls -l "$addon/character/assets" "$addon/character" "$addon/schemas"
gsettings get org.gnome.desktop.interface enable-animations
gsettings --schemadir "$addon/schemas" list-recursively org.gnome.shell.extensions.where-was-i
```

If the schema directory is missing on the old build, follow the update section. A missing compiler on Ubuntu usually means `libglib2.0-bin` is unavailable. If files on the **new** installation are damaged, use [update recovery](#update-failed-or-an-installed-file-was-modified).

**Optional preference changes** are local to Doodle. Run these only if you want to restore visibility and reset the position, or change the base walking interval to three minutes. The allowed range is 20–3600 seconds. Walking still requires the menu toggle.

```bash
addon="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/where-was-i@companion.local"
gsettings --schemadir "$addon/schemas" set org.gnome.shell.extensions.where-was-i visible true
gsettings --schemadir "$addon/schemas" reset org.gnome.shell.extensions.where-was-i position
gsettings --schemadir "$addon/schemas" set org.gnome.shell.extensions.where-was-i walk-interval 180
```

### Service unavailable, inactive after login or reset pending

Collect these results before restarting. The name query does not activate the companion or request any observations.

```bash
systemctl --user status where-was-i.service --no-pager
systemctl --user show where-was-i.service -p FragmentPath -p PartOf -p After -p Result -p NRestarts -p ExecMainStatus
systemctl --user list-dependencies graphical-session.target --plain | grep -F where-was-i.service
busctl --user --auto-start=no call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus NameHasOwner s local.wherewasi.Companion
journalctl --user -b -u where-was-i.service --no-pager -n 40
journalctl --user -b _COMM=systemd --grep='graphical-session.target|where-was-i.service|gnome-session-restart-dbus.service' --no-pager -n 40
```

Expect `PartOf=graphical-session.target`, the companion under that target and `b true`. A stale default-target link calls for **update.sh**. Let automatic reset retries finish. If the owner is present and retries are exhausted, Doodle shows **Doodle is paused. Reconnect to try again.** Avoid sharing unredacted logs, paths or window titles.

**Optional recovery actions change the running session.** Use only the relevant command after diagnosis. Restarting discards in-memory recall. Normal login should require none of these.

- If you deliberately want to enable a disabled **updated** service at future logins and start it now, run `systemctl --user enable --now where-was-i.service`.
- For a stopped service that should run now, use `systemctl --user start where-was-i.service`.
- If the service is still unresponsive, use `systemctl --user restart where-was-i.service`. Wait for the face to reconnect paused. You should not need to toggle the extension.
- If systemd reports a start limit, fix the reported fault first. Then run `systemctl --user reset-failed where-was-i.service` followed by `systemctl --user start where-was-i.service`. Avoid repeatedly restarting a failing process.

### Face missing, disabled or showing older behavior

```bash
gnome-extensions info where-was-i@companion.local
gnome-extensions list --enabled | grep -Fx where-was-i@companion.local
gnome-extensions list --active | grep -Fx where-was-i@companion.local
gsettings get org.gnome.shell disable-user-extensions
journalctl --user -b _COMM=gnome-shell --grep='where-was-i@companion.local' --no-pager -n 30
```

After a source update, sign out and back in. If disabled and you want it enabled, run `gnome-extensions enable where-was-i@companion.local`. If the global setting reports `true`, review the Extensions app's master switch. Do not replace or restart GNOME Shell on a working Wayland session.

### Blank observations, missing titles or Mark disabled

Check the menu mode. Check **Manage current app** for the exact app and approval. Focus that app for a second. In title mode, try two harmless pages with different titles. Check the installed desktop IDs without inspecting window contents.

```bash
find /usr/share/applications /var/lib/snapd/desktop/applications /var/lib/flatpak/exports/share/applications "$HOME/.local/share/flatpak/exports/share/applications" -maxdepth 1 -name '*.desktop' -printf '%f\n' 2>/dev/null | grep -Ei 'chrome|chromium|firefox|code|nautilus'
```

A desktop file is a clue. The runtime ID can differ. Private patterns, unknown apps, minimized windows, the overview or an unsettled focus change may leave a gap. Mark waits for a stable observation. Repeated matching labels do not create a new Before entry.

### Selected labels missing or optional keyring unavailable

These import checks never start a lookup or read a key.

```bash
/usr/bin/python3 -Bs -c 'import gi; gi.require_version("Atspi","2.0"); from gi.repository import Atspi; print("AT-SPI bindings available")'
/usr/bin/python3 -Bs -c 'import gi; gi.require_version("Secret","1"); from gi.repository import Secret; print("Secret bindings available")'
apt-cache policy python3-gi gir1.2-atspi-2.0 gir1.2-secret-1
```

On Ubuntu the optional packages are `gir1.2-atspi-2.0` for labels and `gir1.2-secret-1` for protected credentials. If desired, use Ubuntu's package manager to install only the missing component. An import cannot show whether a browser exposes a tab strip. Check both the global mode and per-app level. **Denied** means policy prevented lookup. **Not supported** means the capability is restricted or unavailable. **Unknown** or **inaccessible** can indicate multiple strips, mismatched titles, sandbox process IDs, missing services or timeout. Keep the window-title fallback. Doodle never changes desktop accessibility settings.

### Update failed or an installed file was modified

The updater checks a fixed file list and the previous release's checksums. It refuses unknown files in those positions, modified managed files and unexpected symlinks. Other files are left alone. Inspect differences locally.

```bash
cd ~/Programs/Doodle
bash doctor.sh
diff -u "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/where-was-i.service" systemd/where-was-i.service
diff -u "${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/where-was-i@companion.local/extension.js" gnome/extension.js
diff -u "$HOME/.local/share/where-was-i-starter/companion/service.py" companion/service.py
```

Differences between releases are normal. Preserve any local edits separately. Restore a flagged installed file from your trusted copy of the **previous installed release** before retrying. Do not delete the manifest or force an overwrite. If you cannot identify the installed version, stop and inspect it before changing anything.

For a caught update failure the updater attempts to restore prior files and links and reload systemd. A power loss or second filesystem error can interrupt recovery. Verify with the doctor. If files are restored but a reload failed, run `systemctl --user daemon-reload` once the manager is reachable. After resolving the cause, rerun `bash update.sh` and sign out and back in.

## Remove Doodle

To remove an identified installation, run `bash uninstall.sh` from this directory as the desktop user. It disables the extension if enabled, stops the service and removes managed files and known links. The source folder stays intact. Sign out and back in to refresh Shell.

## Privacy

Character preferences persist locally through GSettings and can survive removal. They include visibility, size, motion, walking interval, bubble and fullscreen choices, and position. They never store observation permission, titles, activity or answers. Optional proactive questions can display topic words or a prior goal on screen. Leave them off on shared displays. Other people looking at the display may see that text.

New apps start ignored in Approved only mode. A local settings schema stores scope, login preference and saved app rules. Saving a permission never starts observation. Desktop IDs are Shell's attribution, not proof against malicious applications. Ordinary sessions limit terminal and browser entries to identity and location. An approved non-browser title can still contain private information. Use app-only mode or pause before sensitive work.

The service keeps at most 100 spans, one marker and bounded derived state in RAM. Restarting loses them. Doodle never reads clipboard data, captures pixels, records keystrokes, reads document content or operates applications. Only the separate opt-in [history](#seven-day-history) can preserve activity across restarts. User-approved preferences, the protected key and the optional daily counter can survive removal. See [retention and limitations](#seven-day-history).
