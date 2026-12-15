"""Recover just this CSMod session when its owner exits unexpectedly."""

import os
import subprocess
import sys
import time
import uuid

import psutil
from PySide6.QtCore import QLockFile

from csmod import reports
from csmod import windows as win
from csmod.journal import ROOT, Journal


def retry(journal, log, completed=False):
    for attempt in range(3):
        if attempt:
            time.sleep(attempt)
        if journal.restore(log, completed):
            return True
        if win.game():
            break
    return False


def owner_alive(pid, created):
    try:
        return psutil.Process(pid).create_time() == created
    except psutil.NoSuchProcess:
        return False
    except psutil.AccessDenied:
        return True


class Guard:
    def __init__(self, folder):
        self.token = uuid.uuid4().hex
        self.marker = folder / ("guard-" + self.token)
        self.child = None

    def start(self):
        args = [sys.executable]
        env = os.environ.copy()
        if getattr(sys, "frozen", False):
            env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        else:
            args.extend(["-m", "csmod.app"])
        args.extend(
            [
                "--recover-session",
                str(os.getpid()),
                str(psutil.Process().create_time()),
                self.token,
            ]
        )
        self.child = subprocess.Popen(
            args, env=env, creationflags=subprocess.CREATE_NO_WINDOW
        )
        for _ in range(200):
            if self.child.poll() is not None:
                break
            if self.marker.exists():
                return
            time.sleep(0.1)
        self.stop()
        raise RuntimeError(
            "Kurtarma yardımcısı başlatılamadı. Oturum değişiklikleri uygulanmadı."
        )

    def stop(self):
        self.marker.unlink(missing_ok=True)


def recover_orphan(folder, token):
    journal = Journal(folder)
    if not journal.entries or any(
        item.get("owner") != token for item in journal.entries.values()
    ):
        return
    if win.game():
        return
    record = reports.new("Otomatik kurtarma", "Kesilen oturum")
    ok = retry(journal, record["events"].append)
    record["restore"] = "Tamamlandı" if ok else "Bekliyor"
    record["result"] = "Kurtarıldı" if ok else "Kurtarma gerekli"
    record["audit"] = journal.summary()
    reports.save(folder, record)


def supervise(pid, created, token, folder=ROOT):
    if not owner_alive(pid, created):
        return
    marker = folder / ("guard-" + token)
    marker.write_text(str(os.getpid()), encoding="ascii")
    try:
        while marker.exists() and owner_alive(pid, created):
            time.sleep(1)
        if not marker.exists() or not (folder / "session.json").exists():
            return
        # Wait out a game exit/relaunch. A new CSMod takes ownership via app.lock.
        quiet = 0
        while quiet < 5:
            quiet = 0 if win.game() else quiet + 1
            time.sleep(1)
            if not marker.exists() or not (folder / "session.json").exists():
                return
        lock = QLockFile(str(folder / "app.lock"))
        lock.setStaleLockTime(0)
        if lock.tryLock(2000):
            try:
                recover_orphan(folder, token)
            finally:
                lock.unlock()
    finally:
        marker.unlink(missing_ok=True)
