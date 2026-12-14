import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from csmod import windows as win
from csmod.profiles import DEFAULT
from csmod.session import Session


class DisplayTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.displays = {"a": ("screen1", "one"), "b": ("screen2", "two")}
        self.enterContext(patch.object(win, "displays", return_value=self.displays))
        self.level = {"a": 60, "b": 40}

        def vibrance(target=None, token=""):
            if target is not None:
                self.level[token] = target
            return self.level[token]

        self.enterContext(patch.object(win, "vibrance", side_effect=vibrance))
        self.s = Session(
            {**DEFAULT, "follow_color": True, "fixed": False, "display_id": "b"},
            Mock(),
            self.folder,
        )

    def test_move(self):
        with patch.object(win, "game_display", side_effect=[None, "a", "b", None, "b"]):
            for expected in [(60, 40), (75, 40), (60, 75), (60, 40), (60, 75)]:
                self.s.colors(42)
                self.assertEqual(tuple(self.level.values()), expected)
        self.assertTrue(self.s.j.restore(Mock(), True))
        self.assertEqual(self.level, {"a": 60, "b": 40})

    def test_unplug(self):
        self.s.j.set("NVIDIA@b", 72)
        screen = self.displays.pop("b")
        self.assertFalse(self.s.j.restore(Mock()))
        self.assertEqual(self.level["a"], 60)
        self.displays["b"] = screen
        self.assertTrue(self.s.j.restore(Mock()))
        self.assertEqual(self.level["b"], 40)

    def test_mode_focus(self):
        state = {"b": "1920×1080 · 165 Hz"}

        def display(value, token):
            state[token] = value

        with (
            patch.object(win, "display", side_effect=display),
            patch.object(win, "current", side_effect=state.__getitem__),
            patch.object(win, "foreground", side_effect=[False, True]),
        ):
            self.s.j.set("Ekran@b", "1280×960 · 180 Hz")
            self.s.mode_focus(12)
            self.assertEqual(state["b"], "1920×1080 · 165 Hz")
            self.s.mode_focus(12)
            self.assertEqual(state["b"], "1280×960 · 180 Hz")
            self.s.j.restore(Mock())
            self.assertEqual(state, {"b": "1920×1080 · 165 Hz"})
