# Doodle · Where Was I?

Doodle is an animated, full-body desktop companion for Ubuntu GNOME Shell 46 on Wayland. Click Doodle to recall a previous place, or use the original panel face to mark work and manage privacy. Both share one extension and one local Python service. **Observation starts paused**, even when Doodle is visible and animated.

**Phase 2 is implemented in the repository. Live GNOME verification is pending.** See the [Phase 2 report](PHASE_2_REPORT.md), [desktop checklist](MANUAL_TESTS.md), [architecture](ARCHITECTURE.md) and [Phase 1 audit](PHASE_1_REPORT.md).

| Laptop | Curious | Welcome | Sleep |
|:--:|:--:|:--:|:--:|
| ![Doodle writing code](assets/Doodle/artwork/focus.png) | ![Curious Doodle](assets/Doodle/artwork/curious.png) | ![Doodle waving](assets/Doodle/artwork/welcome.png) | ![Sleeping Doodle](assets/Doodle/artwork/sleep.png) |
| Think | Pout | Celebrate | Walk |
| ![Doodle thinking](assets/Doodle/artwork/think.png) | ![Doodle pouting](assets/Doodle/artwork/pout.png) | ![Doodle celebrating](assets/Doodle/artwork/celebrate.png) | ![Doodle walking](assets/Doodle/artwork/walk.png) |

The images above are original kit thumbnails. [Preview.html](assets/Doodle/Preview.html) shows the browser artwork offline. The desktop uses the supplied transparent PNG sprite sheets.

## Update an existing installation

Use a terminal inside your GNOME session as the desktop user. Never use sudo for these scripts. Start with the read-only check.

```bash
cd ~/Programs/Doodle
bash doctor.sh
```

Before migration, expect `CHECK` for files that differ from the repository and, on the original build, the login link. Keep the full `assets/Doodle` directory in the checkout. The updater needs `glib-compile-schemas` to build a private settings schema. The doctor exits 1 if any check needs attention. If it reports an unrecognized or modified **installed file**, see [update recovery](#update-failed-or-an-installed-file-was-modified).

When ready, save your work and select **Pause and forget everything**. Updating restarts a running backend and clears its in-memory session. Run the following from the project directory.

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

Expect all doctor rows to say `OK`, including `graphical=True legacy=False` and matching files. Look for `enabled`, two `active` lines and extension state `ACTIVE`. The panel should be **paused** with empty memory. On first use, look for a wave followed by a sleeping character near the bottom right. On-disk checks cannot prove which JavaScript Shell has loaded.

## Try the demo and automated tests

These use synthetic activity. The first two commands require only Python 3.10+. The full suite uses system Python with PyGObject and GdkPixbuf, glib-compile-schemas, Node.js 18+ for the Shell simulation, dbus-run-session for the private bus and GJS for the optional headless transport check.

```bash
cd ~/Programs/Doodle
python3 -B -m companion.demo
python3 -B -m unittest tests.test_core -v
bash test.sh
bash test.sh --bus
```

The last command repeats the suite and adds isolated service tests. Look for `OK`, `PASS` and any skips. Never run the fake Shell script directly on your desktop bus.

## Using Doodle

| Gesture or control | Result |
|---|---|
| Click the center of the face or torso | Show the same answer as the panel, or the connection status if paused. Click the bubble to dismiss it. It also disappears after seven seconds. |
| Right-click the character | Open the shared panel menu with Where was I?, Mark, Remove, observation and Pause controls. Expand **Doodle** for visual preferences and previews. |
| Drag from the face or torso | Move across monitors. Release to save the monitor index and relative position. Right-click during a drag to cancel. |
| Panel face → Doodle → Show Doodle | Hide or restore the character independently of observation. **Reset position** returns it to the primary work area. |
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
| Now | Chrome “YouTube” | Latest stable, allowed observation |
| Before | Chrome “Documentation” | Previous distinct observation |
| Marked work | VS Code “Login.java” | The snapshot you chose |

The answer leads with the marker. Removing it reveals Documentation and keeps both observations. With no earlier place, the menu suggests marking work. Expand a populated row with a click or the Right arrow to inspect the retained label, local date, time and known display/workspace. Use Up and Down to navigate, Enter to activate and Escape to close.

**Last observed** means live focus is uncertain. A marker keeps its original location and observation time even after a move or close. It does not guarantee that a window is open. App-only mode cannot distinguish files. Two pages with identical retained titles look alike.

**Pause and forget everything** stops observation and clears the panel immediately. Only an empty, paused service reply confirms deletion. If the service cannot confirm, old data may remain in its RAM. Locking or preparing to suspend also requests a reset. A reconnect or wake never opts you back in.

## Troubleshooting commands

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

### Doodle missing, stuck, too large or outside the screen

Use **panel face → Doodle → Show Doodle** and **Reset position**. Leave fullscreen and the overview. Check both animation switches before testing Walk. Lock, sleep, hide and overview stop playback. If the updated menu is missing, sign out and back in after the update. Never apply the starter example patch on top of this build.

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

Expect `PartOf=graphical-session.target`, the companion under that target and `b true`. A stale default-target link calls for **update.sh**. Let automatic reset retries finish. If the owner is present and retries are exhausted, use **Pause and forget everything** again. Avoid sharing unredacted logs, paths or window titles.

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

Check the menu mode. Focus a supported app for a second. In title mode, try two harmless pages with different titles. Check the installed desktop IDs without inspecting window contents.

```bash
find /usr/share/applications /var/lib/snapd/desktop/applications /var/lib/flatpak/exports/share/applications "$HOME/.local/share/flatpak/exports/share/applications" -maxdepth 1 -name '*.desktop' -printf '%f\n' 2>/dev/null | grep -Ei 'chrome|chromium|firefox|code|nautilus'
```

A desktop file is a clue. The runtime ID can differ. Private patterns, unknown apps, minimized windows, the overview or an unsettled focus change may leave a gap. Mark waits for a stable observation. Repeated matching labels do not create a new Before entry.

### Update failed or an installed file was modified

The updater checks a fixed file list and the previous release's checksums. It refuses unknown files in those positions, modified managed files and unexpected symlinks. Other files are left alone. Inspect differences locally.

```bash
cd ~/Programs/Doodle
bash doctor.sh
diff -u "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/where-was-i.service" where-was-i.service
diff -u "${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/where-was-i@companion.local/extension.js" gnome/extension.js
diff -u "$HOME/.local/share/where-was-i-starter/companion/service.py" companion/service.py
```

Differences between releases are normal. Preserve any local edits separately. Restore a flagged installed file from your trusted copy of the **previous installed release** before retrying. Do not delete the manifest or force an overwrite. If you cannot identify the installed version, stop and inspect it before changing anything.

For a caught update failure the updater attempts to restore prior files and links and reload systemd. A power loss or second filesystem error can interrupt recovery. Verify with the doctor. If files are restored but a reload failed, run `systemctl --user daemon-reload` once the manager is reachable. After resolving the cause, rerun `bash update.sh` and sign out and back in.

## First installation and removal

Only for a fresh installation, run `bash install.sh` from this directory. It starts the per-user backend and enables it for graphical logins. Sign out and back in, then run `gnome-extensions enable where-was-i@companion.local`. Observation starts paused.

To remove an identified installation, run `bash uninstall.sh` from this directory as the desktop user. It disables the extension if enabled, stops the service and removes managed files and known links. The source folder stays intact. Sign out and back in to refresh Shell.

## Privacy

Character preferences persist locally through GSettings and can survive removal. They include visibility, size, motion, walking interval, bubble and fullscreen choices, and position. They never store observation permission, titles, activity or answers. The panel passes detailed text to the bubble only after an explicit request. Other people looking at the display may see that text.

Only VS Code, Chrome, Chromium, Firefox and Files are supported. App-only mode never reads titles. Title mode can disclose filenames, people, private browsing or secrets in a title. Filtering familiar English markers and explicit HTTP(S) and file links cannot detect every private window. Pause before sensitive work. The companion reads no input fields, keystrokes, clipboard, documents or screen images. It stores up to three places in RAM with local timestamps, has no network or activity log and cannot operate other applications.
