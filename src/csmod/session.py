import ctypes
import os
import subprocess
import sys
import threading
import time
import uuid

import psutil

from csmod import benchmark, optimize, reports
from csmod import windows as win
from csmod.journal import ROOT, Journal, display_key, identity, path_id, process_key
from csmod.monitor import Monitor
from csmod.network import loadtest, nic
from csmod.network.probes import Network


def watchdog(token):
    marker = ROOT / token
    marker.write_text("ready", encoding="utf8")
    for _ in range(180):
        if not marker.exists():
            return
        time.sleep(0.1)
    try:
        for key, item in Journal(ROOT).entries.items():
            if key.partition("@")[0] != "Ekran" or item.get("watch") != token:
                continue
            display_id = key.partition("@")[2]
            if (
                item["monitor"] == identity(key)
                and win.current(display_id) == item["after"]
                and marker.exists()
            ):
                win.display(item["before"], token=display_id)
    finally:
        marker.unlink(missing_ok=True)


class Session:
    def __init__(self, p, emit, folder=ROOT, name="Yerel profil"):
        self.quick = None
        self.p, self.folder = dict(p), folder
        self.report = reports.new(name, "")
        self.launch_time = None

        def dispatch(kind, data):
            if kind in ("log", "status", "error"):
                self.report["events"].append(
                    time.strftime("%H:%M:%S") + "   " + str(data)
                )
                self.report["events"] = self.report["events"][-200:]
            if kind == "log" and "atlandı" in data:
                self.report["skipped"] = True
            if kind == "error":
                self.report["error"] = str(data)
            emit(kind, data)

        self.emit = dispatch
        self.resume_requested = threading.Event()
        self.cancel = threading.Event()
        self.accept = threading.Event()
        self.j = Journal(folder)
        self.net = Network(folder, self.p, self.emit, self.check)
        self.active = False

    def checkpoint(self):
        try:
            reports.save(self.folder, self.report)
        except (OSError, ValueError) as exc:
            self.log("Rapor kaydedilemedi · " + str(exc))

    def log(self, text):
        self.emit("log", text)

    def check(self):
        if self.cancel.is_set():
            raise RuntimeError("İşlem iptal edildi.")

    def change(self, on):
        self.check()
        win.guard()
        self.emit("status", "WARP açılıyor" if on else "Doğrudan bağlantıya geçiliyor")
        self.j.set("WARP", on)

    def screen(self):
        target = f"{self.p['resolution']} · {self.p['hz']} Hz"
        token = self.p["display_id"]
        self.check()
        if target == win.current(token):
            return
        available = win.modes(token)
        if win.current(token) not in available or target not in available:
            raise RuntimeError("Ekran modu desteklenmiyor. Çözünürlük ve Hz seçin.")
        win.display(target, True, token)
        marker = self.folder / uuid.uuid4().hex
        command = [sys.executable]
        if not getattr(sys, "frozen", False):
            command += ["-m", "csmod.app"]
        child = subprocess.Popen(
            [*command, "--watch", marker.name],
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        for _ in range(120):
            if child.poll() is not None:
                raise RuntimeError("Ekran koruması başlatılamadı.")
            if marker.exists():
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("Ekran koruması başlatılamadı.")
        self.check()
        self.j.set(display_key("Ekran", token), target, watch=marker.name)
        self.emit("confirm", target)
        for _ in range(150):
            self.check()
            if child.poll() is not None:
                raise RuntimeError("Ekran koruması sona erdi.")
            if self.accept.wait(0.1):
                marker.unlink(missing_ok=True)
                return
        raise RuntimeError("Ekran onaylanmadı.")

    def optional(self, key, value):
        try:
            self.j.set(key, value)
            self.log(key + " · doğrulandı")
        except (
            OSError,
            RuntimeError,
            ValueError,
            psutil.Error,
            win.api.error,
            subprocess.SubprocessError,
        ) as exc:
            self.log(f"{key} atlandı · {exc}")

    def background(self):
        names = {name.lower() for name in self.p["background"]}
        custom = {path_id(x) for x in self.p["custom"]}
        custom_names = {os.path.basename(x).lower() for x in self.p["custom"]}
        custom_names.difference_update(n.lower() for n in self.p["pause"])
        if names or custom:
            for proc in psutil.process_iter(["name"]):
                name = (proc.info["name"] or "").lower()
                if name in names or name in custom_names:
                    try:
                        if name in custom_names:
                            signature = path_id(proc.exe())
                            if signature not in custom:
                                continue
                            key = f"Özel:{proc.pid}:{proc.create_time()}:{signature}"
                        else:
                            key = process_key("Öncelik", proc)
                        if (
                            proc.username() == psutil.Process().username()
                            and proc.nice()
                            in (
                                psutil.NORMAL_PRIORITY_CLASS,
                                psutil.ABOVE_NORMAL_PRIORITY_CLASS,
                            )
                        ):
                            self.optional(
                                key,
                                int(psutil.BELOW_NORMAL_PRIORITY_CLASS),
                            )
                    except psutil.Error:
                        continue
        for name in self.p["services"]:
            self.check()
            try:
                if psutil.win_service_get(name).status() == "running":
                    self.optional("Hizmet:" + name, 1)
            except psutil.Error as exc:
                self.log(str(exc))

    def pause_apps(self):
        paused = {name.lower() for name in self.p["pause"]}
        if paused:
            for proc in psutil.process_iter(["name"]):
                self.check()
                if (proc.info["name"] or "").lower() in paused:
                    try:
                        if (
                            proc.username() == psutil.Process().username()
                            and proc.status() != psutil.STATUS_STOPPED
                        ):
                            self.optional(process_key("Askı", proc), True)
                    except psutil.Error as exc:
                        self.log(f"Askıya alma atlandı · {exc}")
        self.emit("paused", any(k.startswith("Askı:") for k in self.j.entries))

    def resume_apps(self):
        self.resume_requested.clear()
        for key in reversed(list(self.j.entries)):
            if key.startswith("Askı:"):
                self.j.restore(self.log, only=key)
        remaining = any(k.startswith("Askı:") for k in self.j.entries)
        self.emit("paused", remaining)
        self.log(
            "Bazı uygulamalar için yeniden deneyin."
            if remaining
            else "Askıdaki uygulamalar devam ediyor."
        )

    def cpu(self, proc):
        disabled = set(self.p["excluded"])
        if self.p["cpu"]:
            disabled.add(0)
        if disabled:
            allowed = proc.cpu_affinity()
            mask = [i for i in allowed if i not in disabled]
            if not mask or (psutil.cpu_count() or 1) > 64:
                self.log("CPU seçimi atlandı · kullanılabilir işlemci grubu korunuyor.")
            elif mask != allowed:
                self.optional(process_key("CPU", proc), mask)
        level = {
            "Normal": psutil.NORMAL_PRIORITY_CLASS,
            "Normal üstü": psutil.ABOVE_NORMAL_PRIORITY_CLASS,
        }.get(self.p["priority"])
        if level:
            self.optional(process_key("Öncelik", proc), int(level))

    def colors(self, pid):
        p = self.p
        token = p["display_id"]
        if p["follow_color"]:
            found = win.game_display(pid)
            if found is None:
                if not hasattr(self, "color_key") or not p["focus"]:
                    return
                key = self.color_key
                focus = False
            else:
                key = display_key("NVIDIA", found)
                focus = True
        else:
            key = display_key("NVIDIA", token)
            focus = not p["focus"] or win.foreground(pid)
        previous = getattr(self, "color_key", None)
        if previous != key and previous and not self.j.restore(self.log, only=previous):
            raise RuntimeError("Önceki ekran rengi geri yüklenemedi.")
        if previous != key or focus != getattr(self, "focus", None):
            if focus or key in self.j.entries:
                target = (
                    p["game"]
                    if focus
                    else (p["desktop"] if p["fixed"] else self.j.entries[key]["before"])
                )
                self.j.set(key, target, p["desktop"] if p["fixed"] else None)
                self.log(f"NVIDIA · %{target}")
            self.color_key = key
            self.focus = focus

    def mode_focus(self, pid):
        key = display_key("Ekran", self.p["display_id"])
        if key not in self.j.entries:
            return
        focused = win.foreground(pid)
        if focused != getattr(self, "mode_active", True):
            target = (
                f"{self.p['resolution']} · {self.p['hz']} Hz"
                if focused
                else self.j.entries[key]["before"]
            )
            self.j.set(key, target)
            self.mode_active = focused
            self.log("Windows · " + target)

    def follow(self, attached):
        p = self.p
        limit = time.monotonic() + p["wait"]
        last = None
        color = p["color"]
        mode_focus = not attached and p["screen"] and p["focus_mode"]
        state = None
        while True:
            if self.resume_requested.is_set():
                self.resume_apps()
            proc = win.game()
            now = time.monotonic()
            if proc is None:
                if last is None:
                    if attached or now > limit:
                        raise RuntimeError("CS2 bulunamadı.")
                    self.check()
                elif now - last > p["grace"]:
                    return
            else:
                last = now
                try:
                    ident = (proc.pid, proc.create_time())
                    if state != ident:
                        if not self.active and not attached and p["pause"]:
                            self.pause_apps()
                        self.active = True
                        self.emit("active", p["tray"])
                        state = ident
                        try:
                            self.cpu(proc)
                        except psutil.AccessDenied:
                            self.log("İşlemci ayarları için yetki yok.")
                    try:
                        self.monitor.tick(proc, now)
                    except (OSError, RuntimeError, psutil.Error, win.api.error) as exc:
                        self.log("Ölçüm atlandı · " + str(exc))
                    if mode_focus:
                        try:
                            self.mode_focus(proc.pid)
                        except (
                            OSError,
                            RuntimeError,
                            ValueError,
                            win.api.error,
                        ) as exc:
                            mode_focus = False
                            self.log(f"Ekran geçişi atlandı · {exc}")
                    if color:
                        self.colors(proc.pid)
                except psutil.NoSuchProcess:
                    pass
                except (
                    OSError,
                    RuntimeError,
                    ValueError,
                    psutil.Error,
                    win.api.error,
                    subprocess.SubprocessError,
                ) as exc:
                    color = False
                    self.log(f"Oyun ayarı atlandı · {exc}")
            time.sleep(0.8)

    def quick_network(self):
        if not self.quick["network"]:
            return
        try:
            if win.CLI.exists():
                self.net.optimize(self.change)
                self.p["warp"] = True
            else:
                self.net.sample(None, "Mevcut bağlantı")
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
            self.check()
            win.guard()
            if "WARP" in self.j.entries and not self.j.restore(self.log, only="WARP"):
                raise RuntimeError(
                    "Bağlantı geri yüklenemedi. Başlatma durduruldu."
                ) from exc
            self.log(f"Rota seçimi atlandı · {exc}")
            if win.CLI.exists():
                try:
                    self.net.sample(None, "Mevcut bağlantı")
                except (
                    OSError,
                    RuntimeError,
                    ValueError,
                    subprocess.SubprocessError,
                ) as error:
                    self.check()
                    self.log(f"Ölçüm atlandı · {error}")

    def run(self, action):
        recording = action in ("play", "attach")
        if recording:
            self.report["action"] = (
                "CSMod ile başlatma" if action == "play" else "Steam’den algılandı"
            )
            if self.quick is not None:
                self.report["action"] = "Otomatik optimizasyon"
            self.monitor = Monitor(self)
            self.checkpoint()
        restore = action == "restore" or (
            action not in ("measure", "load", "scan", "mtu", "nic", "capture_check")
            and not self.j.entries
        )
        try:
            if action == "restore":
                return
            if action == "capture_check":
                win.guard()
                self.emit("status", "PresentMon kayıt izni kontrol ediliyor")
                benchmark.capture(self.folder, os.getpid(), 1, check_only=True)
                return
            if action in ("scan", "mtu", "nic"):
                win.guard()
                self.emit(
                    "status",
                    {
                        "scan": "Ağ kartları okunuyor",
                        "mtu": "Yol MTU ölçülüyor",
                        "nic": "Ayar ve yedek doğrulanıyor",
                    }[action],
                )
                if action == "mtu":
                    self.emit("mtu", nic.mtu(self.nic_options))
                elif action == "scan":
                    self.emit("cards", nic.scan())
                else:
                    if self.j.entries:
                        raise RuntimeError("Önce oturumu geri yükleyin.")
                    self.emit("cards", nic.change(self.folder, *self.nic_options))
                return
            if action == "load":
                result = loadtest.run(self, *self.load_options)
                self.check()
                tmp = self.folder / "loadtest.tmp"
                tmp.write_text(result, encoding="utf8")
                tmp.replace(self.folder / "loadtest.txt")
                self.emit("load_result", result)
                return
            if action == "measure":
                try:
                    on = win.warp()
                except (RuntimeError, OSError, subprocess.TimeoutExpired):
                    on = None
                self.net.sample(on)
                return
            if self.j.entries:
                raise RuntimeError("Önce bekleyen değişiklikleri geri alın.")
            p = self.p
            attached = action == "attach"
            if not attached:
                win.guard()
                if self.quick is not None:
                    self.emit("status", "Oturum ayarları hazırlanıyor")
                    p.update(optimize.prepare(p, self.quick, self.log))
                    if p["services"] and not ctypes.windll.shell32.IsUserAnAdmin():
                        self.log("Hizmetler atlandı · yönetici izni yok.")
                        p["services"] = []
                    self.check()
                if self.report.get("trial"):
                    self.emit("status", "PresentMon kayıt izni kontrol ediliyor")
                    benchmark.capture(self.folder, os.getpid(), 1, check_only=True)
                    self.check()
                    win.guard()
                if p["color"] and not p["follow_color"]:
                    try:
                        win.vibrance(token=p["display_id"])
                    except (OSError, RuntimeError, ValueError, win.api.error) as exc:
                        if self.quick is None:
                            raise
                        p["color"] = False
                        self.log(f"NVIDIA atlandı · {exc}")
                if p["services"] and not ctypes.windll.shell32.IsUserAnAdmin():
                    raise RuntimeError(
                        "Hizmet seçimi yönetici yetkisi gerektiriyor. Hizmetleri kaldırın veya yönetici olarak açın."
                    )
                if self.quick is not None:
                    self.quick_network()
                elif p["warp"]:
                    self.net.optimize(self.change)
                self.check()
                win.guard()
                if p["screen"]:
                    self.screen()
                if p["power"]:
                    self.optional("Güç planı", p["power"])
                self.background()
                self.check()
                win.guard()
                self.launch_time = time.monotonic()
                os.startfile("steam://rungameid/730")
                self.emit("status", "Steam başlatıldı · CS2 bekleniyor")
            if win.CLI.exists():
                try:
                    self.report["route"] = win.route(win.warp())
                except (OSError, RuntimeError, subprocess.SubprocessError):
                    self.report["route"] = "Belirsiz"
            if attached:
                self.log(
                    "Steam oturumu · ağ, ekran modu, güç planı ve arka plan ayarları korunuyor."
                )
            self.follow(attached)
        except (
            OSError,
            RuntimeError,
            ValueError,
            psutil.Error,
            win.api.error,
            subprocess.SubprocessError,
        ) as exc:
            self.emit("error", str(exc))
        finally:
            if restore:
                self.emit("status", "Ayarlar geri yükleniyor")
                try:
                    self.report["changed"] = [
                        "Özel uygulama önceliği"
                        if key.startswith("Özel:")
                        else (key.split(":")[0] + " · " + key.split(":")[-1])
                        if ":" in key
                        else key
                        for key, item in self.j.entries.items()
                        if "previous" not in item
                    ]
                    ok = self.j.restore(self.log, self.active)
                    self.report["restore"] = "Tamamlandı" if ok else "Bekliyor"
                finally:
                    if recording:
                        self.monitor.close()
                        self.report["result"] = (
                            "Hata / iptal"
                            if "error" in self.report
                            else (
                                "Tamamlandı"
                                if self.report.get("restore") == "Tamamlandı"
                                else "Kurtarma gerekli"
                            )
                        )
                        self.checkpoint()
