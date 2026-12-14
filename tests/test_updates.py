import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from csmod import updates as u


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.payload = b"MZ fixture"
        self.digest = hashlib.sha256(self.payload).hexdigest()
        self.asset = {
            "name": "CSMod.exe",
            "state": "uploaded",
            "size": len(self.payload),
            "digest": "sha256:" + self.digest,
        }
        self.data = {"tag_name": "v99.1.0", "assets": [self.asset]}
        self.release = u.parse_release(self.data, u.OFFICIAL)

    def test_official_releases_only(self):
        self.assertEqual(self.release.digest, self.digest)
        self.assertFalse(u.parse_release(self.data, "other/repo").digest)
        for flag in ("draft", "prerelease"):
            self.assertFalse(
                u.parse_release({**self.data, flag: True}, u.OFFICIAL).digest
            )
        self.data["tag_name"] = u.VERSION
        self.assertFalse(u.parse_release(self.data, u.OFFICIAL).newer)

    def test_missing_digest(self):
        self.asset.pop("digest")
        self.assertFalse(u.parse_release(self.data, u.OFFICIAL).digest)

    def fetch(self, payload, host="release-assets.githubusercontent.com"):
        response = io.BytesIO(payload)
        response.geturl = lambda: "https://" + host + "/file"
        with patch.object(u.urllib.request, "urlopen", return_value=response):
            return u.download(self.release)

    def test_download(self):
        self.assertEqual(self.fetch(self.payload), self.payload)
        for payload in [self.payload[:-1], self.payload + b"!", b"MZ corrupt"]:
            with self.assertRaises(ValueError):
                self.fetch(payload)
        with self.assertRaises(ValueError):
            self.fetch(self.payload, "untrusted.invalid")

    def test_backup_and_restart(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(u.subprocess, "Popen") as launch,
        ):
            current = Path(folder) / "CSMod.exe"
            current.write_bytes(b"old")
            u.replace_executable(current, self.payload, self.digest)
            self.assertEqual(current.read_bytes(), self.payload)
            self.assertEqual(next(current.parent.glob("*.bak")).read_bytes(), b"old")
            self.assertEqual(launch.call_args.args[0], [str(current), "--updated"])

    def test_rollback(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(u.subprocess, "Popen", side_effect=OSError),
        ):
            current = Path(folder) / "CSMod.exe"
            current.write_bytes(b"old")
            with self.assertRaises(OSError):
                u.replace_executable(current, self.payload, self.digest)
            self.assertEqual(current.read_bytes(), b"old")
            self.assertEqual(list(current.parent.iterdir()), [current])

    def test_wrong_digest_keeps_original(self):
        with tempfile.TemporaryDirectory() as folder:
            current = Path(folder) / "CSMod.exe"
            current.write_bytes(b"old")
            with self.assertRaises(ValueError):
                u.replace_executable(current, self.payload, "0" * 64)
            self.assertEqual(current.read_bytes(), b"old")
