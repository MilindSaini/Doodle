# Doodle 11 · Activity awareness

## What changed

| Phase | Integrated behavior | Limits |
|---|---|---|
| 4.2 | Foreground observations carry a source, opaque reference, start, end, permission generation and eligibility. One bounded accessibility worker can recognize selected tabs, documents, exposed page numbers and file chooser selections by role. | A focused app needs approval. An unknown window can receive temporary identity-only access. Custom canvases, ambiguous selections and inaccessible controls retain only the permitted fallback. |
| 4.3 | Approved directories use Gio change notifications. Repeated saves coalesce. In-folder renames can preserve identity. Exclusions and revocation clear affected evidence. | Direct children only. A file event cannot identify its author or establish attention. No directory inventory, content reads, Git dependency or new Git adapter. |
| 4.4 | MPRIS tracks approved players asynchronously. The app permission limits detail. A separate switch permits title extraction while playing. | Only supported players exposing a matching desktop entry qualify. MPRIS supplies a metadata dictionary when titles are enabled. Only the permitted title is extracted. Player state never adds foreground time. |
| 4.5 | The existing character offers optional daily check-in, manual switching, tentative grouping, evidence review, dismissal and recall. GTK provides native text entry, explicit selection, next steps, corrections, undo and deletion. | No silent assignments, semantic model, automatic learning, screen capture or new network path. Only confirmed activity data can enter the optional archive. |

The [usage guide](../../README.md#activity-awareness--version-11) explains the switches. The [architecture](../architecture.md) describes the boundaries between the extension, service, GTK and the existing SQLite worker.

## Design and tradeoffs

The service treats an app as evidence of a place and a user-created goal as a statement of intent. A person can create a goal while observation is off, select unrelated items explicitly or leave every item unassigned. A stable activity ID survives renames. Switching retains the previous activity as paused. Returning to it requires confirmation.

Local grouping uses Unicode normalization, case folding and conservative token overlap. It ignores numeric-only tokens, common UI terms, extensions, app names, duplicate labels and switches under five seconds. It requires two distinct qualifying foreground labels and 120 seconds of combined eligible time in one uninterrupted segment. The most recent eligible item must participate for a proactive question. A confident-looking match can still be wrong. Shared words can be ambiguous, and short words, inflection, scripts without spaces or a lack of shared terms can hide a real connection. Manual selection remains available.

The 30-minute cooldown, maximum of three questions per observation session and repeated-evidence suppression apply to automatic grouping. The separate greeting uses the local date. Shell checks notification banners, busy state, overview, fullscreen, idle and visibility. It has no universal meeting detector. Use **Mute proactive questions** when sharing a display. The interface keeps the original six More actions and uses the character's existing reactions and motion preferences.

The SQLite schema migrates in place to version 3. The existing history and note switches together govern activity persistence. A manual goal can outlive an associated app deletion. Revoking the app removes its archived evidence and dependent links. Removing a goal deletes its links. Day and session deletion apply to the corresponding saved records. Global deletion covers both. Folder signals, player titles, unconfirmed proposals and rejection feedback stay in memory. A saved next step expires according to its own edit time or with the containing goal, whichever happens first. Temporary selections are not backfilled when history is enabled.

## Automated results

The checkpoints below used synthetic data and disposable storage. Counts refer to the Python discovery suite at each stage. Node simulations, GJS pipe tests and the history reboot demonstration also ran.

| Checkpoint | Python result |
|---|---|
| 4.2 | 136 passed |
| 4.3 | 137 passed |
| 4.4 | 138 passed |
| 4.5 final | 154 discovered, 153 passed, one skipped |
| One-click all-apps update | 155 discovered, 154 passed, one skipped |

The one-click update passed a headless Wayland check that started observation before launching the synthetic app, verified its focused title and then restored the previous scope on pause. Node simulations covered delayed desktop identity, app-only and ignored overrides, coalesced open/close updates and cleanup. GTK tested page visibility and list changes without replacing existing controls. The SQLite integration test verified that temporary all-apps access does not expand archived permissions.

- **Private D-Bus passed.** The real service handled synthetic sender checks, restarts, cancellation, history, shutdown and a fake MPRIS player with explicit grants.
- **GTK under Xvfb passed.** Disposable profiles and memory settings exercised the activity picker and evidence rows alongside existing settings.
- **Headless GNOME Wayland passed.** A staged extension exercised the character, paused check-in, Skip, manual goal creation and display, a synthetic window in both modes, marking, pause and settings. A repeat exposed a temporary document portal cleanup race. The harness now waits briefly for the private portal to disconnect and the rerun exited cleanly.
- **Native Gio directory monitor skipped.** The host returned “Too many open files” when creating an inotify instance. Simulated callbacks for temporary files, exclusion, rename, move, repeated saves, loss of the approved directory and late events passed. Doodle reports monitor unavailability. No system limits were changed.

### Synthetic measurements

| Measure | Result |
|---|---|
| Expected grouping questions | 12 of 12, including a runtime-generated subject |
| Expected quiet replays | 10 of 10 |
| False prompts / missed groupings | 0 / 0 on those 22 controlled replays |
| Manual corrections | 3 of 3 split, merge, undo and rename sequences preserved the asserted identities and assignments |
| Resumption | 1 of 1 suggested returns waited for a manual switch and restored the expected ID |
| Local review time | About 0.49 ms median and 0.57 ms p95 over 1,000 reviews of 30 synthetic items on this runner |

The replays vary foreground labels, order, app identities and hour. These figures measure the fixed tests and one in-process grouping benchmark. They do not estimate real-user accuracy, desktop CPU or battery usage.

## Reproduce

Run from the repository directory. Each integration option also runs the base regressions. The headless test stages a temporary profile and requires a working GNOME Shell test environment.

```bash
bash test.sh
bash test.sh --bus
bash test.sh --settings
bash test.sh --shell
/usr/bin/python3 -B -m tests.test_activities
```

For an existing installation, see [update and rollback guidance](../../README.md#update-an-existing-installation). The implementation run left the installed desktop, personal settings, saved history, accounts and credentials untouched. No external AI calls were made.

## Pending live verification

Use the [manual checklist](../manual-tests.md) for real login and lock behavior, input focus and IME, monitor geometry, actual app accessibility support, working filesystem notifications, player-specific permissions, deletion, long-session costs and prompt usefulness. Record missed and incorrect suggestions with consent. Never include raw private labels or credentials in reports.
