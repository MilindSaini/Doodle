"""Optional loopback smoke test. No desktop, saved settings, keys or activity."""
import time

from companion.hybrid_worker import embed
from doodle_hybrid import Engine, Evidence
from doodle_hybrid.engine import EMBED_MODEL


def main():
    print(f'Checking {EMBED_MODEL} on 127.0.0.1:11434 with synthetic labels only.')
    now = int(time.time())
    rows = [Evidence('one', now, 'Bicycle maintenance guide', True),
            Evidence('two', now-10, 'Making bread at home', True)]
    result = Engine(transport=embed).retrieve('Bicycle repairs', rows, semantic=True)
    if result.retrieval != 'local-minilm':
        print(result.warning or 'Local MiniLM check failed.')
        return 1
    print('Local MiniLM ready. Ollama reported cloud disabled and returned usable vectors.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
