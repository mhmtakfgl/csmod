import csv
import json
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QInputDialog,
    QMessageBox,
    QPlainTextEdit,
)

from csmod import benchmark, reports, sharing, trials, updates, video
from csmod import windows as win
from csmod.theme import MINT, Choice, button, label, layout


class Analysis:
    def report_page(self):
        self.runs = []
        self.first = Choice()
        self.second = Choice()
        head = layout()
        head.addWidget(label("Oturum raporu", 16, MINT, 650), 1)
        experiment = button("A/B deneyi", self.experiment)
        head.addWidget(experiment)
        self.box.addLayout(head)
        self.box.addWidget(self.first)
        actions = layout()
        self.box.addLayout(actions)
        self.report_actions = [experiment]
        for name, fn in [
            ("Test etiketi", self.tag),
            ("CSV / TXT aç", self.open_sample),
            ("VProf yapıştır", self.paste_sample),
            ("Raporu kaydet", self.write_report),
        ]:
            w = button(name, fn)
            self.report_actions.append(w)
            actions.addWidget(w)
        actions.addStretch()
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMinimumHeight(180)
        self.box.addWidget(self.output, 3)
        self.box.addWidget(label("İkinci ölçüm ve öneri", 16, MINT, 650))
        self.box.addWidget(self.second)
        self.delta = QPlainTextEdit()
        self.delta.setReadOnly(True)
        self.delta.setMinimumHeight(128)
        self.box.addWidget(self.delta, 2)
        self.first.activated.connect(self.show_run)
        self.second.activated.connect(self.show_run)
        self.refresh_runs()

    def experiment(self):
        if self.job or self.running:
            QMessageBox.information(
                self, "A/B deneyi", "Önce oyunu ve mevcut oturumu kapatın."
            )
            return
        if self.dirty and not self.save():
            return
        field_name, ok = QInputDialog.getItem(
            self,
            "A/B deneyi",
            "Yalnızca bu ayar değişir.",
            [v[0] for v in trials.OPTIONS.values()],
            0,
            False,
        )
        if not ok:
            return
        field = next(k for k, v in trials.OPTIONS.items() if v[0] == field_name)
        previous = next(
            (r.get("scenario", "") for r in self.runs if r.get("field") == field), ""
        )
        scene, ok = QInputDialog.getText(
            self,
            "A/B deneyi",
            "Harita ve test rotası · Aynı seri için aynı etiketi kullanın.",
            text=previous,
        )
        scene = scene.strip()[:60]
        if not ok or not scene:
            return
        p = self.values()
        token = trials.trial_id(p, field, scene)
        rows, rejected = trials.series(self.runs, token, field)
        dlg = QDialog(self)
        dlg.setWindowTitle("A/B deneyi · " + scene)
        dlg.resize(610, 430)
        box = layout(dlg, True, 16)
        description = (
            "A · CPU 0 açık     B · CPU 0 kapalı"
            if field == "cpu"
            else "A · Normal     B · Normal üstü"
        )
        box.addWidget(label(description, 15, MINT))
        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setPlainText(
            f"Sıra · A B  /  B A  /  A B\nPresentMon · {p['delay']} sn sonra {p['duration']} sn ölçüm\n\n"
            + trials.summary(rows, rejected)
            + "\n\nHer koşu için oyunu bu pencereden başlatın. Oyun kapandığında değişiklikler geri alınır. Profil yalnızca seçim yaparsanız güncellenir."
        )
        box.addWidget(text)
        row = layout()
        row.addWidget(button("Kapat", dlg.reject))
        row.addStretch()
        if len(rows) < 6:
            side = trials.ORDER[len(rows)]
            start = button(f"{side} koşusunu başlat", dlg.accept, "primary")
            row.addWidget(start)
        else:
            for i, side in enumerate(("A", "B")):

                def keep(index=i):
                    updated = {**p, field: trials.OPTIONS[field][index + 1]}
                    if self.commit(lambda: self.db.save(updated)):
                        dlg.reject()

                row.addWidget(button(f"{side} ayarını kaydet", keep))
        box.addLayout(row)
        if dlg.exec() != QDialog.Accepted or len(rows) >= 6:
            return
        if not (self.folder / benchmark.EXE).is_file():
            QMessageBox.information(
                self, "PresentMon", "Oturum bölümünden PresentMon’u indirin."
            )
            self.page(5)
            self.tabs_by_page[5][1].click()
            return
        if field == "cpu" and len(p["excluded"]) >= len(self.lists["excluded"]):
            QMessageBox.warning(
                self, "İşlemci", "CPU 0 dışında en az bir işlemci açık olmalı."
            )
            return
        if win.game():
            return
        self.start(
            "play",
            {
                "scenario": scene,
                "trial": token,
                "field": field,
                "side": side,
                "setting": trials.OPTIONS[field][1 if side == "A" else 2],
            },
        )

    def refresh_runs(self):
        try:
            self.runs = reports.load(self.folder)
        except (ValueError, OSError) as exc:
            self.output.setPlainText(str(exc))
            return
        for w in [self.first, self.second]:
            w.clear()
            w.addItems([reports.title(r) for r in self.runs])
            w.setEnabled(bool(self.runs))
        if len(self.runs) > 1:
            self.second.setCurrentIndex(1)
        self.show_run()

    def show_run(self, *_):
        if not self.runs:
            self.output.setPlainText(
                "CSMod ile bir oyun oturumu başlatın veya CS2 konsolundaki FPS: Avg=…, P1=… satırını kopyalayıp VProf yapıştır’a basın. PresentMon CSV dosyaları da desteklenir."
            )
            self.delta.setPlainText(
                "İki ölçüm eklendiğinde sonuçları karşılaştırabilirsiniz."
            )
            return
        a, b = (self.runs[w.currentIndex()] for w in (self.first, self.second))
        self.output.setPlainText(reports.render(a))
        self.delta.setPlainText(
            reports.comparison(a, b) + "\n\n" + reports.advice(self.runs, a)
        )

    def store_run(self, r):
        try:
            reports.save(self.folder, r)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Rapor", str(exc))
        self.refresh_runs()
        for i, item in enumerate(self.runs):
            if item["id"] == r["id"]:
                self.first.setCurrentIndex(i)
                if i == self.second.currentIndex():
                    self.second.setCurrentIndex(0)
                self.show_run()
                break

    def tag(self):
        if not self.runs:
            return
        r = self.runs[self.first.currentIndex()]
        if r.get("trial"):
            QMessageBox.information(
                self,
                "A/B deneyi",
                "Seri başladıktan sonra deney etiketi değiştirilemez.",
            )
            return
        text, ok = QInputDialog.getText(
            self,
            "Test etiketi",
            "Aynı harita ve rotaya aynı etiketi verin.",
            text=r.get("scenario", ""),
        )
        if ok:
            self.store_run({**r, "scenario": text.strip()[:60]})

    def add_sample(self, data):
        try:
            frames = benchmark.parse(data)
        except (ValueError, OverflowError, csv.Error) as exc:
            QMessageBox.warning(self, "Ölçüm", str(exc))
            return
        name, ok = QInputDialog.getText(
            self, "Ölçüm adı", f"{frames['fps']} FPS  ·  Test sahnesi veya açıklama"
        )
        if not ok:
            return
        r = reports.new(self.db.active, "İçe aktarma")
        r.update(scenario=name.strip()[:60], result=frames["source"], frames=frames)
        self.store_run(r)

    def open_sample(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Ölçüm seç", "", "Ölçüm (*.csv *.txt *.log)"
        )
        if not path:
            return
        try:
            if Path(path).stat().st_size > 64 * 1024 * 1024:
                raise ValueError("En fazla 64 MB destekleniyor.")
            self.add_sample(
                Path(path).read_text(encoding="utf-8-sig", errors="replace")
            )
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Ölçüm", str(exc))

    def paste_sample(self):
        self.add_sample(QApplication.clipboard().text())

    def write_report(self):
        if not self.runs:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Rapor kaydet", "CSMod-rapor.txt", "Metin (*.txt)"
        )
        if path:
            try:
                Path(path).write_text(
                    self.output.toPlainText() + "\n\n" + self.delta.toPlainText(),
                    encoding="utf8",
                )
            except OSError as exc:
                QMessageBox.warning(self, "Rapor", str(exc))

    def transfer(self, export):
        if not self.leave():
            return
        if export:
            path, _ = QFileDialog.getSaveFileName(
                self, "Profili dışa aktar", "CSMod-profil.json", "Profil (*.json)"
            )
            if path:
                try:
                    sharing.export_profile(
                        Path(path), self.db.active, self.db.items[self.db.active]
                    )
                except (ValueError, OSError) as exc:
                    QMessageBox.warning(self, "Profil", str(exc))
                else:
                    self.status.setText(
                        "Profil kaydedildi · Ölçümler ve Steam bilgileri dahil edilmedi."
                    )
            return
        path, _ = QFileDialog.getOpenFileName(self, "Profil seç", "", "Profil (*.json)")
        if not path:
            return

        try:
            try:
                win.vibrance()
            except (OSError, RuntimeError, win.api.error):
                color = False
            else:
                color = True
            name, p, notes = sharing.import_profile(
                Path(path),
                self.default_profile(),
                win.modes(),
                win.CLI.exists(),
                color,
                (self.folder / benchmark.EXE).exists(),
            )
        except (ValueError, OSError, RecursionError) as exc:
            QMessageBox.warning(self, "Profil", str(exc))
            return
        if name in self.db.items:
            name = name[:15] + " kopya"
        name, ok = QInputDialog.getText(
            self,
            "Profil içe aktar",
            "\n".join([*notes, self.summary(p), "Yeni profil adı"]),
            text=name,
        )
        if ok:
            self.commit(lambda: self.db.save(p, name, True))

    def download(self):
        if (
            QMessageBox.question(
                self,
                "PresentMon",
                "Intel PresentMon 2.6.1 GitHub üzerinden indirilsin mi? Dosya özeti doğrulanır. Windows izinleri değiştirilmez.",
            )
            != QMessageBox.Yes
        ):
            return
        self.download_btn.setEnabled(False)
        self.download_btn.setText("İndiriliyor…")
        task = self.pool.submit(benchmark.install, self.folder)
        task.add_done_callback(
            lambda f: self.event_received.emit("installed", f.exception())
        )

    def setup_update(self):
        path = self.folder / "updates.json"
        self.repo = ""
        try:
            self.repo = updates.repository(
                json.loads(path.read_text(encoding="utf8"))["repo"]
            )
        except (ValueError, KeyError, TypeError, AttributeError, OSError):
            pass
        self.group("Sürüm denetimi  /  " + updates.VERSION)
        self.repo_label = label(self.repo or "GitHub deposu tanımlanmadı.", 13)
        self.section.addWidget(self.repo_label)
        row = layout()
        row.addWidget(button("Depoyu ayarla", self.configure_repo))
        self.check_btn = button("Güncellemeleri denetle", self.check_version)
        row.addWidget(self.check_btn)
        row.addWidget(button("GitHub’da aç", self.open_repo))
        row.addStretch()
        self.section.addLayout(row)

    def configure_repo(self):
        repo, ok = QInputDialog.getText(
            self,
            "GitHub deposu",
            "Açılışta sürüm kontrolü için kullanıcı/depo girin.\nGitHub’a yalnız depo adı iletilir. Kapatmak için boş bırakın.",
            text=self.repo,
        )
        if not ok:
            return
        try:
            name = updates.repository(repo) if repo.strip() else ""
            video.atomic(
                self.folder / "updates.json", json.dumps({"repo": name}).encode()
            )
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "GitHub", str(exc))
            return
        self.repo = name
        self.repo_label.setText(name or "Sürüm denetimi kapalı.")

    def open_repo(self):
        if not self.repo:
            self.configure_repo()
        if self.repo:
            QDesktopServices.openUrl(
                QUrl("https://github.com/" + self.repo + "/releases")
            )

    def check_version(self, quiet=False):
        if not self.repo:
            self.configure_repo()
        if not self.repo:
            return
        name = self.repo
        self.check_btn.setEnabled(False)
        task = self.pool.submit(updates.latest, name)
        task.add_done_callback(
            lambda f: self.event_received.emit(
                "release", (name, quiet, f.exception() or f.result())
            )
        )

    def show_release(self, data):
        self.check_btn.setEnabled(True)
        name, quiet, result = data
        if name != self.repo:
            return
        if isinstance(result, Exception):
            self.repo_label.setText(name + " · Denetleme yapılamadı")
            if not quiet:
                QMessageBox.warning(self, "GitHub", str(result))
            return
        tag, newer = result
        text = f"Yeni sürüm var · {tag}" if newer else "Uygulama güncel"
        self.repo_label.setText(name + " · " + text)
        if newer:
            self.status.setText(text + " · Oturum bölümünden GitHub’da açabilirsiniz.")
