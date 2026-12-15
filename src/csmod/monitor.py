import os
import re
import subprocess as sp
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psutil

from csmod import benchmark, reports, usage, video
from csmod import windows as win
from csmod.network.probes import NODES, targets


def ping(ip):
    result = sp.run(
        [
            str(Path(os.environ["SystemRoot"]) / "System32" / "ping.exe"),
            "-4",
            "-n",
            "1",
            "-w",
            "950",
            ip,
        ],
        capture_output=True,
        creationflags=sp.CREATE_NO_WINDOW,
        timeout=4,
        check=False,
    )
    m = re.search(rb"[=<](\d+)\s*ms\s+TTL=", result.stdout, re.IGNORECASE)
    return int(m[1]) if m else None


def endpoint(index, ips):
    ips = ips or targets()
    return ips, ping(ips[index])


class Monitor:
    def __init__(self, session):
        self.session = session
        self.p = session.p
        self.r = session.report
        self.log = session.log
        self.pool = ThreadPoolExecutor(2)
        self.started = None
        self.last = None
        self.next = 0
        self.samples = []
        self.test = None
        self.net = None
        self.finished = False
        self.ips = session.net.ips
        self.usage = usage.Usage() if self.p["hardware"] else None

    def tick(self, proc, now):
        if self.started is None:
            self.started = now
            self.pid = proc.pid
            if "trial" in self.r:
                try:
                    self.r["actual_priority"] = int(proc.nice())
                    self.r["build"] = Path(proc.exe()).stat().st_mtime_ns
                    self.r["plan"] = win.power()
                except (OSError, RuntimeError, psutil.Error, sp.SubprocessError):
                    self.log(
                        "Deney koşulları okunamadı. Bu koşu karşılaştırmaya alınmayacak."
                    )
            try:
                self.r["video"] = video.parse(video.locate().read_bytes())
            except (OSError, ValueError):
                pass
            try:
                self.r["display"] = (
                    win.current(self.p["display_id"])
                    if self.p["display_id"]
                    else win.current()
                )
            except (OSError, RuntimeError, win.api.error):
                pass
            try:
                affinity = proc.cpu_affinity()
                if isinstance(affinity, list):
                    self.r["affinity"] = affinity
            except (AttributeError, psutil.Error):
                pass
            self.r["conditions"] = {
                k: self.p[k]
                for k in (
                    "priority",
                    "fast_cores",
                    "unpark",
                    "usb_awake",
                    "nv_max",
                    "watch_apps",
                    "close_apps",
                    "hardware",
                    "excluded",
                    "duration",
                    "delay",
                    "background",
                    "pause",
                    "power",
                    "services",
                    "track",
                    "interval",
                    "region",
                    "warp",
                    "screen",
                    "display_id",
                    "focus_mode",
                    "follow_color",
                    "color",
                    "game",
                    "focus",
                )
            }
            from csmod.journal import path_id

            self.r["conditions"]["custom"] = sorted(
                path_id(x) for x in self.p["custom"]
            )
            self.r["conditions"]["launch"] = self.r["action"]
            if self.session.launch_time is not None:
                self.r["launch"] = round(max(0, now - self.session.launch_time), 1)
            self.r["result"] = "Oyun açık"
            self.session.checkpoint()
        if proc.pid != self.pid:
            self.r["interrupted"] = True
        self.last = now
        if self.usage and self.pid == proc.pid:
            self.usage.tick(proc, now, win.foreground(proc.pid))
        if self.p["track"]:
            if self.net and self.net.done():
                try:
                    self.ips, ms = self.net.result()
                    self.samples.append(ms)
                except (OSError, sp.SubprocessError, ValueError):
                    self.samples.append(None)
                self.net = None
            if not self.net and now >= self.next:
                self.next = now + self.p["interval"]
                self.net = self.pool.submit(
                    endpoint, NODES.index(self.p["region"]), self.ips
                )
        if (
            self.p["fps"]
            and not self.finished
            and now - self.started >= self.p["delay"]
        ):
            if self.test is not None and self.test.done():
                self.collect()
                return
            focused = win.foreground(proc.pid)
            if self.test is None and focused:
                self.log("FPS ölçümü başladı")
                self.test = self.pool.submit(
                    benchmark.capture, self.session.folder, proc.pid, self.p["duration"]
                )
            elif self.test is not None and not focused:
                self.r["interrupted"] = True

    def collect(self):
        self.finished = True
        try:
            frames = self.test.result()
            self.r["frames"] = frames
            if frames["seconds"] < 0.9 * self.p["duration"]:
                self.r["interrupted"] = True
            self.log(f"Ölçüm · {frames['fps']} FPS, %1 düşük {frames['low']} FPS")
        except Exception as exc:  # noqa: BLE001 - optional telemetry must not interrupt a running game
            self.log("FPS ölçümü yapılamadı · " + str(exc))
        self.session.checkpoint()

    def close(self):
        if self.usage:
            self.usage.close()
            self.r["usage"] = self.usage.result()
        if self.started is not None:
            self.r["elapsed"] = int(self.last - self.started)
            if self.p["track"]:
                if self.net and self.net.done():
                    try:
                        self.samples.append(self.net.result()[1])
                    except (OSError, sp.SubprocessError, ValueError):
                        self.samples.append(None)
                self.r["region"] = self.p["region"]
                self.r["net"] = reports.network_stats(self.samples)
            if self.test and not self.finished and self.test.done():
                self.collect()
            elif self.p["fps"] and not self.finished:
                self.log("FPS ölçümü tamamlanmadan oturum sonlandı.")
        self.pool.shutdown(wait=False, cancel_futures=True)
