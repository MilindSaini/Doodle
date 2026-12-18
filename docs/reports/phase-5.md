# Phase 5 · Doodle 12 activity questions

## Delivery

The reference engine is integrated into the existing service, SQLite writer, GNOME character, GTK preferences and provider gateway. The original reference folder remains intact. Only the engine, exports and history projection ship from the new package. Its standalone CLI and credential prompt stay out of the installed application. The installer recognizes the version 11 manifest and stages 53 files. The history schema remains version 3.

Version 11 already has a live timeline, activity IDs, memberships, a single writer, approved auxiliary sources, profile-specific credentials and separate summary reviews. The reference history adapter expects completed foreground spans. Doodle now projects live events into the same shape, preserves identity for explicit item lookups and queries SQLite for the requested date range and activity before ranking. A goal is a membership filter. Its wording, next step and internal ID do not enter chat.

## Scope and privacy decisions

- Live search uses the bounded recent buffer. Saved search uses up to 100 newest eligible foreground intervals in the chosen range. Exact duration uses recorded foreground seconds across the selected scope, including repeated same-title visits. Idle and unknown intervals do not contribute to archived totals. A duration question uses the chosen filters, without guessing a task or date from a phrase.
- Offline retrieval uses binary TF-IDF and cosine matching. Local MiniLM can rerank a shortlist of up to 12 labels. It receives the question and these labels before chat review only after an explicit opt-in. Embeddings are requested at a fixed loopback address and never sent to a hosted service. Cloud-enabled, remote-backed, missing or unverifiable models fail closed. A local failure leaves keyword retrieval available. Runtime trust still matters. Server status is self-reported and cannot establish what a malicious local proxy does.
- Local checks use Ollama's [server status API](https://github.com/ollama/ollama/blob/main/api/client.go) and [cloud status fields](https://github.com/ollama/ollama/blob/main/api/types.go) alongside installed tags and model details. The server must report cloud disabled and the selected local GGUF model must expose the required capability. Older servers may be unable to supply these checks. No installation or download runs automatically.
- The original summary flows retain their policies. The separate Ask Doodle path needs its own sharing switch, a provider-specific profile, individually saved app title permission or stronger, a permitted label, and one explicit confirmation. Selected labels require the corresponding level. App-only information remains available for local lookup only. Foreground document and chooser labels follow accessibility permissions. Background folder events and player metadata remain outside model requests and duration calculations.
- Hosted reasoning uses the saved NVIDIA or OpenRouter profile. The fictional test reconstructs input in the backend. The shared attempt limit and OpenRouter routing and price controls apply. After confirmation the worker checks the provider catalog before sending the reviewed bytes. Use a provider only where terms and data sensitivity permit.
- The owner, session, observation generation, policy changes, activity revision, model profile and two clocks bound each review. Exclusion creates a fresh nonce. The frozen chat payload uses up to four short labels with temporary aliases. Consent expires within 90 seconds or at earlier evidence expiry. Cancellation invalidates the engine and kills the active child. It cannot retract transmitted requests.
- Ranking and generation use a single cancellable child slot with 30-second and 70-second outer deadlines. No queue of outstanding model calls is created. Results return to GLib with a generation check. The model cannot execute actions, assign observations, change goals or persist generated text. The UI reconstructs suggestions from validated reference IDs and locally checked terms. A suggested reference does not establish proof of a relationship.

## Verification

All tests used synthetic data. The test runner isolated the desktop bus, config, data and model credentials. Real providers, user credentials and personal history were not used.

| Check | Outcome |
|---|---|
| Integrated Python discovery | 195 passed, zero skipped on the final run, including the temporary Gio folder monitor |
| Original supplied tests | 25 passed separately. Their integrated copies also run in discovery |
| Reference history check | Passed with temporary SQLite and deletion |
| Node and GJS | Passed observer, character, review, stale send control, exclusion, teardown and pipe checks |
| Private D-Bus | Passed owner rejection, real service and keyword subprocess, restart, shutdown and policy handling |
| GTK under Xvfb | Passed question editing, cancellation, defaults, settings and existing provider tests |
| Disposable headless GNOME Wayland | Passed packaged extension with a synthetic app, keyword result in the bubble, cancellation, marking, pause and settings |
| Mock provider tests | Passed exact request bytes, credential scope, local-only checks, forged IDs, hostile labels, 429, timeout, changed profiles, cancellation, replay, expiry and deletion |

### Measurements

The offline benchmark uses 100 synthetic records for 200 in-process keyword queries and ten short-lived worker runs. One run on this machine measured 1.22 ms CPU per search, 1.22 ms median elapsed and 1.28 ms p95. Peak benchmark-process RSS was 21.1 MiB. Starting a fresh ranking child including imports and IPC took 67.6 ms median, with 22.7 MiB peak child RSS. These are process peaks, not incremental desktop memory or model requirements.

On the same eight labeled synthetic inputs, keyword retrieval placed the expected answer first in four cases. The hybrid ranker using deliberately simulated similarities did so in six. Cases include ambiguity, Unicode, mixed languages and a generated term. This tests the scoring and selection logic. Real MiniLM accuracy, cold and warm model latency, energy use, idle memory and provider quality remain unmeasured. Keywords remain the default.

### Reproduce from the repository root

```bash
bash test.sh
bash test.sh --bus
bash test.sh --settings
bash test.sh --shell
/usr/bin/python3 -B -m tools.benchmark_hybrid
(cd Doodle-Hybrid && /usr/bin/python3 -B -m unittest discover -s tests && PYTHONPATH=.. /usr/bin/python3 -B verify_history.py)
```

The integration options repeat the base suite. The Shell option stages a disposable profile and virtual display. Do not add credentials or live models to these commands.

## Update, verify and roll back

1. Keep a trusted version 11 source snapshot if you need binary rollback. Save work and choose **Pause · keep saved history**. Live state and unsaved goals may be lost. Run the following as your desktop user only when ready to update.

   ```bash
   cd ~/Programs/Doodle
   bash doctor.sh
   bash update.sh
   ```

2. Sign out and sign in again. Run `bash ~/Programs/Doodle/doctor.sh`. For a new installation follow [Run Doodle](../../README.md#run-doodle). Review [Ask Doodle](../../README.md#ask-doodle--phase-5) before enabling any optional model.
3. Verify the [manual checks](../manual-tests.md#activity-questions--version-12). Real login and lock, IME focus, multi-monitor placement, a trusted local runtime, installed weights, keyring, account quota and provider access remain live checks. Measure desktop and Ollama separately at idle, during first and repeated queries, and 60 seconds after completion. Record aggregate timings and memory only.
4. For functional rollback turn off reviewed sharing and MiniLM, then set Reasoning to Off. Cancel existing reviews. No database downgrade is required.
5. To return to an actual version 11 checkout, pause, turn off the new settings and follow the [uninstall guidance](../../README.md#remove-doodle) from version 12. Reinstall from the trusted version 11 tree with `bash install.sh`, sign out and back in, enable the extension and run its doctor. An older updater may reject a newer manifest. Preserve the private history directory and keyring. Never use a pre-schema-3 writer on this database.
