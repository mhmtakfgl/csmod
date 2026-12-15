import unittest
from unittest.mock import Mock, patch

from csmod import trials, usage


class TrialTests(unittest.TestCase):
    def setUp(self):
        self.rows = []
        for i, side in enumerate(trials.ORDER):
            self.rows.append(
                {
                    "ts": i,
                    "trial": "t",
                    "side": side,
                    "affinity": [1, 2] if side == "B" else [0, 1, 2],
                    "actual_priority": 32,
                    "result": "Tamamlandı",
                    "build": 12,
                    "plan": "abc",
                    "video": {"quality": 1},
                    "display": "1080p",
                    "frames": {
                        "source": "PresentMon",
                        "method": "v1",
                        "fps": 300,
                        "low": 150 if side == "A" else 170,
                        "p99": 6,
                    },
                }
            )

    def test_forecast(self):
        p = {"cpu": True}
        for r in self.rows:
            r.update(
                field="cpu", trial=trials.trial_id(p, "cpu", "demo"), scenario="demo"
            )
            if r["side"] == "B":
                r["frames"]["fps"] = 315
        with patch("csmod.trials.time.time", return_value=100):
            self.assertIn("+5.0%", trials.forecast(self.rows, p))
            self.assertNotIn("%", trials.forecast(self.rows[:-1], p))
            self.assertNotIn("%", trials.forecast(self.rows, dict(p, other=True)))
            self.rows[-1]["frames"]["fps"] = 295
            self.assertNotIn("%", trials.forecast(self.rows, p))
        self.assertNotIn("%", trials.forecast(self.rows, p))

    def test_route_delta(self):
        from csmod.reports import route_delta

        r = {"ts": 100, "route": "WARP IST"}
        a = {
            "ts": 110,
            "label": "Normal",
            "route": "Normal",
            "busy": False,
            "rows": [[55, 1, 12], [55, 1, 12]],
        }
        b = dict(
            a,
            ts=135,
            label="Doğrulama",
            route=r["route"],
            rows=[[47, 1, 12], [36, 1, 12]],
        )
        self.assertIn("Viyana 55 → 36 ms", route_delta(r, [b, a]))
        self.assertFalse(route_delta(r, [dict(b, busy=True), a]))
        self.assertFalse(route_delta(r, [dict(b, ts=300), a]))
        self.assertFalse(route_delta(dict(r, network_run="x"), [b, a]))
        self.assertIn(
            "ICMP",
            route_delta(dict(r, network_run="x"), [dict(b, run="x"), dict(a, run="x")]),
        )

    def test_verdict(self):
        self.assertEqual(trials.verdict(self.rows)[0], "B")
        self.assertIsNone(trials.verdict(self.rows[:4])[0])
        self.rows[-1]["frames"]["p99"] = 7
        self.assertIsNone(trials.verdict(self.rows)[0])

    def test_timeline(self):
        from csmod import benchmark

        f = benchmark.frames([4] * 100 + [42] + [4] * 5000)
        self.assertEqual(f["stalls"], 1)
        self.assertLessEqual(len(f["timeline"]), 160)
        self.assertEqual(max(v[2] for v in f["timeline"]), 42)
        self.assertEqual(f["timeline"][-1][0], 20.442)
        self.assertTrue(
            all(i[0] < j[0] for i, j in zip(f["timeline"], f["timeline"][1:]))
        )

    def test_series(self):
        pair = trials.series(self.rows[::-1], "t", "cpu")
        self.assertEqual(len(pair[0]), 6)
        self.assertIn("B daha", trials.summary(*pair))
        self.rows[1]["frames"]["low"] = 100
        self.assertIn("değişken", trials.summary(*trials.series(self.rows, "t", "cpu")))

    def test_filters(self):
        for key, v in [
            ("interrupted", True),
            ("skipped", True),
            ("build", 32),
            ("route", "WARP"),
            ("plan", "new"),
            ("affinity", [0, 1, 2]),
            ("actual_priority", 32768),
        ]:
            rows = self.rows[:]
            rows[1] = {**rows[1], key: v}
            accepted, skipped = trials.series(rows, "t", "cpu")
            self.assertLess(len(accepted), 6)
            self.assertGreater(skipped, 0)

    def test_priority(self):
        for r in self.rows:
            r["actual_priority"] = 32 if r["side"] == "A" else 32768
            r["affinity"] = [0, 1, 2]
        self.assertEqual(len(trials.series(self.rows, "t", "priority")[0]), 6)

    def test_six_sessions(self):
        import sys
        import tempfile
        from pathlib import Path

        from csmod import benchmark, reports
        from csmod import windows as win
        from csmod.profiles import DEFAULT
        from csmod.session import Session

        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        v = folder / "video.txt"
        v.write_bytes(b'"setting.defaultres" "1280"')
        proc = Mock(pid=100)
        proc.create_time.return_value = 100
        proc.name.return_value = "cs2.exe"
        proc.exe.return_value = sys.executable
        proc.nice.return_value = 32
        self.enterContext(patch("csmod.video.locate", return_value=v))
        self.enterContext(patch.object(win, "guard"))
        self.enterContext(patch.object(win, "foreground", return_value=True))
        self.enterContext(patch.object(win, "power", return_value="p"))
        self.enterContext(patch.object(win, "current", return_value="display"))
        self.enterContext(patch.object(win, "warp", return_value=False))
        self.enterContext(patch("os.startfile"))
        self.enterContext(patch("csmod.journal.psutil.Process", return_value=proc))
        self.enterContext(patch("csmod.session.time.sleep"))
        for i, side in enumerate(trials.ORDER):
            allowed = [0, 1, 2]

            def affinity(value=None, allowed=allowed):
                if value is not None:
                    allowed[:] = value
                return allowed.copy()

            proc.cpu_affinity.side_effect = affinity
            p = {
                **DEFAULT,
                "cpu": side == "B",
                "fps": True,
                "duration": 15,
                "delay": 0,
                "grace": 2,
                "priority": "Değiştirme",
            }
            session = Session(p, Mock(), folder)
            session.report.update(
                trial="test", side=side, scenario="map", field="cpu", ts=i
            )

            def read_game(session=session, proc=proc):
                if session.monitor.finished:
                    return None
                if session.monitor.test:
                    session.monitor.test.result(timeout=3)
                return proc

            with (
                patch.object(win, "game", side_effect=read_game),
                patch.object(
                    benchmark, "capture", return_value=benchmark.frames([5] * 3000)
                ),
                patch("csmod.session.time.monotonic", side_effect=[0, 0, 1, 2, 6]),
            ):
                session.run("play")
            self.assertEqual(allowed, [0, 1, 2])
            self.assertFalse(session.j.entries)
        records = reports.load(folder)
        self.assertEqual(len(trials.series(records, "test", "cpu")[0]), 6)
        self.assertIn("6/6", reports.advice(records, records[0]))

    def test_gpu(self):
        counters = {
            "pid_2_engtype_Copy": 93,
            "pid_20_engtype_3D": 100,
            "pid_2_engtype_3D": 54,
        }
        self.assertEqual(usage.gpu_peak(counters, 2), 54)
        self.assertIsNone(usage.gpu_peak(counters, 3))
        with patch.object(usage, "pdh") as pdh:
            pdh.GetFormattedCounterArray.return_value = counters
            proc = Mock(pid=2)
            proc.cpu_percent.return_value = 10
            proc.memory_info.return_value.rss = 1048576
            s = usage.Usage()
            for t, focus in enumerate([True, True, False, True, True]):
                s.tick(proc, 3 * t, focus)
            s.close()
            self.assertEqual(s.result()["gpu_count"], 2)
            self.assertEqual(s.result()["ram"], 1)
            pdh.CloseQuery.assert_called_once()
