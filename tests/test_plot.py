#!/usr/bin/env python3
"""Tests of plotting in scripts/simulate.py, with kicad-cli, ngspice and matplotlib stubbed."""

import importlib.util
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
            self.written, self.drawn = {}, {}  # per data file: what ngspice is told to write, what is drawn from it

            def ngspice(args, cwd=None, **kwargs):
                deck = (Path(cwd) / "deck.cir").read_text(encoding="utf-8")
                self.written.update((n, e.split()) for n, e in re.findall(r"^wrdata (\S+) (.+)$", deck, re.MULTILINE))
                return fake_ngspice(args, cwd, **kwargs)

            def draw(data, traces, command, svg):
                self.drawn[data.name] = traces
                svg.write_text("")

            with (
                mock.patch.object(simulate, "export_netlist", return_value="* netlist"),
                mock.patch.object(simulate.subprocess, "run", side_effect=ngspice),
                mock.patch.object(simulate, "draw", side_effect=draw),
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

    def test_each_trace_is_drawn_from_its_own_columns(self):
        self.plot(["V(In)", "V(/out)", "I(R1)", "V(a)-V(b)"])
        self.assertEqual([t[0] for t in self.drawn["tran.txt"]], ["V(In)", "V(/out)", "V(a)-V(b)"])
        self.assertEqual({n: [t[2] for t in traces] for n, traces in self.drawn.items()}, self.written)

    def test_axes_name_what_the_analysis_sweeps(self):
        self.assertEqual(simulate.x_axis(".tran 1u 1m"), ("Time", "s"))
        self.assertEqual(simulate.x_axis(".noise v(Out) V1 dec 20 1 10Meg"), ("Frequency", "Hz"))
        self.assertEqual(simulate.x_axis(".dc R1 1k 10k 100"), ("R1", "Ω"))
        self.assertEqual(simulate.x_axis(".dc TEMP -40 85 5"), ("Temperature", "°C"))
        self.assertEqual(simulate.y_axis(["I(R1) (gain)"]), ("Gain", "dB"))
        self.assertEqual(simulate.y_axis(["I(R1)"]), ("Current", "A"))
        self.assertEqual(simulate.y_axis(["onoise_spectrum"]), ("Noise density", "V/√Hz"))

    def test_nested_sweep_leaves_a_gap_where_x_jumps_back(self):
        xs, ys = simulate.split_sweeps([0, 1, 2, 0, 1, 2], [0, 5, 5, 0, 9, 9])
        self.assertEqual([x for x in xs if x == x], [0, 1, 2, 0, 1, 2])
        self.assertTrue(xs[3] != xs[3] and ys[3] != ys[3])
        for whole in ([0, 1, 2], [2, 1, 0], [3, 3, 3]):
            self.assertEqual(simulate.split_sweeps(whole, [5, 6, 7]), (whole, [5, 6, 7]))
        self.assertEqual(simulate.split_sweeps([1], [2]), ([1], [2]))

    def test_nested_sweep_that_starts_with_a_repeated_point_is_split_once(self):
        xs, _ = simulate.split_sweeps([0, 0, 1, 0, 0, 1], [5] * 6)
        self.assertEqual([i for i, x in enumerate(xs) if x != x], [3])


@unittest.skipUnless(importlib.util.find_spec("matplotlib"), "matplotlib is not installed")
class Draw(unittest.TestCase):
    def draw(self, command, *traces):
        """Draw three points per trace and return the axes; trace n has y = n + 1 to n + 3."""
        from matplotlib.figure import Figure

        rows = [" ".join(f"{10**i} {i + n + 1}" for n in range(len(traces))) for i in range(3)]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(Figure, "savefig", autospec=True) as save:
            data = Path(tmp) / "tran.txt"
            data.write_text("\n".join(rows), encoding="utf-8")
            simulate.draw(data, list(traces), command, Path(tmp) / "tran.svg")
        return save.call_args.args[0].axes[0]

    def test_each_trace_keeps_its_name_color_and_data(self):
        axes = self.draw(".tran 1 100", ("V(In)", "rgb(255, 0, 0)", "v(in)"), ("V(Out)", "rgb(0, 0, 255)", "v(out)"))
        lines = [(l.get_label(), l.get_color(), list(l.get_xdata()), list(l.get_ydata())) for l in axes.lines]
        self.assertEqual(
            lines, [("V(In)", [1, 0, 0], [1, 10, 100], [1, 2, 3]), ("V(Out)", [0, 0, 1], [1, 10, 100], [2, 3, 4])]
        )
        self.assertEqual((axes.get_xscale(), axes.get_xlabel(), axes.get_ylabel()), ("linear", "Time", "Voltage"))
        self.assertEqual(axes.yaxis.get_major_formatter()(0.002), "2 mV")

    def test_frequency_sweeps_are_logarithmic(self):
        axes = self.draw(".ac dec 10 1 100", ("I(R1) (gain)", "rgb(0, 0, 0)", "db(r1#branch)"))
        self.assertEqual((axes.get_xscale(), axes.get_ylabel()), ("log", "Gain"))
        self.assertEqual(axes.yaxis.get_major_formatter()(-3), "−3 dB")


if __name__ == "__main__":
    unittest.main()
