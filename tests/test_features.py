import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from csmod import benchmark, reports, sharing, updates
from csmod import windows as win
from csmod.profiles import DEFAULT, MEASURE, upgrade
from csmod.session import Session


class Features(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder = Path(d.name)

    def test_metrics(self):
        csv = (
            "Application,ProcessID,SwapChainAddress,MsBetweenPresents\n"
            + "cs2.exe,42,0x1,5\n" * 99
            + "cs2.exe,42,0x1,10\n"
            + "other.exe,11,a,22\n" * 250
        )
        m = benchmark.parse(csv)
        self.assertEqual(m["frames"], 100)
        self.assertEqual(m["low"], 100)
        self.assertEqual(m["p99"], 5)
        self.assertEqual(m["fps"], 198.02)
        with self.assertRaises(ValueError):
            benchmark.frames([1] * 99)
        with self.assertRaises(ValueError):
            benchmark.verify(b"invalid")

    def test_live_presentmon_header(self):
        text = "\ufeffApplication,ProcessID,SwapChainAddress,Runtime,SyncInterval,PresentFlags,Dropped,TimeInSeconds,msInPresentAPI,msBetweenPresents,AllowsTearing,PresentMode,msUntilRenderComplete,msUntilDisplayed,msBetweenDisplayChange,msFlipDelay,QPCTime\n"
        text += (
            "cs2.exe,42,0x1,DXGI,0,0,0,0.01,0.0967,4.2848,1,Independent Flip,4,4,4,0,123\n"
            * 100
        )
        stats = benchmark.parse(text)
        self.assertEqual(stats["fps"], round(1000 / 4.2848, 2))
        self.assertEqual(stats["method"], "slowest-1pct-v1:MsBetweenPresents")
        self.assertEqual(benchmark.parse(text.lower()), stats)
        self.assertEqual(
            benchmark.parse(text.replace("msBetweenPresents", "MsBetweenPresents")),
            stats,
        )

    def test_vprof(self):
        self.assertEqual(
            benchmark.parse("[VProf] FPS: Avg=359.8, P1=152.0")["fps"], 359.8
        )
        self.assertEqual(benchmark.parse("FPS: Avg=400,1, P1=149,5")["low"], 149.5)
        with self.assertRaises(ValueError):
            benchmark.parse("FPS: not present")

    def test_network(self):
        n = reports.network_stats([20, None, 20, 40])
        self.assertEqual(
            n,
            {
                "received": 3,
                "attempts": 4,
                "median": 20,
                "spikes": 1,
                "jitter": 20,
                "peak": 40,
            },
        )
        self.assertEqual(reports.network_stats([None])["received"], 0)

    def test_advice(self):
        rows = []
        for i in range(6):
            r = reports.new("Test", "CSMod")
            r.update(
                scenario="test",
                video={"x": 1},
                result="Tamamlandı",
                affinity=[1, 2] if i < 3 else [0, 1, 2],
                frames={
                    "fps": 300,
                    "low": 170 if i < 3 else 140,
                    "p99": 6,
                    "source": "PresentMon",
                },
            )
            rows.append(r)
        self.assertIn("kapalı daha", reports.advice(rows, rows[0]))
        for item, low in zip(rows[:3], (80, 160, 220), strict=True):
            item["frames"]["low"] = low
        self.assertIn("dalgalanma", reports.advice(rows, rows[0]))
        for item in rows[:3]:
            item["frames"]["low"] = 170
        rows[3]["interrupted"] = True
        self.assertNotIn("kapalı daha", reports.advice(rows, rows[0]))
        self.assertIn("P99", reports.comparison(rows[0], rows[1]))
        rows[1]["frames"]["source"] = "VProf"
        self.assertIn("farklı yöntemler", reports.comparison(rows[0], rows[1]))

    def test_profile_exchange(self):
        path = self.folder / "transfer.json"
        p = {
            **DEFAULT,
            "fps": True,
            "auto": True,
            "warp": True,
            "color": True,
            "screen": True,
        }
        sharing.export_profile(path, "Profil", p)
        name, p, notes = sharing.import_profile(path, DEFAULT, [], False, False, False)
        self.assertEqual(name, "Profil")
        self.assertEqual(len(notes), 5)
        self.assertFalse(any(p[k] for k in ("screen", "warp", "color", "fps", "auto")))
        path.write_text("{}")
        with self.assertRaises(ValueError):
            sharing.import_profile(path, DEFAULT, [], False, False, False)

    def test_migration(self):
        old = {k: v for k, v in DEFAULT.items() if k not in MEASURE}
        self.assertEqual(upgrade({"items": {"old": old}})["items"]["old"], DEFAULT)

    def test_updates(self):
        self.assertEqual(updates.repository("team/project.git"), "team/project")
        self.assertGreater(updates.version("v1.10.0"), updates.version("1.9"))
        with self.assertRaises(ValueError):
            updates.repository("invalid")

    def test_follow_and_persist(self):
        proc = Mock(pid=101)
        proc.cpu_affinity.return_value = [1, 2]
        proc.create_time.return_value = 1
        cfg = {**DEFAULT, "priority": "Değiştirme", "grace": 2}
        with (
            patch.object(win, "game", side_effect=[proc, None]),
            patch.object(win, "warp", return_value=False),
            patch("csmod.session.time.sleep"),
            patch("csmod.session.time.monotonic", side_effect=[0, 1, 5]),
            patch("csmod.video.locate", side_effect=FileNotFoundError),
        ):
            Session(cfg, Mock(), self.folder, "Örnek").run("attach")
        data = reports.load(self.folder)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["result"], "Tamamlandı")
        self.assertIn("Örnek", reports.render(data[0]))
        self.assertEqual(data[0]["affinity"], [1, 2])
        self.assertEqual(data[0]["restore"], "Tamamlandı")
