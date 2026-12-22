# Optional local BGE setup

Doodle starts with keyword search. BGE Small English adds local semantic search. If you already have the model, go straight to [the offline check](#123-offline-checks).

## 12. Owner-run downloads and local checks

Doodle refers to this guide as Section 12 in its diagnostics. The one-time download creates a private Python environment and fetches public model files. It leaves observation, the GNOME service and your system Python unchanged.

### 12.1 What you need

| Item | Purpose |
|---|---|
| Ubuntu system Python with `venv`, `curl` and `sha256sum` | Create a user-owned environment and fetch the pinned public files. If venv creation reports a missing Ubuntu package, install the matching `python3-venv` package first. |
| `numpy`, `onnxruntime`, `tokenizers` | CPU inference and local tokenization in the optional worker environment. No full PyTorch or Transformers installation is required for this path. |
| `onnx/model_int8.onnx` and `tokenizer.json` | The English model weights and tokenizer from one fixed conversion revision. The 33.8 MB figure covers the model file alone. Python wheels, the environment and runtime memory add to it. |

The setup uses the Xenova ONNX conversion of BAAI's model. It pins the conversion revision and checks the published model SHA-256. The tokenizer is fetched from the same revision and its local checksum is recorded for later integrity checks. Treat the tokenizer checksum as a record of the first download. Independent verification of that file remains a distribution task. The setup pins `tokenizers` to the tested 0.22.1 release because the worker uses `token_to_id`. The environment records all installed versions in `runtime-versions.txt`.

### 12.2 Optional one-time download

Run this entire block in Bash. It uses a dedicated private directory and refuses to overwrite an existing model directory. If the target already exists, run the check in Section 12.3 first. The script can resume with an existing valid virtual environment if a model download failed.

```bash
(
set -euo pipefail
umask 077
ROOT="${XDG_DATA_HOME:-$HOME/.local/share}/doodle-bge/phase5.8-v1"
REV="ea104dacec62c0de699686887e3f920caeb4f3e3"
BASE="https://huggingface.co/Xenova/bge-small-en-v1.5/resolve/$REV"
SHA="bf64d05457cb391fa88d045faf5927a15ea36d96228ddf23ea970087afdc1197"
[[ "$ROOT" = /* ]] || { echo "Use an absolute XDG_DATA_HOME"; exit 1; }
command -v curl >/dev/null
command -v sha256sum >/dev/null
mkdir -p "$ROOT"
if [[ -e "$ROOT/model" || -L "$ROOT/model" ]]; then
    echo "Model path already exists. Run the local check first."
    exit 1
fi
if [[ ! -x "$ROOT/venv/bin/python" ]]; then
    /usr/bin/python3 -m venv "$ROOT/venv"
fi
PY="$ROOT/venv/bin/python"
"$PY" -I -m pip install --only-binary=:all: numpy onnxruntime tokenizers==0.22.1
"$PY" -I -m pip check
"$PY" -I -m pip freeze > "$ROOT/runtime-versions.txt"
TMP="$(mktemp -d "$ROOT/.model-download.XXXXXXXX")"
trap 'rm -f -- "$TMP/model_int8.onnx" "$TMP/tokenizer.json" "$TMP/SHA256SUMS" "$TMP/REVISION"
      rmdir -- "$TMP" 2>/dev/null || true' EXIT
curl --fail --location --retry 3 --proto '=https' --proto-redir '=https' \
    "$BASE/onnx/model_int8.onnx" --output "$TMP/model_int8.onnx"
curl --fail --location --retry 3 --proto '=https' --proto-redir '=https' \
    "$BASE/tokenizer.json" --output "$TMP/tokenizer.json"
(
    cd "$TMP"
    printf '%s  model_int8.onnx\n' "$SHA" | sha256sum --check -
    "$PY" -I -B -c 'from tokenizers import Tokenizer; Tokenizer.from_file("tokenizer.json")'
    sha256sum model_int8.onnx tokenizer.json > SHA256SUMS
    printf '%s\n' "$REV" > REVISION
)
mv -T -- "$TMP" "$ROOT/model"
trap - EXIT
printf 'BGE assets ready at %s\n' "$ROOT/model"
)
```

If the model checksum differs, stop and verify the source. Keep keyword search available. If pip reports that no compatible binary wheel exists, record the Python version and machine architecture. Use a supported Python interpreter to create the dedicated environment after checking wheel support. Leave the GNOME service interpreter alone.

### 12.3 Offline checks

Run these from the repository root. They use fictional activity and the local model. If the first check fails, verify the model path, checksums and tokenizer version before running the acceptance tests.

```bash
cd ~/Programs/Doodle
/usr/bin/python3 -B -m tools.check_bge --synthetic
/usr/bin/python3 -B -m tests.english_acceptance -v
/usr/bin/python3 -B -m tests.short_title_acceptance -v
```

### 12.4 Verify English questions

In Settings → AI Models → Activity questions → Local search, select **BGE Small English (local)** and run **Check local readiness**. Keep hosted sharing off. Follow [the verification checklist](verification.md) and use the fictional files from the [manual kit](../tests/manual/index.html) in approved native windows. Confirm the expected titles reached history before testing retrieval.

1. “What was I researching about photography?” Check the accepted and possible visits under Why. Record the automatic result before correcting it.
2. “When did I first see it?” Verify the earliest accepted visit against the actual test session.
3. “How long did I spend on it?” Verify the bubble shows the permitted foreground union directly. Real-time totals will differ from the fixed fixture.
4. Exclude one visit, ask the duration again, then Undo. Verify that the total decreases and returns to the original value.
5. Start a fresh conversation and ask “Which activities might be related?” Verify the useful groups or a justified statement of insufficient evidence.
6. Ask “What was I doing before cricket highlights?” Verify the preceding eligible visit. Test model-unavailable fallback separately with a disposable configuration.

For immediate rollback select **Keywords** or the previously verified **MiniLM** backend. Confirm local search, corrections, saved history and permissions still behave correctly. For a code rollback use the repository's supported release restore process. Keep the user's saved observations separate from the optional model files.
