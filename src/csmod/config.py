"""Manage a bounded section of the installation's CS2 autoexec.cfg."""

import hashlib
import re
import winreg
from pathlib import Path

from csmod import windows as win
from csmod.video import atomic

BEGIN = b"// CSMod begin"
END = b"// CSMod end"
FIELDS = {
    "fps_max": ("FPS sınırı (0 sınırsız)", 0, 1000),
    "mm_dedicated_search_maxping": ("Eşleştirme ping sınırı (ms)", 25, 350),
    "cl_hud_telemetry_ping_show": ("Ping", 0, 2),
    "cl_hud_telemetry_frametime_show": ("Kare süresi ve FPS", 0, 2),
    "cl_hud_telemetry_net_misdelivery_show": ("Ağ teslim sorunları", 0, 2),
    "cl_hud_telemetry_net_quality_graph_show": ("Ağ kalite grafiği", 0, 2),
}


def locate(base=None):
    if base is None:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as steam:
            base = Path(winreg.QueryValueEx(steam, "SteamPath")[0])
    libraries = [base]
    vdf = base / "steamapps/libraryfolders.vdf"
    if vdf.exists():
        for path in re.findall(
            r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf-8-sig")
        ):
            libraries.append(Path(path.replace("\\\\", "\\")))
    for library in libraries:
        apps = library / "steamapps"
        manifest = apps / "appmanifest_730.acf"
        if not manifest.is_file():
            continue
        m = re.search(
            r'"installdir"\s+"([^"\\/:]+)"', manifest.read_text(encoding="utf-8-sig")
        )
        if not m or m[1] in (".", ".."):
            continue
        cfg = apps / "common" / m[1] / "game/csgo/cfg"
        if cfg.is_dir():
            return cfg / "autoexec.cfg"
    raise ValueError("Steam kitaplığında CS2 yapılandırma klasörü bulunamadı.")


def split(raw):
    if b"\0" in raw:
        raise ValueError("Autoexec dosya biçimi desteklenmiyor.")
    if BEGIN not in raw and END not in raw:
        return raw, {}, b""
    if raw.count(BEGIN) != 1 or raw.count(END) != 1:
        raise ValueError("CSMod bölümü eksik veya yinelenmiş.")
    m = re.search(
        rb"(?m)^// CSMod begin\r?\n(.*?)^// CSMod end(?:\r?\n|\Z)", raw, re.DOTALL
    )
    if not m:
        raise ValueError("CSMod bölümü okunamadı.")
    values = {}
    for line in m[1].splitlines():
        pair = re.fullmatch(rb'([a-z_]+) "([0-9]{1,4})"', line)
        if not pair or pair[1].decode() not in FIELDS or pair[1].decode() in values:
            raise ValueError("CSMod bölümünde elle düzenlenmiş satırlar var.")
        key = pair[1].decode()
        _, lo, hi = FIELDS[key]
        if not lo <= int(pair[2]) <= hi:
            raise ValueError("CSMod değeri sınır dışında.")
        values[key] = int(pair[2])
    return raw[: m.start()], values, raw[m.end() :]


def block(values):
    if not values.keys() <= FIELDS.keys():
        raise ValueError("Bilinmeyen komut.")
    lines = []
    for key, (_, lo, hi) in FIELDS.items():
        if key in values:
            v = values[key]
            if type(v) is not int or not lo <= v <= hi:
                raise ValueError("Geçersiz komut değeri.")
            lines.append(f'{key} "{v}"'.encode())
    return b"\r\n".join([BEGIN, *lines, END, b""]) if lines else b""


class Config:
    def __init__(self, folder, path=None):
        self.path = path or locate()
        self.original = self.read()
        self.prefix, self.values, self.suffix = split(self.original or b"")
        tag = hashlib.sha256(str(self.path.resolve()).encode()).hexdigest()[:16]
        self.backup = folder / f"autoexec-{tag}.bak"

    def read(self):
        if self.path.is_symlink():
            raise ValueError("Bağlantı dosyası düzenlenemez.")
        if not self.path.exists():
            return None
        if self.path.stat().st_size > 2**20:
            raise ValueError("Autoexec dosyası çok büyük.")
        return self.path.read_bytes()

    def render(self, values):
        section = block(values)
        sep = (
            b"\r\n"
            if section and self.prefix and not self.prefix.endswith(b"\n")
            else b""
        )
        return self.prefix + sep + section + self.suffix

    def save(self, values=None):
        if values is None:
            data = self.backup.read_bytes()
            if (
                len(data) < 33
                or data[:32] != hashlib.sha256(self.original or b"").digest()
                or self.original is None
                or data[32] not in (0, 1)
            ):
                raise ValueError(
                    "Dosya yedekten sonra değişmiş. Geri yükleme iptal edildi."
                )
            target = data[33:] if data[32] else None
            # Only restore if all unrelated commands are still byte-identical.
            a, _, b = split(target or b"")
            if (a, b) != (self.prefix, self.suffix) and not (
                a + b == self.prefix + self.suffix
                or (a + b + b"\r\n" == self.prefix + self.suffix)
            ):
                raise ValueError("Yedekte farklı kullanıcı komutları var.")
        else:
            target = self.render(values)
            if target == (self.original or b""):
                return
            if len(target) > 2**20:
                raise ValueError("Autoexec boyut sınırı aşıldı.")
        if win.game():
            raise RuntimeError("Önce CS2’yi kapatın.")
        if self.read() != self.original:
            raise ValueError("Dosya değişti. Düzenleyiciyi yeniden açın.")
        if values is not None:
            atomic(
                self.backup,
                hashlib.sha256(target).digest()
                + bytes([int(self.original is not None)])
                + (self.original or b""),
            )
        if target is None:
            self.path.unlink()
        else:
            atomic(self.path, target)
        if self.read() != target:
            raise RuntimeError("Autoexec doğrulanamadı.")
        if values is None:
            self.backup.unlink()
