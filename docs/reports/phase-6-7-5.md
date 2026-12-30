# Doodle 6.7.5 · extension 34

This build extends the incoming 6.7.4 checkout. Development used temporary profiles, fictional records and independent buses. The installed desktop, keys, personal activity, clipboard and settings were left alone.

## User-visible changes

| Area | Incoming checkout | New behavior |
|---|---|---|
| Gemini and Claude | No direct selection | Separate keys, catalogues, model IDs, request formats, provider labels and review for each. Existing NVIDIA and compatible profiles are preserved. |
| Screen questions | Window labels only | Paste one selection in Session and review the question and actual resized image. A validated reply can reach the character and Session. |
| Recall | Notes and observed metadata | Search saved screen notes locally with keywords, BGE or MiniLM. Each excerpt must be saved explicitly. |
| Repeated local inference | Optional five-minute retention, off by default | Ask requests five minutes by default for Ollama chat and MiniLM. Turning this off requests immediate unloading. Model and prompt data may remain in memory while warm. |
| Other audit items | Longer timeouts, observation recovery, history retry and focus-change feedback already present | Regression-tested the existing fixes. A changed activity context can still require a fresh review. An in-flight cancellation explains what happened. |

The checkout did not contain the linked slow-response audit. The short description identifies only part of its list of eleven bugs. See [the previous audit repairs](phase-6-7-4.md) for the earlier behavior and reproduction.

## Verification

- A loopback HTTP stub delayed Ollama chat replies by 9 and 20 seconds. The adapter received them in 9.001 and 20.001 seconds. This checks the socket timeout. A real Ollama load, memory footprint and warm speedup were not measured.
- The existing local BGE assets ranked “Bicycle repair manual” for “How to fix a bike” ahead of “Bread making instructions” in 0.563 seconds, including startup. This single fictional query does not measure overall accuracy.
- Native tests use simulated catalogues, credentials, images and responses. They cover frozen requests, header isolation, consent, expiry, replay, activity citations, Retry, SQLite reload, embedding fallback and the real subprocess pipe with a large attachment. A synthetic GTK texture exercises JPEG conversion. A simulated Shell routes the approval only to GTK and displays the final answer in the bubble.
- Node syntax checks and 42 reported test groups passed, including the character, adapter, observer and animation player. The isolated shell script uses a restricted PATH, so Node ran separately.
- Temporary install, update and rollback tests passed. All 63 uncompiled files in the reconstructed version 33 package matched the incoming checkout byte for byte. The new package includes 65 files with the compiled schema.
- `bash test.sh --bus` passed 565 Python tests in 33.468 seconds, the isolation guard, GJS and private D-Bus checks, including the image size limit and owner checks.
- `bash test.sh --shell` passed 565 Python tests in 34.987 seconds and a 63.34-second disposable GNOME Wayland scenario. The service reached 47.55 MiB RSS and used 0.43 CPU seconds. The scenario included dragging, observation, pause, return review and six approved simulated Ollama calls. GTK controls ran against a generated blue rectangle and a test clipboard. This did not exercise a real hosted account or physical display.

## Scope and limitations

The selected image and question go to a hosted model only after review. A screenshot can contain secrets and private text that Doodle cannot reliably redact. Crop it first. Doodle does not run continuous capture, retain screenshots or create an index of every open document. Existing title permissions still apply. Screen notes share the saved note limit and can appear in ordinary note searches. Semantic retrieval can miss matches or return unrelated results. The model must support the input and return the expected JSON. Provider model availability, billing, latency and live output quality require owner verification.

Follow the [setup and owner checks](../verification.md#phase-6-owner-checks) and [rollback instructions](../verification.md#roll-back-to-the-incoming-build). Preserve the old connection file before creating Gemini or Claude profiles. Version 33 does not understand those entries.

## Changed files relative to the incoming checkout

- Providers and policy in `companion/native.py`, `configuration.py`, `credentials.py`, `inference.py`, `answer_policy.py`, `answer_contracts.py`, `hybrid.py`, `hybrid_worker.py`, `summaries.py`, `replies.py` and `doodle_hybrid/engine.py`.
- Session, transport and filtering in `companion/settings.py`, `service.py`, `core.py`, `adapters.py`, `doodle_memory/store.py`, GNOME's `extension.js`, `observer.js`, `character/conversation.js`, `panel.js` and privacy schema.
- Packaging in `manage.py`, `gnome/metadata.json` and [the reverse delta](6.7.5-to-6.7.4.json). Tests in `tests/test_native.py`, `test_management.py`, `test_english58.py`, `settings_smoke.py`, `dbus_smoke.py`, `adapter.mjs` and `shell_smoke.js`. The file-count expectations now include the native provider module.
- The project README, documentation index, architecture notes, verification checklist and this report.
