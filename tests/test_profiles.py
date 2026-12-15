import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from csmod.profiles import DEFAULT, Profiles


class ProfileTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "profiles.json"
        self.db = Profiles(self.path)

    def test_lifecycle(self):
        first = self.db.active
        self.db.save({**DEFAULT, "game": 65}, "İkinci", True)
        self.assertEqual(Profiles(self.path).active, "İkinci")
        self.db.save(self.db.items["İkinci"], "Yeni")
        self.assertNotIn("İkinci", self.db.items)
        self.db.select(first)
        self.assertEqual(Profiles(self.path).items[first]["game"], 75)
        self.db.delete()
        self.assertEqual(Profiles(self.path).items["Yeni"]["game"], 65)
        with self.assertRaises(ValueError):
            self.db.delete()

    def test_validation(self):
        for p in ({"ping": 0}, {"game": 101}, {"audio": " "}, {"cpu": 1}):
            with self.assertRaises(ValueError):
                self.db.save({**DEFAULT, **p})
        with self.assertRaises(ValueError):
            self.db.save(DEFAULT, "rekabetçi", True)

    def test_pause_upgrade(self):
        from csmod.profiles import upgrade

        old = DEFAULT.copy()
        del old["pause"]
        self.assertEqual(upgrade({"items": {"old": old}})["items"]["old"], DEFAULT)
        for name in (
            "cs2.exe",
            "explorer.exe",
            "OneDrive.exe",
            "ts3client_win64.exe",
            "steam.exe",
            "audiodg.exe",
            "SteelSeriesGG.exe",
        ):
            with self.assertRaises(ValueError):
                self.db.save({**DEFAULT, "pause": [name]})

    def test_backup_before_first_write(self):
        import json

        from csmod.profiles import Profiles

        p = {
            k: v
            for k, v in DEFAULT.items()
            if k not in ("watch_apps", "protect", "close_apps")
        }
        raw = json.dumps({"active": "test", "items": {"test": p}}).encode()
        self.path.write_bytes(raw)
        db = Profiles(self.path)
        self.assertFalse(db.items["test"]["watch_apps"])
        db.save(dict(DEFAULT, protect=["brave.exe"]))
        self.assertEqual(
            next(self.path.parent.glob("profiles-before-1.11-*.json")).read_bytes(), raw
        )
        self.assertEqual(Profiles(self.path).items["test"]["protect"], ["brave.exe"])

    def test_corruption(self):
        self.path.write_text("broken")
        with self.assertRaises(ValueError):
            Profiles(self.path)
        self.assertEqual(self.path.read_text(), "broken")

    def test_failed_save(self):
        self.db.save(DEFAULT)
        with (
            patch("csmod.profiles.os.replace", side_effect=PermissionError),
            self.assertRaises(PermissionError),
        ):
            self.db.save(DEFAULT, "Yeni")
        self.assertEqual(Profiles(self.path).active, self.db.active)
