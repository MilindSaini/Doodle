# Phase 5 repairs and verification · version 14

The patch targets the supplied version 13 checkout. It keeps the GNOME extension ID, existing service, seven-day SQLite schema and model profiles. No new dependencies, models, background inference or data migrations are required.

## Apply one distribution

If you already have a Git checkout, save the patch in Downloads and run the following in the matching checkout. Check your local changes first. If the check fails, stop and compare the file versions. Do not force the patch.

```bash
cd ~/Programs/Doodle
git status --short
git apply --check ~/Downloads/Doodle-Phase-5.patch && git apply ~/Downloads/Doodle-Phase-5.patch
```

Alternatively extract the full ZIP into an empty directory and open its Doodle folder. It contains the patched source and assets without repository history. Do not apply the patch to the ZIP copy.

## Check before updating

```bash
bash test.sh
/usr/bin/python3 -B -m tools.replay_phase5
bash test.sh --bus
bash doctor.sh
```

The replay uses a temporary database, simulated provider responses and fictional labels. It verifies the reported NVIDIA sentences, local follow-ups and a total of 32 seconds from visits of 12 and 20 seconds. Two approved simulated generations should need one catalogue request. This checks the service logic and the card data. It does not time a real NVIDIA request. The optional private bus test needs permission to create a temporary socket. The doctor can report expected differences between old and new files before update.

Save work, select **Pause · keep saved history**, then run `bash update.sh` from the patched directory as the regular desktop user. Sign out, sign back in and run `bash doctor.sh` there again. See the [update and recovery steps](../../README.md#update-an-existing-installation). This restarts a running backend and discards the live session. The update does not reconfigure Ollama.

## Optional MiniLM setup

Doodle requires a trusted Ollama instance on 127.0.0.1 port 11434. If your existing server is shared or you rely on Ollama cloud models, leave it alone and use keyword retrieval. NVIDIA direct is independent of Ollama cloud. Do not publish this loopback service through a tunnel.

Run this from the patched project directory on the machine that runs Ollama. Only synthetic labels go to the local embedding endpoint. Doodle verifies cloud status, model listing, local GGUF details and the embedding capability before trying the vectors. The check does not read your database or API key. The probe exits with status 1 if it falls back to keywords.

```bash
/usr/bin/python3 -B -m tools.check_minilm
```

If the message includes `OLLAMA_NO_CLOUD`, the server still permits cloud features. On a personal Linux machine using the system service, finish any active requests and run `sudo systemctl edit ollama.service`. Add this above the editor's discard marker while keeping any unrelated settings.

```ini
[Service]
Environment="OLLAMA_NO_CLOUD=1"
```

Save the override. This disables Ollama cloud models and web search for **all clients on that server**. Restarting interrupts active Ollama requests.

```bash
sudo systemctl daemon-reload
sudo systemctl restart ollama.service
curl -fsS --noproxy '*' http://127.0.0.1:11434/api/status
/usr/bin/python3 -B -m tools.check_minilm
```

Look for `cloud.disabled` set to the JSON boolean `true` and then **Local MiniLM ready**. If you start Ollama manually, stop that instance and start it with `OLLAMA_NO_CLOUD=1 ollama serve` instead of editing the system service. Do not run two servers on port 11434. To reverse the change, remove only the added environment line and reload and restart the service, or relaunch your manual server with its previous environment. If you see a missing model error, check `ollama list` and the exact `all-minilm:22m` tag. A missing or malformed status response leaves embeddings blocked.

Open **Settings → AI Models → Activity questions**, turn on MiniLM and choose **Check local readiness**. Use **Details** after a topical question to verify actual retrieval. Direct time questions use Local history by design. Read [Ollama’s cloud settings](https://docs.ollama.com/faq) and [Linux instructions](https://docs.ollama.com/linux) before changing a shared configuration.

## What changed

| Area | Behavior |
|---|---|
| 5.2 · Reviewed answers | The worker and service accept supported inflections and tentative phrasing. Each cited title must support a content term. Each substantive claim term must have support in the cited titles. Unsupported claims, unsafe commands, invalid IDs and malformed answers fall back to local evidence. Two interpretations can cite separate activities. |
| 5.3 · Follow-ups | Doodle keeps the latest subject in RAM for up to ten minutes of inactivity, bounded by evidence expiry. Opening Settings cancels a pending send and keeps permitted references. First-seen questions prefer full matches. A weaker result is marked partial. A single displayed first visit does not replace the whole subject for the next duration question. |
| 5.4 · Corrections and style | Live links survive the 15-minute picker limit within the existing live buffer. A session separation blocks conflicting assignment. A repeated separation preserves undo. One reversible edit is available for ten minutes. Brief answers and two device-only rating counters are optional. |
| 5.5 · Diagnostics and performance | **Details** separates retrieval and actual reasoning, fallback, catalogue and generation timings. A successful non-demo NVIDIA request can reuse its model lookup for up to five minutes. The key is fetched again for every send. A key or model change causes a fresh check. Failures do not retry automatically. |

**Clear conversation** in Settings → Session drops the prior references and pending review without deleting saved activity. Closing or editing an answer cancels its review. Use the typed question “How long?” for the current topic. The dedicated **How long?** button totals the selected scope. For a different day, include the topic and select the matching date. Doodle asks for clarification on ambiguous dates such as “kal”. Common Hindi and Hinglish time patterns are handled locally, for example “Maine solar energy pehli baar kab dekha?” and “solar par kitna time bitaya?”.

**Brief answers** keeps supporting observations under **Why?**. **Allow local answer ratings** enables Helpful and Not helpful under **Details** on completed, non-demo answers without a pending review. **Reset answer style and ratings** clears these preferences. The counters do not train a model or alter permissions. Existing confirmed membership persistence requires History and saved notes consent. Keep separate remains session-only.

## Verification boundaries

- The offline suite includes synthetic provider and GNOME events. The new regressions cover review cancellation, rate limiting, rejected claims, cached and fresh catalogue checks, long sessions, a 23 → 16 → 23 minute split and undo, and a relevant visit followed by 1,120 unrelated visits. The deterministic replay also detects an intentionally incorrect duration injected into a test copy.
- The full live buffer still holds 100 visits. Saved intervals are streamed, with bounded ranking, up to 12 embedding labels and up to four reviewed labels. Follow-ups keep at most 100 exact references plus the earliest match and visible hits. Truncation is flagged. Name the topic for a fresh full-scope factual scan. A partial title match cannot establish an exact first visit. No time is inferred from gaps.
- A title cannot prove that a person read, learned or completed something. Validation checks the form and lexical support of short interpretations. It can reject legitimate paraphrases or miss errors. Arbitrary languages and natural dialogue remain limited. No transcript, embedding store or cross-restart conversation was added.
- This release was checked in a separate workspace. Live focus behavior, GTK and GNOME rendering, the real Ollama server, the private D-Bus integration and real provider speed still need verification on a compatible desktop. Use the [manual checklist](../manual-tests.md). No user data or real credentials are required for the offline replay.
