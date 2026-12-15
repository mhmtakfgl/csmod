"""Application-level transfer of preferences. No account or history files."""

import json
import re

from csmod.profiles import SYSTEM_FLAGS, valid
from csmod.video import atomic


def export_profile(path, name, p):
    if not valid(p):
        raise ValueError("Profil geçersiz.")
    atomic(
        path,
        json.dumps(
            {
                "format": "CSMod-1",
                "name": name,
                "settings": {
                    **p,
                    "custom": [],
                    "protect": [],
                    "close_apps": [],
                    "watch_apps": False,
                    "display_id": "",
                    "power": "",
                    "screen": p["screen"] and not p["display_id"],
                    "color": p["color"] and not p["display_id"],
                },
            },
            ensure_ascii=False,
            indent=2,
        ).encode(),
    )


def import_profile(path, local, modes, warp, color, pm):
    if path.stat().st_size > 65536:
        raise ValueError("Profil dosyası çok büyük.")
    obj = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(obj, dict) and isinstance(obj.get("settings"), dict):
        obj["settings"].setdefault("pause", [])
        for flag in SYSTEM_FLAGS:
            obj["settings"].setdefault(flag, False)
        obj["settings"].setdefault("protect", [])
        obj["settings"].setdefault("close_apps", [])
        obj["settings"].setdefault("watch_apps", False)
        obj["settings"].setdefault("power", "")
        obj["settings"].setdefault("custom", [])
        obj["settings"].setdefault("excluded", [])
        obj["settings"].setdefault("hardware", False)
        obj["settings"].setdefault("display_id", "")
        obj["settings"].setdefault("follow_color", False)
        obj["settings"].setdefault("focus_mode", False)
    if (
        not isinstance(obj, dict)
        or obj.get("format") != "CSMod-1"
        or not valid(obj.get("settings"))
    ):
        raise ValueError("CSMod profili okunamadı.")
    p = obj["settings"]
    if not re.fullmatch(r"[0-9]{3,5}×[0-9]{3,5}", p["resolution"]) or any(
        len(p[k]) != len(set(p[k])) for k in ("services", "background", "pause")
    ):
        raise ValueError("Geçersiz profil değerleri.")
    notes = []
    if any(p[k] for k in SYSTEM_FLAGS):
        p.update(dict.fromkeys(SYSTEM_FLAGS, False))
        notes.append("Donanım deneylerini yerel cihazınızda yeniden seçin.")
    if p["excluded"]:
        notes.append("Ek işlemci seçimlerini bu bilgisayarda yeniden yapın.")
        p["excluded"] = []
    p.update(custom=[], protect=[], close_apps=[], watch_apps=False)
    if p["display_id"]:
        p.update(display_id="", screen=False, color=False)
        notes.append("Ekranı ve renk profilini bu bilgisayarda yeniden seçin.")
    if p["power"]:
        p["power"] = ""
        notes.append("Güç planını bu bilgisayarda yeniden seçin.")
    if p["pause"]:
        p["pause"] = []
        notes.append("Askıya alınacak uygulamaları bu bilgisayarda yeniden seçin.")
    for k, ok, note in [
        ("warp", warp, "WARP bulunamadı"),
        ("color", color, "NVIDIA renk denetimi kullanılamıyor"),
        ("fps", pm, "PresentMon bulunamadı"),
        ("auto", False, "Otomatik başlatma için yerel seçim gerekiyor"),
    ]:
        if p[k] and not ok:
            p[k] = False
            notes.append(note + " · kapatıldı")
    if f"{p['resolution']} · {p['hz']} Hz" not in modes:
        p.update(screen=False, resolution=local["resolution"], hz=local["hz"])
        notes.append("Desteklenmeyen ekran modu yerine masaüstü korunacak.")
    name = obj.get("name", "")
    if not isinstance(name, str) or not name.isprintable() or len(name) > 22:
        name = "Aktarılan profil"
    return name, p, notes
