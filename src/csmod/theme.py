from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

MINT = "#bca8ff"
DIM = "#a9afc1"
PATHS = {
    "home": "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    "net": "M2 8Q12 0 22 8M5 12Q12 6 19 12M8 16Q12 12 16 16M11 20h2",
    "cpu": "M5 5h14v14H5z M9 9h6v6H9z M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3M19 9h3m-3 6h3",
    "screen": "M2 4h20v13H2zM12 17v4m-5 0h10",
    "settings": "M3 6h6m4 0h8M3 12h12m4 0h2M3 18h3m4 0h11 M9 4h4v4H9zM15 10h4v4h-4zM6 16h4v4H6z",
    "graphics": "M3 4h18v16H3zM3 16l6-6 5 5 3-3 4 4M15 8h1",
    "log": "M4 5v5h5M4 10a8.5 8.5 0 1 1 .8 6M12 7v6l3 2",
    "play": "M6 3L20 12 6 21Z",
    "save": "M4 3h12l4 4v14H4zM8 3v6h8V3M8 21v-7h8v7",
    "pulse": "M1 12h5l4-9 5 18 3-9h5",
    "arrow": "M5 12h14m-6-6 6 6-6 6",
}


def icon(key, color=MINT):
    if key == "logo":
        return QIcon(str(Path(__file__).parent / "assets" / "csmod.ico"))
    fill = color if key == "play" else "none"
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[key]}" stroke="{color}" fill="{fill}" stroke-width="{0 if fill != "none" else 1.7}" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pix = QPixmap(96, 96)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    return QIcon(pix)


STYLE = """
QWidget { background: #111218; color:#eaf1fb; font: 14px 'Segoe UI'; }
QFrame#side {background:#0c0d13;border-right:1px solid #272f39}
QFrame#panel {background:transparent;border:0;border-top:1px solid #313944}
QLabel,QCheckBox {background:transparent;border:0}
QCheckBox {spacing:8px}
QCheckBox::indicator {width:16px;height:16px}
QCheckBox::indicator:unchecked {border:1px solid #8995af;background:#1c2231;border-radius:3px}
QCheckBox::indicator:unchecked:hover {border-color:#c3abff;background:#312547}
QListWidget#running {border:1px solid #323d4c;background:#14161e;outline:none}
QListWidget#running::item {padding:5px 9px;border-left:3px solid transparent}
QListWidget#running::item:hover {background:#202333}
QListWidget#running::item:selected {background:#302749;border-left:3px solid #bca8ff;color:white}
QPushButton,QComboBox,QSpinBox,QLineEdit {background:#1d1f29; border:1px solid #323d4c; border-radius:3px; padding:5px 12px; font-weight:600; min-height:20px}
QPushButton:hover,QComboBox:hover,QSpinBox:hover {background:#2b2d3b;border-color:#53657b}
QPushButton:disabled,QComboBox:disabled,QSpinBox:disabled {color:#74869b;background:#191f27}
QPushButton#primary:enabled {background:#bca8ff;color:#1b1033;border:0;padding:8px 19px;font-weight:700}
QPushButton#primary:hover {background:#d2c4ff}
QPushButton#nav {background:transparent;border:0;text-align:left;color:#aebdd0;padding:9px 12px;border-radius:0;border-left:2px solid transparent}
QPushButton#nav:hover {background:#1b222b}
QPushButton#nav:checked {background:#251f3c;border-left:2px solid #bca8ff;color:#d6c8ff}
QPushButton#section {background:transparent;border:0;border-radius:0;border-bottom:2px solid transparent;color:#b0b5c7;padding:8px 15px}
QPushButton#section:checked {color:#ded5ff;border-bottom:2px solid #a98aff;background:#211d30}
QPushButton#section:hover {color:#fff;background:#241f34}
QPushButton:focus,QComboBox:focus {border-color:#bda7ff}
QPushButton#flat {background:transparent;color:#b8afe3;border:0;padding:5px}
QPushButton#flat:hover {color:#bca8ff}
QComboBox QAbstractItemView,QMenu {background:#19202a;selection-background-color:#483870;padding:5px}
QMenu::item {padding:8px 24px}
QMenu::item:selected {background:#483870}
QFrame#rule {background:#252d37;border:none}
QProgressBar {background:#27313d;border-radius:2px;border:none}
QProgressBar::chunk {background:#bca8ff;border-radius:2px}
QSpinBox {min-height:32px;max-height:32px;padding: 0px 31px;background:#171923;border:1px solid #333e4b;selection-background-color:#255649}
QSpinBox:focus {border:1px solid #bca8ff}
QPushButton#step {min-height:26px;max-height:26px;border:0;background:#242e3a;border-radius:2px;font-size:18px;padding:0;color:#c7e6fa}
QPushButton#step:hover {background:#3e325a;color:#bca8ff}
QComboBox {padding-right:28px}
QComboBox::drop-down {width:24px;border:0}
QToolTip { font:13px "Segoe UI";background:#272439;color:white;border:0;padding:5px}
QScrollArea {border:0;background:transparent}
QScrollBar:vertical{background:transparent;width:7px}
QScrollBar::handle:vertical{background:#32455d;min-height:28px;border-radius:3px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:none}
QPlainTextEdit{background:#0e1218;border:1px solid #25364c;border-radius:2px;padding:12px;font:13px Consolas}
"""


def label(text="", size=14, color="#eaf1fb", weight=400):
    w = QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setStyleSheet(f"color:{color};font-size:{size}px;font-weight:{weight};")
    return w


def button(text, fn, kind="", symbol=None):
    w = QPushButton(text)
    w.setObjectName(kind)
    if symbol:
        w.setIcon(icon(symbol, "#1b1033" if kind == "primary" else DIM))
        w.setIconSize(QSize(19, 19))
        w.setText("  " + text)
    w.clicked.connect(lambda: fn())
    w.setCursor(Qt.PointingHandCursor)
    return w


def layout(parent=None, vertical=False, pad=0, gap=10):
    box = (QVBoxLayout if vertical else QHBoxLayout)(parent)
    box.setContentsMargins(pad, pad, pad, pad)
    box.setSpacing(gap)
    return box


def panel(parent, vertical=True, pad=20, gap=10):
    w = QFrame()
    w.setObjectName("panel")
    parent.addWidget(w)
    box = layout(w, vertical, 0, gap)
    box.setContentsMargins(0, min(14, pad), 0, 4)
    return box


class Toggle(QCheckBox):
    def __init__(self):
        super().__init__()
        self.setFixedSize(38, 22)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setOpacity(1.0 if self.isEnabled() else 0.4)
        p.setBrush(QColor(MINT if self.isChecked() else "#364961"))
        p.drawRoundedRect(0, 1, 38, 20, 3, 3)
        p.setBrush(QColor("#241542" if self.isChecked() else "#e1ecfb"))
        p.drawRoundedRect(21 if self.isChecked() else 3, 4, 14, 14, 2, 2)
        if self.hasFocus():
            p.setPen(QPen(QColor("white"), 1))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(1, 1, 36, 20, 3, 3)
        p.end()


class Choice(QComboBox):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(34)
        self.setMaxVisibleItems(10)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(DIM), 1.6))
        x, y = self.width() - 16, self.height() // 2
        p.drawLine(x - 4, y - 2, x, y + 2)
        p.drawLine(x, y + 2, x + 4, y - 2)
        p.end()

    def wheelEvent(self, e):
        e.ignore()


class Number(QSpinBox):
    def __init__(self):
        super().__init__()
        self.setButtonSymbols(QSpinBox.NoButtons)
        self.setAlignment(Qt.AlignCenter)
        self.setFixedHeight(34)
        self.steps = []
        for title, action, tip in [
            ("−", self.stepDown, "Azalt"),
            ("+", self.stepUp, "Artır"),
        ]:
            b = QPushButton(title, self)
            b.setObjectName("step")
            b.setAutoRepeat(True)
            b.setFixedSize(27, 26)
            b.setAccessibleName(tip)
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(action)
            self.steps.append(b)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.steps[0].move(4, 4)
        self.steps[1].move(self.width() - 31, 4)

    def wheelEvent(self, e):
        e.ignore()
