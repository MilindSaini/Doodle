# Doodle Phase 3 engineering report

17 December 2026 · Ubuntu 24.04 target · GNOME Shell 46 on Wayland

**Implemented in the checkout. Offline tests and isolated integration checks passed. Live desktop, application accessibility, keyring and provider verification remain pending.** No installation, extension activation, desktop observation, settings change, credential access or inference request was performed.

## What changed

Doodle helps you return to a place you deliberately marked. The panel keeps that snapshot separate from where you went next. In the fictional acceptance test, marking `JWTAuthFilter.java` with “Fix JWT authentication” and then visiting a Chrome reference and two Firefox pages produced the following result.

| Panel evidence | Result |
|---|---|
| Where was I? | The marked editor and your goal |
| Now | Firefox · Cricket highlights |
| Before | Firefox · JWT authentication test cases |
| Possibly related | Chrome reference and Firefox test cases, each sharing “authentication” and “jwt” |
| Your next step | Check the token expiry test |

These results came from invented events in the production rules and an isolated bus test. A label gives no evidence of an edit, a completed test, distraction or a window still being open.

## Audit and delivery

The original Shell extension watched focus, title, movement, workspace and lifecycle signals. It waited about 450 ms before sending a version 1 Step request. The Python core knew five app families and stored three places. Equal labels in different windows could collapse. The Phase 2 renderer shared the panel's answer and had its own preferences and cleanup. The graphical login dependency, owner checks and bounded reset retries already existed and remain in place.

| Milestone | Implementation and decision | Verification |
|---|---|---|
| 1. Discovery | `gnome/observer.js` checks the focused Shell app against its Gio desktop entry. No inventory is built. | Localized, missing, mismatched and alias fixtures passed |
| 2. Permissions | `gnome/panel.js` and the privacy schema start each new ID at Ignore. App and session restrictions both apply. Permission changes purge recall. | Getter spies and simulated menu actions passed |
| 3. Windows | Stable sequence or window object maps to a random session reference. Moving preserves identity. | Identical titles, movement, destruction and reset passed |
| 4. Accessibility | `companion/accessibility.py` and `worker.py` isolate a scoped, read-only lookup. Dispatch remains responsive when the helper stalls. | Synthetic trees, scoped registration, process timeout and late callbacks passed. Live AT-SPI pending |
| 5. Browser and editor | `companion/adapters.py` recognizes a small set of exact IDs. It parses conservative filename and project hints. | Format and selection fixtures passed |
| 6. Generic apps | Any other approved ID gets the generic adapter. A terminal category caps it at app only. | Postman, DBeaver and 100 generated names passed |
| 7. Normalization | `companion/events.py` and `service.py` add Companion2 beside unchanged Companion1. Stale sessions, bad types, gaps in sequence and mixed streams are rejected. | Both versions passed headless GJS and Python transport checks |
| 8. Memory | `companion/timeline.py` bounds RAM spans, uses offset timestamps and monotonic elapsed time, and copies a marker independently. | Fake clock, gaps, eviction and purge passed |
| 9. Relationships | `companion/context.py` requires two significant words or a project plus another topic. User corrections override matching. | Story, ambiguity, conflicting projects, corrections, undo and expiry passed |
| 10. Recall | `gnome/extension.js` and the new panel show source, references, goals, notes and links. The existing character controller receives presentation events. | Simulated panel, celebration, greeting, lock and cleanup passed |
| 11. Providers | `companion/providers.py` separates model suggestions from local facts. Generated prose never reaches the renderer. | Fake provider, invalid IDs, unsupported claims and cancellation passed |
| 12. Integrations | `inference.py` and `summaries.py` implement reviewed, single-use previews, a shared daily cap and cancellable requests. | Mock HTTP, errors, missing models, canary isolation and stale results passed |
| 13. BYOK | `companion/credentials.py` uses hidden terminal entry and libsecret. No settings or plaintext fallback. | Mock keyring set, lookup, refusal and removal passed |
| 14. Integration | `manage.py` recognizes earlier manifests, includes 37 runtime files and compiles both schemas. `test.sh` checks new modules. | Temporary install, upgrade, rollback, removal, import paths and private bus passed |

The extension UUID, service unit, bus name, object path, original Python core, sprite assets and character modules remain intact. Version 2 is required for observation from the new panel. A legacy backend gets a reset and an update message. The independent replay kit and Phase 3 brief are not runtime dependencies.

## Capability matrix

All sources in this table are **synthetic**. No real application was inspected.

| Application fixture | Evidence exercised | What still needs verification |
|---|---|---|
| Chrome | Desktop ID, approved title, separate window references, generic synthetic tab strip | Actual process attribution, active frame, duplicate tabs and selection events |
| Chromium | Browser alias and approved title path | Distribution-specific IDs and native strip |
| Firefox | Approved titles, same-window changes, simulated label and stable reference | Sandboxing, accessible names, same-title selection and tab rebuilds |
| VS Code | Filename, project, marker, goal and note | Edited-file indicators, split editors and whether any tab strip is accessible |
| Files | Legacy app mapping and generic app path | Actual desktop entry and title filtering |
| Postman and DBeaver | Generic metadata only | Actual title sensitivity. Prefer App only for sensitive tools |
| Terminal-category fixture | App only, no title getter | Correct desktop-entry category. Leave unclassified terminals at Ignore or App only |
| Unfamiliar apps | Default deny and explicit approval | Local packaging, aliases and missing desktop entries |

Python GI exposed Atspi 2.0 and Secret 1 during import-only checks. This says nothing about the running accessibility bus, a particular browser's support or the user's keyring.

## Privacy, retention and blind spots

- No accounts, network, models, credentials or AT-SPI are required by local recall. The desktop runtime still needs system Python GI, Gio and GLib. The sender check trusts the current Shell owner. Other extensions share that process. A matching desktop entry is a classification hint and cannot authenticate an untrusted program.
- App names, filtered titles, selected labels, current-session topic links and user notes can be sensitive. Filtering is heuristic. Use Ignore, App only or Pause for confidential work. The character speaks details only on request. Anyone looking at the screen can read them.
- A fresh session uses random window and event references. Up to 100 spans and one marker are kept in memory. The marker can outlive a span. Corrections expire with the event or marker. No activity database, screen capture, clipboard collection, remote history, automatic reminders or autonomous actions were added.
- Focus duration is an estimate. Unknown intervals stop counting. A Shell idle monitor, where available, pauses timing after 60 seconds. Lock, suspend, revocation or pause clears locally and requests a backend purge. Wait for **Paused · memory cleared · ready**. A lost connection can leave deletion unconfirmed until reset. A reconnect never resumes collection.
- Selection requires matching PID and active window title, one eligible strip and one selected child. Missing IDs, localization, title masking, large trees, timeouts and sandboxed apps can defeat lookup. The fallback is an approved title or app name. Without a reliable tab reference, identical tabs may collapse and slow title changes can appear as separate places. An accessibility provider may reuse IDs. No browser extension or debugging port is used.
- Explicitly saved ID grants and character preferences can persist. Unsaved grants last until the extension reloads. Pause clears activity while preserving preferences. A protected provider key and the optional date/count counter have separate lifetimes. Reset and uninstall do not promise forensic erasure or deletion of these preferences.
- Ollama is limited to loopback, an exact installed tag and local GGUF metadata. Doodle cannot attest to the server behind that port. Use a trusted offline runtime. Only filtered topic words, aliases and adapter categories are used for the optional session request. The hosted path always reconstructs fictional evidence. OpenRouter model input is configurable only within a single reviewed preset. The [model disclosure](https://openrouter.ai/nvidia/nemotron-3.5-lightning:free) and [trial terms](https://assets.ngc.nvidia.com/products/api-catalog/legal/NVIDIA%20API%20Trial%20Terms%20of%20Service.pdf) require careful review before any trial. No live availability, billing or endpoint behavior was tested. Clearing cannot retract a completed send.

## Reproduce the checks

Run from the checkout. The first demo exercises the original core. The story test uses the Phase 3 implementation. The last two commands exercise the separate supplied kit when present.

```bash
cd ~/Programs/Doodle
python3 -B -m companion.demo
/usr/bin/python3 -B -m unittest -v tests.test_context.Story.test_story
bash test.sh
env -u DBUS_SESSION_BUS_ADDRESS bash test.sh --bus
python3 -B -m tools.replay
python3 -B -m unittest -v tests.test_replay
```

| Check | Before | Final |
|---|---:|---:|
| Project Python tests | 29 passed | 63 passed |
| JavaScript simulation groups | 15 passed | 21 passed |
| Private bus groups | 3 passed | 4 passed |
| Separate kit tests | 9 passed | 9 passed |

No final test skips were reported. The sandbox initially denied binding the temporary bus socket. The approved isolated rerun succeeded. The runner clears display variables, uses memory settings and starts a private session bus. It never claims the Shell name on the desktop bus. The bus tests use real GJS, Gio, GVariant and Python with a synthetic Shell owner. The real menu and character rendering require GNOME. Desktop management calls in packaging tests are mocked. The provider and keyring checks use fakes. No API keys or provider setup are needed.

## Deploy only when you choose

Editing the checkout does not update the installed copy. Run as the logged-in GNOME user without sudo. Save your work first. For an existing installation, choose **Pause and forget everything**, wait for acknowledgement and run the following.

```bash
cd ~/Programs/Doodle
bash doctor.sh
bash update.sh
```

The doctor can report older files before an update. Resolve modified installed files using [README recovery](../../README.md#update-failed-or-an-installed-file-was-modified). The updater restarts a running service and preserves a deliberately stopped service. For a first installation only, use the following instead.

```bash
cd ~/Programs/Doodle
bash install.sh
```

Sign out of GNOME and sign back in after either path. For a fresh installation, then run `gnome-extensions enable where-was-i@companion.local`. Verify before any manual restart.

```bash
cd ~/Programs/Doodle
bash doctor.sh
gnome-shell --version
printf '%s / %s\n' "$XDG_CURRENT_DESKTOP" "$XDG_SESSION_TYPE"
gnome-extensions info where-was-i@companion.local
systemctl --user status where-was-i.service --no-pager
```

Expect one panel face, an optional sleeping Doodle, a paused session, an active service and matching installed files. Follow [the first session steps](../../README.md#first-phase-3-session) and [live checklist](../manual-tests.md). Test two windows, the JWT story, selection sources, rapid changes, permission revocation, keyboard navigation, lock, sleep, login and recovery. Record the source per app without exposing activity. Provider trials are separate and voluntary.

To back out, pause and wait for acknowledgement. Remove saved permissions under **Manage current app** and, if applicable, remove the credential using `/usr/bin/python3 -Bs -m companion.credentials remove` in the checkout. To remove the installed runtime run `bash uninstall.sh` there and sign out and back in. The checkout stays intact. For a version rollback, use a trusted earlier checkout for a fresh installation after removal. Do not overwrite the new manifest with an older one.
