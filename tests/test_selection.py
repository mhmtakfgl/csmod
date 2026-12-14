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
