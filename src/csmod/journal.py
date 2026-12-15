import hashlib
import json
import os
from pathlib import Path

import psutil
import win32serviceutil as svc

from csmod import system_options as system
from csmod import windows as win
from csmod.profiles import APPS, PAUSABLE, SERVICES, custom_allowed

ROOT = Path(os.environ["LOCALAPPDATA"]) / "CSMod"


def process_key(kind, p):
    return f"{kind}:{p.pid}:{p.create_time()}:{p.name()}"


def path_id(path):
    return hashlib.sha256(os.path.normcase(os.path.abspath(path)).encode()).hexdigest()


def custom_process(key):
    _, pid, stamp, signature = key.split(":")
    proc = psutil.Process(int(pid))
    if proc.create_time() != float(stamp):
        raise psutil.NoSuchProcess(proc.pid)
    path = proc.exe()
    if (
        proc.username() != psutil.Process().username()
        or not custom_allowed(path)
        or path_id(path) != signature
    ):
        raise ValueError("Uygulama kimliği değişti.")
    return proc


def process(key):
    _, pid, stamp, name = key.split(":")
    allowed = PAUSABLE if key.startswith("Askı:") else (*APPS, "cs2.exe")
    if name.lower() not in {a.lower() for a in allowed}:
        raise ValueError("Bilinmeyen uygulama")
    p = psutil.Process(int(pid))
    if p.create_time() != float(stamp) or p.name() != name:
        raise psutil.NoSuchProcess(p.pid)
    return p


def pausable(key):
    p = process(key)
    if (
        p.name().lower() not in {n.lower() for n in PAUSABLE}
        or p.username() != psutil.Process().username()
    ):
        raise ValueError("Uygulama askıya alınamaz.")
    return p


def service(key):
    name = key.split(":")[1]
    if name not in SERVICES:
        raise ValueError("Bilinmeyen hizmet")
    return name


def display_key(kind, token):
    return f"{kind}@{token}" if token else kind


def identity(key):
    return list(win.resolve(key.partition("@")[2]))


def read(key):
    if key == "GPU gücü":
        return system.gpu_power()
    if key.startswith(("parking@", "usb@")):
        return system.power_option(key)
    if key.startswith("NVIDIA@"):
        return win.vibrance(token=key.split("@")[1])
    if key.startswith("Ekran@"):
        return win.current(key.split("@")[1])
    if key == "Güç planı":
        return win.power()
    if key == "WARP":
        return win.warp()
    if key == "NVIDIA":
        return win.vibrance()
    if key == "Ekran":
        return win.current()
    if key.startswith("Askı:"):
        return pausable(key).status() == psutil.STATUS_STOPPED
    if key.startswith("Hizmet:"):
        return svc.QueryServiceStatus(service(key))[1]
    if key.startswith("Özel:"):
        return int(custom_process(key).nice())
    if key.startswith("CPU:"):
        return process(key).cpu_affinity()
    if key.startswith("Öncelik:"):
        return int(process(key).nice())
    raise ValueError("Geçersiz kayıt")


def write(key, value):
    if key == "GPU gücü":
        system.gpu_power(value)
    elif key.startswith(("parking@", "usb@")):
        system.power_option(key, value)
    elif key == "Güç planı":
        win.set_power(value)
        if win.power() != value:
            raise RuntimeError("Güç planı doğrulanamadı.")
        return
    elif key == "WARP":
        win.switch(value)
    elif key.startswith("NVIDIA@"):
        win.vibrance(value, key.split("@")[1])
    elif key.startswith("Ekran@"):
        win.display(value, token=key.split("@")[1])
    elif key == "NVIDIA":
        win.vibrance(value)
    elif key == "Ekran":
        win.display(value)
    elif key.startswith("Askı:"):
        p = pausable(key)
        if value:
            p.suspend()
        else:
            p.resume()
    elif key.startswith("Hizmet:"):
        name = service(key)
        if value == 4:
            svc.StartService(name)
        else:
            svc.StopService(name)
        svc.WaitForServiceStatus(name, value, 10)
    elif key.startswith("Özel:"):
        if value not in (
            psutil.NORMAL_PRIORITY_CLASS,
            psutil.ABOVE_NORMAL_PRIORITY_CLASS,
            psutil.BELOW_NORMAL_PRIORITY_CLASS,
        ):
            raise ValueError("Geçersiz öncelik.")
        custom_process(key).nice(value)
    elif key.startswith("CPU:"):
        process(key).cpu_affinity(value)
    elif key.startswith("Öncelik:"):
        process(key).nice(value)
    else:
        raise ValueError("Geçersiz kayıt")
    if read(key) != value:
        raise RuntimeError(f"{key} doğrulanamadı.")


class Journal:
    def __init__(self, folder=ROOT):
        self.path = folder / "session.json"
        self.audit = {}
        self.owner = None
        self.entries = (
            json.loads(self.path.read_text(encoding="utf8"))
            if self.path.exists()
            else {}
        )

    def summary(self):
        return [
            [
                (
                    "Özel uygulama"
                    if key.startswith("Özel:")
                    else key.split(":")[0] + " · " + key.split(":")[-1]
                    if ":" in key
                    else key.split("@")[0]
                ),
                *values,
            ]
            for key, values in self.audit.items()
        ]

    def flush(self):
        if not self.entries:
            self.path.unlink(missing_ok=True)
            return
        tmp = self.path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf8") as f:
            json.dump(self.entries, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(self.path)

    def set(self, key, value, restore=None, *, watch=None):
        old = read(key)
        if old == value and restore is None:
            if key not in self.entries:
                self.audit[key] = (old, value, old, "Zaten uygun")
            return
        item = self.entries.setdefault(key, {"before": old, "after": old})
        if self.owner:
            item["owner"] = self.owner
        if key.partition("@")[0] in ("NVIDIA", "Ekran") and item.setdefault(
            "monitor", identity(key)
        ) != identity(key):
            raise RuntimeError("Ekran kimliği değişti.")
        if old != item["after"]:
            raise RuntimeError(f"{key} dışarıdan değiştirildi.")
        if watch is not None:
            item["watch"] = watch
        item["previous"] = old
        item["after"] = value
        if restore is not None:
            item["restore"] = restore
        self.flush()
        if old != value:
            write(key, value)
        self.audit[key] = (item["before"], value, None, "Uygulandı")
        item.pop("previous", None)
        self.flush()

    def restore(self, log, completed=False, only=None):
        for key, item in reversed(list(self.entries.items())):
            if only is not None and key != only:
                continue
            result = "Doğrulandı"
            final = None
            try:
                if key == "WARP":
                    win.guard()
                if "monitor" in item and item["monitor"] != identity(key):
                    raise RuntimeError("Ekran kimliği değişti.")
                old = read(key)
                target = (
                    item.get("restore", item["before"]) if completed else item["before"]
                )
                final = old
                if old != target:
                    if old in (item["after"], item.get("previous")):
                        write(key, target)
                        final = read(key)
                        if final != target:
                            raise RuntimeError("Geri yükleme doğrulanamadı.")
                    elif key.startswith("Hizmet:") and old in (2, 3):
                        raise RuntimeError("Hizmet geçiş halinde.")
                    else:
                        result = "Harici değişiklik korundu"
                        log(key + " · dışarıdan yapılan değişiklik korundu")
            except psutil.NoSuchProcess:
                result = "İşlem kapandı"
            except Exception as exc:  # noqa: BLE001 - keep restoring unrelated settings
                self.audit[key] = (
                    item.get("before"),
                    item.get("after"),
                    final,
                    "Bekliyor",
                )
                log(f"{key} · geri yükleme bekliyor: {exc}")
                continue
            self.audit[key] = (item["before"], item["after"], final, result)
            del self.entries[key]
            self.flush()
        return not self.entries if only is None else only not in self.entries
