import json
import math
import os
import re
import socket
import statistics as stats
import subprocess as sp
import time
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from ipaddress import IPv4Address
from itertools import pairwise
from pathlib import Path

import psutil

from csmod import windows as win
from csmod.network import selection as sel

NODES = [
    "Frankfurt",
    "Viyana",
    "Varşova",
    "Amsterdam",
    "Londra",
    "Paris",
    "Stockholm",
    "Madrid",
]
FALLBACK = [
    "155.133.226.68",
    "146.66.155.66",
    "155.133.230.100",
    "155.133.248.36",
    "162.254.196.66",
    "185.25.182.18",
    "162.254.198.41",
    "155.133.246.34",
]


def targets():
    try:
        with urllib.request.urlopen(
            "https://api.steampowered.com/ISteamApps/GetSDRConfig/v1/?appid=730",
            timeout=4,
        ) as response:
            pops = json.load(response)["pops"]
        ips = [
            pops[k]["relays"][0]["ipv4"]
            for k in ["fra", "vie", "waw", "ams", "lhr", "par", "sto", "mad"]
        ]
        if all(isinstance(ip, str) and IPv4Address(ip).is_global for ip in ips):
            return ips
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        pass
    return FALLBACK


def parse_ping(raw, details=False):
    # Keep missing replies between successful responses, including localized timeouts.
    times = [
        int(m[1])
        if (m := re.search(rb"[=<](\d+)\s*ms\s+TTL=", line, re.IGNORECASE))
        else None
        for line in raw.splitlines()
    ]
    replies = [x for x in times if x is not None]
    deltas = [abs(x - y) for x, y in pairwise(times) if x is not None and y is not None]
    result = [
        stats.median(replies) if len(replies) >= 2 else None,
        round(stats.mean(deltas), 1) if deltas else None,
        len(replies),
    ]
    if not details:
        return result
    median = result[0]
    spikes = sum(t >= median + 20 for t in replies) if median is not None else None
    return result, spikes


def probe(ip):
    try:
        raw = sp.run(
            [
                str(Path(os.environ["SystemRoot"]) / "System32" / "ping.exe"),
                "-4",
                "-n",
                "12",
                "-w",
                "850",
                ip,
            ],
            capture_output=True,
            timeout=22,
            creationflags=sp.CREATE_NO_WINDOW,
            check=False,
        ).stdout
        return parse_ping(raw, True)
    except (OSError, sp.TimeoutExpired):
        return [None, None, 0], None


def adapter(ip):
    # Resolve the outgoing local address without sending a datagram.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect((ip, 27015))
            local = sock.getsockname()[0]
        for name, addresses in psutil.net_if_addrs().items():
            if any(
                a.family == socket.AF_INET and a.address == local for a in addresses
            ):
                return name
    except (OSError, psutil.Error):
        pass
    return None


def counters(name):
    return {
        k: (v.bytes_recv, v.bytes_sent)
        for k, v in psutil.net_io_counters(pernic=True).items()
        if k == name
    }


class Network:
    def __init__(self, folder, p, emit, check):
        self.p, self.emit, self.check = p, emit, check
        self.path = folder / "history.json"
        self.run_id = uuid.uuid4().hex
        self.ips = None
        self.scores = {}
        self.routes = {}
        self.records = self.history(self.path)
        self.prior = list(sel.recent(self.records, time.time()))

    @staticmethod
    def history(path):
        try:
            data = json.loads(path.read_text(encoding="utf8"))
            if not isinstance(data, list):
                return []
            return [
                r
                for r in data
                if isinstance(r, dict)
                and isinstance(r.get("ts"), (int, float))
                and 0 < r["ts"] < 4102444800
                and isinstance(r.get("cap"), int)
                and isinstance(r.get("rows"), list)
                and len(r["rows"]) == 8
                and all(
                    isinstance(row, list)
                    and len(row) == 3
                    and all(
                        v is None
                        or (
                            type(v) in (int, float)
                            and 0 <= v <= 1e7
                            and math.isfinite(v)
                        )
                        for v in row
                    )
                    and type(row[2]) is int
                    and 0 <= row[2] <= 12
                    for row in r["rows"]
                )
                and all(k in r for k in ("route", "busy", "label"))
                and isinstance(r["route"], str)
                and isinstance(r.get("run", ""), str)
            ][:100]
        except (ValueError, OSError):
            return []

    def sample(self, on=None, title="Ölçüm"):
        self.check()
        self.emit("status", title + " · 8 bölge ölçülüyor")
        if self.ips is None:
            self.ips = targets()
        if on is not None and win.warp() != on:
            raise RuntimeError("Bağlantı değişti.")
        key = (
            win.route(on)
            if on is not None
            else ("Belirsiz" if win.CLI.exists() else "Mevcut bağlantı")
        )
        start = time.monotonic()
        name = adapter(self.ips[0])
        before = counters(name)
        with ThreadPoolExecutor(8) as pool:
            samples = list(pool.map(probe, self.ips))
        rows = [s[0] for s in samples]
        spikes = [s[1] for s in samples]
        self.check()
        if on is not None and (win.warp() != on or key != win.route(on)):
            raise RuntimeError("Ölçüm sırasında rota değişti.")
        if name != adapter(self.ips[0]):
            raise RuntimeError("Ölçüm sırasında ağ bağdaştırıcısı değişti.")
        speed = sel.rates(before, counters(name), time.monotonic() - start)
        now = time.time()
        cap = self.p["ping"]
        score = sel.rank(rows, cap, self.p["jitter"], self.p["replies"])
        prior = (
            sel.memory(self.prior, key, cap, now, self.p["jitter"], self.p["replies"])
            if self.p["memory"]
            else []
        )
        self.scores[id(rows)] = sel.adjusted(score, prior)
        self.routes[id(rows)] = key
        record = {
            "ts": now,
            "spikes": spikes,
            "run": self.run_id,
            "adapter": name,
            "speed": speed,
            "route": key,
            "rows": rows,
            "busy": sel.heavy(speed),
            "label": title,
            "cap": cap,
        }
        self.records.insert(0, record)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(self.records[:100], ensure_ascii=False), encoding="utf8"
        )
        tmp.replace(self.path)
        self.emit("rows", record)
        return rows

    def optimize(self, change):
        if not win.CLI.exists() or not re.search(
            r"Mode:\s*Warp\s*$", win.cli("settings"), re.MULTILINE
        ):
            raise RuntimeError(
                "Cloudflare WARP kurulu ve WARP modunda olmalı. Ağ ayarlarından karşılaştırmayı kapatabilirsiniz."
            )
        p = self.p
        attempts = sel.attempt_limit(self.prior, p, time.time())
        if attempts < p["attempts"]:
            self.emit(
                "log",
                "Son 5 karşılaştırmada WARP avantaj sağlamadı · bu oturumda 1 deneme",
            )
        on, rows = sel.choose(
            win.warp(),
            p["ping"],
            self.sample,
            change,
            lambda r, _: self.scores[id(r)],
            attempts,
            p["margin"],
        )
        if win.warp() != on or win.route(on) != self.routes[id(rows)]:
            raise RuntimeError("Bağlantı değişti.")
        self.emit(
            "log",
            f"{win.route(on)} seçildi · {self.scores[id(rows)][0]} bölge sınır içinde",
        )
