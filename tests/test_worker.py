import json
import sys
import unittest
from gi.repository import GLib
from companion.worker import Worker


class IsolatedWorker(unittest.TestCase):
    def test_roundtrip(self):
        loop, worker = GLib.MainLoop(), Worker()
        results = []

        def ready(result):
            results.append(result)
            loop.quit()

        worker.start('tests.test_worker', {'fiction': 1}, ready, 1000, watch=True)
        loop.run()
        worker.cancel()
        self.assertEqual(results, [{'fiction': 1}])
        self.assertIsNone(worker.proc)
        self.assertEqual(worker.timer, 0)

    def test_timeout(self):
        loop, worker = GLib.MainLoop(), Worker()
        results = []

        def ready(result):
            results.append(result)
            loop.quit()

        worker.start('tests.test_worker', {}, ready, 1000, watch=True)
        loop.run()
        self.assertEqual(results, [{'status': 'inaccessible'}])


if __name__ == '__main__':
    request = json.loads(sys.stdin.readline())
    print('{"busy":true}', flush=True)
    if not request:
        sys.stdin.readline()
    print(json.dumps(request), flush=True)
