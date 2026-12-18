"""Offline by default. All activities are fictional, even in live provider tests."""
import argparse
import getpass
import os
import sys
import time

from .engine import DEFAULT_NV, Engine, Evidence, InvalidReview, Result

QUESTION = "Which pottery workshop items might belong together?"
LABELS = ("Music playlist", "Pottery workshop registration",
          "Pottery materials checklist", "Clay workshop schedule",
          "Book club notes")


def samples():
    now = int(time.time())
    return [Evidence(str(i), now-60*(i+1), s, allowed=True, cloud_allowed=True)
            for i, s in enumerate(LABELS)]


def show(r):
    print("Retrieval:", r.retrieval)
    if r.warning:
        print(r.warning)
    if r.summary:
        print("Model interpretation (" + r.source + "):", r.summary)
    if r.suggestion:
        print("Possible next step:", r.suggestion)
    print("Supporting labels:" if r.hits else "No relevant evidence.")
    for hit in r.hits:
        print(" -", hit.label)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--embed", choices=("keywords", "minilm"), default="keywords")
    p.add_argument("--chat", choices=("off", "ollama", "nvidia", "openrouter"), default="off")
    p.add_argument("--model", help="Chat model ID. NVIDIA has a default.")
    a = p.parse_args()
    semantic = a.embed == "minilm"
    service = Engine()
    records = samples()
    print("Fictional activity only. No desktop access.")
    if a.chat == "off":
        show(service.retrieve(QUESTION, records, semantic=semantic))
        return
    model = a.model or (DEFAULT_NV if a.chat == "nvidia" else "")
    if not model:
        p.error("Use --model with the selected provider's chat model ID")
    try:
        plan = service.preview(QUESTION, records, provider=a.chat, model=model,
                               semantic=semantic, cloud_enabled=a.chat in ("nvidia", "openrouter"))
    except ValueError:
        p.error("Invalid model or unavailable provider")
    if isinstance(plan, Result):
        show(plan)
        return
    show(plan.fallback)
    print("\nDestination:", plan.endpoint)
    print("Exact JSON request body:\n" + plan.payload.decode())
    if not sys.stdin.isatty() or input("Type SEND to authorize this one request: ") != "SEND":
        service.invalidate()
        print("Cancelled. No chat request sent.")
        return

    def key(provider):
        name = {"nvidia": "NVIDIA_API_KEY", "openrouter": "OPENROUTER_API_KEY"}[provider]
        return os.environ.get(name) or getpass.getpass(name + " (hidden, for this request only): ")

    # Synthetic rows are immutable. Real service must also recheck live policy and generation.
    result = service.confirm(plan.nonce, still_allowed=lambda x: x is plan, get_key=key)
    show(result)


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt, InvalidReview):
        sys.exit("Cancelled or expired. Prepare a fresh review.")
