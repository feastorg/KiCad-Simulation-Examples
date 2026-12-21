#!/usr/bin/env python3
"""Tests of scripts/generate_sim_pages.py."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import generate_sim_pages as pages  # noqa: E402


class EscapePipes(unittest.TestCase):
    def test_absolute_value_is_escaped(self):
        self.assertEqual(pages.escape_pipes("1/(|Vgs| − |Vto|)"), r"1/(\|Vgs\| − \|Vto\|)")

    def test_tables_and_code_are_left_alone(self):
        for text in ("| a | b |\n|---|---|", "run `a | b` here", "```sh\na | b\n```"):
            self.assertEqual(pages.escape_pipes(text), text)


class SplitReadme(unittest.TestCase):
    def test_title_first_paragraph_and_body(self):
        readme = "# RC Charge\n\nA step.\n\n## Circuit\n\nV1.\n"
        self.assertEqual(pages.split_readme(readme), ("RC Charge", "A step.", "## Circuit\n\nV1."))


class InlineHtml(unittest.TestCase):
    def test_code_becomes_html_and_the_rest_is_escaped(self):
        self.assertEqual(pages.inline_html("The `.op` run, a < b"), "The <code>.op</code> run, a &lt; b")


if __name__ == "__main__":
    unittest.main()
