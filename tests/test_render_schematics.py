#!/usr/bin/env python3
"""Tests of scripts/render_schematics.py."""

import importlib.util
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


@unittest.skipUnless(importlib.util.find_spec("PIL"), "Pillow is not installed")
class CloseGaps(unittest.TestCase):
    def test_only_long_gaps_shrink_and_no_drawing_is_lost(self):
        import render_schematics
        from PIL import Image

        gap = render_schematics.MAX_GAP
        # Drawing, a gap at the limit, drawing, a long gap, drawing.
        used = [1] * 3 + [0] * gap + [1] * 2 + [0] * (gap + 50) + [1] * 4
        image = Image.new("L", (1, len(used)))
        image.putdata([255 * u for u in used])
        closed = render_schematics.close_gaps(image.convert("RGB"), used)
        rows = [int(closed.getpixel((0, y))[0] > 0) for y in range(closed.height)]
        self.assertEqual(rows, [1] * 3 + [0] * gap + [1] * 2 + [0] * gap + [1] * 4)


if __name__ == "__main__":
    unittest.main()
