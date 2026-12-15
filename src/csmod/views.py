import os
import subprocess
import time
from pathlib import Path

import psutil
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QPlainTextEdit,
    QProgressBar,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QWidget,
)

from csmod import benchmark, updates
from csmod import system_options as system
from csmod import windows as win
from csmod.analysis_page import Analysis
from csmod.apps import Applications
from csmod.charts import LiveStrip
from csmod.graphics import Graphics
from csmod.network import nic, selection
from csmod.network.loadtest import LIMITS
from csmod.network.probes import NODES, Network
from csmod.profiles import SERVICES
from csmod.theme import (
    DIM,
    MINT,
    Choice,
    Number,
    Toggle,
    button,
    icon,
    label,
    layout,
    panel,
)
from csmod.video import ping_limit

PAGES = [
    "Genel bakış",
    "Ağ ve rota",
    "Performans",
    "Ekran ve renk",
    "CS2 grafikleri",
    "Oturum",
    "Geçmiş",
    "Raporlar",
]
ICONS = ["home", "net", "cpu", "screen", "graphics", "settings", "log", "pulse"]


class ArenaBanner(QWidget):
    def __init__(self):
        super().__init__()
        self.art = QPixmap(str(Path(__file__).parent / "assets" / "arena.png"))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        clip = QPainterPath()
        clip.addRoundedRect(self.rect(), 2, 2)
        painter.setClipPath(clip)
        painter.fillRect(self.rect(), Qt.black)
        if not self.art.isNull():
            width = max(round(self.width() * 0.76), self.height() * 3)
            height = round(width * self.art.height() / self.art.width())
            painter.fillRect(self.rect(), self.art.toImage().pixelColor(0, 0))
            painter.drawPixmap(
                self.width() - width,
                (self.height() - height) // 2,
                width,
                height,
                self.art,
            )
        painter.end()


class Views(Analysis, Applications):
    def build(self):
        root = layout(self, gap=0)
        sidebar = QFrame()
        sidebar.setObjectName("side")
        sidebar.setFixedWidth(202)
        root.addWidget(sidebar)
        side = layout(sidebar, True, 13, 4)
        brand = layout(gap=8)
        mark = label()
        logo = QPixmap(str(Path(__file__).parent / "assets" / "csmod-logo.png"))
        mark.setPixmap(logo.scaledToHeight(38, Qt.SmoothTransformation))
        brand.addWidget(mark)
        brand.addStretch()
        side.addSpacing(5)
        side.addLayout(brand)
        side.addSpacing(8)
        side.addWidget(label("  AKTİF PROFİL", 11, DIM, 700))
        self.profiles = Choice()
        self.profiles.activated.connect(self.select)
        side.addWidget(self.profiles)
        self.manager = button("Profilleri yönet", self.manage, "flat")
        side.addWidget(self.manager)
        side.addSpacing(3)
        self.nav = []
        for i, title in enumerate(PAGES):
            if i in (0, 3, 6):
                section = label(
                    {0: "  OTURUM", 3: "  YAPILANDIRMA", 6: "  ANALİZ"}[i],
                    10,
                    "#8792ac",
                    700,
                )
                section.setFixedHeight(22)
                side.addWidget(section)
            b = button(title, lambda i=i: self.page(i), "nav", ICONS[i])
            b.setCheckable(True)
            side.addWidget(b)
            self.nav.append(b)
        side.addStretch()
        self.pending = button("Geri yükle", lambda: self.start("restore"))
        side.addWidget(self.pending)
        self.pending.hide()
        side.addWidget(label("  CSMOD    /    " + updates.VERSION, 11, "#71879e", 650))
        body = layout(vertical=True, pad=20, gap=9)
        root.addLayout(body, 1)
        top = layout()
        self.heading = label("", 21, "#f1f6ff", 700)
        top.addWidget(self.heading)
        top.addStretch()
        self.live_strip = LiveStrip()
        top.addWidget(self.live_strip)
        self.badge = label("", 13, MINT, 600)
        top.addWidget(self.badge)
        self.saved = button("Kaydet", self.save, "", "save")
        top.addWidget(self.saved)
        body.addLayout(top)
        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        self.tabs_by_page = {}
        self.controls = {}
        self.lists = {}
        for build in (
            self.overview,
            self.network,
            self.performance,
            self.display,
            None,
            self.session,
            self.history,
            self.report_page,
        ):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            if build is None:
                self.graphics = Graphics(self.folder)
                scroll.setWidget(self.graphics)
                self.stack.addWidget(scroll)
                continue
            page = QWidget()
            self.box = layout(page, True, gap=12)
            self.box.setContentsMargins(0, 0, 5, 0)
            outer = self.box
            build()
            self.box = outer
            if build not in (self.overview, self.history, self.report_page):
                self.box.addStretch()
            scroll.setWidget(page)
            self.stack.addWidget(scroll)
        foot = layout()
        self.status = label("Hazır", 13, DIM)
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        foot.addWidget(self.status, 1)
        self.stop = button("İptal et", self.cancel)
        foot.addWidget(self.stop)
        self.stop.hide()
        foot.addWidget(button("Kayıtlara git", lambda: self.page(6), "flat"))
        body.addLayout(foot)
        self.page(0)

    def page(self, i):
        if i != 2 and hasattr(self, "traffic"):
            self.stop_traffic()
        self.stack.setCurrentIndex(i)
        self.saved.setVisible(i not in (4, 7))
        if i == 2 and self.tabs_by_page[2][1].isChecked():
            self.refresh_apps()
        if i == 7:
            self.refresh_runs()
        if i == 4 and not self.graphics.dirty():
            self.graphics.reload()
        if i == 0:
            video = self.graphics.video
            if video:
                v = video.values
                self.game_mode.setText(
                    v.get("defaultres", "—")
                    + "×"
                    + v.get("defaultresheight", "—")
                    + "   ·   "
                    + ("Tam ekran" if v.get("fullscreen") == "1" else "Pencere")
                )
            else:
                self.game_mode.setText("Steam hesabı bekleniyor")
        self.heading.setText(PAGES[i])
        for j, b in enumerate(self.nav):
            b.setChecked(j == i)
            b.setIcon(icon(ICONS[j], MINT if i == j else DIM))

    def open_apps(self):
        self.page(2)
        self.tabs_by_page[2][1].click()

    def overview(self):
        banner = ArenaBanner()
        self.box.addWidget(banner)
        title = layout(banner, vertical=True, pad=16, gap=3)
        profile_line = layout(gap=12)
        profile_line.addWidget(label("COUNTER-STRIKE  2", 11, "#FFD633", 700))
        self.rule_count = label("", 12, "#ded7fa", 600)
        profile_line.addWidget(self.rule_count)
        profile_line.addStretch()
        title.addLayout(profile_line)
        self.headline = label("", 25, "#f5faff", 650)
        title.addWidget(self.headline)
        title.addSpacing(5)
        line = layout()
        title.addLayout(line)
        self.quick = button(
            "Optimize et ve başlat", lambda: self.start("optimize"), "primary", "play"
        )
        self.quick.setStyleSheet("""
            QPushButton#primary:enabled {background:#FFD633;color:#160933}
            QPushButton#primary:hover {background:#FFE67A}
        """)
        line.addWidget(self.quick)
        self.quick_edit = button("", self.quick_settings, "", "settings")
        self.quick_edit.setToolTip("Otomatik optimizasyon ayarları")
        self.quick_edit.setAccessibleName(self.quick_edit.toolTip())
        line.addWidget(self.quick_edit)
        self.launch = button("Profille başlat", lambda: self.start("play"))
        line.addWidget(self.launch)
        line.addWidget(button("Sistem ve profil", self.preview))
        line.addWidget(button("Uygulamalar", self.open_apps))
        line.addStretch()
        line = layout()
        self.box.addLayout(line)
        self.benefit = label("", 13, MINT, 600)
        self.benefit.setWordWrap(True)
        line.addWidget(self.benefit, 1)
        line.addWidget(button("Raporlar", lambda: self.page(7), "flat", "arrow"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(2)
        self.box.addLayout(grid)
        self.stats = []
        for i, title in enumerate(
            ("Bağlantı", "İşlemci", "Ekran ve renk", "CS2 grafikleri")
        ):
            mark = label()
            mark.setPixmap(icon(ICONS[i + 1], DIM).pixmap(17, 17))
            grid.addWidget(mark, i, 0)
            grid.addWidget(label(title, 14, DIM), i, 1)
            value = label("", 14, "#e7edf6", 600)
            sub = label("", 13, DIM)
            grid.addWidget(value, i, 2)
            grid.addWidget(sub, i, 3)
            shortcut = button("Düzenle", lambda i=i: self.page(i + 1), "flat", "arrow")
            shortcut.setAccessibleName(title + " ayarları")
            grid.addWidget(shortcut, i, 4)
            if i < 3:
                self.stats.append((value, sub))
            else:
                self.game_mode = value
                sub.setText("Windows  ·  " + win.current())
        for col, weight in [(1, 2), (2, 3), (3, 3)]:
            grid.setColumnStretch(col, weight)
        self.steps_box = QFrame()
        steps = layout(self.steps_box, True, 0, 5)
        self.steps_title = label("Optimizasyon", 15, MINT, 650)
        self.steps_title.setWordWrap(True)
        steps.addWidget(self.steps_title)
        self.step_meter = QProgressBar()
        self.step_meter.setTextVisible(False)
        self.step_meter.setFixedHeight(5)
        self.step_meter.setRange(0, 6)
        self.step_meter.setStyleSheet(
            "QProgressBar{background:#2b2d3a;border:none}QProgressBar::chunk{background:#bca8ff}"
        )
        steps.addWidget(self.step_meter)
        self.steps_text = label("", 13, DIM)
        self.steps_text.setWordWrap(True)
        steps.addWidget(self.steps_text)
        self.box.addWidget(self.steps_box)
        self.steps_box.hide()
        box = panel(self.box, pad=12, gap=8)
        line = layout()
        line.addWidget(label("Bölge testi · ICMP", 16, "#e9f2ff", 650))
        self.timestamp = label("Henüz ölçülmedi", 12, DIM)
        line.addWidget(self.timestamp)
        line.addStretch()
        self.measure = button("Ping ölç", lambda: self.start("measure"), "", "pulse")
        line.addWidget(self.measure)
        box.addLayout(line)
        table = QGridLayout()
        table.setHorizontalSpacing(18)
        table.setVerticalSpacing(0)
        box.addLayout(table, 1)
        self.box.setStretch(self.box.count() - 1, 1)
        for col, name in enumerate(("BÖLGE", "PING", "", "JITTER", "YANIT")):
            head = label(name, 12, DIM, 650)
            head.setFixedHeight(24)
            if col in (1, 3, 4):
                head.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            table.addWidget(head, 0, col)
        table.setColumnStretch(0, 2)
        table.setColumnStretch(2, 6)
        self.latency = []
        for i, city in enumerate(NODES):
            row = 2 * i + 2
            rule = QFrame()
            rule.setObjectName("rule")
            rule.setFixedHeight(1)
            table.addWidget(rule, row - 1, 0, 1, 5)
            name = label(city, 13, "#d6e1ed", 550)
            name.setMinimumHeight(28)
            table.setRowStretch(row, 1)
            table.addWidget(name, row, 0)
            value, jitter, count = [label("—", 13, DIM) for _ in range(3)]
            for col, cell in [(1, value), (3, jitter), (4, count)]:
                cell.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                cell.setMinimumWidth(82)
                table.addWidget(cell, row, col)
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setFixedHeight(5)
            bar.setRange(0, 150)
            bar.setValue(0)
            table.addWidget(bar, row, 2)
            self.latency.append((value, bar, jitter, count))
        self.hint = label(
            "Her bölge için 12 deneme yapılır. Maç pingi farklı olabilir.", 12, DIM
        )
        box.addWidget(self.hint)

    def tabs(self, *names):
        page = self.stack.count()
        outer = self.box
        row = layout(gap=3)
        outer.addLayout(row)
        panels = []
        buttons = []

        def choose(which):
            for i, (b, panel_widget) in enumerate(zip(buttons, panels, strict=True)):
                b.setChecked(i == which)
                panel_widget.setVisible(i == which)
            if page == 2 and which != 1 and hasattr(self, "traffic"):
                self.stop_traffic()
            if page == 2 and which == 1:
                self.refresh_apps()

        for i, name in enumerate(names):
            b = button(name, lambda n=i: choose(n), "section")
            b.setCheckable(True)
            row.addWidget(b)
            buttons.append(b)
            panel_widget = QWidget()
            layout(panel_widget, True, gap=18)
            outer.addWidget(panel_widget)
            panels.append(panel_widget)
        row.addStretch()
        self.tabs_by_page[page] = buttons
        choose(0)
        self.tab_panels = panels
        self.tab_section(0)

    def tab_section(self, n):
        self.box = self.tab_panels[n].layout()

    def group(self, title):
        self.section = panel(self.box, pad=12, gap=12)
        self.section.addWidget(label(title, 17, MINT, 650))

    def row(self, key, title, note, options=None):
        line = layout()
        text = layout(vertical=True, gap=2)
        heading = label(title, 15, "#eef5ff", 600)
        heading.setToolTip(note)
        text.addWidget(heading)
        desc = label(note, 13, DIM)
        desc.setWordWrap(True)
        if key not in {
            "game",
            "desktop",
            "resolution",
            "hz",
            "priority",
            "attempts",
            "duration",
            "interval",
        }:
            text.addWidget(desc)
        else:
            desc.deleteLater()
        line.addLayout(text, 1)
        if options is None:
            w = Toggle()
            w.toggled.connect(self.changed)
        elif isinstance(options, tuple):
            w = Number()
            w.setRange(*options[:2])
            w.setSuffix(options[2])
            w.setFixedWidth(170)
            w.valueChanged.connect(self.changed)
        else:
            w = Choice()
            w.addItems(options)
            w.currentTextChanged.connect(self.changed)
            w.setMinimumWidth(168)
        w.setAccessibleName(title)
        w.setToolTip(note)
        w.setAccessibleDescription(note)
        line.addWidget(w)
        self.controls[key] = w
        self.section.addLayout(line)

    def network(self):
        self.tabs("Bağlantı testleri", "Rota seçimi", "Ağ kartı", "Bölge analizi")
        self.group("Yük altında gecikme")
        note = label(
            "Steam bölgesine medyan ping ölçülür. Parantezde başlangıca göre fark gösterilir. Tek bağlantı hattı tamamen doldurmayabilir.",
            13,
            DIM,
        )
        note.setWordWrap(True)
        self.section.addWidget(note)
        line = layout()
        self.load_region = Choice()
        self.load_region.addItems(NODES)
        self.load_region.setToolTip("Gecikmenin ölçüleceği Steam bölgesi")
        self.load_limit = Choice()
        self.load_limit.addItems([f"{n} MiB / yön" for n in LIMITS])
        self.load_limit.setCurrentIndex(1)
        self.load_limit.setToolTip(
            "İndirme ve yükleme için ayrı ayrı uygulanacak veri sınırı"
        )
        self.load_btn = button(
            "Yük testini başlat", lambda: self.start("load"), "primary"
        )
        for widget in (self.load_region, self.load_limit, self.load_btn):
            line.addWidget(widget)
        self.section.addLayout(line)
        self.load_result = label("", 14, MINT)
        self.load_result.setWordWrap(True)
        self.load_result.setTextFormat(Qt.PlainText)
        try:
            self.load_result.setText(
                (self.folder / "loadtest.txt").read_text(encoding="utf8")[:512]
            )
        except (OSError, ValueError):
            pass
        self.section.addWidget(self.load_result)
        self.group("Yol MTU testi  /  IPv4")
        line = layout()
        self.mtu_region = Choice()
        self.mtu_region.addItems(NODES)
        self.mtu_region.setToolTip(
            "Seçilen Steam bölgesine giden rotanın paket boyutu sınanır."
        )
        self.mtu_btn = button("MTU ölç", lambda: self.start("mtu"))
        line.addWidget(self.mtu_region)
        line.addWidget(self.mtu_btn)
        self.section.addLayout(line)
        self.mtu_text = label(
            "Parçalanmadan geçebilen paket boyutunu sınar. Ayar değiştirmez.", 13, DIM
        )
        self.mtu_text.setWordWrap(True)
        self.mtu_text.setTextFormat(Qt.PlainText)
        self.section.addWidget(self.mtu_text)
        self.tab_section(2)
        self.group("Ağ kartı  /  kalıcı ayarlar")
        note = label(
            "Yalnızca fiziksel kartlar listelenir. Her değişiklik ayrı yedeklenir. Uygulama ve geri alma yönetici izni gerektirir, bağlantı kesilebilir.",
            13,
            DIM,
        )
        note.setWordWrap(True)
        self.section.addWidget(note)
        line = layout()
        self.cards = Choice()
        self.cards.setPlaceholderText("Önce kartları tara")
        self.cards.setSizeAdjustPolicy(Choice.AdjustToMinimumContentsLengthWithIcon)
        self.cards.currentIndexChanged.connect(self.show_card)
        self.scan_btn = button("Kartları tara", lambda: self.start("scan"))
        line.addWidget(self.cards, 1)
        line.addWidget(self.scan_btn)
        self.section.addLayout(line)
        self.card_tip = label("", 13, MINT)
        self.card_tip.setWordWrap(True)
        self.section.addWidget(self.card_tip)
        self.nic_rows = {}
        for key, title in nic.OPTIONS.items():
            line = layout()
            desc = label(title, 13, DIM)
            desc.setWordWrap(True)
            line.addWidget(desc, 1)
            value = label("—", 13, MINT)
            change = button("Değiştir", lambda k=key: self.edit_card(k))
            tip = {
                "*InterruptModeration": "Paket bildirimlerini gruplar. Kapatmak işlemci yükünü artırabilir.",
                "*EEE": "Trafik azaldığında bağlantı enerjisini azaltır.",
                "AdvancedEEE": "Sürücüye özel ek Ethernet güç tasarrufu.",
                "RSS": "Gelen ağ trafiğinin işlenmesini birden fazla mantıksal işlemciye dağıtır.",
            }[key]
            desc.setToolTip(tip)
            change.setToolTip(tip)
            change.setAccessibleName(title)
            change.setEnabled(False)
            line.addWidget(value)
            line.addWidget(change)
            self.section.addLayout(line)
            self.nic_rows[key] = (value, change)
        self.tab_section(1)
        self.group(
            "Otomatik rota seçimi"
            if win.CLI.exists()
            else "Otomatik rota seçimi  ·  WARP bulunamadı"
        )
        self.row(
            "warp",
            "WARP ile otomatik seçim",
            "Başlatmadan önce ölçer. İyi bağlantıyı korur. Tünel geçişleri diğer uygulamaların internetini kısa süre kesebilir.",
        )
        cap = ping_limit()
        self.row(
            "ping",
            "Ping sınırı",
            (f"CS2 sınırı {cap} ms. " if cap else "")
            + "Bu sınır yalnızca rota seçimini etkiler.",
            (1, 350, " ms"),
        )
        self.row(
            "memory",
            "Geçmişi hesaba kat",
            "Son 7 günün sakin ölçümlerini kullanır. Son 5 karşılaştırmada WARP avantaj sağlamadıysa tek deneme yapar.",
        )
        self.group("Kararlılık ve doğrulama")
        self.row(
            "attempts",
            "En fazla WARP denemesi",
            "İyileşme ikinci bir ölçümle doğrulanır.",
            (1, 4, ""),
        )
        self.row(
            "jitter",
            "En yüksek jitter",
            "Ardışık yanıtlar arasındaki ortalama fark.",
            (1, 50, " ms"),
        )
        self.row(
            "replies",
            "En az yanıt",
            "Daha az yanıt veren bölgeler puanlanmaz.",
            (6, 12, " / 12"),
        )
        self.row(
            "margin",
            "Gerekli puan farkı",
            "Bölge sayısı eşitse geçiş için gereken iyileşme.",
            (1, 20, " puan"),
        )

        self.tab_section(3)
        self.group("Rota karşılaştırması  /  son 7 gün")
        line = layout()
        self.route_region = Choice()
        self.route_region.addItems(NODES)
        self.route_region.currentIndexChanged.connect(self.regional_view)
        line.addWidget(self.route_region, 1)
        line.addWidget(button("Geçmişi yenile", self.readings))
        self.section.addLayout(line)
        self.route_tip = label("", 14, MINT)
        self.route_tip.setWordWrap(True)
        self.section.addWidget(self.route_tip)
        self.route_rows = QPlainTextEdit()
        self.route_rows.setReadOnly(True)
        self.route_rows.setMinimumHeight(190)
        self.section.addWidget(self.route_rows)
        desc = label(
            "Öneri için rota başına en az 3 ölçüm ve %75 kararlılık gerekir. Yoğun trafik ve aynı oturumdaki tekrarlar hariçtir. Sıçrama, medyandan en az 20 ms yüksek yanıttır. Yanıtsız ping, oyun içi paket kaybını doğrudan göstermez. Bu ekran bağlantıyı değiştirmez.",
            13,
            DIM,
        )
        desc.setWordWrap(True)
        self.section.addWidget(desc)

    def regional_view(self, *args):
        if not hasattr(self, "data"):
            return
        idx = self.route_region.currentIndex()
        scores = selection.regional(
            self.data,
            idx,
            time.time(),
            self.controls["jitter"].value(),
            self.controls["replies"].value(),
        )
        candidates = [d for d in scores if d["eligible"]]
        tip = "Karşılaştırma için en az iki rotada yeterli ölçüm bekleniyor."
        if len(candidates) >= 2:
            best = candidates[0]
            if best["ms"] > self.controls["ping"].value():
                tip = "En iyi puanlı rota ping sınırının üzerinde."
            elif candidates[1]["cost"] - best["cost"] < self.controls["margin"].value():
                tip = "Puan farkı küçük · mevcut bağlantıyı koruyun."
            else:
                tip = f"Geçmişte en iyi sonuç · {best['route']}   /   {best['ms']:g} ms medyan"
        self.route_tip.setText(tip)
        lines = ["Rota         Ping    Jitter   Yanıtsız   Sıçrama   Kararlı"]
        for d in scores:

            def ms(v):
                return f"{v:g}" if v is not None else "—"

            lines.append(
                f"{d['route']:<12} {ms(d['ms']):>5}   {ms(d['jitter']):>6}   %{d['loss']:>5.1f}   {ms(d['spikes']):>6}     {d['stable']}/{d['total']}"
            )
        self.route_rows.setPlainText(
            "\n".join(lines) if scores else "Bu bölgede henüz uygun ölçüm yok."
        )

    def set_cards(self, devices):
        selected = self.cards.currentData() or {}
        self.cards.clear()
        if not devices:
            self.cards.addItem("Fiziksel kart bulunamadı")
        for d in devices:
            self.cards.addItem(
                f"{d['name']} · {d['status']} · MTU {d['mtu'] or '—'}", d
            )
            if selected.get("id") == d["id"]:
                self.cards.setCurrentIndex(self.cards.count() - 1)
        if self.cards.currentIndex() < 0 and devices:
            self.cards.setCurrentIndex(0)
        self.show_card()

    def show_card(self, *_):
        d = self.cards.currentData()
        tips = []
        if d:
            if d["flags"].get("RSS") is False:
                tips.append(
                    "RSS kapalı. Çok çekirdekli sistemde açık durumu karşılaştırın."
                )
            if any(d["flags"].get(k) for k in ("*EEE", "*AdvancedEEE")):
                tips.append(
                    "Ethernet güç tasarrufu açık. Gecikme sıçramalarında kapalı durumu deneyebilirsiniz."
                )
            if d["flags"].get("*InterruptModeration"):
                tips.append(
                    "Kesme yönetimini değiştirirken CPU yükünü ve jitter değerini birlikte karşılaştırın."
                )
        self.card_tip.setText(" ".join(tips))
        for key, (label_widget, btn) in self.nic_rows.items():
            btn.setEnabled(False)
            btn.setText("Değiştir")
            if not d or key not in d["flags"]:
                label_widget.setText("Okunamadı" if d else "—")
                continue
            old = d["flags"][key]
            label_widget.setText("Açık" if old else "Kapalı")
            try:
                before = nic.saved(self.folder, d["id"], key)
            except (OSError, ValueError):
                btn.setText("Yedek hatası")
                continue
            btn.setText(
                "Geri yükle" if before is not None else ("Kapat" if old else "Aç")
            )
            btn.setEnabled(True)

    def performance(self):
        self.tabs("İşlemci ve güç", "Uygulamalar", "Hizmetler", "Windows ve GPU")
        self.group(f"İşlemci  /  {psutil.cpu_count() or 1} mantıksal işlemci")
        self.row(
            "cpu",
            "CS2 için CPU 0’ı kapat",
            "CS2 ilk mantıksal işlemciyi kullanmaz. Windows ve diğer uygulamalar kullanmaya devam eder.",
        )
        self.lists["excluded"] = {}
        count = psutil.cpu_count() or 1
        if 1 < count <= 64:
            advanced = button(
                "Diğer mantıksal işlemcileri seç",
                lambda: cores.setVisible(cores.isHidden()),
                "flat",
            )
            self.section.addWidget(advanced)
            cores = QWidget()
            group = layout(cores, True, gap=8)
            group.addWidget(
                label("İşaretlenen işlemciler CS2 için kapatılır.", 13, DIM)
            )
            grid = QGridLayout()
            group.addLayout(grid)
            for index in range(1, count):
                w = Toggle()
                w.setAccessibleName(f"CS2 için CPU {index} kapalı")
                w.toggled.connect(self.changed)
                self.lists["excluded"][index] = w
                r, c = divmod(index - 1, 4)
                grid.addWidget(w, r, c * 2)
                grid.addWidget(label(f"CPU {index}", 13), r, c * 2 + 1)
            self.section.addWidget(cores)
            cores.hide()
        else:
            self.controls["cpu"].setEnabled(False)
        self.row(
            "priority",
            "İşlem önceliği",
            "Yalnızca CS2 için geçerlidir.",
            ["Normal", "Normal üstü", "Değiştirme"],
        )
        self.group("Oyun sırasında Windows güç planı")
        self.power_choice = Choice()
        self.power_choice.addItem("Mevcut planı koru", "")
        self.power_choice.setToolTip(
            "Oyun başında uygulanır. CS2 kapanınca önceki güç planı geri yüklenir."
        )
        try:
            current = win.power()
            for guid, name in win.plans().items():
                self.power_choice.addItem(
                    name + ("  ·  etkin" if current == guid else ""), guid
                )
        except (OSError, RuntimeError, subprocess.SubprocessError):
            self.power_choice.setEnabled(False)
        self.power_choice.setSizeAdjustPolicy(
            Choice.AdjustToMinimumContentsLengthWithIcon
        )
        self.power_choice.currentIndexChanged.connect(self.changed)
        self.section.addWidget(self.power_choice)
        desc = label(
            "CSMod ile başlatırken uygulanır. Çıkışta önceki plan geri yüklenir. Oyun sırasında elle değiştirilen plan korunur.",
            13,
            DIM,
        )
        desc.setWordWrap(True)
        self.section.addWidget(desc)
        self.tab_section(1)
        self.build_apps()
        self.tab_section(2)
        self.group("Hizmetleri geçici durdur")
        note = "Yönetici gerekir. Windows araması ve Xbox işlevleri etkilenebilir. Başlangıç türleri korunur."
        desc = label(note, 13, DIM)
        desc.setWordWrap(True)
        self.section.addWidget(desc)
        grid = QGridLayout()
        self.section.addLayout(grid)
        self.lists["services"] = {}
        captions = {
            "WSearch": "Windows Arama",
            "XblAuthManager": "Xbox kimlik doğrulama",
            "XblGameSave": "Xbox oyun kayıtları",
            "XboxNetApiSvc": "Xbox ağı",
            "MapsBroker": "Çevrimdışı haritalar",
            "PhoneSvc": "Telefon hizmeti",
        }
        for i, name in enumerate(SERVICES):
            w = Toggle()
            w.setAccessibleName(name)
            w.toggled.connect(self.changed)
            self.lists["services"][name] = w
            text = label(captions.get(name, name), 14)
            text.setToolTip(name + " · " + note)
            w.setToolTip(name + " · " + note)
            r, c = divmod(i, 2)
            grid.addWidget(w, r, c * 2)
            grid.addWidget(text, r, c * 2 + 1)
            grid.setColumnStretch(c * 2 + 1, 1)

        self.tab_section(3)
        self.group("Windows tercihleri")
        self.health = label(
            "Durumu okumak için Kontrol et düğmesini kullanın.", 13, DIM
        )
        self.health.setWordWrap(True)
        self.section.addWidget(self.health)
        row = layout(gap=5)
        row.addWidget(button("Kontrol et", self.inspect_system, "primary"))
        for title, uri in (
            ("Oyun Modu", "gaming-gamemode"),
            ("HAGS", "display-advancedgraphics"),
            ("Kayıt", "gaming-gamedvr"),
            ("Bildirimler", "notifications"),
            ("Başlangıç", "startupapps"),
        ):
            row.addWidget(button(title, lambda u=uri: os.startfile("ms-settings:" + u)))
        self.section.addLayout(row)
        self.group("Deneysel oturum ayarları")
        info = label(
            "Güç seçenekleri yalnızca prizdeyken, CSMod üzerinden başlatılan oturumda uygulanır. Isı ve güç tüketimi artabilir. Tek tek deneyin. Windows düğmeleri sistem ayarlarını açar.",
            13,
            DIM,
        )
        info.setWordWrap(True)
        self.section.addWidget(info)
        low = system.efficient_indices(system.cores())
        self.row(
            "fast_cores",
            "Yüksek performanslı çekirdekleri kullan",
            "CS2 için düşük sınıftaki mantıksal işlemciler hariç tutulur."
            if low
            else "Bu cihazda farklı işlemci sınıfları algılanmadı.",
        )
        self.controls["fast_cores"].setEnabled(bool(low))
        self.row(
            "unpark",
            "Çekirdek parkını sınırla",
            "Etkin planda prizdeki en düşük aktif çekirdek yüzdesini 100 yapar.",
        )
        self.row(
            "usb_awake",
            "USB seçmeli askıya almayı kapat",
            "Etkin planda USB güç tasarrufunu geçici olarak kapatır.",
        )
        self.row(
            "nv_max",
            "NVIDIA maksimum performans",
            "Yalnızca mevcut CS2 sürücü profilini etkiler. Sürücü yazma izni gerektirebilir.",
        )

    def inspect_system(self):
        try:
            lines = system.diagnostics()
            plan = win.power()
            for key, title in (
                ("parking", "En az aktif çekirdek"),
                ("usb", "USB seçmeli askıya alma"),
            ):
                try:
                    value = system.power_option(key + "@" + plan)
                    lines.append(
                        title
                        + "  ·  "
                        + (
                            f"%{value}"
                            if key == "parking"
                            else "Açık"
                            if value
                            else "Kapalı"
                        )
                    )
                except (OSError, RuntimeError, subprocess.SubprocessError):
                    lines.append(title + "  ·  Okunamadı")
            try:
                mode, value = system.gpu_power()
                lines.append(
                    "NVIDIA / CS2  ·  "
                    + (
                        "Genel ayarı kullanıyor"
                        if mode == "inherited"
                        else "Maksimum performans"
                        if value == 1
                        else f"Sürücü kipi {value}"
                    )
                )
            except (OSError, RuntimeError):
                lines.append("NVIDIA / CS2  ·  Profil okunamadı")
            self.health.setText("\n".join(lines))
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            self.health.setText(str(exc))

    def display(self):
        self.group("Hedef ekran")
        self.display_choice = Choice()
        self.display_choice.setSizeAdjustPolicy(
            Choice.AdjustToMinimumContentsLengthWithIcon
        )
        self.display_choice.addItem("Windows ana ekranı", "")
        self.display_choice.setToolTip(
            "Windows modu ve sabit renk profili için hedef monitör."
        )
        for n, (token, (name, _)) in enumerate(win.displays().items(), 1):
            try:
                self.display_choice.addItem(
                    f"{name.split('DISPLAY')[-1]}. ekran · {win.current(token)}", token
                )
            except (RuntimeError, win.api.error):
                continue
        self.section.addWidget(self.display_choice)
        try:
            color = f"Şu an %{win.vibrance()}"
        except (RuntimeError, OSError):
            color = "Sürücüye erişilemiyor"
        self.group("NVIDIA Digital Vibrance  /  " + color)
        self.color_title = self.section.itemAt(0).widget()
        self.row(
            "color",
            "Renk profilini etkinleştir",
            "Seçili ekrana uygulanır. Değerler yüzde olarak gösterilir.",
        )
        self.row(
            "follow_color",
            "Renk için CS2 penceresini takip et",
            "Oyunu diğer ekrana taşıdığında önceki ekranın özgün rengini geri yükler.",
        )
        self.row(
            "game",
            "Oyun canlılığı",
            "CS2 ön plandayken kullanılacak değer.",
            (0, 100, " %"),
        )
        self.row(
            "focus",
            "Alt+Tab sırasında masaüstüne dön",
            "Kapalıysa oyun kapanana kadar renk korunur.",
        )
        self.row(
            "fixed",
            "Sabit masaüstü değeri",
            "Kapalıysa oturum başında okunan değere döner.",
        )
        self.row(
            "desktop",
            "Masaüstü canlılığı",
            "Sabit masaüstü değeri açıkken kullanılır.",
            (0, 100, " %"),
        )
        self.group(
            f"Windows  /  {win.current()}  ·  {win.api.GetSystemMetrics(80)} ekran"
        )
        self.row(
            "screen",
            "Masaüstü modunu değiştir",
            "CS2 ayar dosyasına dokunmaz. 15 saniyede onaylamazsan eski moda döner.",
        )
        self.mode_title = self.section.itemAt(0).widget()
        self.row(
            "focus_mode",
            "Alt+Tab sırasında çözünürlüğü geri al",
            "Yalnız onaylanan Windows modu için geçerlidir. Ekran kısa süre kararabilir.",
        )
        self.available = win.modes()
        self.row(
            "resolution",
            "Çözünürlük",
            "Seçili ekranın desteklediği Windows modları.",
            list(dict.fromkeys(m.split()[0] for m in self.available)),
        )
        self.row(
            "hz", "Yenileme hızı", "Seçili çözünürlüğün desteklediği frekanslar.", []
        )
        self.controls["resolution"].currentTextChanged.connect(self.rates)

        self.display_choice.currentIndexChanged.connect(self.select_display)

    def refresh_color(self):
        try:
            token = self.display_choice.currentData()
            level = win.vibrance(token=token) if token else win.vibrance()
            color = f"Şu an %{level}"
        except (RuntimeError, OSError, win.api.error):
            color = "Sürücüye erişilemiyor"
        self.color_title.setText("NVIDIA Digital Vibrance  /  " + color)

    def select_display(self, *_):
        token = self.display_choice.currentData()
        self.refresh_color()
        try:
            available = win.modes(token) if token else win.modes()
            current = win.current(token) if token else win.current()
        except (RuntimeError, OSError, win.api.error):
            self.mode_title.setText("Ekran bağlı değil")
            return
        self.mode_title.setText(f"Windows  /  {current}")
        self.available = available
        combo = self.controls["resolution"]
        combo.clear()
        combo.addItems(list(dict.fromkeys(m.split()[0] for m in available)))
        combo.setCurrentText(current.split()[0])
        self.rates()
        self.controls["hz"].setCurrentText(current.split()[2] + " Hz")
        self.changed()

    def rates(self):
        hz = self.controls["hz"]
        prev = hz.currentText()
        modes = sorted(
            {
                int(m.split()[2])
                for m in self.available
                if m.split()[0] == self.controls["resolution"].currentText()
            },
            reverse=True,
        )
        hz.clear()
        hz.addItems([str(n) + " Hz" for n in modes])
        hz.setCurrentText(prev)

    def session(self):
        self.tabs("Başlatma", "Ölçümler", "Güncellemeler")
        self.group("Oyun algılama")
        self.row(
            "auto",
            "Steam’den açılan CS2’yi takip et",
            "CSMod açıkken renk ve işlemci ayarlarını uygular. Oyun açıkken bağlantı ve Windows ekran modu değişmez.",
        )
        self.row(
            "tray",
            "Oyun açıldığında tepsiye küçült",
            "Bildirim alanındaki CSMod simgesinden geri dönebilirsin.",
        )
        self.row(
            "wait",
            "Başlatma zaman aşımı",
            "Bu süre içinde oyun görünmezse değişiklikleri geri alır.",
            (30, 600, " sn"),
        )
        self.row(
            "grace",
            "Kapanış gecikmesi",
            "Kısa yeniden başlatmalarda profilin hemen kapanmasını önler.",
            (2, 60, " sn"),
        )
        self.tab_section(1)
        self.group("Donanım takibi")
        self.row(
            "hardware",
            "CPU, RAM ve GPU kullanımını ölç",
            "CS2 ön plandayken yaklaşık iki saniyede bir örnek alır. Sonuçları Raporlar bölümünde gösterir.",
        )
        self.group("Kare hızı ölçümü")
        self.row(
            "fps",
            "PresentMon ile FPS kaydı",
            "Açılış gecikmesinden sonra CS2 ön plandayken bir kez ölçer. Performance Log Users üyeliği veya yönetici izni gerekir.",
        )
        self.row(
            "delay",
            "Ölçüm gecikmesi",
            "Menü ve yükleme süresini atlamak için artırabilirsiniz.",
            (0, 600, " sn"),
        )
        self.row(
            "duration",
            "Ölçüm süresi",
            "Karşılaştırma sırasında aynı sahneyi kullanın.",
            (15, 180, " sn"),
        )
        self.download_btn = button(
            "PresentMon’u indir"
            if not (self.folder / benchmark.EXE).exists()
            else "PresentMon yüklü · Yeniden indir",
            self.download,
        )
        measurement = layout()
        measurement.addWidget(self.download_btn)
        self.check_capture = button(
            "Kayıt iznini sına", lambda: self.start("capture_check")
        )
        self.check_capture.setToolTip(
            "CS2 açılmadan CSMod üzerinde bir saniyelik PresentMon denemesi yapar. Windows izinleri değişmez."
        )
        measurement.addWidget(self.check_capture)
        self.section.addLayout(measurement)
        self.group("Oyun sırasında ağ takibi")
        self.row(
            "track",
            "Referans bölgeyi izle",
            "Bağlantıyı değiştirmeden ICMP yanıtlarını ölçer. Maç sunucusu gecikmesini göstermez.",
        )
        self.row(
            "region",
            "Ölçüm bölgesi",
            "Farklı oturumlarda aynı bölgeyi kullanın.",
            NODES,
        )
        self.row(
            "interval",
            "Örnekleme aralığı",
            "Her aralıkta bir istek gönderilir.",
            (2, 30, " sn"),
        )
        self.tab_section(2)
        self.setup_update()
        self.tab_section(0)
        self.group("Kurtarma")
        message = label(
            "CSMod bir ayarı değiştirmeden önce mevcut durumu kaydeder. Yarım kalan işlemler için sol menüde Geri yükle görünür. Başka bir uygulamanın yaptığı değişiklikler korunur.",
            14,
            DIM,
        )
        message.setWordWrap(True)
        self.section.addWidget(message)

    def history(self):
        self.records = Choice()
        self.records.activated.connect(self.record)
        self.box.addWidget(self.records)
        self.details = label("", 14, DIM)
        self.details.setStyleSheet("font:14px Consolas;color:#bee4e4;padding:10px")
        self.details.setWordWrap(True)
        self.box.addWidget(self.details)
        self.box.addWidget(label("Oturum günlüğü", 17, MINT, 650))
        self.logs = QPlainTextEdit()
        self.logs.setReadOnly(True)
        self.logs.setMaximumBlockCount(300)
        self.logs.setMinimumHeight(135)
        self.box.addWidget(self.logs, 1)

    def record(self, index):
        r = self.data[index]
        lines = ["Bölge         Medyan      Jitter     Yanıt   Yanıtsız"]
        speed = r.get("speed")
        if (
            isinstance(speed, list)
            and len(speed) == 2
            and all(type(v) in (int, float) for v in speed)
        ):
            lines.insert(
                0,
                f"{r.get('adapter')}  ·  ↓ {speed[0]}  ↑ {speed[1]} Mbps (ölçüm ortalaması)",
            )
        for name, (ms, j, n) in zip(NODES, r["rows"]):
            lines.append(
                f"{name:13} {ms if ms is not None else '—'!s:>5} ms   {j if j is not None else '—'!s:>5} ms    {n:2}/12     %{100 * (12 - n) / 12:4.1f}"
            )
        spikes = r.get("spikes")
        if isinstance(spikes, list) and len(spikes) == 8:
            lines.append(
                "Sıçramalar · "
                + (
                    ", ".join(f"{n} {v}" for n, v in zip(NODES, spikes) if v)
                    or "Saptanmadı"
                )
            )
        self.details.setText("\n".join(lines))

    def readings(self):
        self.data = Network.history(self.folder / "history.json")
        if not self.loading:
            self.update_benefit(self.values())
        self.regional_view()
        self.records.clear()
        if not self.data:
            self.records.addItem("Henüz ölçüm yok")
            self.records.setEnabled(False)
            return
        self.records.setEnabled(True)
        for r in self.data:
            stamp = time.strftime("%d.%m  %H:%M", time.localtime(r["ts"]))
            self.records.addItem(
                f"{stamp}    /    {r['route']}    /    {r['label']}"
                + ("    /    Yoğun trafik" if r["busy"] else "")
            )
        self.record(0)
        r = self.data[0]
        self.timestamp.setText(
            time.strftime("%d.%m  %H:%M", time.localtime(r["ts"]))
            + "  ·  "
            + r["route"]
        )
        self.hint.setText(
            f"Ölçüm sınırı {r['cap']} ms    ·    Turuncu değerler sınırı aşıyor. Maç pingi farklı olabilir."
        )
        for (w, bar, jitter, count), (ms, j, n) in zip(self.latency, r["rows"]):
            bar.setValue(min(150, round(ms or 0)))
            jitter.setText(f"{j:g} ms" if j is not None else "—")
            count.setText(f"{n} / 12")
            bar.setStyleSheet(
                "QProgressBar::chunk {background:"
                + (MINT if ms is not None and ms <= r["cap"] else "#e6b77a")
                + ";border-radius:0}"
            )
            w.setText(f"{ms:g} ms" if ms is not None else "—")
            w.setToolTip(f"Jitter {j} ms · {n}/12 yanıt")
            w.setStyleSheet(
                "font-size:13px;font-weight:600;color:"
                + (MINT if ms is not None and ms <= r["cap"] else "#efc18a")
            )
