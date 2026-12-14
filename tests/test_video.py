import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from csmod import video

RAW = b'"video.cfg"\r\n{\r\n\t"setting.fullscreen_min_on_focus_loss"\t"1"\r\n  "setting.other"  "123"\r\n}\r\n'
CHANGE = {"fullscreen_min_on_focus_loss": "0"}


class GraphicsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.file = root / "123/730/local/cfg/cs2_video.txt"
        self.file.parent.mkdir(parents=True)
        self.file.write_bytes(RAW)
        for mock in [
            patch.object(video, "locate", return_value=self.file),
            patch.object(video.win, "game", return_value=None),
        ]:
            mock.start()
            self.addCleanup(mock.stop)
        self.editor = video.Video(root)

    def test_round_trip(self):
        self.editor.apply(CHANGE)
        self.assertEqual(self.file.read_bytes(), RAW.replace(b'"1"', b'"0"'))
        self.assertEqual(self.editor.backup.name, "video-123.bak")
        self.assertEqual(self.editor.backup.read_bytes(), RAW)
        self.editor.apply()
        self.assertEqual(self.file.read_bytes(), RAW)

    def test_stale(self):
        self.file.write_bytes(RAW + b" ")
        with self.assertRaises(RuntimeError):
            self.editor.apply(CHANGE)
        self.assertEqual(self.file.read_bytes(), RAW + b" ")

    def test_block_game(self):
        with (
            patch.object(video.win, "game", return_value=True),
            self.assertRaises(RuntimeError),
        ):
            self.editor.apply(CHANGE)
        self.assertFalse(self.editor.backup.exists())

    def test_block_other_account(self):
        with (
            patch.object(video, "locate", return_value=Path("different")),
            self.assertRaises(RuntimeError),
        ):
            self.editor.apply(CHANGE)
        self.assertEqual(self.file.read_bytes(), RAW)

    def test_unknown_and_duplicate(self):
        with self.assertRaises(ValueError):
            video.patch(RAW, {"other": "0"})
        with self.assertRaises(ValueError):
            video.parse(RAW + RAW)
