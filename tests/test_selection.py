import unittest
from unittest.mock import Mock

from csmod.network import selection as e


def rows(ms, j=1, n=12):
    return [[ms, j, n]] * 8


class Tests(unittest.TestCase):
    def test_keep(self):
        change = Mock()
        for on in [True, False]:
            self.assertEqual(e.choose(on, 50, lambda *_: rows(35), change)[0], on)
        change.assert_not_called()

    def test_bad(self):
        change = Mock()
        self.assertFalse(
            e.choose(False, 50, lambda on, _: rows(30, 14) if on else rows(60), change)[
                0
            ]
        )
        self.assertEqual(change.call_count, 4)

    def test_verify(self):
        samples = iter([rows(60), rows(40), rows(68), rows(42), rows(41)])
        self.assertEqual(
            e.choose(False, 50, lambda *_: next(samples), Mock()), (True, rows(41))
        )

    def test_empty(self):
        with self.assertRaises(RuntimeError):
            e.choose(False, 50, lambda *_: rows(None, None, 0), Mock())

    def test_profile_limits(self):
        history = [{"route": "Normal", "ts": 1, "rows": rows(35, 9, 9)}]
        self.assertEqual(e.memory(history, "Normal", 50, 2, 12, 9), [56])
        self.assertEqual(e.memory(history, "Normal", 50, 2, 8, 9), [])
        self.assertEqual(e.rank(rows(41), 50)[1] - e.rank(rows(40), 50)[1], 1)

    def test_keep_tunnel(self):
        change = Mock()
        self.assertEqual(
            e.choose(True, 50, lambda *_: rows(45), change), (True, rows(45))
        )
        change.assert_not_called()
        samples = iter([rows(55), rows(65), rows(57)])
        self.assertEqual(
            e.choose(True, 50, lambda *_: next(samples), change), (True, rows(57))
        )
        samples = iter([rows(65), rows(42), rows(43)])
        self.assertEqual(
            e.choose(True, 50, lambda *_: next(samples), change), (False, rows(43))
        )

    def test_missing_ping(self):
        from csmod.network.probes import parse_ping
        from csmod.reports import network_stats

        self.assertEqual(network_stats([30, None, 65])["jitter"], None)
        self.assertEqual(
            parse_ping(
                b"time=30ms TTL=50\r\ntimeout\r\ntime=65ms TTL=50\r\ntime=66ms TTL=50"
            ),
            [65, 1, 3],
        )

    def test_counter(self):
        self.assertEqual(
            e.rates({"eth": (5, 5)}, {"eth": (25000005, 3750005)}, 2), (100, 15)
        )
        self.assertEqual(e.rates({"eth": (5, 5)}, {"eth": (1, 2)}, 2), (0, 0))
        self.assertTrue(e.heavy((100, 0)))
        self.assertTrue(e.heavy((0, 15)))
        self.assertFalse(e.heavy(None))

    def test_history(self):
        h = {"route": "WARP IST", "ts": 1000000, "rows": [[44, 1, 12]] * 8}
        a = e.memory(
            [h, dict(h, busy=True), dict(h, ts=1), dict(h, route="Normal"), {}],
            "WARP IST",
            50,
            1000002,
        )
        self.assertEqual(a, [45])
        self.assertEqual(e.adjusted((3, 18), a), (3, 18))
        self.assertEqual(e.adjusted((3, 18), a * 3), (3, 19.25))
        self.assertEqual(e.adjusted(None, a * 3), None)


class TrafficTests(unittest.TestCase):
    def test_kernel_counts(self):
        import ctypes as ct

        from csmod.network.traffic import GUID, PROVIDER, U32, Record, Traffic

        t = Traffic()
        t.sample([123])
        data = (U32 * 2)(123, 100)
        ev = Record(
            provider=GUID.from_buffer_copy(PROVIDER), length=8, data=ct.addressof(data)
        )
        for event in (10, 11, 26, 27, 42, 43, 58, 59, 12, 20):
            ev.id = event
            t.event(ct.pointer(ev))
        self.assertEqual(t.counts[123], [400, 400])
        ev.id = 10
        ev.length = 4
        t.event(ct.pointer(ev))
        self.assertEqual(t.counts[123], [400, 400])

    def test_aggregation_pid_reuse(self):
        from csmod.apps import combine_rates, format_rate

        before = {1: ("browser.exe", 1), 2: ("browser.exe", 2), 3: ("old.exe", 5)}
        after = {**before, 3: ("new.exe", 6)}
        self.assertEqual(
            combine_rates({1: (15, 20), 2: (45, 70), 3: (100, 100)}, before, after),
            {"browser.exe": [60, 90]},
        )
        self.assertEqual(format_rate(None), "—")
        self.assertEqual(format_rate(0), "0 B/s")
        self.assertEqual(format_rate(1250000), "1.2 MB/s")

    def test_spike(self):
        from csmod.network.probes import parse_ping

        row, spikes = parse_ping(
            b"time=30ms TTL=50\ntime=50ms TTL=50\ntime=30ms TTL=50", True
        )
        self.assertEqual(row, [30, 20, 3])
        self.assertEqual(spikes, 1)
        self.assertIsNone(parse_ping(b"timeout", True)[1])

    def test_region_requires_independent_measurements(self):
        base = {
            "route": "Normal",
            "ts": 999990,
            "rows": rows(40),
            "busy": False,
            "run": "1",
        }
        history = [
            base,
            base,
            dict(base, run="2"),
            dict(base, run="3", busy=True),
            dict(base, run="4", ts=1),
        ]
        summary = e.regional(history, 0, 1000000)[0]
        self.assertEqual(summary["total"], 2)
        self.assertFalse(summary["eligible"])
        history.append(dict(base, run="5"))
        self.assertTrue(e.regional(history, 0, 1000000)[0]["eligible"])
        history.extend(dict(base, run=str(i), rows=rows(None, None, 0)) for i in (7, 8))
        self.assertFalse(e.regional(history, 0, 1000000)[0]["eligible"])

    def test_attempts(self):
        from csmod.profiles import DEFAULT

        history = [
            {
                "route": route,
                "ts": 999990,
                "rows": rows(ms),
                "busy": False,
                "run": str(i),
            }
            for i in range(5)
            for route, ms in (("Normal", 60), ("WARP IST", 61))
        ]
        self.assertEqual(e.attempt_limit(history, DEFAULT, 1000000), 1)
        self.assertEqual(
            e.attempt_limit(history, dict(DEFAULT, memory=False), 1000000), 2
        )
        history[-1]["rows"] = rows(40)
        self.assertEqual(e.attempt_limit(history, DEFAULT, 1000000), 2)
