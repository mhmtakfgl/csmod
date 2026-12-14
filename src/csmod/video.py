"""Read the active Steam user's CS2 video configuration without rewriting unrelated bytes."""

import os
import re
import tempfile
import winreg
from pathlib import Path

from csmod import windows as win

FIELDS = {
    "fullscreen_min_on_focus_loss": (
        "Yan ekrana geçince küçültmeyi önle",
        {"1": "Kapalı", "0": "Açık"},
    ),
    "mat_vsync": ("Dikey senkronizasyon (V-Sync)", {"0": "Kapalı", "1": "Açık"}),
    "r_low_latency": (
        "NVIDIA Reflex",
        {"0": "Kapalı", "1": "Açık", "2": "Açık + Boost"},
    ),
    "r_texturefilteringquality": (
        "Doku filtreleme",
        dict(
            enumerate(
                [
                    "Bilinear",
                    "Trilinear",
                    "Anizotropik 2×",
                    "Anizotropik 4×",
                    "Anizotropik 8×",
                    "Anizotropik 16×",
                ]
            )
        ),
    ),
    "videocfg_shadow_quality": (
        "Gölge kalitesi",
        {"0": "Düşük", "1": "Orta", "2": "Yüksek", "3": "Çok yüksek"},
    ),
    "videocfg_dynamic_shadows": (
        "Dinamik gölgeler",
        {"0": "Yalnızca güneş", "1": "Tümü"},
    ),
    "videocfg_texture_detail": (
        "Model ve doku detayı",
        {"0": "Düşük", "1": "Orta", "2": "Yüksek"},
    ),
    "shaderquality": ("Gölgelendirici detayı", {"0": "Düşük", "1": "Yüksek"}),
}
SPECIAL = {
    "fullscreen",
    "nowindowborder",
    "msaa_samples",
    "r_csgo_cmaa_enable",
    "defaultres",
    "defaultresheight",
    "refreshrate_numerator",
    "refreshrate_denominator",
    "aspectratiomode",
}
LINE = re.compile(rb'(?m)^[ \t]*"setting\.([a-z0-9_]+)"[ \t]+"(-?\d+)"')


def locate():
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as steam:
        base = Path(winreg.QueryValueEx(steam, "SteamPath")[0])
        with winreg.OpenKey(steam, "ActiveProcess") as active:
            user = int(winreg.QueryValueEx(active, "ActiveUser")[0])
    if user <= 0:
        raise ValueError("Steam’e giriş yapın.")
    return base / "userdata" / str(user) / "730" / "local" / "cfg" / "cs2_video.txt"


def ping_limit():
    try:
        text = (
            locate()
            .with_name("cs2_machine_convars.vcfg")
            .read_text(encoding="utf8", errors="replace")
        )
        m = re.search(r'"mm_dedicated_search_maxping"\s+"(\d+)"', text)
        if m and 1 <= int(m[1]) <= 350:
            return int(m[1])
    except (OSError, ValueError):
        pass
    return None


def parse(raw):
    result = {}
    for m in LINE.finditer(raw):
        k = m[1].decode()
        if k not in FIELDS and k not in SPECIAL:
            continue
        if k in result:
            raise ValueError("Yinelenen ayar: " + k)
        result[k] = m[2].decode()
    if not result:
        raise ValueError("CS2 görüntü dosyası tanınmadı.")
    return result


def patch(raw, changes):
    before = parse(raw)
    if not changes.keys() <= before.keys() or not all(
        re.fullmatch(r"\d{1,8}", v) for v in changes.values()
    ):
        raise ValueError("Desteklenmeyen görüntü ayarı.")

    def replace(m):
        name = m[1].decode()
        if name not in changes:
            return m[0]
        return m[0][: m.start(2) - m.start()] + changes[name].encode() + b'"'

    data = LINE.sub(replace, raw)
    if parse(data) != before | changes:
        raise ValueError("Değişiklikler doğrulanamadı.")
    return data


def atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


class Video:
    def __init__(self, folder):
        self.path = locate()
        self.backup = folder / ("video-" + self.path.parents[3].name + ".bak")
        self.raw = self.path.read_bytes()
        self.values = parse(self.raw)

    def apply(self, changes=None):
        if win.game():
            raise RuntimeError("Önce CS2’yi kapatın.")
        if changes is None:
            data = self.backup.read_bytes()
            parse(data)
        else:
            data = patch(self.raw, changes)
        if self.path != locate() or self.path.read_bytes() != self.raw:
            raise RuntimeError("Hesap veya dosya değişti. Ayarları yeniden okuyun.")
        if data == self.raw:
            return
        if not os.access(self.path, os.W_OK):
            raise PermissionError("CS2 görüntü dosyası salt okunur.")
        atomic(self.backup, self.raw)
        if win.game() or self.path != locate() or self.path.read_bytes() != self.raw:
            raise RuntimeError("CS2 durumunu kontrol edip ayarları yeniden okuyun.")
        atomic(self.path, data)
        if self.path.read_bytes() != data:
            raise RuntimeError("Kayıt doğrulanamadı. Yedeği kontrol edin.")
        self.raw = data
        self.values = parse(data)
