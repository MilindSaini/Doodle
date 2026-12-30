# Doodle 6.7.3 · extension 32

28 December 2026 · Activity reviews and Retry

## Changes

| Action | Previous behavior | Updated behavior |
|---|---|---|
| Switch to another permitted window during a summary or search review | The Shell and the service both discarded the review. | The original text stays visible for the remainder of the review. The old Send action is invalid. Refresh review prepares a new approval from the same titles. |
| Switch windows after an answer and choose Retry | The original activity context could be gone. | The same turn and evidence are used with a new attempt. A reviewed provider needs a new approval. |
| Remove the last title and retry | An earlier subset could become available again. | The superseded subset is discarded even when no replacement request is possible. |
| Stop a retry or receive an invalid replacement | The earlier answer could disappear at the 90-second review cutoff. | The earlier answer remains labeled and readable within the original turn and evidence lifetime. |

The service checks the full access and storage snapshot and both expiry clocks. No focus transition approves a send. Privacy gaps, revoked access, session changes and live window requests still invalidate affected activity. Switching windows during a pending provider request can cancel it. A sent request cannot be recalled.

## Verification

- The original service dropped the review and could no longer retry an answered turn after a new visit. Both reproductions now pass. A separate failing test exposed the final-title exclusion problem during repair.
- `bash test.sh --bus` passed the isolation guard, all 545 Python tests in 29.252 seconds, the GJS pipe check and private D-Bus integration scenarios. These include a mocked NVIDIA adapter and the exact question “What was I working on earlier today?”
- `bash test.sh --shell` passed 545 tests in 29.634 seconds and the GNOME Wayland scenario in 62.75 seconds. GTK checked the read-only preview, the revoked button, duplicate clicks, follow-up typing and labeled previous answer. The service used 47.20 MiB RSS and 0.45 seconds of CPU in this run.
- `bash test.sh --continuity` passed on GNOME Shell 50.1 in 163.78 seconds. Switching windows revoked the old Send action. Refresh produced an identical preview and a different ticket. After switching back, the character still showed the answer and Retry at 100.090 seconds. Retry produced the same request with a fresh attempt. Invalid model output was blocked and the previous answer remained labeled. All six explicitly approved requests matched their previews. The staged service used 47.14 MiB RSS and 0.53 seconds of CPU.
- Two earlier runs reached the long wait but exposed test setup problems in later steps. Revisiting the same document produced three visits where the duration fixture required two. Returning to a different document restored the two-visit scenario. The long wait also triggered idle detection, so the test now resumes input inside the disposable compositor before checking live marking. The production idle rules are unchanged.
- Node ran separately because the test launcher restricts PATH. All 23 adapter, 11 character and 6 observer groups passed, along with the animation player and JavaScript syntax checks.
- A disposable upgrade and rollback passed. All 63 sources reconstructed for extension 31 matched the incoming Git revision byte for byte. The schema is compiled at packaging time.

## Owner verification

Use the [update and rollback checklist](../verification.md#phase-6-owner-checks). An update clears the current in-memory session. A read-only status check showed extension 31 active on GNOME Shell 50.1 and the user service active. All checks of the updated code used disposable profiles with fictional data. No personal activity, credentials or live provider were used. A real NVIDIA response, the full ten-minute wait and GNOME 46 still require separate verification.
