import json
import os
import re
import tempfile
from pathlib import Path

from csmod.network.probes import NODES
from csmod.windows import GUID

APPS = (
    "Spotify.exe",
    "OneDrive.exe",
    "EpicGamesLauncher.exe",
    "Battle.net.exe",
    "Overwolf.exe",
    "PhoneExperienceHost.exe",
    "Widgets.exe",
    "chrome.exe",
    "msedge.exe",
    "firefox.exe",
    "brave.exe",
    "opera.exe",
    "ms-teams.exe",
    "Zoom.exe",
    "Dropbox.exe",
    "GoogleDriveFS.exe",
    "EADesktop.exe",
    "UbisoftConnect.exe",
    "RiotClientServices.exe",
    "Everything.exe",
    "Discord.exe",
    "Telegram.exe",
)
PAUSABLE = (
    "brave.exe",
    "chrome.exe",
    "firefox.exe",
    "opera.exe",
    "msedge.exe",
    "wallpaper64.exe",
    "webwallpaper64.exe",
    "WhatsApp.Root.exe",
    "SpotifyLauncher.exe",
    "EADesktop.exe",
    "UbisoftConnect.exe",
    "Spotify.exe",
    "EpicGamesLauncher.exe",
    "Battle.net.exe",
    "Discord.exe",
    "Telegram.exe",
)
SERVICES = (
    "WSearch",
    "XblAuthManager",
    "XblGameSave",
    "XboxNetApiSvc",
    "MapsBroker",
    "PhoneSvc",
    "Everything",
)
MEASURE = {
    "fps": False,
    "delay": 60,
    "duration": 60,
    "track": False,
    "region": "Frankfurt",
    "interval": 5,
}
SYSTEM_FLAGS = ("fast_cores", "unpark", "usb_awake", "nv_max")
DEFAULT = {
    **dict.fromkeys(SYSTEM_FLAGS, False),
    **MEASURE,
    "ping": 50,
    "warp": False,
    "cpu": False,
    "excluded": [],
    "hardware": False,
    "resolution": "1280×960",
    "game": 75,
    "desktop": 50,
    "color": False,
    "fixed": True,
    "focus": True,
    "screen": False,
    "hz": 180,
    "priority": "Normal",
    "background": [],
    "pause": [],
    "protect": [],
    "close_apps": [],
    "watch_apps": False,
    "custom": [],
    "power": "",
    "display_id": "",
    "follow_color": False,
    "focus_mode": False,
    "services": [],
    "wait": 180,
    "grace": 10,
    "auto": False,
    "tray": True,
    "memory": True,
    "attempts": 2,
    "margin": 3,
    "jitter": 8,
    "replies": 10,
}


PROTECTED = (
    "ts3client_win64.exe",
    "ts3client_win32.exe",
    "teamspeak.exe",
    "teamspeak3.exe",
    "steelseriesgg.exe",
    "steelseriesengine.exe",
    "steelseriesprism.exe",
    "steam.exe",
    "steamservice.exe",
    "steamwebhelper.exe",
    "cs2.exe",
    "csmod.exe",
    "faceit.exe",
    "faceitclient.exe",
    "faceitservice.exe",
    "faceitac.exe",
    "nvcontainer.exe",
    "nvdisplay.container.exe",
    "audiodg.exe",
    "avp.exe",
    "avpui.exe",
    "msmpeng.exe",
    "warp-svc.exe",
    "teamviewer.exe",
    "teamviewer_service.exe",
    "codex.exe",
    "pythonw.exe",
)


def disjoint(p):
    names = [
        n.lower()
        for k in ("background", "pause", "protect", "close_apps")
        for n in p[k]
    ]
    return len(names) == len(set(names))


def custom_allowed(path):
    if not isinstance(path, str) or not re.match(r"^[A-Za-z]:[\\/]", path):
        return False
    normalized = os.path.normcase(os.path.abspath(path))
    name = os.path.basename(normalized)
    windows = os.path.normcase(os.environ["SystemRoot"])
    excluded = {
        "cs2.exe",
        "csmod.exe",
        "steam.exe",
        "steamservice.exe",
        "steamwebhelper.exe",
        "faceit.exe",
        "faceitclient.exe",
        "faceitservice.exe",
        "faceitac.exe",
        *(n.lower() for n in APPS),
    }
    return (
        name.endswith(".exe")
        and name not in excluded
        and not normalized.startswith(windows + "\\")
        and ":" not in normalized[2:]
        and "\x00" not in path
    )


def valid(p):
    limits = {
        "delay": (0, 600),
        "duration": (15, 180),
        "interval": (2, 30),
        "ping": (1, 350),
        "game": (0, 100),
        "desktop": (0, 100),
        "hz": (50, 1000),
        "wait": (30, 600),
        "grace": (2, 60),
        "attempts": (1, 4),
        "margin": (1, 20),
        "jitter": (1, 50),
        "replies": (6, 12),
    }
    return (
        isinstance(p, dict)
        and p.keys() == DEFAULT.keys()
        and all(type(p[k]) is type(v) for k, v in DEFAULT.items())
        and all(a <= p[k] <= b for k, (a, b) in limits.items())
        and all(type(i) is int and 1 <= i < 64 for i in p["excluded"])
        and len(set(p["excluded"])) == len(p["excluded"])
        and len(p["custom"]) <= 32
        and all(custom_allowed(x) for x in p["custom"])
        and all(x in APPS for x in p["background"])
        and all(x in PAUSABLE for x in p["close_apps"])
        and all(
            isinstance(x, str)
            and x.lower().endswith(".exe")
            and len(x) <= 260
            and os.path.basename(x) == x
            for x in p["protect"]
        )
        and all(x in PAUSABLE and x not in p["background"] for x in p["pause"])
        and disjoint(p)
        and all(x in SERVICES for x in p["services"])
        and (not p["power"] or re.fullmatch(GUID, p["power"]) is not None)
        and (
            not p["display_id"]
            or re.fullmatch("[a-f0-9]{24}", p["display_id"]) is not None
        )
        and p["region"] in NODES
        and p["priority"] in ("Normal", "Normal üstü", "Değiştirme")
        and 0 < len(p["resolution"]) < 32
    )


def upgrade(data):
    if isinstance(data, dict) and isinstance(data.get("items"), dict):
        for name, p in data["items"].items():
            if isinstance(p, dict):
                for flag in SYSTEM_FLAGS:
                    p.setdefault(flag, False)
                p.setdefault("pause", [])
                p.setdefault("protect", [])
                p.setdefault("close_apps", [])
                p.setdefault("watch_apps", False)
                p.setdefault("power", "")
                p.setdefault("custom", [])
                p.setdefault("excluded", [])
                p.setdefault("hardware", False)
                p.setdefault("display_id", "")
                p.setdefault("follow_color", False)
                p.setdefault("focus_mode", False)
            if isinstance(p, dict) and "audio" in p and "color" not in p:
                data["items"][name] = {
                    **DEFAULT,
                    **{k: v for k, v in p.items() if k in DEFAULT},
                }
            elif isinstance(p, dict) and p.keys() == DEFAULT.keys() - MEASURE.keys():
                data["items"][name] = {**MEASURE, **p}
    return data


class Profiles:
    def __init__(self, path: Path):
        self.path = path
        self.legacy = None
        self.active = "Rekabetçi"
        self.items = {self.active: DEFAULT.copy()}
        if path.exists():
            raw = path.read_bytes()
            data = json.loads(raw.decode("utf8"))
            if (
                isinstance(data, dict)
                and isinstance(data.get("items"), dict)
                and any(
                    isinstance(p, dict) and "watch_apps" not in p
                    for p in data["items"].values()
                )
            ):
                self.legacy = raw
            data = upgrade(data)
            if (
                not isinstance(data, dict)
                or not isinstance(data.get("items"), dict)
                or not isinstance(data.get("active"), str)
                or data["active"] not in data["items"]
                or not all(
                    name.strip() and valid(p) for name, p in data["items"].items()
                )
            ):
                raise ValueError("Geçersiz profil dosyası")
            self.items = data["items"]
            self.active = data["active"]

    def write(self, items, name):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.legacy is not None:
            with tempfile.NamedTemporaryFile(
                dir=self.path.parent,
                prefix="profiles-before-1.11-",
                suffix=".json",
                delete=False,
            ) as backup:
                backup.write(self.legacy)
            self.legacy = None
        with tempfile.NamedTemporaryFile(
            dir=self.path.parent, delete=False, mode="w", encoding="utf8"
        ) as f:
            json.dump({"items": items, "active": name}, f, ensure_ascii=False, indent=2)
        try:
            os.replace(f.name, self.path)
        finally:
            Path(f.name).unlink(missing_ok=True)
        self.items, self.active = items, name

    def select(self, name):
        if name not in self.items:
            raise ValueError("Profil bulunamadı.")
        self.write(self.items, name)

    def save(self, p, name=None, create=False):
        name = self.active if name is None else name.strip()
        if not name or len(name) > 22 or not name.isprintable():
            raise ValueError("Profil adı 1–22 karakter olmalı.")
        if any(
            k.casefold() == name.casefold()
            for k in self.items
            if create or k != self.active
        ):
            raise ValueError("Bu ad zaten kullanılıyor.")
        if not valid(p):
            raise ValueError("Profilde desteklenmeyen değer var.")
        items = self.items.copy()
        if not create and name != self.active:
            del items[self.active]
        items[name] = p.copy()
        self.write(items, name)

    def delete(self):
        if len(self.items) == 1:
            raise ValueError("En az bir profil kalmalı.")
        items = self.items.copy()
        del items[self.active]
        self.write(items, next(iter(items)))
