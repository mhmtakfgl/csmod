"""Read-only system summary and local profile comparison."""

import subprocess
import winreg
from pathlib import Path

import psutil
from PySide6.QtWidgets import QDialog, QPlainTextEdit

from csmod import windows as win
from csmod.network import nic
from csmod.theme import MINT, Choice, button, label, layout


def registry(root, path, key):
    try:
        with winreg.OpenKey(root, path) as item:
            return winreg.QueryValueEx(item, key)[0]
    except OSError:
        return None


def snapshot(folder):
    mem = psutil.virtual_memory()
    cpu = registry(
        winreg.HKEY_LOCAL_MACHINE,
        r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
        "ProcessorNameString",
    )
    lines = [
        str(cpu or "İşlemci"),
        f"{psutil.cpu_count()} mantıksal işlemci · {mem.available / 2**30:.1f} / {mem.total / 2**30:.1f} GiB RAM kullanılabilir",
    ]
    try:
        lines.append("Güç planı · " + win.plans().get(win.power(), "Bilinmiyor"))
    except (OSError, RuntimeError, subprocess.SubprocessError):
        lines.append("Güç planı okunamadı.")
    for token, (name, _) in win.displays().items():
        try:
            mode = win.current(token)
            gpu = next(
                (
                    win.api.EnumDisplayDevices(None, i).DeviceString
                    for i in range(32)
                    if win.api.EnumDisplayDevices(None, i).DeviceName == name
                ),
                "",
            )
            lines.append(f"Ekran {name.split('DISPLAY')[-1]} · {gpu} · {mode}")
            lines[-1] += f" · Canlılık %{win.vibrance(token=token)}"
        except (OSError, RuntimeError, win.api.error):
            continue
    game = registry(
        winreg.HKEY_CURRENT_USER, r"Software\Microsoft\GameBar", "AutoGameModeEnabled"
    )
    hags = registry(
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "HwSchMode",
    )
    lines.extend(
        [
            "",
            "Windows tercihleri · etkin sürücü durumu değişebilir",
            "Oyun Modu · " + {0: "Kapalı", 1: "Açık"}.get(game, "Windows varsayılanı"),
            "GPU zamanlaması (HAGS) · "
            + {1: "Kapalı", 2: "Açık"}.get(hags, "Windows varsayılanı"),
        ]
    )
    lines.append(
        "Bekleyen oturum · " + ("Var" if (folder / "session.json").exists() else "Yok")
    )
    lines.append(f"Ağ kartı yedekleri · {len(list(folder.glob('nic-*.json')))}")
    return lines


def differences(app, left, right):
    names = {
        "power": "Güç planı",
        "excluded": "Ek kapalı işlemciler",
        "custom": "Özel uygulamalar",
        "display_id": "Ekran",
        "pause": "Askıya alma",
        "protect": "Korunanlar",
        "close_apps": "Başlatırken kapat",
        "background": "Öncelik azaltma",
        "services": "Hizmetler",
    }
    names.update(
        {key: control.accessibleName() for key, control in app.controls.items()}
    )

    def fmt(key, value):
        if isinstance(value, bool):
            return "Açık" if value else "Kapalı"
        if isinstance(value, list):
            return ", ".join(Path(str(x)).name for x in value) or "Yok"
        if key in ("power", "display_id"):
            choice = app.power_choice if key == "power" else app.display_choice
            return choice.itemText(choice.findData(value)) or "Bu bilgisayarda yok"
        return str(value)

    return [
        f"{names[key]}   ·   {fmt(key, left[key])} → {fmt(key, right[key])}"
        for key in left
        if left[key] != right[key]
    ]


def show(app):
    dlg = QDialog(app)
    dlg.setWindowTitle("Sistem ve profil özeti")
    dlg.resize(min(790, app.width() - 40), min(690, app.height() - 40))
    body = layout(dlg, True, 18)
    bar = layout()
    body.addLayout(bar)
    choice = Choice()
    choice.addItem("Sistem ve seçili profil", None)
    for name in app.db.items:
        choice.addItem("Karşılaştır · " + name, name)
    bar.addWidget(choice, 1)
    output = QPlainTextEdit()
    output.setReadOnly(True)
    body.addWidget(label("Geçerli seçim · " + app.db.active, 15, MINT))
    body.addWidget(output)

    def update(*_):
        p = app.values()
        other = choice.currentData()
        if other:
            diff = differences(app, p, app.db.items[other])
            lines = [f"Mevcut seçim → {other}", "", *(diff or ["Ayarlar aynı."])]
        else:
            lines = [*snapshot(app.folder), "", "Profil uygulanınca", app.summary(p)]
            if p["follow_color"] and p["color"]:
                lines.append("Canlılık CS2 penceresini takip eder.")
            if p["focus_mode"] and p["screen"]:
                lines.append("Alt+Tab sırasında masaüstü çözünürlüğüne dönülür.")
            for i in range(app.cards.count()):
                d = app.cards.itemData(i)
                if d:
                    lines.extend(["", d["name"] + " · Son kart taraması"])
                    lines.extend(
                        f"{nic.OPTIONS[k]} · {'Açık' if v else 'Kapalı'}"
                        for k, v in d["flags"].items()
                    )
        output.setPlainText("\n".join(lines))

    choice.currentIndexChanged.connect(update)
    bar.addWidget(button("Yenile", update))
    bar.addWidget(button("Kapat", dlg.accept))
    update()
    dlg.exec()
