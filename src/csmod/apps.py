"""Profile rules and live, local process measurements."""

import os
import sys
import time
from collections import Counter
from pathlib import Path

import psutil
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QTreeWidget,
    QTreeWidgetItem,
)

from csmod import windows as win
from csmod.network.traffic import Traffic
from csmod.profiles import APPS, PAUSABLE, PROTECTED, custom_allowed
from csmod.theme import DIM, MINT, Choice, Toggle, button, label, layout

RULES = {"background": "Düşük öncelik", "pause": "Askıya al", "close_apps": "Kapat"}
KNOWN = {n.lower(): n for n in (*APPS, *PAUSABLE)}


def combine_rates(rates, previous, current):
    totals = {}
    for pid, (down, up) in rates.items():
        if pid not in current or current[pid] != previous.get(pid):
            continue
        name = current[pid][0]
        pair = totals.setdefault(name, [0.0, 0.0])
        pair[0] += down
        pair[1] += up
    return totals


def format_rate(value):
    if value is None:
        return "—"
    for unit in ("B/s", "KB/s", "MB/s", "GB/s"):
        if value < 1000 or unit == "GB/s":
            return (
                f"{value:.0f} {unit}"
                if unit == "B/s" or value >= 100
                else f"{value:.1f} {unit}"
            )
        value /= 1000


def suggestion(cpu, io, connections, locked):
    if locked:
        return "Korumayı sürdür"
    if cpu >= 3:
        return "CPU yüksek · önceliği düşürmeyi değerlendir"
    if io is not None and io >= 2:
        return "Yoğun G/Ç · indirme veya eşitlemeyi kontrol et"
    if connections >= 10:
        return "Çok sayıda TCP bağlantısı · indirmeleri kontrol et"
    return "Müdahale önerilmiyor"


def windows():
    ids = set()

    def visit(h, _):
        try:
            if win.win32gui.IsWindowVisible(h) and win.win32gui.GetWindowText(h):
                ids.add(win.win32process.GetWindowThreadProcessId(h)[1])
        except win.api.error:
            pass

    win.win32gui.EnumWindows(visit, None)
    return ids


def io_bytes(proc):
    try:
        data = proc.io_counters()
        return int(data.read_bytes + data.write_bytes)
    except (OSError, psutil.Error, TypeError, AttributeError):
        return None


class AppRow(QTreeWidgetItem):
    def __lt__(self, other):
        col = self.treeWidget().sortColumn()
        if col in (1, 2, 3, 4, 5, 6):
            return self.data(col, Qt.UserRole) < other.data(col, Qt.UserRole)
        return super().__lt__(other)


class Applications:
    def build_apps(self):
        self.group("Uygulama yönetimi")
        self.protected_names = []
        self.paths = {}
        self.app_metrics = {}
        self.sampled = []
        self.io_start = {}
        self.tcp_available = False
        self.traffic = Traffic()
        self.net_rates = {}
        self.net_owners = {}
        self.custom_apps = Choice()
        self.custom_apps.setParent(self)
        self.custom_apps.hide()
        for key, items in [
            ("pause", PAUSABLE),
            ("close_apps", PAUSABLE),
            ("background", APPS),
        ]:
            self.lists[key] = {}
            for name in items:
                w = QCheckBox(self)
                w.hide()
                self.lists[key][name] = w
                w.toggled.connect(
                    lambda checked, k=key, n=name: self.rule_changed(checked, k, n)
                )
        bar = layout()
        self.app_search = QLineEdit()
        self.app_search.setPlaceholderText("Uygulama ara")
        self.app_search.setClearButtonEnabled(True)
        bar.addWidget(self.app_search, 1)
        self.app_filter = Choice()
        self.app_filter.addItems(
            ["Tümü", "Çalışanlar", "Kurallı", "Korunanlar", "Öneriler"]
        )
        bar.addWidget(self.app_filter)
        bar.addWidget(button("EXE ekle", self.add_app))
        bar.addWidget(button("Yenile", self.refresh_apps))
        self.section.addLayout(bar)
        tree = self.app_stats = QTreeWidget()
        tree.setAccessibleName("Uygulama kuralları")
        tree.setRootIsDecorated(False)
        tree.setUniformRowHeights(True)
        tree.setAlternatingRowColors(True)
        tree.setFixedHeight(302)
        tree.setHeaderLabels(
            [
                "Uygulama",
                "CPU %",
                "MiB",
                "G/Ç MB/s",
                "TCP",
                "↓ İndir",
                "↑ Yükle",
                "Oyun kuralı",
            ]
        )
        tree.setStyleSheet("""QTreeWidget{background:#12141c;alternate-background-color:#161923;border:1px solid #303541;outline:none;font-size:13px}
        QTreeWidget::item{height:30px;padding:0 4px} QTreeWidget::item:selected{background:#342955;color:white}
        QHeaderView::section{background:#1e2230;color:#cbd3e8;font-size:12px;padding:6px;border:0;border-bottom:1px solid #394156}""")
        tree.header().setStretchLastSection(False)
        tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        for i, width in enumerate((60, 55, 80, 46, 89, 89, 115), 1):
            tree.setColumnWidth(i, width)
        tree.headerItem().setToolTip(
            3, "İşlem okuma ve yazma hızı. Disk dışı giriş ve çıkışları da içerir."
        )
        tree.headerItem().setToolTip(
            4, "Kurulu TCP bağlantılarının sayısı. UDP ve trafik hızı ölçülmez."
        )
        for col in (5, 6):
            tree.headerItem().setToolTip(
                col,
                "TCP ve UDP · son ölçüm aralığının ortalaması. Yerel aktarımlar dahil.",
            )
        tree.setSortingEnabled(True)
        tree.sortItems(1, Qt.DescendingOrder)
        self.section.addWidget(tree)
        self.traffic_note = label("Ağ hızları için ilk ölçüm bekleniyor", 12, DIM)
        self.traffic_note.setWordWrap(True)
        netline = layout()
        netline.addWidget(self.traffic_note, 1)
        self.traffic_admin = button(
            "Yönetici olarak yeniden aç", self.restart_for_traffic
        )
        netline.addWidget(self.traffic_admin)
        self.traffic_admin.hide()
        self.section.addLayout(netline)
        tree.currentItemChanged.connect(self.selection)
        self.app_filter.currentIndexChanged.connect(self.sync_running)
        self.app_search.textChanged.connect(self.sync_running)
        self.advice = label("Uygulama seçin", 13, DIM)
        self.advice.setWordWrap(True)
        self.section.addWidget(self.advice)
        bar = layout(gap=5)
        for key, title, attr in [
            ("protect", "Koru", "protect_btn"),
            ("background", "Önceliği düşür", "lower_btn"),
            ("pause", "Askıya al", "pause_btn"),
            ("close_apps", "Başlarken kapat", "exit_btn"),
            (None, "Sıfırla", "clear_btn"),
        ]:
            b = button(title, lambda k=key: self.choose_running(k))
            setattr(self, attr, b)
            bar.addWidget(b)
        bar.addStretch()
        self.close_btn = button("Şimdi kapat", self.close_running)
        bar.addWidget(self.close_btn)
        self.section.addLayout(bar)
        self.exit_btn.setToolTip(
            "Her başlatmada onayla normal kapatma isteği gönderilir. Çıkışta tekrar açılmaz."
        )
        self.pause_btn.setToolTip(
            "CS2 açıldığında duraklatır. İndirmeler ve görüşmeler kesilebilir."
        )
        self.clear_btn.setToolTip("Kuralı ve varsa özel EXE kaydını kaldırır.")
        self.protect_btn.setToolTip(
            "Otomatik optimizasyon dahil bu uygulamaya dokunma."
        )
        watch = Toggle()
        watch.setAccessibleName("Yeni işlemleri izle")
        watch.setToolTip(
            "CSMod ile başlatılan oyunda altı saniyede bir yeni işlemleri kontrol eder. Kapatma kuralını tekrar uygulamaz."
        )
        watch.toggled.connect(self.changed)
        self.controls["watch_apps"] = watch
        bar = layout()
        bar.addWidget(watch)
        bar.addWidget(
            label(
                "Oyun sırasında yeni işlemlere öncelik ve askıya alma kurallarını uygula",
                13,
                DIM,
            ),
            1,
        )
        self.section.addLayout(bar)
        self.cpu_timer = QTimer(self)
        self.cpu_timer.setSingleShot(True)
        self.cpu_timer.timeout.connect(self.app_usage)
        self.live_timer = QTimer(self)
        self.live_timer.timeout.connect(self.live_update)
        self.live_timer.start(3000)
        self.selection()

    def live_update(self):
        if (
            self.app_stats.isVisible()
            and not self.job
            and not self.cpu_timer.isActive()
            and not self.isMinimized()
        ):
            self.refresh_apps()
        elif not self.app_stats.isVisible() or self.job or self.isMinimized():
            self.stop_traffic()

    def restart_for_traffic(self):
        if (
            self.job
            or self.updating
            or self.dirty
            or self.graphics.dirty()
            or win.game()
        ):
            QMessageBox.information(
                self,
                "Ağ ölçümü",
                "Önce açık oturumu bitirin ve kaydedilmemiş değişiklikleri kontrol edin.",
            )
            return
        if not getattr(sys, "frozen", False):
            return
        try:
            os.startfile(sys.executable, "runas", "--traffic")
        except OSError as exc:
            self.status.setText("Yönetici olarak açılamadı · " + str(exc))
            return
        self.close()

    def stop_traffic(self):
        if self.traffic.handle.value:
            self.traffic.stop()
        self.net_owners = {}
        self.net_rates = {}
        self.traffic.error = None

    def sample_traffic(self):
        if not self.app_stats.isVisible() or self.job or self.isMinimized():
            self.stop_traffic()
            return
        if self.traffic.error or not self.traffic.start():
            code = self.traffic.error
            self.traffic_admin.setVisible(
                code == 5 and bool(getattr(sys, "frozen", False))
            )
            if self.traffic.handle.value:
                self.traffic.stop()
            self.traffic_note.setText(
                "Ağ hızları için CSMod’u yönetici olarak açın."
                if code == 5
                else f"Ağ ölçümü kullanılamıyor · Windows hata kodu {code}"
            )
            self.net_rates = {}
            return
        self.traffic_admin.hide()
        owners = {}
        for proc, name in self.sampled:
            try:
                if proc.is_running():
                    owners[proc.pid] = (name, proc.create_time())
            except psutil.Error:
                continue
        rates = self.traffic.sample(owners)
        self.net_rates = combine_rates(rates, self.net_owners, owners)
        self.net_owners = owners
        self.traffic_note.setText(
            "TCP + UDP  ·  Son aralığın ortalaması  ·  Yerel aktarımlar dahil"
            if rates
            else "İndirme ve yükleme ölçülüyor…"
        )

    def rule_changed(self, checked, key, name):
        if self.loading:
            return
        if checked:
            self.protected_names = [
                n for n in self.protected_names if n.lower() != name.lower()
            ]
            for group in RULES:
                if group != key and name in self.lists[group]:
                    self.lists[group][name].setChecked(False)
        self.changed()

    def custom_paths(self):
        return [self.custom_apps.itemData(i) for i in range(self.custom_apps.count())]

    def refresh_apps(self):
        user = psutil.Process().username()
        visible = windows()
        self.sampled = []
        self.io_start = {}
        self.paths = {}
        self.sample_start = time.monotonic()
        custom = {os.path.normcase(p) for p in self.custom_paths()}
        for proc in psutil.process_iter(["name"]):
            n = proc.info["name"] or ""
            low = n.lower()
            try:
                if not low.endswith(".exe") or proc.username() != user:
                    continue
                if proc.pid == os.getpid():
                    continue
                path = proc.exe()
                if (
                    low not in KNOWN
                    and low not in PROTECTED
                    and os.path.normcase(path) not in custom
                    and (proc.pid not in visible or not custom_allowed(path))
                ):
                    continue
                name = KNOWN.get(low, n)
                self.paths.setdefault(name, set()).add(path)
                proc.cpu_percent()
                self.io_start[proc.pid] = io_bytes(proc)
                self.sampled.append((proc, name))
            except (psutil.Error, OSError):
                continue
        self.sample_traffic()
        self.cpu_timer.start(1000)

    def app_usage(self):
        elapsed = max(0.1, time.monotonic() - getattr(self, "sample_start", 0))
        try:
            tcp = Counter(
                c.pid
                for c in psutil.net_connections(kind="tcp")
                if c.status == psutil.CONN_ESTABLISHED
            )
        except (OSError, psutil.Error):
            tcp = None
        totals = {}
        for proc, name in self.sampled:
            try:
                if not proc.is_running():
                    continue
                cpu = proc.cpu_percent() / (psutil.cpu_count() or 1)
                ram = proc.memory_info().rss / 1048576
                pid = proc.pid
                start = self.io_start.get(pid)
                end = io_bytes(proc)
                a = totals.setdefault(name, [0, 0, 0, 0, 0])
                a[0] += 1
                a[1] += cpu
                a[2] += ram
                if start is None or end is None:
                    a[3] = None
                elif a[3] is not None:
                    a[3] += max(0, end - start) / elapsed / 1000000
                a[4] += tcp[pid] if tcp is not None else 0
            except (psutil.Error, OSError):
                continue
        self.app_metrics = totals
        self.tcp_available = tcp is not None
        self.sync_running()

    def current_app(self):
        item = self.app_stats.currentItem()
        return item.text(0) if item and not item.isHidden() else None

    def mode(self, name):
        if name.lower() in PROTECTED:
            return "Sistem korumalı"
        if name.lower() in {x.lower() for x in self.protected_names}:
            return "Koru"
        for key, title in RULES.items():
            control = self.lists[key].get(name)
            if control and control.isChecked():
                return title
        if any(Path(p).name.lower() == name.lower() for p in self.custom_paths()):
            return "Özel öncelik"
        return "—"

    def sync_running(self, *args):
        if self.loading:
            return
        tree = self.app_stats
        old = self.current_app()
        scroll = tree.verticalScrollBar().value()
        tree.blockSignals(True)
        tree.setUpdatesEnabled(False)
        tree.setSortingEnabled(False)
        tree.clear()
        selected = None
        names = dict(KNOWN)
        for n in [
            *self.protected_names,
            *(Path(p).name for p in self.custom_paths()),
            *self.app_metrics,
        ]:
            names.setdefault(n.lower(), n)
        metrics = {k.lower(): v for k, v in self.app_metrics.items()}
        for n in sorted(names.values(), key=str.lower):
            if self.app_search.text().casefold() not in n.casefold():
                continue
            mode = self.mode(n)
            locked = mode in ("Sistem korumalı", "Koru")
            count, cpu, ram, io, tcp = metrics.get(n.lower(), (0, 0, 0, None, 0))
            advice = suggestion(cpu, io, tcp, locked)
            if not locked and mode != "—" and cpu >= 3:
                advice = (
                    "CPU yüksek · oyun kuralı uygulanınca kullanımı tekrar kontrol et"
                )
            down, up = self.net_rates.get(n, (0, 0))
            heavy = down >= 1_000_000 or up >= 250_000
            if heavy and not locked:
                advice = "Ağ trafiği yüksek · indirme ve eşitlemeyi kontrol et"
            if not (
                True,
                count,
                mode != "—",
                locked,
                count
                and not locked
                and (cpu >= 3 or (io or 0) >= 2 or tcp >= 10 or heavy),
            )[self.app_filter.currentIndex()]:
                continue
            vals = [
                n,
                f"{cpu:.1f}",
                f"{ram:.0f}",
                f"{io:.2f}" if io is not None else "—",
                str(tcp) if getattr(self, "tcp_available", False) else "—",
                *[format_rate(v) for v in self.net_rates.get(n, (None, None))],
                mode,
            ]
            if not count:
                vals[1:7] = ["—"] * 6
            item = AppRow(vals)
            for i, num in enumerate(
                (cpu, ram, io, tcp, *self.net_rates.get(n, (None, None))), 1
            ):
                item.setData(i, Qt.UserRole, num if count and num is not None else -1)
                item.setTextAlignment(i, Qt.AlignRight | Qt.AlignVCenter)
            item.setData(0, Qt.UserRole, advice)
            item.setToolTip(0, "\n".join(sorted(self.paths.get(n, []))) or n)
            item.setForeground(0, QColor("#edf2ff" if count else DIM))
            item.setForeground(7, QColor("#76dbbd" if locked else MINT))
            tree.addTopLevelItem(item)
            if n == old:
                selected = item
        tree.setSortingEnabled(True)
        if (
            not old
            and selected is None
            and tree.topLevelItemCount()
            and (self.app_metrics or self.app_search.text())
        ):
            selected = tree.topLevelItem(0)
        tree.setCurrentItem(selected)
        tree.verticalScrollBar().setValue(scroll)
        tree.setUpdatesEnabled(True)
        tree.blockSignals(False)
        self.selection()

    def selection(self, *args):
        name = self.current_app()
        editable = bool(name and name.lower() not in PROTECTED)
        paths = self.paths.get(name, set())
        custom = len(paths) == 1 and custom_allowed(next(iter(paths)))
        self.lower_btn.setEnabled(editable and (name in APPS or custom))
        self.pause_btn.setEnabled(editable and name in PAUSABLE)
        self.exit_btn.setEnabled(editable and name in PAUSABLE)
        self.protect_btn.setEnabled(editable)
        self.clear_btn.setEnabled(editable)
        self.close_btn.setEnabled(
            editable
            and self.mode(name) != "Koru"
            and name in self.app_metrics
            and (name in APPS or name in PAUSABLE)
        )
        if not name:
            self.advice.setText("Eşleşen uygulama yok.")
            return
        count = self.app_metrics.get(name, [0])[0]
        info = f"{count} işlem" if count else "Kapalı"
        note = (
            self.app_stats.currentItem().data(0, Qt.UserRole)
            if count
            else "Kural bir sonraki oyun için kaydedilir"
        )
        self.advice.setText(f"{name}  ·  {info}  ·  {note}")

    def choose_running(self, key):
        name = self.current_app()
        if not name or name.lower() in PROTECTED:
            return
        if key == "background" and name not in APPS:
            paths = self.paths.get(name, set())
            if len(paths) == 1:
                self.register_path(next(iter(paths)))
            return
        self.loading = True
        self.protected_names = [
            x for x in self.protected_names if x.lower() != name.lower()
        ]
        if key == "protect":
            self.protected_names.append(name)
        for i in reversed(range(self.custom_apps.count())):
            if Path(self.custom_apps.itemData(i)).name.lower() == name.lower():
                self.custom_apps.removeItem(i)
        for group in RULES:
            w = self.lists[group].get(name)
            if w:
                w.setChecked(group == key)
        self.loading = False
        self.changed()

    def add_app(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Uygulamayı seç", "", "Programlar (*.exe)"
        )
        if path:
            self.register_path(os.path.normpath(path))

    def register_path(self, path):
        name = Path(path).name
        if (
            not custom_allowed(path)
            or name.lower() in PROTECTED
            or self.custom_apps.count() >= 32
        ):
            QMessageBox.information(
                self,
                "Uygulama",
                "Hazır listedeki veya korunan uygulamalar eklenemez. En fazla 32 özel dosya seçilebilir.",
            )
            return
        if os.path.normcase(path) not in {
            os.path.normcase(p) for p in self.custom_paths()
        }:
            self.custom_apps.addItem(name, path)
        self.protected_names = [
            n for n in self.protected_names if n.lower() != name.lower()
        ]
        for k in RULES:
            w = self.lists[k].get(KNOWN.get(name.lower(), name))
            if w:
                w.setChecked(False)
        self.app_filter.setCurrentIndex(0)
        self.app_search.setText(name)
        self.changed()
        self.refresh_apps()

    def close_running(self):
        row = self.app_stats.currentItem()
        if not row:
            return
        name = row.text(0)
        if not self.close_btn.isEnabled():
            return
        targets = [p for p, n in self.sampled if n == name]
        if (
            not targets
            or QMessageBox.question(
                self,
                "Uygulamayı kapat",
                f"{name} için tüm açık pencerelere kapatma isteği gönderilsin mi? İndirmeler veya görüşmeler kesilebilir. Uygulama oyun sonunda yeniden açılmaz.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        count = win.request_close(targets, name)
        self.status.setText(
            f"{name} · {count} pencereye kapatma isteği gönderildi."
            if count
            else "Kapatılabilir pencere bulunamadı. İşlem zorla sonlandırılmadı."
        )
        self.refresh_apps()
