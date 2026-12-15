import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import QLockFile, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QInputDialog,
    QMenu,
    QMessageBox,
    QSystemTrayIcon,
    QWidget,
)

from csmod import optimize, overview, recovery, updates
from csmod import windows as win
from csmod.journal import ROOT
from csmod.network import nic
from csmod.network.loadtest import LIMITS
from csmod.profiles import DEFAULT, Profiles
from csmod.session import Session, watchdog
from csmod.theme import STYLE, Number, Toggle, icon
from csmod.video import ping_limit
from csmod.views import Views


def device_profile():
    resolution, _, rate, _ = win.current().split()
    try:
        color = win.vibrance()
    except (RuntimeError, OSError, win.api.error):
        color = 50
    return {
        **DEFAULT,
        "resolution": resolution,
        "ping": ping_limit() or DEFAULT["ping"],
        "hz": int(rate),
        "game": color,
        "desktop": color,
        "fixed": False,
        "priority": "Değiştirme",
    }


class App(QWidget, Views):
    default_profile = staticmethod(device_profile)
    event_received = Signal(str, object)

    def __init__(self, folder=ROOT):
        super().__init__()
        self.folder = folder
        self.db = Profiles(folder / "profiles.json")
        if not self.db.path.exists():
            self.db.items[self.db.active] = device_profile()
        self.job = None
        self.pool = ThreadPoolExecutor(2)
        self.loading = True
        self.dirty = False
        self.running = False
        self.recover_at_start = folder == ROOT and (folder / "session.json").exists()
        self.setWindowTitle("CSMod  /  " + updates.VERSION)
        self.setWindowIcon(icon("logo"))
        area = self.screen().availableGeometry()
        self.resize(min(1170, area.width() - 26), min(842, area.height() - 50))
        self.setMinimumSize(min(958, area.width() - 30), min(610, area.height() - 55))
        self.build()
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.tray.setToolTip("CSMod")
        menu = QMenu(self)
        menu.addAction("CSMod’u aç", self.reveal)
        self.resume_action = menu.addAction(
            "Askıdaki uygulamaları devam ettir", self.resume_apps
        )
        self.resume_action.setEnabled(False)
        menu.addAction("Çıkış", self.close)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda reason: (
                self.reveal()
                if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick)
                else None
            )
        )
        self.tray.show()
        self.event_received.connect(self.receive)
        self.load()
        self.readings()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(1800)
        if self.repo and getattr(sys, "frozen", False):
            QTimer.singleShot(
                500, lambda: self.check_version(True) if self.repo else None
            )
        self.poll()

    def reveal(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def load(self):
        self.loading = True
        p = self.db.items[self.db.active]
        self.protected_names = list(p["protect"])
        self.custom_apps.clear()
        for path in p["custom"]:
            self.custom_apps.addItem(Path(path).name, path)
        if p["custom"]:
            self.custom_apps.setCurrentIndex(0)
        index = self.display_choice.findData(p["display_id"])
        if index < 0:
            self.display_choice.addItem("Kayıtlı ekran bağlı değil", p["display_id"])
            index = self.display_choice.count() - 1
        self.display_choice.setCurrentIndex(index)
        index = self.power_choice.findData(p["power"])
        if index < 0:
            self.power_choice.addItem("Kayıtlı plan bulunamadı", p["power"])
            index = self.power_choice.count() - 1
        self.power_choice.setCurrentIndex(index)
        self.profiles.clear()
        self.profiles.addItems(list(self.db.items))
        self.profiles.setCurrentText(self.db.active)
        for k, w in self.controls.items():
            if isinstance(w, Toggle):
                w.setChecked(p[k])
            elif isinstance(w, Number):
                w.setValue(p[k])
            elif k == "hz":
                self.rates()
                w.setCurrentText(str(p[k]) + " Hz")
            else:
                w.setCurrentText(p[k])
        for k, group in self.lists.items():
            for name, w in group.items():
                w.setChecked(name in p[k])
        self.loading = False
        self.changed()

    def values(self):
        p = {
            "power": self.power_choice.currentData(),
            "display_id": self.display_choice.currentData(),
        }
        p["protect"] = list(self.protected_names)
        p["custom"] = [
            self.custom_apps.itemData(i) for i in range(self.custom_apps.count())
        ]
        for k, w in self.controls.items():
            if isinstance(w, Toggle):
                p[k] = w.isChecked()
            elif isinstance(w, Number):
                p[k] = w.value()
            elif k == "hz":
                p[k] = int((w.currentText() or "60").split()[0])
            else:
                p[k] = w.currentText()
        for k, group in self.lists.items():
            p[k] = [name for name, w in group.items() if w.isChecked()]
        return p

    def changed(self, *args):
        if self.loading:
            return
        p = self.values()
        self.sync_running()
        self.regional_view()
        self.dirty = p != self.db.items[self.db.active]
        self.saved.setEnabled(self.dirty)
        self.saved.setText("  Kaydet" if self.dirty else "  Kayıtlı")
        self.headline.setText(self.db.active)
        self.update_benefit(p)
        self.rule_count.setText(
            f"  /   {len(p['pause'])} askıya alma    ·    {len(p['background']) + len(p['custom'])} öncelik    ·    {len(p['services'])} hizmet"
        )
        for (w, d), (title, note) in zip(
            self.stats,
            [
                (
                    "Otomatik rota" if p["warp"] else "Mevcut rota",
                    f"Ping sınırı  ·  {p['ping']} ms",
                ),
                (
                    f"{len(p['excluded']) + int(p['cpu'])} CPU kapalı"
                    if p["excluded"]
                    else ("CS2’de CPU 0 kapalı" if p["cpu"] else "Varsayılan CPU"),
                    "Öncelik  ·  " + p["priority"],
                ),
                (
                    "Canlılık %" + str(p["game"]) if p["color"] else "Mevcut renk",
                    f"{p['resolution']}  ·  {p['hz']} Hz"
                    if p["screen"]
                    else "Windows modu korunur",
                ),
            ],
        ):
            w.setText(title)
            d.setText(note)
        for k in ("follow_color", "game", "focus", "fixed"):
            self.controls[k].setEnabled(p["color"])
        self.controls["desktop"].setEnabled(p["color"] and p["fixed"])
        self.controls["focus_mode"].setEnabled(p["screen"])
        for key in ("region", "interval"):
            self.controls[key].setEnabled(p["track"])

    def commit(self, func):
        try:
            func()
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "CSMod", str(exc))
            return False
        self.load()
        self.status.setText("Profil kaydedildi")
        return True

    def save(self):
        p = self.values()
        if len(p["excluded"]) + int(p["cpu"]) >= len(self.lists["excluded"]) + 1:
            QMessageBox.warning(
                self, "İşlemci", "En az bir mantıksal işlemci açık kalmalı."
            )
            return False
        return self.commit(lambda: self.db.save(self.values()))

    def leave(self):
        if not self.dirty:
            return True
        res = QMessageBox.question(
            self,
            "CSMod",
            "Değişiklikler kaydedilsin mi?",
            QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
        )
        return res == QMessageBox.No or (res == QMessageBox.Yes and self.save())

    def select(self, index):
        name = self.profiles.itemText(index)
        self.profiles.setCurrentText(self.db.active)
        if name != self.db.active and self.leave():
            self.commit(lambda: self.db.select(name))

    def manage(self):
        menu = QMenu(self)
        for title in ("Yeni profil", "Kopyala", "Yeniden adlandır", "Sil"):
            menu.addAction(title, lambda checked=False, t=title: self.named(t))
        menu.addSeparator()
        menu.addAction("İçe aktar…", lambda: self.transfer(False))
        menu.addAction("Dışa aktar…", lambda: self.transfer(True))
        menu.exec(self.profiles.mapToGlobal(self.profiles.rect().bottomLeft()))

    def named(self, action):
        if not self.leave():
            return
        if action == "Sil":
            if (
                QMessageBox.question(self, "Sil", self.db.active + " silinsin mi?")
                == QMessageBox.Yes
            ):
                self.commit(self.db.delete)
            return
        name, ok = QInputDialog.getText(
            self,
            action,
            "Profil adı",
            text=self.db.active if action == "Yeniden adlandır" else "",
        )
        if ok:
            self.commit(
                lambda: self.db.save(
                    device_profile()
                    if action == "Yeni profil"
                    else self.db.items[self.db.active],
                    name,
                    action != "Yeniden adlandır",
                )
            )

    def summary(self, p):
        return "\n".join(
            [
                "Ağ  ·  "
                + (
                    "WARP denemeleri bağlantıyı kısa süre kesebilir"
                    if p["warp"]
                    else "Mevcut bağlantı"
                ),
                "İşlemci  ·  "
                + ("CS2’de CPU 0 kapalı" if p["cpu"] else "Varsayılan CPU")
                + "  /  "
                + p["priority"],
                "Ek kapalı işlemciler  ·  "
                + (", ".join(map(str, p["excluded"])) or "Yok"),
                "Canlılık  ·  "
                + (
                    f"Oyun %{p['game']}  /  "
                    + (f"Masaüstü %{p['desktop']}" if p["fixed"] else "Önceki değer")
                    if p["color"]
                    else "Korunur"
                ),
                "Ekran  ·  " + self.display_choice.currentText(),
                "Windows  ·  "
                + (f"{p['resolution']}  /  {p['hz']} Hz" if p["screen"] else "Korunur"),
                "Önceliği düşürülecekler  ·  " + (", ".join(p["background"]) or "Yok"),
                "Güç planı  ·  " + self.power_choice.currentText(),
                "Deneysel  ·  "
                + (
                    ", ".join(
                        self.controls[k].accessibleName()
                        for k in ("unpark", "nv_max", "usb_awake", "fast_cores")
                        if p[k]
                    )
                    or "Yok"
                ),
                "Özel uygulamalar  ·  "
                + (", ".join(Path(x).name for x in p["custom"]) or "Yok"),
                "Korunanlar  ·  " + (", ".join(p["protect"]) or "Yok"),
                "Başlarken kapatma isteği  ·  " + (", ".join(p["close_apps"]) or "Yok"),
                "Yeni işlemleri izle  ·  " + ("Açık" if p["watch_apps"] else "Kapalı"),
                "Askıya alınacaklar  ·  " + (", ".join(p["pause"]) or "Yok"),
                "FPS  ·  "
                + (
                    f"{p['delay']} sn sonra {p['duration']} sn"
                    if p["fps"]
                    else "Kapalı"
                ),
                "Ağ takibi  ·  " + (p["region"] if p["track"] else "Kapalı"),
                "Durdurulacak hizmetler  ·  " + (", ".join(p["services"]) or "Yok"),
            ]
        )

    def preview(self):
        overview.show(self)

    def poll(self):
        if self.isVisible() and not self.isMinimized() and not self.job:
            self.live_strip.sample()
        self.running = bool(win.game())
        pending = (self.folder / "session.json").exists() and not self.job
        self.pending.setVisible(bool(pending))
        if (
            self.recover_at_start
            and pending
            and not self.running
            and QApplication.activeModalWidget() is None
        ):
            self.recover_at_start = False
            self.start("restore")
            return
        self.badge.setText("●   " + ("CS2 açık" if self.running else "Masaüstü"))
        self.quick_edit.setEnabled(not self.job)
        self.quick.setEnabled(not self.job and not pending and not self.running)
        self.launch.setEnabled(not self.job and not pending and not self.running)
        for btn in (self.scan_btn, self.mtu_btn):
            btn.setEnabled(not self.job and not self.running and not pending)
        self.load_btn.setEnabled(not self.job and not self.running and not pending)
        self.measure.setEnabled(not self.job and not self.running and not pending)
        self.check_capture.setEnabled(
            not self.job
            and not self.running
            and not pending
            and self.download_btn.isEnabled()
        )
        if (
            not self.job
            and self.running
            and QApplication.activeModalWidget() is None
            and not pending
            and not self.dirty
            and self.db.items[self.db.active]["auto"]
        ):
            self.start("attach")
        if pending:
            self.status.setText(
                "Önceki oturumdan kalan ayarlar var. Geri yükle düğmesini kullanın."
            )

    def edit_card(self, key):
        d = self.cards.currentData()
        if not d or self.job:
            return
        if self.running or (self.folder / "session.json").exists():
            QMessageBox.warning(
                self,
                "Ağ kartı",
                "Önce CS2’yi kapatın ve bekleyen oturumu geri yükleyin.",
            )
            return
        old = d["flags"][key]
        try:
            before = nic.saved(self.folder, d["id"], key)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Yedek", str(exc))
            return
        undo = before is not None
        mode = "Yedeği geri yükle" if undo else "Yedekle ve uygula"
        state = ["Kapalı", "Açık"]
        if (
            QMessageBox.question(
                self,
                mode,
                f"{d['name']} · {nic.OPTIONS[key]}\n{state[old]} → {state[before if undo else 1 - old]}\n\nBağlantı kesilebilir. Bu ayar oyun dışında da kalır. Devam edilsin mi?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            == QMessageBox.Yes
        ):
            self.start("nic", (d["id"], key, old, undo))

    def quick_settings(self):
        try:
            if optimize.configure(self, self.values(), edit=True) is not None:
                self.log("Otomatik optimizasyon seçimleri kaydedildi.")
        except OSError as exc:
            QMessageBox.warning(self, "Optimizasyon", str(exc))

    def start(self, action, options=None):
        quick = action == "optimize"
        if quick:
            action = "play"
        if self.job:
            return
        if action == "load":
            limit = LIMITS[self.load_limit.currentIndex()]
            region = self.load_region.currentText()
            if (
                QMessageBox.question(
                    self,
                    "Yük altında gecikme",
                    f"{region} için ping ölçülür. Cloudflare’a rastgele test verisi gönderilir. Toplam en fazla {2 * limit} MiB test verisi ve ek protokol trafiği kullanılır. Görüşme ve indirmeler etkilenebilir. Başlatılsın mı?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                != QMessageBox.Yes
            ):
                return
            if self.job or self.running:
                return
        if action == "restore" and win.game():
            QMessageBox.warning(self, "CSMod", "Geri yükleme için CS2’yi kapatın.")
            return
        if action == "play" and self.graphics.dirty():
            self.page(4)
            QMessageBox.information(
                self,
                "CS2 grafikleri",
                "Önce değişiklikleri CS2’ye uygulayın veya Yeniden oku ile geri alın.",
            )
            return
        if action == "play" and not quick and self.dirty and not self.save():
            return
        p = self.values()
        flags = None
        if quick:
            if win.game() or (self.folder / "session.json").exists():
                return
            try:
                flags = optimize.configure(self, p)
            except OSError as exc:
                QMessageBox.warning(self, "Optimizasyon", str(exc))
                return
            if flags is None or self.job or win.game():
                return
        if action == "play" and options:
            p.update(fps=True)
            p[options["field"]] = options["setting"]
        if (
            action == "play"
            and not quick
            and any(
                p[k]
                for k in (
                    "services",
                    "background",
                    "pause",
                    "custom",
                    "power",
                    "unpark",
                    "nv_max",
                    "usb_awake",
                    "fast_cores",
                    "warp",
                    "screen",
                )
            )
            and (
                QMessageBox.question(
                    self, "Profili uygula", self.summary(p) + "\n\nDevam edilsin mi?"
                )
                != QMessageBox.Yes
            )
        ):
            return
        close_approved = False
        if (
            action == "play"
            and p["close_apps"]
            and (flags is None or flags["background"])
        ):
            choice = QMessageBox.question(
                self,
                "Oyun öncesi kapatma",
                ", ".join(p["close_apps"])
                + "\n\nAçık pencerelerine kapatma isteği gönderilsin mi? Kaydedilmemiş çalışmalar etkilenebilir. Oyun sonunda yeniden açılmazlar. Hayır seçerseniz kapatmadan devam edilir.",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
                QMessageBox.No,
            )
            if choice == QMessageBox.Cancel:
                return
            close_approved = choice == QMessageBox.Yes
            if not close_approved:
                p["close_apps"] = []
        try:
            self.job = Session(p, self.event_received.emit, self.folder, self.db.active)
            self.job.quick = flags
            if action in ("attach", "play") and self.folder == ROOT:
                self.job.guard = recovery.Guard(self.folder)
            self.job.close_approved = close_approved
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Kurtarma", str(exc))
            return
        self.error = ""
        if action == "play" and options:
            self.job.report.update(options)
        if action == "load":
            self.job.load_options = (region, limit)
        self.stop_traffic()
        self.job.nic_options = (
            self.mtu_region.currentText() if action == "mtu" else options
        )
        self.action = action
        self.log(
            self.db.active
            + "  /  "
            + {
                "play": "Otomatik optimizasyon" if quick else "Başlatma",
                "measure": "Ölçüm",
                "capture_check": "PresentMon izin kontrolü",
                "scan": "Ağ kartları taranıyor",
                "mtu": "Yol MTU testi",
                "nic": "Ağ kartı değişikliği",
                "load": "Yük testi",
                "attach": "CS2 algılandı",
                "restore": "Kurtarma",
            }[action]
        )
        self.pending.hide()
        self.quick.setEnabled(False)
        self.quick_edit.setEnabled(False)
        self.launch.setEnabled(False)
        self.measure.setEnabled(False)
        self.profiles.setEnabled(False)
        self.manager.setEnabled(False)
        for b in self.report_actions:
            b.setEnabled(False)
        for i in range(1, 6):
            self.stack.widget(i).setEnabled(False)
        self.stop.setVisible(action in ("play", "measure", "load"))
        if action in ("play", "attach", "restore"):
            self.live_steps = {}
            self.steps_box.show()
            self.steps_text.setText("Profil hazırlanıyor")
            self.steps_title.setText("Oturum işlemleri")
            self.step_meter.setValue(0)
            if action == "play":
                self.page(0)
        self.status.setText("Hazırlanıyor…")
        task = self.pool.submit(self.job.run, action)
        task.add_done_callback(
            lambda f: self.event_received.emit("done", f.exception())
        )

    def resume_apps(self):
        if self.job:
            self.resume_action.setEnabled(False)
            self.job.resume_requested.set()

    def cancel(self):
        if self.job:
            self.job.cancel.set()
        self.stop.hide()
        self.status.setText("Geçerli adımın bitmesi bekleniyor…")

    def log(self, text):
        self.logs.appendPlainText(time.strftime("%H:%M:%S") + "   " + text)

    def receive(self, kind, data):
        if kind == "step":
            name, state, detail = data
            self.live_steps[name] = (state, detail)
            done = sum(
                k != "Geri yükleme" and s not in ("Çalışıyor", "Odak bekliyor", "Durdu")
                for k, (s, _) in self.live_steps.items()
            )
            self.step_meter.setValue(done)
            self.steps_title.setText(
                f"{name}  ·  {state}" + (f"  /  {detail}" if detail else "")
            )
            self.steps_text.setText(
                "     ".join(f"{k} · {s}" for k, (s, _) in self.live_steps.items())
            )
            return
        if kind == "update_download":
            self.finish_update(data)
            return
        if kind == "release":
            self.show_release(data)
            return
        if kind == "installed":
            self.download_btn.setEnabled(True)
            self.download_btn.setText(
                "PresentMon’u indir" if data else "PresentMon yüklü · Yeniden indir"
            )
            if data:
                QMessageBox.warning(self, "PresentMon", str(data))
            return
        if kind == "cards":
            self.set_cards(data)
            return
        if kind == "mtu":
            self.mtu_text.setText(data)
            self.log(data)
            return
        if kind == "load_result":
            self.load_result.setText(data)
            self.log(data)
            return
        if kind == "rows":
            self.readings()
            return
        if kind == "paused":
            self.resume_action.setEnabled(bool(data))
            return
        if kind == "active":
            self.stop.hide()
            self.status.setText(
                "Oyun profili etkin · CS2 kapanınca ayarlar geri yüklenecek"
            )
            self.log(self.status.text())
            if data and self.tray.isSystemTrayAvailable():
                self.hide()
        elif kind == "confirm":
            dlg = QMessageBox(
                QMessageBox.Question,
                "Ekran modu",
                data + " korunsun mu? 15 saniye içinde onaylayın.",
                QMessageBox.Yes | QMessageBox.No,
                self,
            )
            dlg.setDefaultButton(QMessageBox.No)
            QTimer.singleShot(15000, dlg.reject)
            pending_job = self.job
            answer = dlg.exec()
            if pending_job is self.job and pending_job is not None:
                if answer == QMessageBox.Yes:
                    pending_job.accept.set()
                else:
                    self.cancel()
        elif kind == "done":
            self.error = str(data) if data else self.error
            if self.action == "nic" and self.error:
                self.set_cards([])
                self.cards.setItemText(0, "Kartları yeniden tarayın")
            if self.job.active and not self.graphics.dirty():
                self.graphics.reload()
                if self.stack.currentIndex() == 0:
                    self.page(0)
            if self.job.active and not self.isVisible():
                self.reveal()
            if self.action in ("play", "attach", "restore"):
                self.steps_title.setText(
                    "Oturum · " + self.job.report.get("result", "Sonlandı")
                )
            self.resume_action.setEnabled(False)
            self.job = None
            self.stop.hide()
            self.profiles.setEnabled(True)
            self.manager.setEnabled(True)
            for b in self.report_actions:
                b.setEnabled(True)
            self.refresh_runs()
            if self.action in ("attach", "play") and not self.error:
                self.page(0)
            for i in range(1, 6):
                self.stack.widget(i).setEnabled(True)
            self.refresh_color()
            msg = self.error or (
                "Ölçüm tamamlandı"
                if self.action in ("measure", "load", "scan", "mtu")
                else (
                    "Ağ kartı ayarı doğrulandı"
                    if self.action == "nic"
                    else "Oturum tamamlandı"
                )
            )
            if self.action == "capture_check" and not self.error:
                msg = "PresentMon kayıt izni doğrulandı."
            self.status.setText(msg)
            self.log(msg)
            self.poll()
            if self.error and self.isVisible():
                QMessageBox.warning(self, "CSMod", self.error)
        else:
            self.log(data)
            if kind == "error":
                self.error = data
            if kind == "status":
                self.status.setText(data)

    def closeEvent(self, e):
        if self.updating:
            e.ignore()
            self.status.setText("Güncelleme indirilirken lütfen bekleyin.")
            return
        if self.job:
            e.ignore()
            if self.job.active and self.tray.isSystemTrayAvailable():
                self.hide()
            else:
                self.status.setText("Önce işlemin bitmesini bekleyin veya iptal edin.")
            return
        if (
            self.graphics.dirty()
            and QMessageBox.question(
                self,
                "CS2 grafikleri",
                "Uygulanmamış grafik değişiklikleri silinsin mi?",
            )
            != QMessageBox.Yes
        ):
            e.ignore()
            return
        if not self.leave():
            e.ignore()
            return
        self.stop_traffic()
        self.timer.stop()
        self.tray.hide()
        self.pool.shutdown(wait=False)
        e.accept()


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) == 5 and sys.argv[1] == "--recover-session":
        token = sys.argv[4]
        if len(token) == 32 and all(c in "0123456789abcdef" for c in token):
            recovery.supervise(int(sys.argv[2]), float(sys.argv[3]), token)
        return
    if (
        len(sys.argv) == 3
        and sys.argv[1] == "--watch"
        and len(sys.argv[2]) == 32
        and all(ch in "0123456789abcdef" for ch in sys.argv[2])
    ):
        watchdog(sys.argv[2])
        return
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    lock = QLockFile(str(ROOT / "app.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(15000 if sys.argv[1:] in (["--updated"], ["--traffic"]) else 0):
        QMessageBox.information(
            None,
            "CSMod",
            "CSMod zaten çalışıyor. Bildirim alanındaki simgeyi kontrol edin.",
        )
        return
    try:
        window = App()
    except (OSError, RuntimeError, ValueError, TypeError, win.api.error) as exc:
        QMessageBox.critical(None, "CSMod", str(exc))
        return
    window.show()
    if sys.argv[1:] == ["--traffic"]:
        window.open_apps()
    app.exec()
    lock.unlock()


if __name__ == "__main__":
    main()
