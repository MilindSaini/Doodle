# Doodle Hybrid • Local search and optional reasoning

This is a standalone Python 3.10+ reference module for Doodle's Python service. It includes a fictional CLI demo and a projection for the Phase 4.1 history format. It cannot read a desktop or open your personal database by itself. It does not update GNOME. See INTEGRATE.md for the Version 11 implementation request.

## Start here

Extract the ZIP and enter the Doodle-Hybrid folder. No pip installation is required.

```bash
python3 -B -m doodle_hybrid
python3 -B -m unittest discover -s tests -v
python3 -B benchmark.py
```

The default demo uses synthetic observations, no network and no model. The benchmark measures only the keyword ranker and the Python process on Linux. It excludes the desktop, Ollama and model memory.

## Option A — Local semantic embeddings plus NVIDIA reasoning

1. Install [Ollama for Linux](https://ollama.com/download/linux) if needed. Run a trusted local server on 127.0.0.1:11434. For private inputs configure the **server process** with OLLAMA_NO_CLOUD=1 or disable_ollama_cloud in its server.json and restart it. A variable set only in Doodle will not change an existing Ollama service. Do not use a tunnel or forwarding proxy. Verify the model is local.
2. Download the embedding model once and test the local retrieval stage. This downloads weights from the registry. Retrieval sends the query and candidate labels to the local Ollama process.

```bash
ollama pull all-minilm:22m
ollama list
python3 -B -m doodle_hybrid --embed minilm
```

Look for “Retrieval: local-minilm”. If you see “lexical”, the model stage was unavailable or returned an invalid response. Check the installed tag and server. The model is intended as a small English-first baseline. Evaluate Hindi, mixed-language and specialized vocabulary separately. Avoid inferring meaning from low similarity.

3. Go to [NVIDIA Build](https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b), sign in and generate a key on your own account. Check current terms, quotas and access for your intended use. A direct NVIDIA key and an OpenRouter key are separate credentials.
4. Run the following in an interactive terminal.

```bash
python3 -B -m doodle_hybrid --embed minilm --chat nvidia
```

The demo shows the exact JSON body and destination. Type SEND to permit this single fictional chat request. If NVIDIA_API_KEY is unset, the CLI asks for it with hidden input. Do not paste it into chat, put it in a command, embed it in source code or ship it to users. A request may consume provider quota. Any other answer cancels. If no terminal is attached the demo cancels automatically.

The default model is nvidia/nemotron-3.5-lightning-30b-a3b. Use --model with an alternative available chat ID if needed. The NVIDIA endpoint is https://integrate.api.nvidia.com/v1/chat/completions. Cloud chat receives a question and up to four short labels with temporary aliases. No embedding, path, original ID, telemetry stream, API key in the JSON body, database or screenshot is included. Labels and questions can still contain private information.

## Option B — Local semantic embeddings plus local chat

Choose an already installed, genuinely local chat model from ollama list. Use a model that fits the machine. Embedding-only models cannot respond to chat.

```bash
read -r -p "Installed Ollama chat model tag: " CHAT_MODEL
python3 -B -m doodle_hybrid --embed minilm --chat ollama --model "$CHAT_MODEL"
```

No NVIDIA key is needed here. Requests are sequential and request keep_alive=0 for both models. This favors freeing model memory after use at the cost of reload latency. Ollama itself can stay resident. The runtime and server control actual memory usage. A 46 MB model download is not a 46 MB RAM guarantee. Verify with ollama ps and your OS process monitor. On low-memory machines, leave chat off or use approved cloud reasoning.

## Option C — OpenRouter

```bash
read -r -p "Available OpenRouter chat model ID: " CHAT_MODEL
python3 -B -m doodle_hybrid --embed minilm --chat openrouter --model "$CHAT_MODEL"
```

Use a model ID from that provider's own catalog. Key input uses OPENROUTER_API_KEY or a hidden prompt. No automatic retry or switching providers. Version 11 policy must remain the authority for real data.

## Data flow

1. Existing service supplies up to 100 currently permitted rows, already restricted by the question's dates, activity and user permissions. The caller handles exact lookups like last active window or yesterday's marked work.
2. Local binary TF-IDF and cosine matching select up to eight strong lexical candidates plus recent rows, filling up to 12 slots. Identical labels are collapsed for topical ranking. Never use this collapsed view to calculate time or distinguish two different same-title tabs.
3. When enabled, one localhost embedding batch contains the question and up to 12 short labels. The ranker combines normalized semantic similarity and keyword scores. The 0.38 similarity threshold and 65/35 weights are experimental. Results outside the shortlist can be missed. Local model failure falls back to keyword scores. The ranker stores no vectors or text in a separate database.
4. For optional reasoning the service prepares a review containing up to four candidate labels. Release only after explicit one-time confirmation, with current permission and expiry checks. The CLI can only use the built-in synthetic records. The library supports separately authorized real inputs for a future reviewed integration.
5. Returned JSON must have bounded fields and references to provided IDs. These checks cannot prove factual correctness. Label generated text as a model interpretation, show supporting evidence separately and keep Doodle's existing semantic validation. No tool execution. Failure produces local matches without forwarding elsewhere.

## Verification and limits

The included unit tests mock model transports. They exercise routing, single-use confirmation, expiry, invalid data, cancellation, permission changes, ranking and malformed replies. A live model test requires Ollama or a provider key. For the optional Phase 4.1 integration test, point PYTHONPATH at the directory containing doodle_memory. Only a temporary test database is created.

```bash
PYTHONPATH=../Doodle-Phase-4.1 python3 -B verify_history.py
```

On low-end hardware measure the incremental memory and CPU of both Doodle and Ollama with the same workload. Compare idle, first lookup, warm lookup, and 60 seconds after the answer. Check model unloading. Keep semantic search opt-in if the laptop swaps or responsiveness suffers.

## Official references

- [Local embedding API](https://docs.ollama.com/api/embed) and [local chat](https://docs.ollama.com/api/chat)
- [Local-only mode](https://docs.ollama.com/faq) and [MiniLM model tag](https://ollama.com/library/all-minilm:22m)
- [NVIDIA direct model example](https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b)
- [OpenRouter API](https://openrouter.ai/docs/api/reference/overview)
