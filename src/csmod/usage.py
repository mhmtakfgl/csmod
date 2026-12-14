"""Low-frequency foreground observations using Windows performance counters."""

import math
import statistics

import psutil
import win32pdh as pdh


def gpu_peak(values, pid):
    return max(
        (
            min(v, 100.0)
            for key, v in values.items()
            if key.startswith(f"pid_{pid}_")
            and key.endswith("_engtype_3D")
            and math.isfinite(v)
            and v >= 0
        ),
        default=None,
    )


class Usage:
    def __init__(self):
        self.query = None
        self.samples = []
        self.gpu = []
        self.next = 0
        self.ready = False
        try:
            self.query = pdh.OpenQuery()
            self.counter = pdh.AddEnglishCounter(
                self.query, r"\GPU Engine(*)\Utilization Percentage"
            )
        except pdh.error:
            self.close()

    def close(self):
        if self.query is not None:
            try:
                pdh.CloseQuery(self.query)
            except pdh.error:
                pass
            self.query = None

    def tick(self, proc, now, focused):
        if not focused:
            self.ready = False
            return
        if self.ready and now < self.next:
            return
        self.next = now + 2
        cpu = proc.cpu_percent() / (psutil.cpu_count() or 1)
        ram = proc.memory_info().rss / 1048576
        busiest = max(psutil.cpu_percent(percpu=True), default=0)
        if self.ready:
            self.samples.append((cpu, ram, busiest))
        if self.query is not None:
            try:
                pdh.CollectQueryData(self.query)
                if self.ready:
                    values = pdh.GetFormattedCounterArray(
                        self.counter, pdh.PDH_FMT_DOUBLE
                    )
                    gpu = gpu_peak(values, proc.pid)
                    if gpu is not None:
                        self.gpu.append(gpu)
            except pdh.error:
                self.close()
        self.ready = True

    def result(self):
        data = {"count": len(self.samples), "gpu_count": len(self.gpu)}
        if self.samples:
            cpu, ram, busy = zip(*self.samples, strict=True)
            data.update(
                cpu=round(statistics.median(cpu), 1),
                ram=round(max(ram)),
                busy=round(statistics.median(busy), 1),
            )
        if self.gpu:
            data["gpu"] = round(statistics.median(self.gpu), 1)
        return data


def describe(data):
    if not data["count"]:
        return ["Donanım ölçümü için yeterli odak süresi yok."]
    lines = [
        f"CS2 · {data['count']} örnek · Ortanca CPU %{data['cpu']} · En yüksek RAM {data['ram']} MiB",
        f"Sistemin en yoğun mantıksal işlemcisi · Ortanca %{data['busy']}",
    ]
    if "gpu" in data:
        lines.append(
            f"CS2 · En yoğun 3D motoru · Ortanca %{data['gpu']} · {data['gpu_count']} örnek"
        )
    else:
        lines.append("CS2 için 3D sayacı okunamadı.")
    if data["gpu_count"] >= 10 and data["gpu_count"] >= 0.8 * data["count"]:
        if data["gpu"] >= 95:
            lines.append(
                "GPU yükü yüksek. Aynı sahnede daha düşük çözünürlükle FPS değişimini karşılaştırın."
            )
        elif data["busy"] >= 95 and data["gpu"] < 85:
            lines.append(
                "Bir işlemci yoğun çalışıyor. Arka plan yükünü ve FPS sınırını kontrol edin."
            )
    return lines
