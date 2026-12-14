import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from csmod.config import Config, block, locate


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.folder / "autoexec.cfg"
        self.game = self.enterContext(patch("csmod.windows.game", return_value=None))

    def config(self):
        return Config(self.folder, self.path)

    def test_new_file(self):
        self.config().save({"fps_max": 300})
        self.assertEqual(self.config().values, {"fps_max": 300})
        self.config().save()
        self.assertFalse(self.path.exists())

    def test_existing(self):
        original = b'\xef\xbb\xbf// abc\nother "1"'
        self.path.write_bytes(original)
        self.config().save({"fps_max": 0})
        self.assertTrue(self.path.read_bytes().startswith(original))
        self.config().save()
        self.assertEqual(self.path.read_bytes(), original)

    def test_keep_suffix(self):
        raw = b"// first\n" + block({"fps_max": 100}) + b"// last\n"
        self.path.write_bytes(raw)
        self.config().save({"fps_max": 200})
        self.assertEqual(self.path.read_bytes(), raw.replace(b"100", b"200"))
        self.config().save({})
        self.assertEqual(self.path.read_bytes(), b"// first\n// last\n")
        self.config().save()
        self.assertIn(b"200", self.path.read_bytes())

    def test_guards(self):
        cfg = self.config()
        self.game.return_value = True
        with self.assertRaises(RuntimeError):
            cfg.save({"fps_max": 300})
        self.game.return_value = None
        self.path.write_bytes(b"// new")
        with self.assertRaises(ValueError):
            cfg.save({"fps_max": 300})
        self.config().save({"fps_max": 300})
        self.path.write_bytes(self.path.read_bytes() + b"// edited")
        with self.assertRaises(ValueError):
            self.config().save()
        self.assertTrue(self.path.read_bytes().endswith(b"// edited"))

    def test_invalid(self):
        for values in ({"fps_max": -1}, {"fps_max": "1;test"}, {"unknown": 1}):
            with self.assertRaises(ValueError):
                self.config().save(values)
        self.path.write_bytes(b"// CSMod begin\nother\n// CSMod end\n")
        with self.assertRaises(ValueError):
            self.config()

    def test_library(self):
        root = self.folder / "steamapps"
        root.mkdir()
        alt = self.folder / "secondary"
        cfg = alt / "steamapps/common/cs/game/csgo/cfg"
        cfg.mkdir(parents=True)
        (root / "libraryfolders.vdf").write_text(f'"path" "{alt}"')
        (alt / "steamapps/appmanifest_730.acf").write_text('"installdir" "cs"')
        self.assertEqual(locate(self.folder), cfg / "autoexec.cfg")
