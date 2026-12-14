from PySide6.QtWidgets import QCheckBox, QDialog, QMessageBox, QPlainTextEdit, QWidget

from csmod import windows as win
from csmod.config import FIELDS as COMMANDS
from csmod.config import Config
from csmod.theme import DIM, MINT, Choice, Number, button, label, layout, panel
from csmod.video import FIELDS, Video


class Graphics(QWidget):
    def __init__(self, folder):
        super().__init__()
        self.folder = folder
        self.box = layout(self, True, gap=13)
        self.box.setContentsMargins(0, 0, 6, 0)
        self.form = None
        self.reload()

    def autoexec(self):
        try:
            cfg = Config(self.folder)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Autoexec", str(exc))
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("CS2 · autoexec.cfg")
        dlg.resize(600, 535)
        box = layout(dlg, True, 16)
        notice = label(
            "Bu kurulumdaki tüm hesaplar için geçerlidir. İşaretlenmeyen komutlar CSMod bölümünden çıkarılır. Oyun içindeki mevcut değerleri kendiliğinden sıfırlamaz.",
            13,
            DIM,
        )
        notice.setWordWrap(True)
        box.addWidget(notice)
        fields = {}
        preview = QPlainTextEdit()
        preview.setReadOnly(True)
        preview.setToolTip(str(cfg.path))

        def values():
            return {
                k: (w.value() if isinstance(w, Number) else w.currentIndex())
                for k, (check, w) in fields.items()
                if check.isChecked()
            }

        def refresh(*_):
            preview.setPlainText(
                cfg.render(values()).decode("utf-8-sig", errors="replace")
            )

        for k, (title, lo, hi) in COMMANDS.items():
            row = layout()
            check = QCheckBox(title)
            check.setToolTip(k)
            check.setChecked(k in cfg.values)
            row.addWidget(check, 1)
            if hi == 2:
                w = Choice()
                w.addItems(["Kapalı", "Sorun olduğunda", "Her zaman"])
                w.setCurrentIndex(cfg.values.get(k, 1))
                w.currentIndexChanged.connect(refresh)
            else:
                w = Number()
                w.setRange(lo, hi)
                w.setValue(cfg.values.get(k, 50 if lo else 0))
                w.valueChanged.connect(refresh)
            w.setFixedWidth(190)
            w.setAccessibleName(title)
            w.setEnabled(check.isChecked())
            fields[k] = (check, w)
            check.toggled.connect(w.setEnabled)
            check.toggled.connect(refresh)
            row.addWidget(w)
            box.addLayout(row)
        box.addWidget(label("Dosya önizlemesi", 14, MINT))
        box.addWidget(preview, 1)
        refresh()

        def commit(undo):
            question = (
                "Son yedeği geri yükle?"
                if undo
                else "Önizlemedeki dosya yedek alınarak kaydedilsin mi?"
            )
            if (
                QMessageBox.question(
                    dlg,
                    "Autoexec",
                    question + "\n" + str(cfg.path),
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                != QMessageBox.Yes
            ):
                return
            try:
                cfg.save(None if undo else values())
            except (OSError, RuntimeError, ValueError) as exc:
                QMessageBox.warning(dlg, "Autoexec", str(exc))
                return
            dlg.accept()

        row = layout()
        row.addWidget(button("Vazgeç", dlg.reject))
        row.addStretch()
        undo = button("Son yedeğe dön", lambda: commit(True))
        undo.setEnabled(cfg.backup.exists())
        row.addWidget(undo)
        row.addWidget(button("Kaydet", lambda: commit(False), "primary"))
        box.addLayout(row)
        dlg.exec()

    def reload(self):
        if self.form:
            self.box.removeWidget(self.form)
            self.form.hide()
            self.form.deleteLater()
        self.form = QWidget()
        self.box.addWidget(self.form)
        body = layout(self.form, True, gap=13)
        self.setMinimumHeight(0)
        self.fields = []
        self.video = None
        self.save = button("CS2’ye uygula", self.apply, "primary")
        self.save.setEnabled(False)
        self.undo = button("Yedeğe dön", lambda: self.apply(True))
        self.undo.setEnabled(False)
        line = layout()
        line.addWidget(button("Yeniden oku", self.refresh))
        line.addWidget(button("Autoexec", self.autoexec))
        line.addStretch()
        line.addWidget(self.undo)
        line.addWidget(self.save)
        body.addLayout(line)
        notice = label(
            "Etkin Steam hesabı  ·  Bu ayarlar CS2’ye kalıcı olarak yazılır ve tüm profiller için geçerlidir.",
            13,
            DIM,
        )
        notice.setWordWrap(True)
        body.addWidget(notice)
        try:
            self.video = Video(self.folder)
        except (OSError, ValueError) as exc:
            body.addWidget(
                label(
                    "Steam’e giriş yapın. CS2’yi bir kez açıp kapatın ve yeniden okuyun.",
                    14,
                    MINT,
                )
            )
            if isinstance(exc, ValueError):
                body.addWidget(label(str(exc), 13, DIM))
            body.addStretch()
            return
        self.undo.setEnabled(self.video.backup.exists())
        v = self.video.values
        group = panel(body, gap=11)
        group.addWidget(label("Oyun ekranı", 17, MINT, 650))
        self.add(
            group,
            "Görüntü modu",
            ("fullscreen", "nowindowborder"),
            {
                ("1", v.get("nowindowborder", "1")): "Tam ekran",
                ("0", "1"): "Kenarlıksız pencere",
                ("0", "0"): "Pencere",
            },
        )
        focus = "fullscreen_min_on_focus_loss"
        self.add(group, FIELDS[focus][0], (focus,), FIELDS[focus][1])
        note = label(
            "Açıkken CS2, başka bir monitöre tıkladığında tam ekranda görünür kalmayı dener. Fare ve klavye odağı diğer pencereye geçer.",
            13,
            DIM,
        )
        note.setWordWrap(True)
        group.addWidget(note)
        keys = (
            "defaultres",
            "defaultresheight",
            "refreshrate_numerator",
            "refreshrate_denominator",
            "aspectratiomode",
        )
        if all(k in v for k in keys):
            current = tuple(v[k] for k in keys)
            width, height, num, den, _ratio = map(int, current)
            hz = round(num / den) if den else 0
            options = {
                current: f"{width} × {height}   ·   "
                + (f"{hz} Hz" if hz else "Otomatik")
            }
            if win.api.GetSystemMetrics(80) >= 1:
                for d in sorted(
                    win.modes().values(),
                    key=lambda x: (x.PelsWidth, x.PelsHeight, x.DisplayFrequency),
                    reverse=True,
                ):
                    x, y, f = d.PelsWidth, d.PelsHeight, d.DisplayFrequency
                    aspect = next(
                        (
                            i
                            for i, (a, b) in enumerate([(4, 3), (16, 9), (16, 10)])
                            if abs(x / y - a / b) < 0.003
                        ),
                        None,
                    )
                    if aspect is None or (x, y, f) == (width, height, hz):
                        continue
                    options[(str(x), str(y), str(f), "1", str(aspect))] = (
                        f"{x} × {y}   ·   {f} Hz"
                    )
            self.add(group, "Çözünürlük ve yenileme hızı", keys, options)
            group.addWidget(
                label(
                    "Liste ana ekrandaki 4:3, 16:9 ve 16:10 modlarını içerir. Windows ayarı değişmez.",
                    12,
                    DIM,
                )
            )
        group = panel(body, gap=8)
        group.addWidget(label("Grafik kalitesi", 17, MINT, 650))
        self.add(
            group,
            "Kenar yumuşatma",
            ("msaa_samples", "r_csgo_cmaa_enable"),
            {
                ("0", "0"): "Kapalı",
                ("0", "1"): "CMAA2",
                ("2", "0"): "MSAA 2×",
                ("4", "0"): "MSAA 4×",
                ("8", "0"): "MSAA 8×",
            },
        )
        for k, (title, options) in FIELDS.items():
            if k != focus:
                self.add(group, title, (k,), options)
        body.addStretch()
        self.setMinimumHeight(335 + 44 * max(0, len(self.fields) - 3))

    def add(self, group, title, keys, options):
        if not all(k in self.video.values for k in keys):
            return
        current = tuple(self.video.values[k] for k in keys)
        line = layout()
        line.addWidget(label(title, 14, "#eaf1fb", 600))
        line.addStretch()
        w = Choice()
        w.setAccessibleName(title)
        help_text = {
            "NVIDIA Reflex": "İşlemci ile GPU arasındaki render kuyruğunu sınırlar. Boost daha yüksek güç tüketebilir.",
            "Kenar yumuşatma": "MSAA kenarlardaki kırılmayı azaltır. Yüksek değerler GPU yükünü artırabilir.",
            "Dikey senkronizasyon (V-Sync)": "Ekran yırtılmasını azaltabilir. Giriş gecikmesini etkileyebilir.",
            "Görüntü modu": "Tam ekran veya pencere modu. Windows masaüstü ayarından bağımsızdır.",
            "Yan ekrana geçince küçültmeyi önle": "Başka bir ekrana tıklayınca oyun penceresinin açık kalmasını dener.",
            "NVIDIA Reflex modu": "Render kuyruğunu sınırlar.",
            "Doku filtreleme": "Eğik yüzeylerin uzaktaki netliğini etkiler.",
            "Gölge kalitesi": "Gölgelerin ayrıntı düzeyini belirler.",
            "Dinamik gölgeler": "Hangi ışık kaynaklarının dinamik gölge üreteceğini belirler.",
            "Model ve doku detayı": "Yüksek ayrıntı daha fazla ekran kartı belleği kullanabilir.",
            "Gölgelendirici detayı": "Yüzey efektlerinin ayrıntısını değiştirir.",
        }.get(
            title,
            "CS2 görüntü dosyasına kaydedilir. Windows masaüstü ayarını değiştirmez.",
        )
        w.setToolTip(help_text)
        w.setAccessibleDescription(help_text)
        w.setFixedWidth(224)
        for key, caption in options.items():
            w.addItem(caption, key if isinstance(key, tuple) else (str(key),))
        index = next((i for i in range(w.count()) if w.itemData(i) == current), None)
        if index is None:
            index = w.count()
            w.addItem("Mevcut · " + "/".join(current), current)
        w.setCurrentIndex(index)
        self.fields.append((w, keys, index))
        w.currentIndexChanged.connect(lambda: self.save.setEnabled(self.dirty()))
        line.addWidget(w)
        group.addLayout(line)

    def dirty(self):
        return any(w.currentIndex() != index for w, _, index in self.fields)

    def refresh(self):
        if (
            not self.dirty()
            or QMessageBox.question(
                self, "Yeniden oku", "Uygulanmamış grafik değişiklikleri silinsin mi?"
            )
            == QMessageBox.Yes
        ):
            self.reload()

    def apply(self, undo=False):
        if not self.video:
            return
        changes = {}
        lines = []
        for w, keys, i in self.fields:
            if w.currentIndex() != i:
                lines.append(
                    f"{w.accessibleName()}\n{w.itemText(i)}  →  {w.currentText()}"
                )
                changes.update(zip(keys, w.currentData()))
        msg = (
            "Son yedek tüm CS2 görüntü ayarlarının yerine yazılsın mı?"
            if undo
            else "\n\n".join(lines)
            + "\n\nMevcut dosya yedeklenip değişiklikler uygulansın mı?"
        )
        if (
            QMessageBox.question(
                self,
                "CS2 grafikleri",
                msg,
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        try:
            self.video.apply(None if undo else changes)
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "CS2 grafikleri", str(exc))
            return
        self.reload()
        QMessageBox.information(
            self,
            "CS2 grafikleri",
            "Kaydedildi. Ayarlar CS2’yi açtığında geçerli olacak.",
        )
