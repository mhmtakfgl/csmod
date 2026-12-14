import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from csmod import windows as win
from csmod.journal import Journal
from csmod.profiles import DEFAULT, upgrade
from csmod.session import Session


class Sessions(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.j = Journal(self.folder)
        self.state = {"NVIDIA": 60, "WARP": False}
        self.changes = []

        def write(k, v):
            self.assertTrue(self.j.path.exists())
            self.changes.append((k, v))
            self.state[k] = v

        for mock in (
            patch("csmod.journal.read", side_effect=self.state.__getitem__),
            patch("csmod.journal.write", side_effect=write),
            patch.object(win, "monitor", return_value=("primary", "id")),
            patch.object(win, "game", return_value=None),
        ):
            mock.start()
            self.addCleanup(mock.stop)

    def test_resume_only_paused(self):
        s = Session(DEFAULT, Mock(), self.folder)
        key = "Askı:1:2:brave.exe"
        self.state[key] = False
        s.j.set("WARP", True)
        s.j.set(key, True)
        s.resume_requested.set()
        s.resume_apps()
        self.assertFalse(s.resume_requested.is_set())
        self.assertFalse(self.state[key])
        self.assertTrue(self.state["WARP"])
        self.assertEqual(list(s.j.entries), ["WARP"])

    def test_recovery(self):
        self.j.set("WARP", True)
        self.j.set("NVIDIA", 75)
        self.assertTrue(Journal(self.folder).restore(print))
        self.assertEqual(self.changes[-2:], [("NVIDIA", 60), ("WARP", False)])
        self.assertFalse(self.j.path.exists())

    def test_manual_override(self):
        self.j.set("NVIDIA", 75, 50)
        self.state["NVIDIA"] = 66
        self.j.restore(Mock(), True)
        self.assertEqual(self.state["NVIDIA"], 66)

    def test_watchdog_bound_to_one_attempt(self):
        from csmod.session import watchdog

        self.state["Ekran"] = "desktop"
        self.j.set("Ekran", "game", watch="new")
        with (
            patch("csmod.session.ROOT", self.folder),
            patch("csmod.session.time.sleep"),
            patch.object(win, "current", return_value="game"),
            patch.object(win, "display") as display,
        ):
            watchdog("old")
            display.assert_not_called()
            watchdog("new")
            display.assert_called_once_with("desktop", token="")
            self.assertFalse((self.folder / "new").exists())

    def test_failed_service_restore_retry(self):
        self.state["Hizmet:WSearch"] = 4
        self.j.set("Hizmet:WSearch", 1)
        self.j.set("NVIDIA", 75)

        def fail(key, value):
            if key == "Hizmet:WSearch":
                raise RuntimeError("service unavailable")
            self.state[key] = value

        with patch("csmod.journal.write", side_effect=fail):
            self.assertFalse(self.j.restore(Mock()))
        self.assertEqual(self.state["NVIDIA"], 60)
        pending = Journal(self.folder)
        self.assertEqual(list(pending.entries), ["Hizmet:WSearch"])
        self.assertTrue(pending.restore(Mock()))
        self.assertEqual(self.state["Hizmet:WSearch"], 4)

    def test_check_does_not_change_pending_settings(self):
        self.j.set("NVIDIA", 74)
        s = Session(DEFAULT, Mock(), self.folder)
        with patch(
            "csmod.benchmark.capture", side_effect=RuntimeError("no permission")
        ):
            s.run("capture_check")
        self.assertEqual(self.state["NVIDIA"], 74)
        self.assertTrue(Journal(self.folder).entries)
        self.assertIn("no permission", s.report["error"])

    def test_steam_timeout(self):
        s = Session({**DEFAULT, "wait": 30}, Mock(), self.folder)
        with (
            patch("csmod.session.time.monotonic", side_effect=[0, 31]),
            self.assertRaisesRegex(RuntimeError, "CS2 bulunamadı"),
        ):
            s.follow(False)

    def test_retry(self):
        self.j.set("WARP", True)
        with patch.object(win, "game", return_value=True):
            self.assertFalse(self.j.restore(Mock()))
        self.assertTrue(Journal(self.folder).restore(Mock()))
        self.assertFalse(self.state["WARP"])

    def test_trial_permission(self):
        s = Session({**DEFAULT, "warp": True}, Mock(), self.folder)
        s.report["trial"] = "test"
        with (
            patch(
                "csmod.benchmark.capture", side_effect=RuntimeError("Permission denied")
            ),
            patch.object(s.net, "optimize") as network,
            patch("os.startfile") as launch,
        ):
            s.run("play")
            network.assert_not_called()
            launch.assert_not_called()
            self.assertIn("Permission denied", s.report["error"])
            self.assertFalse(self.j.path.exists())

    def test_launch_error(self):
        s = Session({**DEFAULT, "warp": True}, Mock(), self.folder)
        with (
            patch.object(s.net, "optimize", side_effect=lambda change: change(True)),
            patch("os.startfile", side_effect=OSError),
        ):
            s.run("play")
        self.assertFalse(self.state["WARP"])
        self.assertFalse(self.j.path.exists())

    def test_focus_and_exit(self):
        proc = Mock(pid=123)
        proc.create_time.return_value = 20
        s = Session(
            {**DEFAULT, "color": True, "priority": "Değiştirme", "grace": 2},
            Mock(),
            self.folder,
        )
        with (
            patch.object(win, "game", side_effect=[proc, proc, proc, None]),
            patch.object(win, "foreground", side_effect=[True, False, True]),
            patch("csmod.session.time.sleep"),
            patch("csmod.session.time.monotonic", side_effect=[0, 1, 2, 3, 7]),
        ):
            s.run("attach")
        self.assertEqual([v for _, v in self.changes], [75, 50, 75, 50])
        self.assertFalse(self.j.path.exists())

    def test_core_mask(self):
        s = Session(
            {**DEFAULT, "excluded": [2, 5], "cpu": True, "priority": "Değiştirme"},
            Mock(),
            self.folder,
        )
        proc = Mock(pid=42)
        proc.cpu_affinity.return_value = [0, 1, 2, 4]
        proc.name.return_value = "cs2.exe"
        proc.create_time.return_value = 100
        with (
            patch.object(s, "optional") as apply,
            patch("psutil.cpu_count", return_value=12),
        ):
            s.cpu(proc)
            apply.assert_called_once_with("CPU:42:100:cs2.exe", [1, 4])
            proc.cpu_affinity.return_value = [0, 2]
            s.cpu(proc)
            self.assertEqual(apply.call_count, 1)
            self.assertTrue(s.report["skipped"])

    def test_switch_guard(self):
        with (
            patch.object(win, "game", return_value=True),
            patch.object(win, "cli") as cli,
        ):
            with self.assertRaises(RuntimeError):
                win.switch(True)
            cli.assert_not_called()

    def test_upgrade(self):
        p = upgrade({"items": {"test": {"audio": "old", "ping": 61, "game": 77}}})[
            "items"
        ]["test"]
        self.assertNotIn("audio", p)
        self.assertEqual(p["game"], 77)
        self.assertFalse(p["color"])


class PauseTests(unittest.TestCase):
    def test_recover_child(self):
        import subprocess
        import sys

        import psutil

        from csmod.journal import process_key

        with (
            tempfile.TemporaryDirectory() as folder,
            subprocess.Popen(
                [sys.executable, "-c", "import sys; sys.stdin.read()"],
                stdin=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW,
            ) as child,
        ):
            proc = psutil.Process(child.pid)
            key = process_key("Askı", proc)
            try:
                with (
                    patch("csmod.journal.APPS", (proc.name(),)),
                    patch("csmod.journal.PAUSABLE", (proc.name(),)),
                ):
                    j = Journal(Path(folder))
                    j.set(key, True)
                    self.assertEqual(proc.status(), psutil.STATUS_STOPPED)
                    self.assertTrue(Journal(Path(folder)).restore(Mock()))
                    self.assertEqual(proc.status(), psutil.STATUS_RUNNING)
                    self.assertFalse(j.path.exists())
            finally:
                if child.poll() is None:
                    child.kill()
