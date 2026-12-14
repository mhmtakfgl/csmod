import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import psutil

from csmod import sharing
from csmod.profiles import DEFAULT, valid
from csmod.session import Session


class CustomTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_custom(self):
        for name in [
            r"C:\games\cs2.exe",
            r"C:\Windows\explorer.exe",
            "app.exe",
            r"C:\apps\Discord.exe",
        ]:
            self.assertFalse(valid({**DEFAULT, "custom": [name]}))
        file = self.folder / "share.json"
        sharing.export_profile(
            file, "Test", {**DEFAULT, "custom": [r"C:\users\private\player.exe"]}
        )
        self.assertNotIn("private", file.read_text())

    def test_child(self):
        with subprocess.Popen(
            [sys.executable, "-c", "import sys; sys.stdin.read()"],
            stdin=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW,
        ) as child:
            try:
                p = psutil.Process(child.pid)
                p.info = {"name": p.name()}
                p.nice(psutil.NORMAL_PRIORITY_CLASS)
                with patch("csmod.session.psutil.process_iter", return_value=[p]):
                    s = Session(
                        {**DEFAULT, "custom": [str(self.folder / p.name())]},
                        Mock(),
                        self.folder,
                    )
                    s.background()
                    self.assertFalse(s.j.entries)
                    s.p["custom"] = [p.exe()]
                    s.background()
                    self.assertEqual(p.nice(), psutil.BELOW_NORMAL_PRIORITY_CLASS)
                    self.assertTrue(s.j.restore(Mock()))
                    self.assertEqual(p.nice(), psutil.NORMAL_PRIORITY_CLASS)
            finally:
                child.kill()
