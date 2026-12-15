"""Frame statistics from PresentMon CSV or CS2 VProf console output."""

import csv
import hashlib
import io
import math
import re
import statistics
import subprocess as sp
import urllib.request
import uuid
from collections import defaultdict
from pathlib import Path

from csmod.video import atomic

EXE = "PresentMon-2.6.1-x64.exe"
URL = "https://github.com/GameTechDev/PresentMon/releases/download/v2.6.1/" + EXE
SHA = "809c339627136cb618b1c702a330045614d90bed42a9a4c74f0d817d8142845a"


def verify(data):
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError("PresentMon dosyası doğrulanamadı.")


def install(folder):
    with urllib.request.urlopen(URL, timeout=20) as response:
        data = response.read(32 * 1024 * 1024)
    verify(data)
    atomic(folder / EXE, data)


def frames(values):
    ordered = [v for v in values if math.isfinite(v) and 0.001 <= v <= 3600000]
    a = sorted(ordered)
    if len(a) < 100:
        raise ValueError("En az 100 geçerli kare gerekli.")
    elapsed = 0
    count = min(160, max(2, len(a) // 10))
    duration = sum(ordered)
    buckets = [[] for _ in range(count)]
    for ms in ordered:
        buckets[min(count - 1, int(elapsed * count / duration))].append(ms)
        elapsed += ms
    timeline = [
        [
            round(duration * (i + 1) / count / 1000, 3),
            round(statistics.median(b), 3),
            round(max(b), 3),
        ]
        for i, b in enumerate(buckets)
        if b
    ]
    baseline = statistics.median(a)
    return {
        "timeline": timeline,
        "stalls": sum(ms > 2 * baseline for ms in ordered),
        "source": "PresentMon",
        "method": "slowest-1pct-v1",
        "frames": len(a),
        "seconds": round(sum(a) / 1000, 2),
        "fps": round(1000 / statistics.mean(a), 2),
        "low": round(1000 / statistics.mean(a[-math.ceil(len(a) * 0.01) :]), 2),
        "p99": round(a[math.ceil(0.99 * len(a)) - 1], 3),
    }


def parse(text):
    match = re.findall(
        r"FPS:\s*Avg\s*=\s*([\d.,]+)\s*[,;]\s*P1\s*=\s*([\d.,]+)", text, re.IGNORECASE
    )
    if match:
        fps, low = (float(x.strip(".,").replace(",", ".")) for x in match[-1])
        if not (0 < fps < 10000 and 0 < low < 10000):
            raise ValueError("Geçersiz FPS değeri.")
        return {"source": "VProf", "fps": fps, "low": low}
    lines = iter(io.StringIO(text.lstrip("\ufeff")))
    columns = {
        k.casefold(): k
        for k in (
            "Application",
            "ProcessID",
            "SwapChainAddress",
            "MsBetweenPresents",
            "FrameTime",
        )
    }
    for line in lines:
        sep = ";" if ";" in line else ","
        names = [name.strip() for name in next(csv.reader([line], delimiter=sep))]
        fields = [columns.get(name.casefold(), name) for name in names]
        if "MsBetweenPresents" in fields or "FrameTime" in fields:
            break
    else:
        raise ValueError(
            "PresentMon CSV veya CS2 'FPS: Avg=…, P1=…' satırı bulunamadı."
        )
    reader = csv.DictReader(lines, fieldnames=fields, delimiter=sep)
    column = "MsBetweenPresents" if "MsBetweenPresents" in fields else "FrameTime"
    streams = defaultdict(list)
    for row in reader:
        if (row.get("Application") or "cs2.exe").lower() not in (
            "cs2.exe",
            "<unknown>",
            "unknown",
        ):
            continue
        try:
            value = float((row.get(column) or "").replace(",", "."))
        except ValueError:
            continue
        streams[row.get("ProcessID"), row.get("SwapChainAddress")].append(value)
    result = frames(max(streams.values(), key=len, default=[]))
    result["method"] += ":" + column
    return result


def capture(folder: Path, pid, seconds, *, check_only=False):
    exe = folder / EXE
    if not exe.is_file():
        raise RuntimeError("Önce Oturum bölümünden PresentMon’u indir.")
    verify(exe.read_bytes())
    name = "CSMod-" + uuid.uuid4().hex
    command = [
        str(exe),
        "--process_id",
        str(pid),
        "--session_name",
        name,
        "--timed",
        str(seconds),
        "--terminate_after_timed",
        "--terminate_on_proc_exit",
        "--output_stdout",
        "--no_console_stats",
        "--v1_metrics",
        "--no_track_input",
        "--no_track_gpu",
    ]
    result = sp.run(
        command,
        capture_output=True,
        timeout=seconds + 15,
        creationflags=sp.CREATE_NO_WINDOW,
        check=False,
    )
    if result.returncode == 6 or b"access denied" in result.stderr.lower():
        raise RuntimeError(
            "FPS ölçümü için Performance Log Users üyeliği veya yönetici yetkisi gerekiyor."
        )
    if result.returncode:
        raise RuntimeError(f"PresentMon hata kodu {result.returncode}")
    if check_only:
        return None
    return parse(result.stdout.decode(errors="replace"))
