"""Tests of scripts/gui_check.py that need neither KiCad nor a display."""

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("gui_check", ROOT / "scripts" / "gui_check.py")
gui_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gui_check)


class ColorCount(unittest.TestCase):
    def count(self, pixels, color=(228, 26, 28)):
        image = bytearray(3 * gui_check.WIDTH * gui_check.HEIGHT)
        for (x, y), value in pixels.items():
            at = 3 * (y * gui_check.WIDTH + x)
            image[at : at + 3] = bytes(value)
        return gui_check.color_count(bytes(image), color)

    def test_counts_the_plot_half_only(self):
        # The signals list on the right shows a swatch of every trace's color.
        red, right = (228, 26, 28), gui_check.WIDTH // 2
        self.assertEqual(self.count({(0, 9): red, (1, 9): red, (right - 1, 9): red, (right, 9): red}), 3)

    def test_ignores_the_same_bytes_across_two_pixels(self):
        self.assertEqual(self.count({(4, 4): (0, 228, 26), (5, 4): (28, 0, 0)}), 0)


class Hidden(unittest.TestCase):
    def test_every_hidden_trace_is_in_its_workbook(self):
        for (example, number), signals in gui_check.HIDDEN.items():
            (wbk,) = (ROOT / "simulations" / example).glob("*.wbk")
            tab = json.loads(wbk.read_text(encoding="utf-8"))["tabs"][number - 1]
            self.assertLessEqual(signals, {t["signal"] for t in tab["traces"]})


if __name__ == "__main__":
    unittest.main()
