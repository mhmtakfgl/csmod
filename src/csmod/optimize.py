"""Per-launch optimization. Never persist generated settings to a profile."""

import hashlib
import json
import subprocess

import psutil
from PySide6.QtWidgets import QCheckBox, QDialog

from csmod import windows as win
from csmod.theme import DIM, MINT, button, label, layout
from csmod.video import atomic

HIGH = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
BALANCED = "381b4222-f694-41f0-9685-ff5bb260df2e"
SAVER = "a1841308-3541-4fab-bc81-f71556f20b4a"
BACKGROUND = (
    "EpicGamesLauncher.exe",
    "Battle.net.exe",
    "Widgets.exe",
    "PhoneExperienceHost.exe",
    "EADesktop.exe",
    "UbisoftConnect.exe",
    "RiotClientServices.exe",
)
OPTIONS = {
    "screen": (
        "Profildeki ekran modunu kullan",
        "Yalnızca profilde etkinse çözünürlük ve Hz değişir.",
    ),
    "network": (
        "Bağlantıyı ölç ve rotayı seç",
        "WARP kullanılabiliyorsa karşılaştırır. Tünel geçişi interneti kısa süre kesebilir.",
    ),
    "power": (
        "Güç planını yönet",
        "Prizde güç planını ve seçili güç deneylerini uygular. Pilde mevcut planı korur.",
    ),
    "cpu": (
        "CS2 işlem önceliğini ayarla",
        "Profildeki çekirdek seçimi korunur. Uygun sistemlerde normal üstü öncelik kullanılır.",
    ),
    "background": (
        "Arka plan yükünü azalt",
        "Profildeki askıya alma, öncelik ve hizmet ayarlarını uygular. İndirmeler kesilebilir.",
    ),
    "color": (
        "NVIDIA renklerini uygula",
        "Profildeki canlılık değerini kullanır. Seçim yoksa oyun ekranında %75 dener.",
    ),
}


def signature(profile):
    keys = (
        "screen",
        "resolution",
        "hz",
        "services",
        "pause",
        "protect",
        "close_apps",
        "watch_apps",
        "fast_cores",
        "unpark",
        "usb_awake",
        "nv_max",
        "custom",
        "background",
        "display_id",
        "cpu",
        "excluded",
        "power",
        "color",
        "game",
        "desktop",
        "fixed",
        "focus",
        "focus_mode",
        "follow_color",
        "priority",
        "warp",
    )
    return hashlib.sha256(json.dumps([profile[k] for k in keys]).encode()).hexdigest()


def preferences(path, profile):
    defaults = {k: True for k in OPTIONS}
    try:
        data = json.loads(path.read_text(encoding="utf8"))
        flags = data["flags"]
        if (
            isinstance(flags, dict)
            and flags.keys() == OPTIONS.keys()
            and all(type(v) is bool for v in flags.values())
        ):
            return flags, data.get("accepted") == signature(profile)
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return defaults, False


def configure(app, profile, edit=False):
    path = app.folder / "optimizer.json"
    flags, accepted = preferences(path, profile)
    if accepted and not edit:
        return flags
    dlg = QDialog(app)
    dlg.setWindowTitle("Otomatik optimizasyon")
    dlg.setMinimumWidth(530)
    box = layout(dlg, True, 18, 9)
    box.addWidget(label("Optimize et ve başlat", 19, MINT, 650))

    def note(text):
        w = label(text, 13, DIM)
        w.setWordWrap(True)
        box.addWidget(w)

    note(
        "Seçimler kaydedilir. Oyun kapanınca geçici ayarlar geri alınır. FPS testi yapılmaz."
    )
    controls = {}
    for key, (title, tip) in OPTIONS.items():
        check = QCheckBox(title)
        check.setToolTip(tip)
        check.setChecked(flags[key])
        controls[key] = check
        box.addWidget(check)
        note(tip)
    extra = []
    if any(profile[k] for k in ("unpark", "usb_awake", "nv_max")):
        extra.append("Deneysel güç ayarları")
    if profile["screen"]:
        extra.append(f"{profile['resolution']} · {profile['hz']} Hz")
    if profile["pause"]:
        extra.append("Askıya alma · " + ", ".join(profile["pause"]))
    if profile["services"]:
        extra.append("Hizmetler · " + ", ".join(profile["services"]))
    if extra:
        note("İlgili seçenek açıldığında · " + " / ".join(extra))
    remember = QCheckBox(
        "Sonraki başlatmada bu onayı atla (ayarlar değişirse tekrar sor)"
    )
    remember.setChecked(accepted or not path.exists())
    box.addWidget(remember)
    row = layout()
    row.addStretch()
    row.addWidget(button("Vazgeç", dlg.reject))
    row.addWidget(
        button("Kaydet" if edit else "Optimize et ve başlat", dlg.accept, "primary")
    )
    box.addLayout(row)
    result = dlg.exec()
    dlg.deleteLater()
    if result != QDialog.Accepted:
        return None
    flags = {k: w.isChecked() for k, w in controls.items()}
    atomic(
        path,
        json.dumps(
            {
                "flags": flags,
                "accepted": signature(profile) if remember.isChecked() else None,
            }
        ).encode(),
    )
    return flags


def prepare(profile, flags, log):
    p = {**profile, "fps": False, "warp": False}
    p["screen"] = p["screen"] and flags["screen"]
    if flags["cpu"]:
        if p["priority"] == "Değiştirme" and (psutil.cpu_count() or 1) >= 4:
            p["priority"] = "Normal üstü"
    else:
        p.update(priority="Değiştirme", cpu=False, excluded=[], fast_cores=False)
    if flags["background"]:
        try:
            running = {
                (proc.info["name"] or "").lower()
                for proc in psutil.process_iter(["name"])
            }
        except (OSError, psutil.Error) as exc:
            running = set()
            log(f"Arka plan taraması atlandı · {exc}")
        extra = [
            n
            for n in BACKGROUND
            if n.lower() in running
            and n not in p["pause"] + p["close_apps"]
            and n.lower() not in {x.lower() for x in p["protect"]}
        ]
        p["background"] = list(dict.fromkeys([*p["background"], *extra]))
    else:
        p.update(
            background=[],
            custom=[],
            pause=[],
            services=[],
            close_apps=[],
            watch_apps=False,
        )
    if not flags["color"]:
        p["color"] = False
    elif not p["color"]:
        p.update(color=True, game=75, follow_color=True, focus=True, fixed=False)
    if not flags["power"]:
        p.update(unpark=False, usb_awake=False, nv_max=False)
    if flags["power"]:
        try:
            battery = psutil.sensors_battery()
            if battery is not None and battery.power_plugged is not True:
                p["power"] = ""
            elif (
                not p["power"]
                and win.power() in (BALANCED, SAVER)
                and HIGH in win.plans()
            ):
                p["power"] = HIGH
        except (OSError, RuntimeError, psutil.Error, subprocess.SubprocessError) as exc:
            p["power"] = ""
            log("Güç planı atlandı · " + str(exc))
    else:
        p["power"] = ""
    log("CS2 önceliği · " + p["priority"])
    if p["background"]:
        log("Arka plan önceliği · " + ", ".join(p["background"]))
    if p["color"]:
        log(f"NVIDIA canlılık hedefi · %{p['game']}")
    return p
