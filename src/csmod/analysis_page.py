import csv
import json
import sys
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
from csmod.charts import FramePlot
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
        self.frame_plot = FramePlot()
        self.box.addWidget(self.frame_plot)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMinimumHeight(180)
        self.box.addWidget(self.output, 3)
        row = layout()
        row.addWidget(label("İkinci ölçüm ve öneri", 16, MINT, 650), 1)
        self.use_advice = button("Öneriyi incele", self.apply_advice)
        self.use_advice.hide()
        self.report_actions.append(self.use_advice)
        row.addWidget(self.use_advice)
        self.box.addLayout(row)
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

    def update_benefit(self, p):
        runs = getattr(self, "runs", [])
        r = next(
            (
                r
                for r in runs
                if r["name"] == self.db.active
                and "elapsed" in r
                and r["result"] == "Tamamlandı"
                and not r.get("trial")
            ),
            None,
        )
        lines = []
        if r:
            import time

            fps = (r.get("frames") or {}).get("fps")
            stamp = time.strftime("%d.%m %H.%M", time.localtime(r["ts"]))
            lines.append(
                f"Son oyun · {stamp} · {r['elapsed'] // 60} dk · Maç pingi ölçülmedi · "
                + (f"Ölçülen {fps:.1f} FPS" if fps else "FPS ölçülmedi")
            )
            lines.append(
                r["route_delta"]
                if "route_delta" in r
                else reports.route_delta(r, getattr(self, "data", []))
            )
            if not lines[-1]:
                lines[-1] = "Rota testi · Karşılaştırılabilir iki rota yok."
        lines.append(trials.forecast(runs, p))
        self.benefit.setText("\n".join(lines))

    def refresh_runs(self):
        try:
            self.runs = reports.load(self.folder)
        except (ValueError, OSError) as exc:
            self.output.setPlainText(str(exc))
            return
        if not self.loading:
            self.update_benefit(self.values())
        for w in [self.first, self.second]:
            w.clear()
            w.addItems([reports.title(r) for r in self.runs])
            w.setEnabled(bool(self.runs))
        if len(self.runs) > 1:
            self.second.setCurrentIndex(1)
        self.show_run()

    def recommendation(self):
        if not self.runs or self.first.currentIndex() < 0:
            return None
        selected = self.runs[self.first.currentIndex()]
        field = selected.get("field")
        if (
            not selected.get("trial")
            or field not in trials.OPTIONS
            or not selected.get("scenario")
        ):
            return None
        token = trials.trial_id(self.values(), field, selected["scenario"])
        if token != selected["trial"]:
            return None
        rows, _ = trials.series(self.runs, token, field)
        side, _ = trials.verdict(rows)
        if not side:
            return None
        title, a, b = trials.OPTIONS[field]
        chosen = a if side == "A" else b
        if self.values()[field] == chosen:
            return None
        return field, chosen, title, side

    def apply_advice(self):
        rec = self.recommendation()
        if not rec or self.job or self.running:
            return
        field, chosen, title, side = rec
        target = (
            ("CS2 için kapalı" if chosen else "CS2 için açık")
            if field == "cpu"
            else chosen
        )
        if (
            QMessageBox.question(
                self,
                "Deney sonucunu uygula",
                f"{self.db.active}  ·  {title}  ·  {target}\n\nÜç eşleştirmede de {side} daha dengeli. Yalnızca bu seçimi düzenleme ekranına aktarmak ister misiniz? Kaydet düğmesiyle kalıcı hale gelir.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            == QMessageBox.Yes
        ):
            if field == "cpu":
                self.controls[field].setChecked(chosen)
            else:
                self.controls[field].setCurrentText(chosen)
            self.page(2)
            self.tabs_by_page[2][0].click()
            self.status.setText(
                "Öneri uygulandı · profili kaydetmeden önce kontrol edin."
            )

    def show_run(self, *_):
        self.use_advice.setVisible(bool(self.recommendation()))
        if not self.runs:
            self.frame_plot.hide()
            self.output.setPlainText(
                "CSMod ile bir oyun oturumu başlatın veya CS2 konsolundaki FPS: Avg=…, P1=… satırını kopyalayıp VProf yapıştır’a basın. PresentMon CSV dosyaları da desteklenir."
            )
            self.delta.setPlainText(
                "İki ölçüm eklendiğinde sonuçları karşılaştırabilirsiniz."
            )
            return
        a, b = (self.runs[w.currentIndex()] for w in (self.first, self.second))
        self.frame_plot.compare(a, b)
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
        self.updating = False
        self.release = None
        self.repo = updates.OFFICIAL if not path.exists() else ""
        try:
            self.repo = updates.repository(
                json.loads(path.read_text(encoding="utf8"))["repo"]
            )
        except (ValueError, KeyError, TypeError, AttributeError, OSError):
            pass
        self.group("Sürüm denetimi  /  " + updates.VERSION)
        self.repo_label = label(self.repo or "Sürüm denetimi kapalı.", 13)
        self.section.addWidget(self.repo_label)
        row = layout()
        self.repo_btn = button("Depoyu ayarla", self.configure_repo)
        row.addWidget(self.repo_btn)
        self.check_btn = button("Güncellemeleri denetle", self.check_version)
        row.addWidget(self.check_btn)
        row.addWidget(button("GitHub’da aç", self.open_repo))
        row.addStretch()
        self.section.addLayout(row)

        self.install_btn = button(
            "Güncelle ve yeniden başlat", self.request_update, "primary"
        )
        self.section.addWidget(self.install_btn)
        self.install_btn.hide()
        hint = label(
            "Açılışta sürümler denetlenir. Yalnızca mhmtakfgl/csmod sürümleri onayınızla indirilir ve SHA-256 ile doğrulanır. Denetimi kapatmak için depo alanını boş bırakın.",
            13,
            MINT,
        )
        hint.setWordWrap(True)
        self.section.addWidget(hint)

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
        self.release = None
        self.install_btn.hide()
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
        if not self.check_btn.isEnabled():
            return
        self.release = None
        self.install_btn.hide()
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
        if not result.newer:
            self.repo_label.setText(name + " · Uygulama güncel")
            return
        text = f"Yeni sürüm var · {result.tag}"
        self.repo_label.setText(name + " · " + text)
        if (
            name != updates.OFFICIAL
            or not result.digest
            or not getattr(sys, "frozen", False)
        ):
            self.status.setText(text + " · GitHub’da açın.")
            return
        self.release = result
        self.install_btn.show()
        self.status.setText(text + " · Oturum → Güncellemeler")
        if self.can_update():
            self.request_update()

    def can_update(self):
        return not (
            self.job
            or self.running
            or self.dirty
            or self.graphics.dirty()
            or (self.folder / "session.json").exists()
            or QApplication.activeModalWidget()
            or not self.download_btn.isEnabled()
            or win.game()
        )

    def request_update(self):
        release = self.release
        if self.updating or not release:
            return
        if not self.can_update():
            QMessageBox.information(
                self,
                "CSMod",
                "Oyunu kapatın, işlemleri tamamlayın ve bekleyen değişiklikleri kaydedin.",
            )
            return
        if (
            QMessageBox.question(
                self,
                "CSMod güncellemesi",
                f"{updates.VERSION} → {release.tag}\nGitHub’dan CSMod.exe ({release.size / 1048576:.1f} MiB) indirilsin ve CSMod yeniden başlatılsın mı?\nÖnceki sürüm aynı klasörde .bak olarak saklanır.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        if not self.can_update():
            return
        self.updating = True
        for btn in (self.check_btn, self.repo_btn, self.install_btn):
            btn.setEnabled(False)
        self.install_btn.setText("İndiriliyor ve doğrulanıyor…")
        self.status.setText("CSMod güncellemesi indiriliyor…")
        task = self.pool.submit(updates.download, release)
        task.add_done_callback(
            lambda f: self.event_received.emit(
                "update_download", f.exception() or f.result()
            )
        )

    def finish_update(self, result):
        self.updating = False
        for btn in (self.check_btn, self.repo_btn, self.install_btn):
            btn.setEnabled(True)
        self.install_btn.setText("Güncelle ve yeniden başlat")
        if not self.can_update():
            self.status.setText(
                "Kurulum ertelendi · Oturum → Güncellemeler bölümünden tekrar deneyin."
            )
            return
        if not isinstance(result, Exception):
            try:
                updates.install(self.release, result)
            except (OSError, ValueError) as exc:
                result = exc
        if isinstance(result, Exception):
            self.status.setText("Güncelleme kurulamadı.")
            QMessageBox.warning(
                self,
                "CSMod",
                f"{result}\nGitHub’da aç düğmesiyle elle indirebilirsiniz.",
            )
            return
        self.close()
        QApplication.quit()
