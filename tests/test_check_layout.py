"""Tests of scripts/check_layout.py."""

import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_layout", ROOT / "scripts" / "check_layout.py")
check_layout = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_layout)


class CheckTraces(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.example = Path(tmp) / "buck"
        shutil.copytree(ROOT / "simulations" / "buck-converter-open-loop", self.example)
        (self.sch,) = self.example.glob("*.kicad_sch")

    def replace_directive(self, new: str) -> None:
        text = self.sch.read_text(encoding="utf-8")
        self.assertEqual(text.count("\\n.save I(L1)"), 1)
        self.sch.write_text(text.replace("\\n.save I(L1)", new), encoding="utf-8")

    def test_accepts_a_trace_a_save_directive_names(self):
        self.assertEqual(check_layout.check_traces(self.example), [])

    def test_refuses_a_trace_nothing_lists(self):
        self.replace_directive("")
        (error,) = check_layout.check_traces(self.example)
        self.assertIn("KiCad drops the TRAN trace I(L1)", error)

    def test_refuses_a_trace_when_the_directive_names_another(self):
        self.replace_directive("\\n.save I(L2)")
        self.assertEqual(len(check_layout.check_traces(self.example)), 1)


if __name__ == "__main__":
    unittest.main()
