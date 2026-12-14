"""Windows adapters. No work at import time."""

import ctypes as ct
import hashlib
import os
import re
import subprocess as sp
import time
from pathlib import Path

import psutil
import win32api as api
import win32con as con
import win32gui
import win32process

CLI = (
    Path(os.environ["ProgramFiles"]) / "Cloudflare" / "Cloudflare WARP" / "warp-cli.exe"
)


def game():
    return next(
        (
            p
            for p in psutil.process_iter(["name"])
            if (p.info["name"] or "").lower() == "cs2.exe"
        ),
        None,
    )


def request_close(processes, name):
    """Request a normal close only for visible windows from the sampled user processes."""
    from csmod.profiles import APPS, PAUSABLE

    if name.lower() not in {n.lower() for n in (*APPS, *PAUSABLE)}:
        return 0
    user = psutil.Process().username()
    targets = {proc.pid: proc for proc in processes}
    sent = []

    def visit(hwnd, _):
        try:
            if not win32gui.IsWindowVisible(hwnd) or win32gui.GetWindow(
                hwnd, con.GW_OWNER
            ):
                return
            pid = win32process.GetWindowThreadProcessId(hwnd)[1]
            proc = targets.get(pid)
            if (
                proc
                and proc.is_running()
                and proc.name().lower() == name.lower()
                and proc.username() == user
                and win32gui.GetWindowText(hwnd)
            ):
                win32gui.PostMessage(hwnd, con.WM_CLOSE, 0, 0)
                sent.append(hwnd)
        except (psutil.Error, api.error, OSError):
            return

    win32gui.EnumWindows(visit, None)
    return len(sent)


def foreground(pid):
    hwnd = win32gui.GetForegroundWindow()
    return bool(hwnd and win32process.GetWindowThreadProcessId(hwnd)[1] == pid)


def guard():
    if game():
        raise RuntimeError("CS2 açıkken bağlantı değiştirilemez.")


def cli(*args):
    result = sp.run(
        [str(CLI), *args],
        capture_output=True,
        timeout=9,
        creationflags=sp.CREATE_NO_WINDOW,
        check=False,
    )
    if result.returncode:
        raise RuntimeError("WARP komutu başarısız.")
    return result.stdout.decode(errors="replace")


def warp():
    s = cli("status")
    for state in ("Disconnected", "Connected"):
        if "update: " + state in s:
            return state == "Connected"
    raise RuntimeError("WARP geçiş yapıyor.")


def switch(on):
    guard()
    cli("connect" if on else "disconnect")
    count = 0
    for _ in range(22):
        time.sleep(1)
        try:
            count = count + 1 if warp() == on else 0
        except RuntimeError:
            count = 0
        if count >= 3:
            return
    raise RuntimeError("WARP bağlantısı doğrulanamadı.")


def route(on):
    if not on:
        return "Normal"
    m = re.search(r"(?im)^\s*Colo:\s*([A-Z]{3})\b", cli("tunnel", "stats"))
    return "WARP " + (m[1] if m else "?")


def monitor():
    for i in range(32):
        dev = api.EnumDisplayDevices(None, i)
        if dev.StateFlags & con.DISPLAY_DEVICE_PRIMARY_DEVICE:
            return dev.DeviceName, api.EnumDisplayDevices(dev.DeviceName, 0).DeviceID
    raise RuntimeError("Ana ekran bulunamadı.")


def displays():
    result = {}
    for handle, _, _ in api.EnumDisplayMonitors():
        info = api.GetMonitorInfo(handle)
        name = info["Device"]
        try:
            dev = api.EnumDisplayDevices(name, 0)
        except api.error:
            continue
        token = hashlib.sha256((name + "|" + dev.DeviceID).encode()).hexdigest()[:24]
        result[token] = (name, dev.DeviceID)
    return result


def resolve(token):
    if not token:
        return monitor()
    device = displays().get(token)
    if not device:
        raise RuntimeError("Seçilen ekran bağlı değil. Ekran seçimini kontrol edin.")
    return device


def game_display(pid):
    hwnd = win32gui.GetForegroundWindow()
    if not hwnd or win32process.GetWindowThreadProcessId(hwnd)[1] != pid:
        return None
    handle = api.MonitorFromWindow(hwnd, con.MONITOR_DEFAULTTONEAREST)
    name = api.GetMonitorInfo(handle)["Device"]
    return next((k for k, v in displays().items() if v[0] == name), None)


def mode(d):
    return f"{d.PelsWidth}×{d.PelsHeight} · {d.DisplayFrequency} Hz"


def current(token=""):
    return mode(api.EnumDisplaySettings(resolve(token)[0] if token else None, -1))


def modes(token=""):
    name = resolve(token)[0] if token else None
    values = {}
    for i in range(10000):
        try:
            d = api.EnumDisplaySettings(name, i)
        except api.error:
            break
        if (
            d.BitsPerPel == 32
            and d.PelsWidth >= 1024
            and d.PelsHeight >= 720
            and d.DisplayFrequency >= 50
            and not d.DisplayFlags & 2
        ):
            values[mode(d)] = d
    return values


def display(value, test=False, token=""):
    d = modes(token).get(value)
    if d is None:
        raise RuntimeError("Seçilen ekran modu artık mevcut değil.")
    d.Fields = (
        con.DM_PELSWIDTH
        | con.DM_PELSHEIGHT
        | con.DM_DISPLAYFREQUENCY
        | con.DM_BITSPERPEL
    )
    if (
        api.ChangeDisplaySettingsEx(resolve(token)[0], d, con.CDS_TEST if test else 0)
        != 0
    ):
        raise RuntimeError("Windows ekran modunu kabul etmedi.")


def vibrance(target=None, token=""):
    # NVAPI DVC Ex uses a signed driver range. Resolve the selected display by name.
    ptr = ct.c_void_p
    nv = ct.CDLL(str(Path(os.environ["SystemRoot"]) / "System32" / "nvapi64.dll"))
    query = nv.nvapi_QueryInterface
    query.argtypes = [ct.c_uint]
    query.restype = ptr

    def call(code, types, *args):
        addr = query(code)
        if not addr or ct.CFUNCTYPE(ct.c_int, *types)(addr)(*args):
            raise RuntimeError("NVIDIA Digital Vibrance kullanılamıyor.")

    call(0x0150E828, [])
    try:
        handle = ptr()
        call(
            0x35C29134, [ct.c_char_p, ptr], resolve(token)[0].encode(), ct.byref(handle)
        )
        data = (ct.c_int * 5)(0x10014)
        types = [ptr, ct.c_uint, ptr]
        call(0x0E45002D, types, handle, 0, data)
        _, level, low, high, _ = data
        if not low <= level <= high or high <= low:
            raise RuntimeError("NVIDIA renk aralığı geçersiz.")
        if target is not None:
            if not 0 <= target <= 100:
                raise ValueError("Renk aralık dışında.")
            data[1] = round(low + (high - low) * target / 100)
            call(0x4A82C2B1, types, handle, 0, data)
        return round((level - low) * 100 / (high - low))
    finally:
        call(0xD22BDD7E, [])


GUID = r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}"


def powercfg(*args):
    raw = sp.check_output(
        [str(Path(os.environ["SystemRoot"]) / "System32" / "powercfg.exe"), *args],
        creationflags=sp.CREATE_NO_WINDOW,
        timeout=5,
        stderr=sp.STDOUT,
    )
    try:
        return raw.decode("utf8")
    except UnicodeDecodeError:
        return raw.decode("oem", errors="replace")


def plans():
    return {
        guid.lower(): name
        for guid, name in re.findall(rf"({GUID})\s+\((.*)\)", powercfg("/list"))
    }


def power():
    m = re.search(GUID, powercfg("/getactivescheme"))
    if not m:
        raise RuntimeError("Etkin güç planı okunamadı.")
    return m[0].lower()


def set_power(guid):
    if guid not in plans():
        raise RuntimeError("Güç planı bulunamadı.")
    powercfg("/setactive", guid)
