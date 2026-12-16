"""Read original RGBA pixels and validate the packaged schema without a desktop."""
import hashlib
import os
from pathlib import Path
import tempfile
import unittest

import gi
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import GdkPixbuf, Gio

import manage


class CharacterAssets(unittest.TestCase):
    def test_256_cells_and_transparency(self):
        self.assertEqual(len(manage.STRIPS), 8)
        for path in manage.STRIPS.values():
            with self.subTest(sheet=path.name):
                pix = GdkPixbuf.Pixbuf.new_from_file(os.fspath(path))
                self.assertEqual((pix.get_width(), pix.get_height()), (1024, 768))
                self.assertTrue(pix.get_has_alpha())
                distinct = set()
                for i in range(32):
                    cell = pix.new_subpixbuf((i % 8) * 128, (i // 8) * 192, 128, 192)
                    stride = cell.get_rowstride()
                    raw = cell.get_pixels()
                    rows = [raw[y*stride:y*stride + 512] for y in range(192)]
                    alpha = b''.join(rows)[3::4]
                    distinct.add(hashlib.sha256(b''.join(rows)).digest())
                    self.assertIn(255, alpha)
                    self.assertIn(0, alpha)
                    # Slight antialiasing on outstretched celebration sleeves.
                    edge = alpha[:128] + alpha[-128:] + alpha[::128] + alpha[127::128]
                    self.assertLessEqual(max(edge), 4)
                self.assertGreaterEqual(len(distinct), 30)

    def test_visual_settings_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = manage.package()
            Path(tmp, 'gschemas.compiled').write_bytes(package[manage.COMPILED])
            source = Gio.SettingsSchemaSource.new_from_directory(tmp, None, False)
            schema = source.lookup('org.gnome.shell.extensions.where-was-i', False)
            self.assertEqual(set(schema.list_keys()), {'visible', 'size', 'animate', 'wander',
                             'walk-interval', 'bubbles', 'hide-fullscreen', 'position'})
            defaults = {k: schema.get_key(k).get_default_value().unpack() for k in schema.list_keys()}
            self.assertEqual(defaults['position'], (-1, -1.0, -1.0))
            self.assertEqual(defaults['size'], 1)
            self.assertTrue(defaults['visible'] and defaults['hide-fullscreen'])
            self.assertFalse(defaults['wander'])
