import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PySide6.QtWidgets import QApplication, QDialog, QWidget

from csmod import optimize as opt
from csmod.profiles import APPS, DEFAULT
from csmod.session import Session


class QuickTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.flags = dict.fromkeys(opt.OPTIONS, True)
        self.p = dict(DEFAULT, fps=True, priority="Değiştirme")

    def test_auto(self):
        self.assertLessEqual(set(opt.BACKGROUND), set(APPS))
        processes = [
            SimpleNamespace(info={"name": n}) for n in ("Widgets.exe", "Discord.exe")
        ]
        with (
            patch.object(opt.psutil, "process_iter", return_value=processes),
            patch.object(opt.psutil, "cpu_count", return_value=6),
            patch.object(opt.psutil, "sensors_battery", return_value=None),
            patch.object(opt.win, "power", return_value=opt.BALANCED),
            patch.object(opt.win, "plans", return_value={opt.HIGH: "high"}),
        ):
            p = opt.prepare(self.p, self.flags, Mock())
        self.assertEqual(p["power"], opt.HIGH)
        self.assertEqual(p["background"], ["Widgets.exe"])
        self.assertEqual(p["priority"], "Normal üstü")
        self.assertTrue(p["follow_color"])
        self.assertFalse(p["fixed"])
        self.assertFalse(p["fps"])
        self.assertTrue(self.p["fps"])
        self.assertEqual(self.p["background"], [])

    def test_protect_blocks_auto_and_opt_out_blocks_close(self):
        p = dict(
            self.p, protect=["Widgets.exe"], watch_apps=True, close_apps=["Spotify.exe"]
        )
        with patch.object(
            opt.psutil,
            "process_iter",
            return_value=[SimpleNamespace(info={"name": "Widgets.exe"})],
        ):
            chosen = opt.prepare(p, dict(self.flags, power=False), Mock())
        self.assertNotIn("Widgets.exe", chosen["background"])
        off = opt.prepare(p, dict.fromkeys(opt.OPTIONS, False), Mock())
        self.assertFalse(off["watch_apps"])
        self.assertEqual(off["close_apps"], [])

    def test_battery(self):
        self.p.update(power=opt.HIGH, color=True, game=83)
        with patch.object(
            opt.psutil,
            "sensors_battery",
            return_value=SimpleNamespace(power_plugged=False),
        ):
            p = opt.prepare(self.p, dict(self.flags, background=False), Mock())
        self.assertEqual(p["power"], "")
        self.assertEqual(p["game"], 83)

    def test_disable(self):
        self.p.update(
            screen=True,
            color=True,
            warp=True,
            cpu=True,
            pause=["Spotify.exe"],
            services=["PhoneSvc"],
        )
        p = opt.prepare(self.p, dict.fromkeys(opt.OPTIONS, False), Mock())
        self.assertFalse(
            any(
                p[k]
                for k in ("screen", "cpu", "color", "warp", "pause", "services", "fps")
            )
        )

    def test_consent(self):
        app = QApplication.instance() or QApplication([])
        host = QWidget()
        host.folder = self.folder
        with patch.object(QDialog, "exec", return_value=QDialog.Accepted) as ask:
            self.assertEqual(opt.configure(host, self.p), self.flags)
            self.assertEqual(opt.configure(host, self.p), self.flags)
            ask.assert_called_once()
            ask.return_value = QDialog.Rejected
            self.assertIsNone(opt.configure(host, dict(self.p, pause=["Spotify.exe"])))
        host.close()
        app.processEvents()

    def session(self):
        s = Session(self.p, Mock(), self.folder)
        s.quick = dict(dict.fromkeys(opt.OPTIONS, False), network=True)
        s.net = Mock(run_id="test")
        s.follow = Mock()
        s.background = Mock()
        return s

    def test_no_warp(self):
        s = self.session()
        with (
            patch.object(opt.win, "CLI") as cli,
            patch.object(opt.win, "guard"),
            patch("os.startfile") as launch,
        ):
            cli.exists.return_value = False
            s.run("play")
            launch.assert_called_once_with("steam://rungameid/730")
        s.net.sample.assert_called_once()
        self.assertFalse(s.p["fps"])
        self.assertTrue(self.p["fps"])
        self.assertEqual(s.report["action"], "Otomatik optimizasyon")

    def test_rollback(self):
        for restored in (True, False):
            s = self.session()
            s.j = Mock(entries={"WARP": {}})
            s.j.restore.return_value = restored
            s.net.optimize.side_effect = RuntimeError("failed")
            with patch.object(opt.win, "CLI"), patch.object(opt.win, "guard"):
                if not restored:
                    with self.assertRaisesRegex(RuntimeError, "durduruldu"):
                        s.quick_network()
                    s.net.sample.assert_not_called()
                else:
                    s.quick_network()
                    s.net.sample.assert_called_once()
                s.j.restore.assert_called_once_with(s.log, only="WARP")

    def test_cancel(self):
        s = self.session()
        s.cancel.set()
        s.net.optimize.side_effect = RuntimeError("cancel")
        with (
            patch.object(opt.win, "CLI"),
            self.assertRaisesRegex(RuntimeError, "iptal"),
        ):
            s.quick_network()
        s.net.sample.assert_not_called()
