# Doodle · GNOME 46 Wayland verification

**Pending for the updated build.** Use harmless sample titles and a disposable account for failure and removal tests. Save work before signing out or rebooting. Follow the [README](README.md) for update, diagnosis and recovery. Record pass, fail or unavailable per row. Do not share raw window titles or unredacted journals.

## Phase 2 · Appearance and input

Use a local GNOME 46 Wayland session. After deliberately running `bash update.sh`, sign out and back in. Leave observation paused for the first checks. Use the original assets in [the preview](assets/Doodle/Preview.html) as a visual reference.

- [ ] Run `bash doctor.sh`. Confirm the extension and service are active, installed files match and memory is empty. Expect one panel face and one Doodle near the bottom right. Check welcome → sleep.
- [ ] Expand **Doodle** in the panel. Preview Laptop, Curious, Welcome, Sleep, Think, Pout, Celebrate and Walk. Watch for blinking and expressive motion. Check that each returns to the underlying mood.
- [ ] Inspect hair, feet, sleeves, sparkles, question marks, Zs and confetti at all three sizes. Check for transparency, neighboring frame fragments, black rectangles and flicker. Verify the shadow and complete character fit above the dock.
- [ ] Type continuously in VS Code while Doodle animates and while it walks. Check shortcut keys and typed text. Click the transparent margins and nearby application controls. Animation must never request focus.
- [ ] Click the center of the character once. Expect the current paused status. Dismiss the bubble with a click. Repeat and let it expire after seven seconds. Check wrapping and arrow direction at all four corners and in light and dark modes.
- [ ] Right-click Doodle. Verify the existing panel menu opens with recall, Mark, Remove, Pause and Doodle controls. Use keyboard navigation and Escape. Disable bubbles and verify a click opens the panel.
- [ ] Drag from the face. Confirm clicking and dragging are distinct, motion remains smooth and release does not show a bubble. Cancel a drag with a secondary click. Check normal pointer input resumes.
- [ ] Drag between displays, including a display to the left or above the primary one. Try mixed scales. Disconnect the display while Doodle is on it and again during a drag. Check fallback, pointer release and **Reset position**.
- [ ] Hide Doodle, restore it from the panel, change its size and drag to a preferred location. Sign out and back in. Confirm the preference survives and observation still starts paused.

## Phase 2 · State transitions and cleanup

- [ ] Opt into app-only mode. Expect a wave and a laptop after VS Code settles. Mark work and check for exactly one celebration. The laptop should return. Moving windows and opening the panel must not repeat the celebration.
- [ ] Using harmless title samples, start fresh, mark Login.java and visit Chrome Documentation and YouTube. Click Doodle and compare the bubble with the panel answer. Thinking may be too brief to see on a fast reply. Return to the marked title and expect one greeting. Browsing alone must never trigger Pout.
- [ ] Remove the marker. Click Doodle and verify the previous-place answer. Pause while a bubble is visible and while recall is pending. No old title should remain or reappear. Repeat the backend stop/reconnect test below. Expect a calm waiting pose followed by paused sleep.
- [ ] Enable occasional walks and leave the panel closed during active observation. At the default interval, allow about 90–150 seconds. Check horizontal travel, direction reversal, smooth return and drag interruption. Disable walking to stop automatic trips.
- [ ] Disable animation and test system reduced motion separately. Verify still poses and no movement. Test fullscreen on the character's display with hiding on and off. The latter should show a still character. Enter the overview, lock and suspend. No floating bubble should survive these transitions.
- [ ] Disable and re-enable several times, including while dragging, previewing and showing a bubble. Confirm no duplicate characters, stuck pointer, old labels or stranded bubble. Check the [diagnostic commands](README.md#troubleshooting-commands) for Shell errors.
- [ ] Compare GNOME Shell responsiveness while visible, hidden and in fullscreen over an ordinary work session. Record display configuration, app versions and any visible stutter. Backend memory alone cannot measure the renderer.

## Phase 1 · Login and service lifecycle

1. [ ] Run `bash doctor.sh` before updating. Note the old login link. After a deliberate `bash update.sh`, sign out and back in. Run the doctor again **before** any restart. Confirm all checks pass and the face shows paused and empty.
2. [ ] Repeat logout and login twice, including a quick login. Confirm one service, one face, a bus owner and no automatic observation. Check the journal for a stop at logout and a start at login. Repeat after a normal shutdown and boot.
3. [ ] Mark a harmless place and lock while a title is changing. Unlock. Check that nothing returned and observation remains off. Repeat with suspend and resume, including a suspend without locking if already configured.
4. [ ] Disable and re-enable the extension several times in the Extensions app. Confirm a single face, no marker and a paused state. Check for new extension errors.
5. [ ] In a disposable session only, stop the backend with `systemctl --user stop where-was-i.service`. Confirm the panel stops locally, clears labels and never restarts it. Start it with `systemctl --user start where-was-i.service`. Confirm automatic reconnection with empty memory, without toggling the extension.
6. [ ] In that test session only, simulate a backend crash with `systemctl --user kill --kill-whom=main --signal=SIGKILL where-was-i.service`. This deliberately terminates the test backend and discards recall. Check `systemctl --user show where-was-i.service -p NRestarts -p MainPID -p ActiveState`. Expect automatic recovery and an empty paused face. Repeat during a pending reset. No old content should return.

## Observation, privacy and display

1. [ ] Start app-only mode. Focus VS Code and mark it. Switch to Chrome. Confirm no titles, correct previous app and unchanged marker. Switch files inside one app. Confirm no fabricated file names.
2. [ ] Start fresh with titles. Confirm all old places cleared. Mark VS Code showing Login.java, visit Chrome Documentation and switch to YouTube. Allow one second per change. Expect Now YouTube, Before Documentation and Marked work Login.java. Remove the marker. The documentation answer should remain.
3. [ ] Test native, Snap and Flatpak variants already available for Chrome, Chromium, Firefox, VS Code and Files. Record any unsupported runtime IDs. Check two windows of one app, identical titles, editor title changes and browser title changes. Equal labels must stay indistinguishable.
4. [ ] Switch rapidly and press Mark during the delay. Check that the old place cannot be pinned. Move a window between displays and workspaces, disconnect a monitor if available and check expanded locations. No new task should appear. The marker keeps its original location.
5. [ ] Close and minimize windows, enter fullscreen, open the overview and open the panel menu. Check that a historical label never claims a closed window is active. Try an unsupported app and a harmless private-window indicator. Confirm a gap and intact marker.
6. [ ] Test long Unicode labels, a harmless URL and text that looks like markup. Inspect the expanded row, compact menu, keyboard navigation and Escape. Check light/dark themes, small displays and available scaling settings. Verify menu actions remain reachable.
7. [ ] Pause during an update. Check immediate local clearing and confirmation once acknowledged. Leave the desktop idle. Compare `systemctl --user show where-was-i.service -p MemoryCurrent -p CPUUsageNSec` before and after. Review GNOME Shell separately for responsiveness over a normal session.

## Packaging in a disposable account

- [ ] Install once, sign out and back in, enable the extension and verify paused startup. A second installation must refuse existing paths.
- [ ] Update twice and check that only the intended login link exists. Verify unrelated files remain untouched. A deliberate edit to a managed test file should block update until you restore the original.
- [ ] Uninstall and verify no owned unit, login links, extension code or service process remain. Confirm unrelated files and repository sources are intact.
