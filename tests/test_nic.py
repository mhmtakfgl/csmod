import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from csmod.network import nic

DEVICE = "{01234567-89ab-cdef-0123-456789abcdef}"


class NicTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.folder = Path(folder)
        self.enterContext(patch.object(nic.win, "guard"))
        self.admin = self.enterContext(
            patch.object(nic.ctypes.windll.shell32, "IsUserAnAdmin", return_value=True)
        )
        self.flags = {"*EEE": 0, "RSS": 1}
        self.enterContext(
            patch.object(
                nic, "scan", return_value=[{"id": DEVICE, "flags": self.flags}]
            )
        )
        self.write = self.enterContext(
            patch.object(nic, "invoke", side_effect=self.apply)
        )

    def apply(self, action, **kwargs):
        self.assertEqual(action, "write")
        self.assertIsNotNone(nic.saved(self.folder, DEVICE, kwargs["key"]))
        self.flags[kwargs["key"]] = kwargs["value"]

    def change(self, key="*EEE", old=0, undo=False):
        nic.change(self.folder, DEVICE, key, old, undo)

    def test_independent_restore(self):
        self.change()
        self.change("RSS", 1)
        self.change(old=1, undo=True)
        self.assertEqual(self.flags, {"*EEE": 0, "RSS": 0})
        self.assertIsNone(nic.saved(self.folder, DEVICE, "*EEE"))
        self.assertEqual(nic.saved(self.folder, DEVICE, "RSS"), 1)

    def test_stale(self):
        with self.assertRaises(RuntimeError):
            self.change(old=1)
        self.write.assert_not_called()

    def test_no_admin(self):
        self.admin.return_value = False
        with self.assertRaises(RuntimeError):
            self.change()
        self.write.assert_not_called()
        self.assertFalse(list(self.folder.iterdir()))

    def test_failure_keeps_backup(self):
        self.write.side_effect = RuntimeError
        with self.assertRaises(RuntimeError):
            self.change()
        self.assertEqual(nic.saved(self.folder, DEVICE, "*EEE"), 0)
        self.change(undo=True)
        self.write.assert_called_once()

    def test_no_overwrite(self):
        self.change()
        with self.assertRaises(RuntimeError):
            self.change(old=1)
        self.assertEqual(nic.saved(self.folder, DEVICE, "*EEE"), 0)

    def test_readback(self):
        self.write.side_effect = None
        with self.assertRaises(RuntimeError):
            self.change()
        self.assertEqual(nic.saved(self.folder, DEVICE, "*EEE"), 0)
