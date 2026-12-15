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

    def test_late_process_and_resume(self):
        import psutil

        s = Session(
            dict(DEFAULT, pause=["Spotify.exe"], watch_apps=True), Mock(), self.folder
        )
        s.optional = Mock()
        proc = Mock(pid=11)
        proc.info = {"name": "Spotify.exe"}
        proc.name.return_value = "Spotify.exe"
        proc.username.return_value = psutil.Process().username()
        proc.create_time.return_value = 2.0
        with patch("csmod.session.psutil.process_iter", return_value=[proc]):
            s.pause_apps()
            s.pause_apps()
            s.optional.assert_called_once()
            proc.pid = 12
            s.pause_apps()
            self.assertEqual(s.optional.call_count, 2)
            s.resume_apps()
            proc.pid = 13
            s.pause_apps()
            self.assertEqual(s.optional.call_count, 2)

    def test_close_is_once_and_opt_in(self):
        s = Session(dict(DEFAULT, close_apps=["Spotify.exe"]), Mock(), self.folder)
        proc = Mock()
        proc.info = {"name": "Spotify.exe"}
        with (
            patch("csmod.session.psutil.process_iter", return_value=[proc]),
            patch.object(win, "request_close", return_value=1) as close,
        ):
            s.close_selected()
            close.assert_not_called()
            s.close_approved = True
            s.close_selected()
            s.close_selected()
            close.assert_called_once_with([proc], "Spotify.exe")

    def test_watch_follows_session(self):
        for attached, enabled in ((False, True), (True, True), (False, False)):
            s = Session(
                dict(DEFAULT, watch_apps=enabled, pause=["Spotify.exe"]),
                Mock(),
                self.folder,
            )
            s.monitor = Mock()
            s.apply_priorities = Mock()
            s.pause_apps = Mock()
            s.cpu = Mock()
            game = Mock(pid=1234)
            with (
                patch.object(win, "game", side_effect=[game, game, game, None]),
                patch("csmod.session.time.monotonic", side_effect=[0, 1, 3, 8, 22]),
                patch("csmod.session.time.sleep"),
            ):
                s.follow(attached)
            self.assertEqual(
                s.apply_priorities.call_count, int(enabled and not attached)
            )
            self.assertEqual(
                s.pause_apps.call_count, 0 if attached else 1 + int(enabled)
            )

    def test_protected_service(self):
        s = Session(
            dict(DEFAULT, protect=["Everything.exe"], services=["Everything"]),
            Mock(),
            self.folder,
        )
        with patch("csmod.session.psutil.win_service_get") as service:
            s.background()
            service.assert_not_called()

    def test_interrupted_session_owner_only(self):
        from csmod.recovery import recover_orphan
        from csmod.reports import load

        self.j.owner = "first"
        self.j.set("NVIDIA", 77)
        recover_orphan(self.folder, "second")
        self.assertEqual(self.state["NVIDIA"], 77)
        with patch.object(win, "game", return_value=True):
            recover_orphan(self.folder, "first")
        self.assertEqual(self.state["NVIDIA"], 77)
        recover_orphan(self.folder, "first")
        self.assertEqual(self.state["NVIDIA"], 60)
        self.assertEqual(
            load(self.folder)[0]["audit"][0], ["NVIDIA", 60, 77, 60, "Doğrulandı"]
        )

    def test_restore_readback(self):
        from csmod.recovery import retry

        self.j.set("NVIDIA", 75)
        with patch("csmod.journal.write") as write, patch("csmod.recovery.time.sleep"):
            self.assertFalse(retry(self.j, Mock()))
            self.assertEqual(write.call_count, 3)
        self.assertEqual(self.j.audit["NVIDIA"][-1], "Bekliyor")
        self.assertTrue(self.j.path.exists())
        self.assertTrue(self.j.restore(Mock()))

    def test_interrupted_launch_audit(self):
        s = Session(dict(DEFAULT, warp=True), Mock(), self.folder)
        with (
            patch.object(s.net, "optimize", side_effect=lambda change: change(True)),
            patch("os.startfile", side_effect=OSError("stop")),
        ):
            s.run("play")
        self.assertEqual(s.report["steps"]["CS2"][0], "Durdu")
        self.assertEqual(s.report["steps"]["Geri yükleme"][0], "Tamam")
        self.assertIn(["WARP", False, True, False, "Doğrulandı"], s.report["audit"])

    def test_hardware_session_rollback(self):
        from csmod import system_options

        self.assertEqual(system_options.efficient_indices({0: 1, 1: 1}), [])
        self.assertEqual(system_options.efficient_indices({0: 1, 1: 1, 2: 0}), [2])
        self.state.update(
            {"GPU gücü": ["inherited", 5], "parking@plan": 4, "usb@plan": 1}
        )
        original = self.state.copy()
        s = Session(
            dict(DEFAULT, unpark=True, usb_awake=True, nv_max=True), Mock(), self.folder
        )
        with (
            patch("csmod.session.psutil.sensors_battery", return_value=None),
            patch.object(win, "power", return_value="plan"),
        ):
            s.system_tuning()
        self.assertEqual(self.state["parking@plan"], 100)
        self.assertEqual(self.state["usb@plan"], 0)
        self.assertEqual(self.state["GPU gücü"], ["user", 1])
        self.assertTrue(s.j.restore(Mock()))
        self.assertEqual(self.state, original)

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
