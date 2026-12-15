"""Exercise the desktop layout with synthetic profiles and measurements."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PySide6.QtWidgets import QApplication, QMessageBox

from csmod import windows as win
from csmod.app import STYLE, App


class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])
        cls.qt.setStyle("Fusion")
        cls.qt.setStyleSheet(STYLE)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for target, value in [
            (win.game, None),
            (win.vibrance, 50),
            (win.current, "1920×1080 · 144 Hz"),
            (win.modes, {"1920×1080 · 144 Hz": None}),
        ]:
            mock = patch.object(win, target.__name__, return_value=value)
            mock.start()
            self.addCleanup(mock.stop)
        steam = patch("csmod.video.locate", side_effect=FileNotFoundError)
        steam.start()
        self.addCleanup(steam.stop)
        self.ui = App(self.root)
        self.ui.show()
        self.addCleanup(self.ui.close)

    def test_navigation(self):
        self.ui.resize(958, 610)
        for index, nav in enumerate(self.ui.nav):
            nav.click()
            self.qt.processEvents()
            self.assertEqual(self.ui.stack.currentIndex(), index)
            self.assertEqual(
                self.ui.stack.currentWidget().horizontalScrollBar().maximum(), 0
            )

    def test_without_nvidia_or_warp(self):
        with (
            patch("csmod.windows.vibrance", side_effect=OSError("No driver")),
            patch("csmod.windows.CLI", self.root / "missing.exe"),
            patch("csmod.windows.displays", return_value={}),
        ):
            ui = App(self.root)
            try:
                self.assertFalse(ui.values()["warp"])
                self.assertFalse(ui.values()["color"])
                self.assertIn("erişilemiyor", ui.color_title.text())
                self.assertTrue(ui.launch.isEnabled())
                ui.page(3)
                self.assertEqual(ui.display_choice.count(), 1)
            finally:
                ui.close()

    def test_check_capture(self):
        from PySide6.QtTest import QTest

        with patch("csmod.benchmark.capture", return_value=None) as capture:
            self.ui.page(5)
            self.ui.tabs_by_page[5][1].click()
            self.ui.check_capture.click()
            for _ in range(100):
                if not self.ui.job:
                    break
                QTest.qWait(10)
            self.assertIsNone(self.ui.job)
            self.assertTrue(capture.call_args.kwargs["check_only"])
            self.assertIn("doğrulandı", self.ui.status.text())
            self.assertFalse((self.root / "session.json").exists())

    def test_load_decline(self):
        from PySide6.QtWidgets import QMessageBox

        self.ui.page(1)
        with (
            patch.object(QMessageBox, "question", return_value=QMessageBox.No),
            patch("csmod.app.Session") as session,
        ):
            self.ui.load_btn.click()
            session.assert_not_called()
        self.ui.receive("load_result", "test result")
        self.assertEqual(self.ui.load_result.text(), "test result")

    def test_card_controls(self):
        d = {
            "id": "{01234567-89ab-cdef-0123-456789abcdef}",
            "flags": {"*EEE": 0},
            "name": "LAN",
            "status": "Up",
            "mtu": 1500,
        }
        self.ui.receive("cards", [d])
        self.assertFalse(self.ui.nic_rows["RSS"][1].isEnabled())
        self.assertEqual(self.ui.nic_rows["*EEE"][1].text(), "Aç")
        with patch("csmod.network.nic.saved", return_value=0):
            self.ui.show_card()
            self.assertEqual(self.ui.nic_rows["*EEE"][1].text(), "Geri yükle")
        self.ui.receive("cards", [])
        self.assertFalse(self.ui.nic_rows["*EEE"][1].isEnabled())

    def test_second_monitor(self):
        token = "b" * 24
        with (
            patch.object(win, "modes", return_value={"1600×900 · 120 Hz": None}),
            patch.object(win, "current", return_value="1600×900 · 120 Hz"),
        ):
            self.ui.display_choice.addItem("Test", token)
            self.ui.display_choice.setCurrentIndex(self.ui.display_choice.count() - 1)
            self.assertEqual(self.ui.values()["display_id"], token)
            self.assertEqual(self.ui.values()["hz"], 120)
            self.assertEqual(self.ui.values()["resolution"], "1600×900")
        self.ui.display_choice.setCurrentIndex(0)

    def test_profile_diff(self):
        from csmod.overview import differences

        current = self.ui.values()
        self.assertEqual(differences(self.ui, current, current), [])
        changed = {**current, "cpu": not current["cpu"], "pause": ["Spotify.exe"]}
        diff = differences(self.ui, current, changed)
        self.assertEqual(len(diff), 2)
        self.assertIn("Spotify.exe", " ".join(diff))

    def test_power_choice(self):
        self.ui.page(2)
        self.assertEqual(self.ui.values()["power"], "")
        if self.ui.power_choice.count() > 1:
            self.ui.power_choice.setCurrentIndex(1)
            self.assertEqual(
                self.ui.values()["power"], self.ui.power_choice.itemData(1)
            )
            self.assertIn(
                self.ui.power_choice.currentText(), self.ui.summary(self.ui.values())
            )
            self.ui.power_choice.setCurrentIndex(0)

    def fake_running(self, name="brave.exe"):
        proc = Mock()
        proc.memory_info.return_value.rss = 1000000
        proc.cpu_percent.return_value = 1
        self.ui.sampled = [(proc, name)]
        self.ui.app_stats.setCurrentItem(None)
        self.ui.app_usage()
        return proc

    def test_protection_filter_and_saved_watch(self):
        self.fake_running("Spotify.exe")
        self.ui.exit_btn.click()
        self.assertEqual(self.ui.values()["close_apps"], ["Spotify.exe"])
        self.ui.protect_btn.click()
        self.ui.controls["watch_apps"].setChecked(True)
        self.assertTrue(self.ui.save())
        self.assertFalse(self.ui.close_btn.isEnabled())
        self.assertEqual(self.ui.values()["protect"], ["Spotify.exe"])
        self.assertEqual(self.ui.values()["close_apps"], [])
        self.ui.app_search.setText("spotifY.exe")
        self.assertEqual(self.ui.app_stats.topLevelItemCount(), 1)
        self.assertTrue(self.ui.db.items[self.ui.db.active]["watch_apps"])

    def test_locked_voice(self):
        self.fake_running("ts3client_win32.exe")
        for b in (
            self.ui.lower_btn,
            self.ui.pause_btn,
            self.ui.close_btn,
            self.ui.exit_btn,
        ):
            self.assertFalse(b.isEnabled())
        self.assertFalse(self.ui.dirty)

    def test_rules_stay_on_selection(self):
        self.fake_running("brave.exe")
        self.ui.app_metrics["Spotify.exe"] = [3, 25, 400, 2, 1]
        self.ui.sync_running()
        self.assertEqual(self.ui.current_app(), "brave.exe")
        self.ui.app_filter.setCurrentIndex(4)
        self.assertEqual(self.ui.app_stats.topLevelItemCount(), 1)
        self.assertEqual(self.ui.app_stats.topLevelItem(0).text(0), "Spotify.exe")

    def test_visible_app_rates(self):
        self.fake_running()
        self.ui.net_rates = {"brave.exe": (2500000, 13000)}
        self.ui.sync_running()
        item = self.ui.app_stats.currentItem()
        self.assertEqual(item.text(5), "2.5 MB/s")
        self.assertEqual(item.text(6), "13.0 KB/s")
        self.assertIn("trafiği", self.ui.advice.text())

    def test_running_roundtrip(self):
        self.fake_running()
        self.ui.lower_btn.click()
        self.assertEqual(self.ui.values()["background"], ["brave.exe"])
        self.ui.pause_btn.click()
        self.assertTrue(self.ui.save())
        self.assertIn("Askıya al", self.ui.app_stats.currentItem().text(7))
        other = App(self.root)
        try:
            self.assertFalse(other.dirty)
            self.assertEqual(other.values()["pause"], ["brave.exe"])
            self.assertEqual(other.values()["background"], [])
        finally:
            other.close()
        self.ui.clear_btn.click()
        self.assertTrue(self.ui.save())
        self.assertEqual(self.ui.values()["pause"], [])

    def test_close_selection(self):
        proc = self.fake_running()
        with (
            patch.object(win, "request_close", return_value=1) as close,
            patch.object(
                QMessageBox, "question", side_effect=[QMessageBox.No, QMessageBox.Yes]
            ),
        ):
            self.ui.close_btn.click()
            close.assert_not_called()
            self.ui.close_btn.click()
            close.assert_called_once_with([proc], "brave.exe")
        self.assertFalse(self.ui.dirty)
        self.assertEqual(win.request_close([proc], "ts3client_win64.exe"), 0)

    def test_running_supported_actions(self):
        self.fake_running("OneDrive.exe")
        self.assertFalse(self.ui.pause_btn.isEnabled())
        self.assertTrue(self.ui.lower_btn.isEnabled())
        self.fake_running("webwallpaper64.exe")
        self.assertTrue(self.ui.pause_btn.isEnabled())
        self.assertFalse(self.ui.lower_btn.isEnabled())

    def test_pause_priority(self):
        self.ui.lists["background"]["Discord.exe"].setChecked(True)
        self.ui.lists["pause"]["Discord.exe"].setChecked(True)
        self.assertEqual(self.ui.values()["background"], [])
        self.assertEqual(self.ui.values()["pause"], ["Discord.exe"])
        self.ui.lists["pause"]["Discord.exe"].setChecked(False)

    def test_sections(self):
        self.ui.resize(958, 610)
        before = self.ui.values()
        for page, buttons in self.ui.tabs_by_page.items():
            self.ui.page(page)
            for btn in buttons:
                btn.click()
                self.qt.processEvents()
                self.assertTrue(btn.isChecked())
                self.assertEqual(sum(b.isChecked() for b in buttons), 1)
                self.assertEqual(
                    self.ui.stack.currentWidget().horizontalScrollBar().maximum(), 0
                )
        self.assertEqual(before, self.ui.values())
        self.assertTrue(all(w.toolTip() for w in self.ui.controls.values()))
        for w in self.ui.controls.values():
            for child in getattr(w, "steps", []):
                self.assertTrue(w.rect().contains(child.geometry()), w.accessibleName())

    def test_autoexec_dialog(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import (
            QCheckBox,
            QMessageBox,
            QPlainTextEdit,
            QPushButton,
        )

        path = self.root / "autoexec.cfg"
        path.write_bytes(b"// original")

        def click():
            dialog = self.qt.activeModalWidget()
            dialog.findChildren(QCheckBox)[0].setChecked(True)
            self.preview = dialog.findChild(QPlainTextEdit).toPlainText()
            for b in dialog.findChildren(QPushButton):
                if b.text() == "Kaydet":
                    b.click()
                    return
            dialog.reject()

        with (
            patch("csmod.config.locate", return_value=path),
            patch.object(QMessageBox, "question", return_value=QMessageBox.Yes),
        ):
            QTimer.singleShot(80, click)
            self.ui.graphics.autoexec()
        self.assertIn("fps_max", self.preview)
        self.assertTrue(path.read_bytes().startswith(b"// original"))
        self.assertIn(b"fps_max", path.read_bytes())

    def test_network_table(self):
        record = {
            "ts": 1700000000,
            "rows": [[38.5, 1.1, 11], [None, None, 0]] * 4,
            "cap": 50,
            "label": "Ölçüm",
            "route": "Normal",
            "busy": False,
        }
        (self.root / "history.json").write_text(json.dumps([record]), encoding="utf8")
        self.ui.readings()
        latency, bar, jitter, count = self.ui.latency[0]
        self.assertGreater(bar.value(), 0)
        self.assertEqual(
            (latency.text(), jitter.text(), count.text()),
            ("38.5 ms", "1.1 ms", "11 / 12"),
        )
        self.assertEqual(self.ui.latency[1][0].text(), "—")
        self.assertEqual(self.ui.latency[1][1].value(), 0)
