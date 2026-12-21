#!/usr/bin/env python3
"""Tests of plotting in scripts/simulate.py, with kicad-cli, ngspice and matplotlib stubbed."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import simulate  # noqa: E402


def fake_ngspice(args, cwd=None, **kwargs):
    # Write each file the deck's wrdata commands name, as ngspice would.
    deck = (Path(cwd) / "deck.cir").read_text(encoding="utf-8")
    for name in re.findall(r"^wrdata (\S+)", deck, re.MULTILINE):
        (Path(cwd) / name).write_text(" 0 1\n 1 2\n", encoding="utf-8")
    return subprocess.CompletedProcess(args, 0, "", "")


class PlotTraces(unittest.TestCase):
    def plot(self, signals: list[str]) -> tuple[list[str], list[Path]]:
        with tempfile.TemporaryDirectory() as tmp:
            example = Path(tmp) / "fixture"
            example.mkdir()
            tab = {"analysis": "TRAN", "commands": [".tran 1u 1m"], "traces": [{"signal": s, "color": "rgb(1, 2, 3)"} for s in signals]}
            (example / "fixture.wbk").write_text(json.dumps({"tabs": [tab]}), encoding="utf-8")
            (example / "fixture.kicad_pro").write_text(json.dumps({"schematic": {}}), encoding="utf-8")
            out = Path(tmp) / "plots"
            with (
                mock.patch.object(simulate, "export_netlist", return_value="* netlist"),
                mock.patch.object(simulate.subprocess, "run", side_effect=fake_ngspice),
                mock.patch.object(simulate, "draw", side_effect=lambda data, traces, command, svg: svg.write_text("")),
            ):
                errors = simulate.plot(example, out)
            return errors, sorted(p.relative_to(out) for p in out.rglob("*.svg"))

    def test_tab_with_no_translatable_trace_fails(self):
        errors, written = self.plot(["P(R1)"])
        self.assertEqual(errors, ["fixture: tran: no ngspice expression for traces ['P(R1)']"])
        self.assertEqual(written, [])

    def test_partly_translated_tab_fails_and_plots_the_rest(self):
        errors, written = self.plot(["V(/out)", "P(R1)"])
        self.assertEqual(errors, ["fixture: tran: no ngspice expression for traces ['P(R1)']"])
        self.assertEqual(written, [Path("fixture/tran.svg")])

    def test_translated_tab_plots(self):
        errors, written = self.plot(["V(/out)", "I(R1)"])
        self.assertEqual(errors, [])
        self.assertEqual(written, [Path("fixture/tran-current.svg"), Path("fixture/tran.svg")])

    def test_axes_name_what_the_analysis_sweeps(self):
        self.assertEqual(simulate.x_axis(".tran 1u 1m"), ("Time", "s"))
        self.assertEqual(simulate.x_axis(".noise v(Out) V1 dec 20 1 10Meg"), ("Frequency", "Hz"))
        self.assertEqual(simulate.x_axis(".dc R1 1k 10k 100"), ("R1", "Ω"))
        self.assertEqual(simulate.x_axis(".dc TEMP -40 85 5"), ("Temperature", "°C"))
        self.assertEqual(simulate.y_axis(["I(R1) (gain)"]), ("Gain", "dB"))

    def test_nested_sweep_leaves_a_gap_where_x_jumps_back(self):
        xs, ys = simulate.split_sweeps([0, 1, 2, 0, 1, 2], [0, 5, 5, 0, 9, 9])
        self.assertEqual([x for x in xs if x == x], [0, 1, 2, 0, 1, 2])
        self.assertTrue(xs[3] != xs[3] and ys[3] != ys[3])
        self.assertEqual(simulate.split_sweeps([0, 1], [2, 3]), ([0, 1], [2, 3]))


if __name__ == "__main__":
    unittest.main()
