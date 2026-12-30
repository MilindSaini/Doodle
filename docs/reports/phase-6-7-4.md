# Doodle 6.7.4 · extension 33

The checkout did not include the linked slow-response audit. This release addresses the issues described in the pasted summary. The other entries in the reported list of eleven could not be identified.

## Changes and evidence

| Path | Earlier behavior | Result |
|---|---|---|
| Ollama chat | A loopback test response delayed by nine seconds timed out after 8.008 seconds | The same adapter received replies in 9.002 and 20.002 seconds. Chat socket timeout is 60 seconds, embedding timeout 25 seconds and local discovery timeout 8 seconds. |
| Repeated local chat and MiniLM | Every Ask request requested unloading | Optional five-minute lifetime. Immediate unloading remains the default to limit memory and prompt retention. The tests check the request bytes. Actual model residency depends on Ollama. |
| Observation | A single two-second timeout caused a pause and reset | A six-second timeout allows a single same-session sequence check for an observation timeout. Success resumes sampling. Lost ownership, failed checks, locked sessions and rejected replies still pause. |
| History | A transient failure could stay latched across a settings change with a healthy writer | Successful reconciliation and a read clear the fault. A failed read keeps saving paused. |
| Focus during an activity request | The result could disappear without explanation | The UI drops stale evidence and explains cancellation. A pending transmission can already have left the machine. |
| OpenAI-compatible | Existing connection setup could not be selected for Ask | Choose the new online writer for general questions, drafts, individually authorized activity and summaries. Review, keyring scope, attempt limits, validation and Retry remain in effect. |

## Verification

- `bash test.sh --bus` passed 554 Python tests in 35.421 seconds plus the guard, GJS pipe and private D-Bus checks. The initial regression run identified a ten-second OpenRouter assertion. It now verifies the 60-second generation timeout. The payload, redirect and disclosure assertions remain in place.
- With the test process in the America/New_York time zone before 09:10, six of the original 545 tests failed on future-dated fixtures. The relevant history and query clocks now use synthetic noon. The rerun passed 554 tests in 35.150 seconds. Production timestamp checks are unchanged.
- `bash test.sh --continuity` passed in a disposable GNOME Wayland session in 164.68 seconds. Settings selected the custom writer and toggled the warm option. The animated character kept its answer and Retry visible for 100.020 seconds. All six approved simulated sends matched their previews. The service used 47.33 MiB RSS and 0.63 seconds of CPU.
- Node ran separately. All 23 adapter, 11 character and 6 observer groups, animation tests and syntax checks passed. Transport delay recovery and stale-result suppression used simulated Shell events.
- A temporary service harness with the actual ranking subprocess and three fictional visits returned ten Built-in keyword answers in 132.43 ms median and 133.80 ms maximum. This small sample excludes desktop rendering and cannot diagnose the owner's original latency.
- The disposable update and rollback test passed. All 63 uncompiled runtime files restored for version 32 matched the incoming checkout. See the [owner checklist](../verification.md#phase-6-owner-checks).

The local HTTP delay test used a temporary loopback server. Hosted tests used simulated responses and credentials. No live API, personal history, real inference speed or GNOME 46 result is claimed. See [provider setup](../../README.md#use-an-api-key-with-ask-doodle) for compatibility requirements.
