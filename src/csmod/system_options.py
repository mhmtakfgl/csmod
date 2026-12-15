"""Scoped Windows AC power preferences and NVIDIA CS2 application settings."""

import ctypes as ct
import os
import re
import shutil
import winreg
from pathlib import Path

import psutil

from csmod import windows as win
from csmod.overview import registry

OPTIONS = {
    "parking": ("SUB_PROCESSOR", "CPMINCORES", 100),
    "usb": (
        "2a737441-1930-4402-8d77-b2bebba308a3",
        "48e6b7a6-50f5-4782-a5d4-53bb8f07e226",
        1,
    ),
}


def power_option(key, value=None):
    kind, guid = key.split("@")
    if kind not in OPTIONS or not re.fullmatch(win.GUID, guid):
        raise ValueError("Güç seçimi geçersiz.")
    group, setting, maximum = OPTIONS[kind]
    if value is not None:
        if type(value) is not int or not 0 <= value <= maximum:
            raise ValueError("Güç aralığı geçersiz.")
        win.powercfg("/setacvalueindex", guid, group, setting, str(value))
        if win.power() == guid:
            win.set_power(guid)
    raw = win.powercfg("/qh", guid, group, setting)
    values = re.findall(r"0x([0-9a-fA-F]+)\s*$", raw, re.MULTILINE)
    if len(values) < 2 or int(values[-2], 16) > maximum:
        raise RuntimeError("Priz ayarı okunamadı.")
    return int(values[-2], 16)


def cores():
    size = ct.c_ulong()
    api = ct.windll.kernel32.GetSystemCpuSetInformation
    api(None, 0, ct.byref(size), None, 0)
    if not size.value:
        return {}
    data = ct.create_string_buffer(size.value)
    if not api(data, size.value, ct.byref(size), None, 0):
        return {}
    buf = data.raw
    result = {}
    offset = 0
    while offset + 20 <= len(buf):
        length = int.from_bytes(buf[offset : offset + 4], "little")
        if length < 20 or offset + length > len(buf):
            return {}
        if not any(buf[offset + 4 : offset + 8]):
            if any(buf[offset + 12 : offset + 14]):
                return {}
            result[buf[offset + 14]] = buf[offset + 18]
        offset += length
    return result


def efficient_indices(classes):
    if len(set(classes.values())) < 2:
        return []
    highest = max(classes.values())
    return sorted(i for i, v in classes.items() if v < highest)


def startup():
    names = set()
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(
                root, r"Software\Microsoft\Windows\CurrentVersion\Run"
            ) as key:
                for i in range(winreg.QueryInfoKey(key)[1]):
                    names.add(winreg.EnumValue(key, i)[0])
        except OSError:
            pass
    return sorted(names, key=str.lower)


def diagnostics():
    mem = psutil.virtual_memory()
    free = shutil.disk_usage(os.environ["SystemRoot"]).free
    game = registry(
        winreg.HKEY_CURRENT_USER, r"Software\Microsoft\GameBar", "AutoGameModeEnabled"
    )
    hags = registry(
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "HwSchMode",
    )
    capture = registry(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\GameDVR",
        "HistoricalCaptureEnabled",
    )

    def flag(v):
        return {0: "Kapalı", 1: "Açık"}.get(v, "Varsayılan")

    names = startup()
    gpu = {1: "Kapalı", 2: "Açık"}.get(hags, "Varsayılan")
    return [
        f"Kullanılabilir RAM  {mem.available / 2**30:.1f} / {mem.total / 2**30:.1f} GiB     ·     Sistem diski  {free / 2**30:.1f} GiB boş",
        f"Oyun Modu  {flag(game)}     ·     HAGS  {gpu}     ·     Arka plan kaydı  {flag(capture)}",
        f"Başlangıç kayıtları ({len(names)})  ·  " + (", ".join(names) or "Yok"),
        *(
            ["RAM kullanımı yüksek. Açık uygulamaları gözden geçirin."]
            if mem.percent >= 85
            else []
        ),
        *(
            ["Sistem diskinde 10 GiB altında boş alan var."]
            if free < 10 * 2**30
            else []
        ),
    ]


U = ct.c_uint32
P = ct.c_void_p


class Setting(ct.Structure):
    _pack_ = 4
    _fields_ = [
        ("version", U),
        ("title", ct.c_wchar * 2048),
        ("id", U),
        ("kind", U),
        ("location", U),
        ("predefined", U),
        ("has_default", U),
        ("default", U * 1025),
        ("value", U * 1025),
    ]


class Application(ct.Structure):
    _fields_ = [
        ("version", U),
        ("predefined", U),
        ("name", ct.c_wchar * 2048),
        ("friendly", ct.c_wchar * 2048),
        ("launcher", ct.c_wchar * 2048),
    ]


def gpu_power(target=None):
    """Only the existing CS2 driver profile, never a base or global profile."""
    dll = ct.CDLL(str(Path(os.environ["SystemRoot"]) / "System32" / "nvapi64.dll"))
    query = dll.nvapi_QueryInterface
    query.restype = P
    query.argtypes = [U]

    def call(code, types, *args):
        addr = query(code)
        if not addr:
            raise RuntimeError("NVIDIA profili desteklenmiyor.")
        rc = ct.CFUNCTYPE(ct.c_int, *types)(addr)(*args)
        if code == 0x73BF8338 and rc == -160:
            return False
        if rc:
            raise RuntimeError(f"NVIDIA CS2 profili kullanılamıyor ({rc}).")
        return True

    session = P()
    profile = P()
    setting_id = 0x1057EB71
    call(0x0150E828, [])
    try:
        call(0x0694D52E, [P], ct.byref(session))
        call(0x375DBD6B, [P], session)
        app = Application(version=ct.sizeof(Application) | 0x10000)
        call(
            0xEEE566B2,
            [P, ct.c_wchar_p, P, P],
            session,
            "cs2.exe",
            ct.byref(profile),
            ct.byref(app),
        )
        for code in (0x617BFF9F, 0xDA8466A0):
            global_profile = P()
            call(code, [P, P], session, ct.byref(global_profile))
            if profile.value == global_profile.value:
                raise RuntimeError("Genel NVIDIA profili değiştirilemez.")
        if not profile.value or Path(app.name).name.lower() != "cs2.exe":
            raise RuntimeError("CS2 sürücü profili doğrulanamadı.")
        setting = Setting(version=ct.sizeof(Setting) | 0x10000)
        found = call(
            0x73BF8338, [P, P, U, P], session, profile, setting_id, ct.byref(setting)
        )
        if not found and target is None:
            return ["inherited", 5]
        if found and (setting.kind != 0 or setting.id != setting_id):
            raise RuntimeError("NVIDIA güç seçeneği doğrulanamadı.")
        mode = (
            "inherited"
            if setting.location
            else ("default" if setting.predefined else "user")
        )
        if target is None:
            return [mode, int(setting.value[0])]
        source, value = target
        if type(value) is not int or not 0 <= value <= 5:
            raise ValueError("NVIDIA güç seçeneği geçersiz.")
        if source == "user":
            setting = Setting(version=ct.sizeof(Setting) | 0x10000, id=setting_id)
            setting.value[0] = value
            call(0x577DD202, [P, P, P], session, profile, ct.byref(setting))
        elif source in ("default", "inherited"):
            call(
                0x53F0381E if source == "default" else 0xE4A26362,
                [P, P, U],
                session,
                profile,
                setting_id,
            )
        else:
            raise ValueError("NVIDIA tercih türü geçersiz.")
        call(0xFCBC7E14, [P], session)
    finally:
        try:
            if session.value:
                call(0xDAD9CFF8, [P], session)
        finally:
            call(0xD22BDD7E, [])
