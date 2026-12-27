# Doodle 6.7.2 · extension 31

27 December 2026 · Phase 6 follow-up

These changes apply to the checkout. The running installation, settings, keyring and personal history were left untouched. Tests used fictional titles and notes, private buses, disposable profiles and the existing local BGE model. Online provider tests used fake transports. The owner previously reported a Nemotron summary from the installed version. That report does not verify this build against NVIDIA.

## Before and after

| Case | Incoming 6.7.1 | 6.7.2 |
|---|---|---|
| Submit a question in GTK Session | Previous question occupied the input | Clears after submission. The pencil restores the question for editing. Typing a follow-up keeps an accepted answer visible. |
| Read the answer after two minutes | The 90-second review limit also closed the result | Validated replies and recalled notes use the remaining lifetime of the turn, capped at ten minutes. Earlier evidence expiry wins. |
| Send near review expiry | The service could reject an already transmitted request at completion | Both sides still enforce the original cutoff before sending. The worker has 70 seconds to finish and the service rechecks current authorization, sources and attempt. |
| Draft from a note with sharing disabled | Generic guidance offered a built-in draft path that could not draft | Note sharing opens the relevant setting. A fresh review is required after enabling. Disabling it invalidates the pending send. |
| Ask for an alarm | Explained a limitation without taking the person to the controls | Reminders opens the mode selector. Clock alarms remain unsupported. Test quietly counts opportunities and Show a quiet reminder enables the dot. |
| How much time did I spend on my apartment move? | Four minutes, missing rental quotes | Six minutes across three relevant titles |
| How long did I spend organising the class outing? | Six minutes and 30 seconds, including an unrelated meeting | Six minutes |
| How much time went into the live show? | Zero seconds | Six minutes. The parser keeps “show” as a subject noun. |

The first 30 targeted tests produced five failures. Additional regressions reproduced completion across the dispatch cutoff and a missing footer in one character view. During evaluation the initial grouping change included a price report in a baking query. A separate paper folding example now protects against partial word overlap. No expected activity lists or pass thresholds were relaxed.

## Local BGE results

The optional worker used its pinned CPU model with no downloads. Encoding the query separately stabilizes title similarities across phrasings. Independent support from two anchors and comparison with alternative titles resolve competing additions. No application or subject gets a special weight.

| Everyday sequence | Exact before | Exact after | Follow-ups after | Median after | 95th percentile after |
|---|---:|---:|---:|---:|---:|
| Named question | 11/12 | 12/12 | 12/12 | 298.4 ms | 311.3 ms |
| Paraphrase | 9/12 | 12/12 | 12/12 | 298.5 ms | 301.2 ms |
| Broad then named | 11/12 | 12/12 | 24/24 | 290.4 ms | 330.9 ms |
| Named then broad | 11/12 | 12/12 | 12/12 | 284.5 ms | 302.5 ms |

All 11 test methods across `tests.english_acceptance`, `tests.short_title_acceptance` and `tests.everyday_acceptance.EverydayBGE` passed in 48.356 seconds. The 48 sequences cover 12 scenarios in four orders or phrasings. They are repeated measurements of a small fictional corpus. The miss count went from six to zero. Follow-ups went from 53/60 to 60/60. The timing includes local process startup. Other checks ran concurrently.

The separate synthetic English evaluation used the built-in BGE policy. Named service cases improved from 31/34 to 34/34. Both negative searches returned no unrelated results. The held-out subset remained 12/12 for named and broad questions. Development and validation broad grouping stayed at 10/12 and 8/10 respectively. The default D1–D9 replay passed 9/9. A different original broad replay remained at 14/18 exact, with agreement in seven of nine pairs. Vague questions can still group the wrong activities. Check **How do you know?** and correct membership before relying on a total.

Across that evaluation, 71 first questions took a median 288.3 ms and 318.7 ms at the 95th percentile. The 35 follow-ups took 12.3 ms and 13.7 ms respectively. Peak child memory was 125.12 MiB during the local model evaluation.

## Tests and limitations

- `bash test.sh --bus` passed 538 Python tests in 27.034 seconds, the isolation guard, reboot demo, GJS settings pipe and ten private bus and transport checks. There were PyGObject deprecation warnings.
- All GNOME JavaScript modules passed syntax checks. The four Node suites reported 41 passes in a separate invocation because the test wrapper's restricted PATH excludes the local Node executable.
- The final `bash test.sh --shell` run repeated all 538 tests in 26.940 seconds and passed the private GNOME and GTK scenario in 61.72 seconds. It exercised click, drag, recovery after a lost release, marking, pausing, provider replies, Retry, return Review and keyboard interaction. The three approved pairs each used one valid and one intentionally rejected response. A first desktop run timed out at reminder evidence and logged disposed menu items during teardown. Three subsequent return runs passed without relaxing the checks. The cause of that one timeout remains unconfirmed.
- `bash test.sh --away` passed in 94.29 seconds with a single cue, keyboard Review and no duplicate on return. `bash test.sh --switch` recorded both titles in order for 8.994 foreground seconds. Tests used virtual input and windows in a private compositor. Hardware, live browser privacy, GNOME 46 and physical accessibility still need owner checks.
- `bash test.sh --idle` measured 47,120 KiB service RSS and 0.0% CPU at the sampling resolution over 60 seconds. The 95th percentile across 1,000 synthetic return decisions was 0.029 ms and across 1,000 away decisions was 0.014 ms.
- The simulated NVIDIA path verifies the exact reviewed payload, delivery, authorization expiry, cancellation, Retry and unsupported responses. It cannot establish live model accuracy or account availability. The disposable Shell uses a staged Ollama transport and the real service and widgets.

## Changed files from the incoming checkout

| Area | Files |
|---|---|
| Policy, parsing and retrieval | `companion/answer_policy.py`, `companion/answers.py`, `companion/bge_worker.py`, `doodle_hybrid/discovery.py` |
| Dispatch and replies | `companion/hybrid.py`, `companion/hybrid_worker.py`, `companion/replies.py`, `companion/service.py` |
| Desktop | `companion/settings.py`, `gnome/panel.js`, `gnome/character/conversation.js`, `gnome/metadata.json` |
| Package | `manage.py`, [6.7.2-to-6.7.1.json](6.7.2-to-6.7.1.json) |
| Tests | `tests/adapter.mjs`, `tests/character.mjs`, `tests/dbus_smoke.py`, `tests/everyday_acceptance.py`, `tests/settings_smoke.py`, `tests/shell_smoke.js`, `tests/test_english58.py`, `tests/test_management.py`, `tests/test_phase6_delivery.py` |
| Documentation | `README.md`, `docs/README.md`, `docs/architecture.md`, `docs/verification.md`, this report |

## Update and rollback

Keep the checkout including the new reverse delta. Follow the [owner checks](../verification.md#phase-6-owner-checks). Save any session-only notes and pause observation before updating. Run `bash doctor.sh`, then `bash update.sh` for a recognized installation. Sign out and back in. Check for extension 31 and build 6.7.2.

The temporary package test upgraded extension 30 to 31 and restored all 64 entries with `rollback-v30`. Service management was mocked. All uncompiled rollback files were also checked byte for byte against the starting checkout, including the existing credential repair. To restore 6.7.1, follow the [rollback steps](../verification.md#roll-back-to-the-incoming-build). Restarting the service clears volatile data. No rollback recovers expired or deleted history.
