"""Optional loopback smoke test. No desktop, saved settings, keys or activity."""
from companion.hybrid_worker import check_embeddings, LocalModeError
from doodle_hybrid.engine import EMBED_MODEL


def main():
    print(f'Checking {EMBED_MODEL} on 127.0.0.1:11434 with synthetic labels only.')
    try:
        check_embeddings()
    except LocalModeError as error:
        print(str(error))
        return 1
    print('Local MiniLM ready. Ollama reported cloud disabled and returned usable vectors.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
