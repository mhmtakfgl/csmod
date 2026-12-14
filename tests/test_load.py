import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from csmod.journal import Journal
from csmod.network import loadtest as load
from csmod.profiles import DEFAULT
from csmod.session import Session


class LoadTests(unittest.TestCase):
    def test_quality(self):
        self.assertIsNone(load.median([10] * 4))
        self.assertIsNone(load.median([10] * 5 + [None] * 3))
        self.assertEqual(load.median([10] * 5 + [None]), 10)

    def test_traffic_limits(self):
        for direction in (False, True):
            with patch.object(load, "HTTPSConnection") as factory:
                conn = factory.return_value
                response = conn.getresponse.return_value.__enter__.return_value
                response.status = 200
                response.read1.return_value = bytes(65536)
                load.traffic(direction, 16, threading.Event(), threading.Event())
                self.assertEqual(conn.getresponse.call_count, 4)
                self.assertEqual(
                    conn.send.call_count if direction else response.read1.call_count,
                    256,
                )
                conn.close.assert_called_once()

    def test_cancel_joins_worker(self):
        finished = threading.Event()

        def fake(upload, limit, stop, active):
            active.set()
            if stop.wait(2):
                finished.set()

        with patch.object(load, "traffic", fake), self.assertRaises(RuntimeError):
            load.phase("test", True, 16, Mock(side_effect=RuntimeError("cancel")))
        self.assertTrue(finished.is_set())

    def test_measure(self):
        with (
            patch.object(load.win, "guard"),
            patch.object(load, "targets", return_value=["test"]),
            patch.object(load, "adapter", return_value="LAN"),
            patch.object(load.time, "sleep"),
            patch.object(load, "phase", side_effect=[[20] * 6, [50] * 5, [24] * 2]),
        ):
            result = load.run(Mock(), "Frankfurt", 16)
            self.assertIn("+30 ms", result)
            self.assertIn("Yetersiz örnek", result)

    def test_failed_baseline(self):
        with (
            patch.object(load.win, "guard"),
            patch.object(load, "targets", return_value=["test"]),
            patch.object(load, "adapter", return_value="LAN"),
            patch.object(load, "phase", return_value=[None] * 8) as phase,
            self.assertRaises(RuntimeError),
        ):
            load.run(Mock(), "Frankfurt", 16)
        phase.assert_called_once()

    def test_cancel_preserves_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "loadtest.txt"
            path.write_text("last")
            s = Session(DEFAULT, Mock(), Path(folder))
            s.load_options = ("Frankfurt", 16)
            s.cancel.set()
            s.run("load")
            self.assertEqual(path.read_text(), "last")

    def test_power_restore(self):
        for override in (False, True):
            state = ["old"]
            with (
                tempfile.TemporaryDirectory() as folder,
                patch.object(
                    load.win, "power", side_effect=lambda state=state: state[0]
                ),
                patch.object(
                    load.win,
                    "set_power",
                    side_effect=lambda val, state=state: state.__setitem__(0, val),
                ),
            ):
                j = Journal(Path(folder))
                j.set("Güç planı", "game")
                self.assertEqual(state[0], "game")
                if override:
                    state[0] = "manual"
                self.assertTrue(Journal(Path(folder)).restore(Mock()))
                self.assertEqual(state[0], "manual" if override else "old")
