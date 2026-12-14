"""Bounded, opt-in HTTPS traffic with concurrent Steam relay pings."""

import os
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException, HTTPSConnection

from csmod import windows as win
from csmod.monitor import ping
from csmod.network.probes import NODES, adapter, targets

MIB = 1024**2
LIMITS = (16, 64, 256)


def traffic(upload, limit, stop, active):
    conn = HTTPSConnection("speed.cloudflare.com", timeout=3)
    sent = 0
    block = os.urandom(65536) if upload else None
    try:
        while sent < limit * MIB and not stop.is_set():
            size = min(4 * MIB, limit * MIB - sent)
            if upload:
                conn.putrequest("POST", "/__up")
                conn.putheader("Content-Type", "application/octet-stream")
                conn.putheader("Content-Length", str(size))
                conn.endheaders()
                for _ in range(size // len(block)):
                    if stop.is_set():
                        return
                    conn.send(block)
                    active.set()
                    sent += len(block)
            else:
                conn.request("GET", f"/__down?bytes={size}")
            with conn.getresponse() as response:
                if response.status != 200:
                    raise RuntimeError(f"Cloudflare HTTP {response.status}")
                if upload:
                    response.read(4096)
                else:
                    remaining = size
                    while remaining and not stop.is_set():
                        chunk = response.read1(min(65536, remaining))
                        if not chunk:
                            raise RuntimeError("İndirme yarıda kesildi.")
                        active.set()
                        remaining -= len(chunk)
                        sent += len(chunk)
    except (OSError, HTTPException) as exc:
        if not stop.is_set():
            raise RuntimeError(f"Yük testi bağlantı hatası · {exc}") from exc
    finally:
        conn.close()


def phase(ip, direction, limit, check):
    samples = []
    stop, active = threading.Event(), threading.Event()
    with ThreadPoolExecutor(1) as pool:
        task = None
        try:
            if direction is not None:
                task = pool.submit(traffic, direction, limit, stop, active)
                deadline = time.monotonic() + 7
                while not active.wait(0.1):
                    check()
                    if task.done():
                        task.result()
                        raise RuntimeError("Test trafiği başlamadı.")
                    if time.monotonic() >= deadline:
                        raise RuntimeError("Yük testi zaman aşımına uğradı.")
            deadline = time.monotonic() + 6
            while time.monotonic() < deadline:
                check()
                if task and task.done():
                    break
                value = ping(ip)
                if task and task.done():
                    break
                samples.append(value)
                time.sleep(0.2)
        finally:
            stop.set()
        if task:
            task.result()
    check()
    return samples


def median(samples):
    valid = [x for x in samples if x is not None]
    if len(valid) >= 5 and len(valid) >= 0.7 * len(samples):
        return statistics.median(valid)
    return None


def run(session, region, limit):
    if limit not in LIMITS:
        raise ValueError("Geçersiz trafik sınırı.")
    session.check()
    win.guard()
    ip = targets()[NODES.index(region)]
    name = adapter(ip)

    def check():
        session.check()
        win.guard()

    lines = [time.strftime("%d.%m %H:%M") + f"   ·   {region}   ·   {name or 'Ağ'}"]
    for direction, label in [
        (None, "Başlangıç"),
        (False, "İndirme"),
        (True, "Yükleme"),
    ]:
        check()
        if direction is not None:
            time.sleep(1)
            check()
        session.emit("status", f"{region} · {label} ölçülüyor")
        samples = phase(ip, direction, limit, check)
        if adapter(ip) != name:
            raise RuntimeError("Bağdaştırıcı değişti. Testi tekrar başlatın.")
        ms = median(samples)
        count = sum(x is not None for x in samples)
        if direction is None:
            if ms is None:
                raise RuntimeError("Yeterli ping yanıtı yok. Başka bir bölge seçin.")
            base = ms
        result = "Yetersiz örnek" if ms is None else f"{ms:g} ms"
        if direction is not None and ms is not None:
            result += f"   ({ms - base:+g} ms)"
        lines.append(f"{label}   ·   {result}   ·   {count}/{len(samples)} yanıt")
    return "\n".join(lines)
