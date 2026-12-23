import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


class Isolation(unittest.TestCase):
    def test_A25(self):
        from doodle_memory.store import History
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)/'normal'
            normal = home/'.local/share/doodle/history'
            normal.mkdir(parents=True,mode=0o700)
            db = normal/'history.sqlite3'
            db.write_bytes(b'sentinel')
            allowed = Path(tmp)/'allowed'
            allowed.mkdir(mode=0o700)
            with patch('doodle_memory.store._TEST', True), patch('doodle_memory.store._ROOT',str(allowed)), patch.dict(
                    os.environ, HOME=str(home), DOODLE_ISOLATED='1', DOODLE_TEST_ROOT_DIR=str(allowed),
                    XDG_DATA_HOME=str(allowed)), patch('sqlite3.connect',wraps=sqlite3.connect) as opens:
                (allowed/'escape').symlink_to(normal)
                for root in (normal,allowed/'escape'):
                    with self.assertRaises(PermissionError):
                        History(root)
                opens.assert_not_called()
                for _ in range(2):
                    History(allowed/'store').close()
                with patch('sqlite3.connect',side_effect=sqlite3.OperationalError('startup')):
                    with self.assertRaises(sqlite3.OperationalError):
                        History(allowed/'store')
                History(allowed/'store').close()
                self.assertTrue(all(c.args[0].is_relative_to(allowed) for c in opens.call_args_list))
                env=dict(os.environ)
                del env['XDG_DATA_HOME']
                subprocess.run([sys.executable,'-B','-c',"""from doodle_memory.store import History
try: History()
except PermissionError: pass
else: raise AssertionError()
"""],env=env,check=True)
            self.assertEqual(db.read_bytes(),b'sentinel')
