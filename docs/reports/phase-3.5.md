# Doodle Phase 3.5 · AI Models

**Implemented in the checkout.** The GTK window was tested on a virtual display. Real GNOME, provider connectivity, model generation and keyring interaction are pending. No desktop installation, profile setup, key access, real observation or model request was performed.

## What is available

| Feature | Implementation |
|---|---|
| Settings | Launch **Doodle Settings · AI Models** from the updated panel or run the [standalone settings command](../../README.md#optional-summaries). GTK4 and Libadwaita run outside GNOME Shell. The Desktop page uses the existing appearance and saved permission schemas. |
| Profiles | Local rules are the default. Save one model per provider and select one default for the context engine. Temperature, output tokens and the daily cap are configurable. |
| Credentials | A masked entry supports explicit storage and removal using libsecret. OpenRouter keeps its prior keyring identity. Each custom HTTPS base has a separate credential. No key is stored in preferences or sent through the activity bus. |
| Discovery | On-demand OpenRouter catalogue, Ollama installed tags and compatible model listings. Filter by search terms, price, capabilities and minimum context. Missing metadata limits filtering. A manual model ID remains available. |
| Connection | Check the OpenRouter key and selected listing, the installed Ollama tag and GGUF metadata, or a compatible models endpoint. Checks never request inference. A listing cannot prove a model will generate successfully. |
| Gateway | The preview and inference worker share model settings. Hosted evidence is reconstructed from fixed fictional events. A local Ollama request may use explicitly previewed session topic words. Raw generated prose is discarded. |
| Usage | Report provider token totals when supplied. Count attempts across restarts, including failures. Only the date and attempt count are retained for usage accounting. |
| Offline fallback | No startup discovery, remote model downloads, automatic requests or cross-provider retries. Existing rules and the marker remain available on failure. |

This release follows the brief's initial provider scope. OpenRouter and Ollama have dedicated adapters. The compatible adapter supports HTTPS services exposing compatible chat completions, including suitable OpenAI models. Dedicated OpenAI, Anthropic and Gemini clients and per-task model overrides are deferred. There is no general chat interface, image upload or persistent activity history.

## Implementation notes

- `companion/settings.py`, `configuration.py` and `catalog.py` implement the new window, atomic private preferences and model filtering. `gnome/panel.js` launches the helper and exposes preview, confirmation and cancellation.
- `companion/credentials.py`, `inference.py`, `summaries.py` and `service.py` connect the saved default to the existing context engine and response checks. A profile change invalidates a preview or pending result. The integration test exposed a missed first-run configuration change. The service now watches the directory when a preview is created and compares preferences again before sending and accepting results.
- `manage.py` packages 40 files, supports the 37-file Phase 3 manifest and adds optional GTK and Adwaita diagnostics. `test.sh` isolates profiles and includes an optional virtual display test. The shell UUID, service unit and existing observation contract remain in place.
- The [README](../../README.md#optional-summaries), [architecture](../architecture.md) and [manual checklist](../manual-tests.md) cover setup, trust boundaries, troubleshooting and live checks. The earlier [Phase 3 report](phase-3.md) describes the previous single-model trial.

## Verification

Run each command from the checkout. The optional runners repeat the base suite.

```bash
cd ~/Programs/Doodle
bash test.sh
bash test.sh --settings
env -u DBUS_SESSION_BUS_ADDRESS bash test.sh --bus
```

| Boundary | Result |
|---|---|
| Python | 73 tests passed, including settings validation, pricing, discovery, credential isolation, mocked HTTP, profile replacement, usage, local evidence and packaging |
| JavaScript | 21 simulation groups passed, including prior observation and character behavior |
| Virtual display | One real GTK4 window smoke test passed under Xvfb with memory-backed settings, fake providers, a mocked credential boundary and temporary profiles. Xvfb reported unavailable DRI3 acceleration. The test used Cairo. |
| Private D-Bus | Five groups passed, including headless GJS and a saved-provider change that revoked a pending preview |
| Live user desktop, Secret Service and models | Not exercised |

For an existing installation follow the [update steps](../../README.md#update-an-existing-installation). The source window alone does not update your running service. Before removing a custom profile's key, use the same base URL and enable bearer authentication. Select Local rules and save to stop model use while retaining profiles.
