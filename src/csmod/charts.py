"""Compact desktop telemetry and frame-time plots."""

import math
from collections import deque

import psutil
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QToolTip, QWidget


def curve(painter, values, box, maximum, color, shade=False):
    if len(values) < 2:
        return
    path = QPainterPath()
    for i, v in enumerate(values):
        pt = QPointF(
            box.left() + box.width() * i / (len(values) - 1),
            box.bottom() - box.height() * min(v / maximum, 1),
        )
        if i:
            path.lineTo(pt)
        else:
            path.moveTo(pt)
    painter.setPen(QPen(QColor(color), 1.6))
    painter.drawPath(path)
    if shade:
        path.lineTo(box.bottomRight())
        path.lineTo(box.bottomLeft())
        path.closeSubpath()
        tint = QColor(color)
        tint.setAlpha(26)
        painter.fillPath(path, tint)


class LiveStrip(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(251, 32)
        self.cpu = deque(maxlen=30)
        self.ram = deque(maxlen=30)
        self.setAccessibleName("Windows canlı işlemci ve bellek kullanımı")
        psutil.cpu_percent()
        self.sample()

    def sample(self):
        self.cpu.append(psutil.cpu_percent())
        ram = psutil.virtual_memory()
        self.ram.append(ram.percent)
        self.setToolTip(
            f"Sistem geneli · CPU %{self.cpu[-1]:g} · Kullanılabilir bellek {ram.available / 2**30:.1f} GiB"
        )
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(QFont("Segoe UI", 9, QFont.DemiBold))
        for x, name, values, color in [
            (0, "CPU", self.cpu, "#b7a0ff"),
            (128, "RAM", self.ram, "#62dbbb"),
        ]:
            p.setPen(QColor("#b6bfd3"))
            p.drawText(x, 20, f"{name}  %{values[-1]:.0f}")
            rect = QRectF(x + 72, 4, 43, 22)
            p.setPen(QColor("#364053"))
            p.drawLine(rect.bottomLeft(), rect.bottomRight())
            curve(p, values, rect, 100, color, True)
        p.end()


class FramePlot(QWidget):
    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setFixedHeight(152)
        self.setAccessibleName("Kare süreleri, milisaniye")
        self.series = []
        self.hide()

    def compare(self, a, b):
        self.series = []
        for key, r, color in (("A", a, "#baa2ff"), ("B", b, "#55dabb")):
            if key == "B" and a is b:
                continue
            f = r.get("frames", {})
            points = f.get("timeline")
            if not isinstance(points, list) or not 2 <= len(points) <= 200:
                continue
            if not all(
                isinstance(row, list)
                and len(row) == 3
                and all(
                    type(x) in (float, int) and math.isfinite(x) and x >= 0 for x in row
                )
                for row in points
            ):
                continue
            self.series.append((key, points, color))
        self.setVisible(bool(self.series))
        self.update()

    def paintEvent(self, event):
        if not self.series:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#10131c"))
        p.setFont(QFont("Segoe UI", 9))
        area = QRectF(62, 34, self.width() - 80, 94)
        ymax = max(
            1, math.ceil(max(v[2] for _, points, _ in self.series for v in points))
        )
        for n in range(3):
            y = area.bottom() - area.height() * n / 2
            p.setPen(QColor("#283141"))
            p.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
            p.setPen(QColor("#a6afc5"))
            p.drawText(8, int(y + 4), f"{ymax * n / 2:g} ms")
        p.drawText(12, 19, "Kare süresi    /    Medyan ve tepe")
        p.drawText(62, 145, "Başlangıç")
        p.drawText(self.width() - 66, 145, "Bitiş")
        for i, (key, points, color) in enumerate(self.series):
            p.setPen(QColor(color))
            p.drawText(
                self.width() - 230 + i * 112, 19, f"{key}   {points[-1][0]:g} sn"
            )
            peak = QColor(color)
            peak.setAlpha(95)
            curve(p, [v[2] for v in points], area, ymax, peak)
            curve(p, [v[1] for v in points], area, ymax, color, True)
        p.end()

    def mouseMoveEvent(self, event):
        pos = max(0, min(1, (event.position().x() - 62) / max(1, self.width() - 80)))
        lines = []
        for key, points, _ in self.series:
            t, med, high = points[round(pos * (len(points) - 1))]
            lines.append(
                f"{key}  ·  {t:g} sn sonu  ·  medyan {med:g} ms  ·  tepe {high:g} ms"
            )
        QToolTip.showText(event.globalPosition().toPoint(), "\n".join(lines), self)
