# Doodle · Phase 2 engineering report

**16 December 2026 · Implemented and tested offline · Live GNOME 46 verification pending**

Doodle now has a floating character and the original top-panel controls in the same extension. No installation, desktop update, enablement, settings write to the user's account or live observation was performed. The existing seven-file installation was recognized with read-only validation.

## Animation kit audit

The supplied playroom, SVG timelines, still artwork, layered drawing data, original renderer, patch and player test were inspected. All eight PNGs are transparent 1024 × 768 RGBA sheets with eight columns and four rows. Cells are 128 × 192 in row-major order. Full-size animated and static SVGs use a 640 × 960 coordinate system. The kit includes the expressions, blinking and limb motion in the original frames. No faces, silhouettes or colors were redrawn.

The starter patch assumed older panel code and direct shell-script file copying. The existing checkout uses confirmed D-Bus state, an asynchronous reset and a Python package manager. The starter renderer also restricted movement to the primary display, restarted playback on layout changes, used a translated CSS background and had no interactive target. I retained the kit as reference and integrated its sprite sheets through the existing package manager.

## Architecture and behavior

The extension selects a mood only from confirmed state. A marker outranks the previous observation for recall. The renderer receives mood names and the requested answer. It has no independent view of desktop activity. [Architecture details](../architecture.md#4-animated-desktop-companion) cover timing, storage, state transitions and cleanup.

| Pose | Artwork | Trigger |
|---|---|---|
| focus | Working at a laptop | Confirmed VS Code observation |
| curious | Side-eye and question mark | Default active mood for other apps and unknown places |
| welcome | Wave and wink | Initial successful reset, fresh start or return from a different known observation to the marked app and title |
| sleep | Closed eyes and floating Zs | Paused, including after a reset |
| think | Hand on chin | Awaiting recall or waiting for an unavailable service |
| pout | Crossed arms and puffed cheeks | Manual preview only |
| celebrate | Jump, confetti and sparkles | A successful mark reply |
| walk | Moving arms and legs | Explicit preview, bounded destination or an optional occasional round trip |

All eight are available in the panel for manual preview. A one-shot returns to the latest underlying mood. Movement uses an eased path and mirrors the body on reversal. Automatic walks default off. Click the face or torso for the panel's answer, right-click for the shared menu, and drag to set a position. The bubble wraps plain text, flips near edges and disappears after seven seconds or a click. A pause, reset or disconnect clears any pending speech and visible text.

GNOME Shell's [texture loader](https://raw.githubusercontent.com/GNOME/gnome-shell/46.0/src/st/st-texture-cache.c) slices PNGs asynchronously. The installed St typelib exposes an eight-argument JavaScript binding. The implementation also supports the shorter six-argument form. I inspected the locally packaged Shell animation, menu, layout and drag code and checked relevant St and Clutter symbols. These checks establish API availability only.

## Files

| New file | Purpose |
|---|---|
| `gnome/character/character.js` | Shell chrome, visual settings, menu and playback scheduling |
| `gnome/character/player.js` | Monotonic frame selection, priorities, pause, resume and one-shots |
| `gnome/character/sprites.js` | Native asynchronous frame slicing, bounded atlas reuse and mirroring |
| `gnome/character/movement.js` | Monitor selection, work-area bounds, saved position and walking math |
| `gnome/character/interaction.js` | Click, right-click, threshold, drag and grab release |
| `gnome/character/bubble.js` | Requested text, placement and dismissal |
| `gnome/stylesheet.css` | Light and dark speech treatments |
| `gnome/schemas/org.gnome.shell.extensions.where-was-i.gschema.xml` | Visual preferences only |
| `tests/character.mjs` | Deterministic player, simulated actors, timing, gestures and teardown |
| `tests/test_character.py` | Native image extraction and private schema tests |
| `docs/reports/phase-2.md` | This report |

Modified files are `gnome/extension.js`, `gnome/metadata.json`, `manage.py`, `test.sh`, `tests/adapter.mjs`, `tests/test_management.py`, `README.md`, `docs/architecture.md`, `docs/manual-tests.md`, `docs/project-context.md`, `docs/reports/phase-1.md` and `docs/archive/original-architecture.md`. The historical documents retain their original content with navigation notes.

The existing install, update, uninstall and doctor wrappers delegate to `manage.py`. This is where their shared file handling changed. The installer compiles a private schema in a temporary directory and deploys 24 managed files plus its checksum manifest. New destinations must be free, parent symlinks are refused, and uninstallation uses only the recognized release's owned files. Neither supported previous release had character files to retire. Unrelated files remain untouched. Visual preferences can remain in the user's settings after uninstall.

The original kit, browser preview, Python core, service, systemd unit and D-Bus v1 contract remain unchanged. No AI, screen capture, browser integration, persistent activity log or distraction classification was introduced.

## Verification and measurements

Run from the repository root with `bash test.sh --bus`. The final automated run passed with no failures or skips.

| Test boundary | Result |
|---|---|
| Python | 29 tests passed. These include 13 recall, 4 wire, 10 packaging, and 2 asset and schema tests. |
| Real image data | All 256 cells extracted through GdkPixbuf. Each contains opaque and transparent pixels. Each sheet has at least 30 distinct images. The maximum outer-edge alpha was 4/255 in celebration, consistent with faint antialiasing. |
| JavaScript simulation | The supplied player test, four production character groups and ten adapter groups passed. Coverage includes late loads, interruption, duplicate events, negative monitor origins, pointer release, privacy, reduced motion, bubbles, 50 adapter reloads and cleanup. |
| Isolated D-Bus | Three checks passed, including headless GJS transport to the actual Python service. Synthetic activity and a private bus were used. Shell graphics were excluded. |
| Packaging | Temporary installations and mocked desktop commands verified fresh install, both earlier layouts, upgrade, rollback, schema compilation, collision refusal and selective removal. |
| Live GNOME | Pending. No desktop session was changed to run these tests. |

The compressed sheets total 5,537,650 bytes. A one-off system-Python GdkPixbuf decode of all eight took about 94.9 ms of process CPU time in this environment. The decoded pixels totaled 25,165,824 bytes (24 MiB). One sheet is 3 MiB of raw pixels. The character loads poses on demand and retains at most eight atlases until destruction. These figures exclude actor overhead, GPU textures, driver caches and other Shell allocations. Actual GNOME CPU use, memory use, frame delivery and latency remain unmeasured. A playback target of 16 frames/s, or 8 during sleep, is a scheduling choice.

## Deployment and remaining work

For the existing installation, save work and use **Pause and forget everything**. Run as the desktop user when ready.

```bash
cd ~/Programs/Doodle
bash update.sh
```

Sign out and back in. Verify before restarting any service.

```bash
cd ~/Programs/Doodle
bash doctor.sh
gnome-extensions info where-was-i@companion.local
systemctl --user is-active graphical-session.target where-was-i.service
```

Only for a fresh account, use `bash install.sh`, sign out and back in, then run `gnome-extensions enable where-was-i@companion.local`. For removal use `bash uninstall.sh`. See [troubleshooting commands](../../README.md#troubleshooting-commands).

The [live checklist](../manual-tests.md) covers rendering, transparency, motion, keyboard focus, input pass-through, monitor changes, fullscreen, lock, service recovery and reinstall. Preferred monitor indices can be reassigned. The PNGs have a fixed source resolution and may soften at high scales. Work areas depend on the dock's reported reserved space. Matching titles cannot prove the same file or tab. Private browsing detection is incomplete. Detailed answers are visible to anyone looking at the screen when explicitly requested. Phase 2 awaits these real desktop checks before final sign-off.
