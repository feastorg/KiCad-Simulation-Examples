#!/usr/bin/env python3
"""Simulate examples with ngspice: check their expected results, or plot them.

Each example's SPICE netlist is exported with kicad-cli, and the analysis commands come
from its .wbk workbook, as KiCad's simulator would run them.

Usage:
  simulate.py [EXAMPLE ...]               check each expect.toml (default: every example
                                          that has one)
  simulate.py --plots DIR [EXAMPLE ...]   write DIR/<example>/<analysis>.svg for each
                                          workbook tab (default: every example)
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIM_ROOT = ROOT / "simulations"
PAPER, GRID = "#f5f4ef", "#d8d6cd"  # a plot's background, KiCad's sheet color, and its grid lines
# The command entries KiCad 10 writes as a tab's settings. Its workbook loader joins every
# other entry onto the analysis line with no separator (simulator_frame_ui.cpp).
KICAD_ENTRIES = {".kicad adjustpaths", ".kicad esavenone", ".save all", ".probe alli", ".probe allp"}
# check() echoes these around its measures, and measured() reads only between them: batch
# ngspice prints "name = value" lines of its own too, such as transfer_function after a tf
# run and "Stack = 0 bytes." in its memory report.
BEGIN, END = "simulate-measures-begin", "simulate-measures-end"


def workbook_tabs(example: Path) -> list[dict]:
    (wbk,) = example.glob("*.wbk")
    tabs = json.loads(wbk.read_text(encoding="utf-8"))["tabs"]
    for tab in tabs:
        entries = [c for c in tab["commands"] if c not in KICAD_ENTRIES]
        if len(entries) != 1:
            raise ValueError(
                f"{example.name}: the {tab['analysis']} tab has command entries {entries}, "
                f"which KiCad runs as one line: {''.join(c.rstrip() for c in entries)!r}"
            )
    return tabs


def tab_commands(tab: dict) -> list[str]:
    # ".kicad adjustpaths" is KiCad's own directive; .save and .probe are ngspice's.
    return [c for c in tab["commands"] if not c.lower().startswith(".kicad")]


def find_tab(example: Path, analysis: str) -> dict:
    for tab in workbook_tabs(example):
        if tab["analysis"].lower() == analysis:
            return tab
    raise ValueError(f"{example.name}: no {analysis} tab in the workbook")


def export_netlist(example: Path, tmp: Path) -> str:
    (sch,) = example.glob("*.kicad_sch")
    out = tmp / "netlist.cir"
    subprocess.run(
        ["kicad-cli", "sch", "export", "netlist", "--format", "spice", "-o", str(out), str(sch)],
        check=True,
    )
    lines = out.read_text(encoding="utf-8").splitlines()
    return "\n".join(line for line in lines if line.strip().lower() != ".end")


def compatibility_mode(example: Path) -> list[str]:
    """The ngspice behaviour KiCad sets for this project, as ngspice arguments.

    KiCad 10 stores NGSPICE_COMPATIBILITY_MODE as schematic.ngspice.model_mode and
    sends the matching command before loading the netlist (eeschema/sim/ngspice.cpp).
    """
    (pro,) = example.glob("*.kicad_pro")
    settings = json.loads(pro.read_text(encoding="utf-8"))["schematic"].get("ngspice", {})
    mode = settings.get("model_mode", 4)  # KiCad's default is LT_PSPICE
    behaviour = {0: None, 1: None, 2: "psa", 3: "lta", 4: "ltpsa", 5: "hsa"}
    if mode not in behaviour:
        raise ValueError(f"{pro.name}: model_mode {mode} is not supported here")
    return ["-D", f"ngbehavior={behaviour[mode]}"] if behaviour[mode] else []


def run_deck(example: Path, tmp: Path, tab: dict, control: list[str], alter: str | None = None) -> str:
    netlist = export_netlist(example, tmp)
    setup = [f"alter {alter}"] if alter else []
    deck = "\n".join([netlist, *tab_commands(tab), ".control", *setup, "run", *control, ".endc", ".end", ""])
    cir = tmp / "deck.cir"
    cir.write_text(deck, encoding="utf-8")
    # kicad-cli writes model includes as absolute paths, so ngspice can run from the
    # temp directory. Files ngspice writes are named relative to it: in KiCad's
    # compatibility modes ngspice lowercases the deck, paths in commands included.
    proc = subprocess.run(
        ["ngspice", *compatibility_mode(example), "-b", str(cir)],
        cwd=tmp,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ngspice exited {proc.returncode}:\n{proc.stdout}{proc.stderr}")
    # ngspice reports a refused alter, such as one naming no part in the circuit, only
    # as an error message, and runs on with the schematic's value.
    errors = re.findall(r"^Error.*", proc.stdout + proc.stderr, re.MULTILINE)
    if alter and errors:
        raise RuntimeError(f"ngspice error during run with alter {alter}: {'; '.join(errors)}")
    return proc.stdout


def measured(output: str, name: str) -> float:
    lines = [line.strip() for line in output.splitlines()]
    if BEGIN not in lines or END not in lines:
        raise RuntimeError(f"ngspice did not reach the end of the measures for {name}:\n{output}")
    output = "\n".join(lines[lines.index(BEGIN) + 1 : lines.index(END)])
    number = r"[-+0-9.eE]+"
    match = re.search(rf"^\s*{re.escape(name)}\s*=\s*({number})(\s*,\s*{number})?", output, re.MULTILINE | re.IGNORECASE)
    if not match:
        raise RuntimeError(f"ngspice printed no value for {name}:\n{output}")
    if match.group(2):
        # A complex value prints as "re,im": check its real() or imag() instead.
        raise RuntimeError(f"{name} is complex, {match.group(1)}{match.group(2)}: check real() or imag() of it")
    return float(match.group(1))


def check(example: Path) -> list[str]:
    spec = tomllib.loads((example / "expect.toml").read_text(encoding="utf-8"))
    # One run per analysis and alter: a measure's alter applies to its own run only.
    by_run: dict[tuple[str, str | None], list[dict]] = {}
    for m in spec["measure"]:
        by_run.setdefault((m["analysis"].lower(), m.get("alter")), []).append(m)
    failures = []
    for (analysis, alter), measures in by_run.items():
        # Measure in the control block, after the run: a .meas dot-line makes ngspice
        # build its save list from the expression, which it misparses for vdb().
        # meas has no operating-point, noise, pole-zero or transfer-function form, so for
        # "op", "noise", "pz" and "tf" the entry's meas is an expression, printed after the
        # run as "name = value". After a noise run the current plot holds the totals,
        # onoise_total and inoise_total. A pole is complex and prints as "re,im", so a pz
        # entry measures real(pole(n)) or imag(pole(n)). A tf run's results are scalars
        # such as transfer_function and v1#input_impedance.
        if analysis in ("op", "noise", "pz", "tf"):
            control = [c for m in measures for c in (f"let {m['name']} = {m['meas']}", f"print {m['name']}")]
        else:
            control = [f"meas {analysis} {m['name']} {m['meas']}" for m in measures]
        control = [f"echo {BEGIN}", *control, f"echo {END}"]
        with tempfile.TemporaryDirectory() as tmp:
            output = run_deck(example, Path(tmp), find_tab(example, analysis), control, alter)
        for m in measures:
            value = measured(output, m["name"])
            expect = m["expect"]
            # rtol is relative to expect; atol is absolute, for values that should be ~0.
            if "atol" in m:
                tol, shown = m["atol"], f"± {m['atol']:g}"
            else:
                tol, shown = m["rtol"] * abs(expect), f"± {m['rtol'] * 100:g}%"
            ok = abs(value - expect) <= tol
            print(f"{example.name}: {m['name']} = {value:.4g} (expect {expect:.4g} {shown}) {'ok' if ok else 'FAIL'}")
            if not ok:
                failures.append(f"{example.name}: {m['name']} = {value:.4g}, expected {expect:.4g} {shown}")
    return failures


def trace_expression(signal: str) -> str | None:
    """Translate a KiCad trace name into an ngspice expression, or None if unknown.

    V(x) stays as it is; I(R1) and I(Q1:c) are the branch currents ngspice records
    under .probe alli; "... (gain)" is the AC magnitude in dB. A noise analysis's
    spectra live in its first plot, noise1; the second holds the totals.
    """
    if signal in ("onoise_spectrum", "inoise_spectrum"):
        return f"noise1.{signal}"
    expr, gain = re.subn(r"\s*\(gain\)$", "", signal)
    expr = re.sub(r"\bI\(([^()]+)\)", lambda m: f"{m.group(1).lower()}#branch", expr)
    term = r"(?:V\([^()]+\)|[\w:]+#branch)"
    if not re.fullmatch(rf"{term}(?:\s*[-+]\s*{term})*", expr):
        return None
    return f"db({expr})" if gain else expr


def x_axis(command: str) -> tuple[str, str]:
    """The name and unit of the axis an analysis command sweeps."""
    words = command.split()
    if words[0].lower() == ".tran":
        return "Time", "s"
    if words[0].lower() != ".dc":
        return "Frequency", "Hz"
    source = words[1]
    if source.upper() == "TEMP":
        return "Temperature", "°C"
    return source, {"V": "V", "I": "A", "R": "Ω"}[source[0].upper()]


def y_axis(signals: list[str]) -> tuple[str, str]:
    """The name and unit of the axis for one plot's traces."""
    if signals[0].endswith("(gain)"):
        return "Gain", "dB"
    if signals[0].endswith("noise_spectrum"):
        return "Noise density", "V/√Hz"
    return ("Current", "A") if signals[0].startswith("I(") else ("Voltage", "V")


def split_sweeps(xs: list[float], ys: list[float]) -> tuple[list[float], list[float]]:
    """Put a gap between the curves of a nested DC sweep, where x jumps back to its start."""
    out_x, out_y = xs[:1], ys[:1]
    # A sweep may run downwards. No step at all, as with one point, leaves nothing to split.
    direction = next((x - xs[0] for x in xs if x != xs[0]), 0)
    for previous, x, y in zip(xs, xs[1:], ys[1:]):
        if (x - previous) * direction < 0:
            out_x.append(math.nan)
            out_y.append(math.nan)
        out_x.append(x)
        out_y.append(y)
    return out_x, out_y


def draw(data: Path, traces: list[tuple[str, str, str]], command: str, svg: Path) -> None:
    """Plot an ngspice wrdata file, which holds an x and a y column per trace."""
    # Imported here so that checking results needs no plotting library.
    import matplotlib
    from matplotlib.figure import Figure
    from matplotlib.ticker import EngFormatter

    rows = [[float(v) for v in line.split()] for line in data.read_text(encoding="utf-8").splitlines()]
    columns = [list(c) for c in zip(*rows)]
    if len(columns) != 2 * len(traces):
        raise RuntimeError(f"{data.name} has {len(columns)} columns for {len(traces)} traces")

    # The fixed salt, with no date in the metadata, makes the same data give the same file.
    matplotlib.rcParams.update({"svg.hashsalt": "simulate", "font.size": 11})
    figure = Figure(figsize=(8, 4), facecolor=PAPER, layout="constrained")
    axes = figure.add_subplot(facecolor=PAPER)
    for (signal, color, _), xs, ys in zip(traces, columns[::2], columns[1::2]):
        rgb = [int(v) / 255 for v in re.findall(r"\d+", color)[:3]]
        axes.plot(*split_sweeps(xs, ys), color=rgb, label=signal, linewidth=1.6)
    axes.margins(x=0)
    axes.grid(color=GRID, linewidth=0.8)
    if command.split()[0].lower() in (".ac", ".noise"):
        axes.set_xscale("log")
        axes.grid(which="minor", color=GRID, linewidth=0.4)
    axes.spines[["top", "right"]].set_visible(False)
    for axis, (name, unit) in ((axes.xaxis, x_axis(command)), (axes.yaxis, y_axis([t[0] for t in traces]))):
        axis.set_label_text(name)
        axis.set_major_formatter("{x:g} dB" if unit == "dB" else EngFormatter(unit))
    figure.legend(loc="outside upper left", ncols=len(traces), frameon=False)
    figure.savefig(svg, metadata={"Date": None})


def plot(example: Path, out_dir: Path) -> list[str]:
    tabs = [t for t in workbook_tabs(example) if t.get("traces")]
    if not tabs:
        print(f"{example.name}: no traces in the workbook, nothing to plot")
        return []
    errors = []
    for tab in tabs:
        analysis = tab["analysis"].lower()
        traces, skipped = [], []
        for trace in tab["traces"]:
            expr = trace_expression(trace["signal"])
            if expr:
                traces.append((trace["signal"], trace["color"], expr))
            else:
                skipped.append(trace["signal"])
        # A trace left out would leave the published plot short of what the workbook
        # shows, so any untranslated trace fails the run; the rest still plot.
        if skipped:
            errors.append(f"{example.name}: {analysis}: no ngspice expression for traces {skipped}")
        # One axis per plot, so currents (often mA) get their own beside the voltages.
        plots = {
            analysis: [t for t in traces if "#branch" not in t[2]],
            f"{analysis}-current": [t for t in traces if "#branch" in t[2]],
        }
        plots = {name: group for name, group in plots.items() if group}
        if not plots:
            continue
        control = [f"wrdata {name}.txt {' '.join(expr for _, _, expr in group)}" for name, group in plots.items()]
        (command,) = [c for c in tab["commands"] if c not in KICAD_ENTRIES]
        with tempfile.TemporaryDirectory() as tmp:
            try:
                run_deck(example, Path(tmp), tab, control)
            except (RuntimeError, subprocess.CalledProcessError) as e:
                errors.append(f"{example.name}: {analysis}: {e}")
                continue
            for name, group in plots.items():
                data = Path(tmp) / f"{name}.txt"
                if not data.is_file():
                    errors.append(f"{example.name}: {analysis}: ngspice wrote no {data.name}")
                    continue
                dest = out_dir / example.name / f"{name}.svg"
                dest.parent.mkdir(parents=True, exist_ok=True)
                draw(data, group, command, dest)
                print(f"{example.name}: {analysis}: {dest.relative_to(out_dir)}")
    return errors


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--plots", type=Path, metavar="DIR", help="write plots under DIR")
    parser.add_argument("examples", nargs="*", help="example folder names")
    args = parser.parse_args(argv)

    missing = [tool for tool in ("kicad-cli", "ngspice") if shutil.which(tool) is None]
    if missing:
        print(f"error: not found on PATH: {', '.join(missing)}", file=sys.stderr)
        return 1
    if args.examples:
        examples = [SIM_ROOT / name for name in args.examples]
    elif args.plots:
        examples = sorted(p.parent for p in SIM_ROOT.glob("*/*.wbk"))
    else:
        examples = sorted(p.parent for p in SIM_ROOT.glob("*/expect.toml"))
    if not examples:
        print("error: no examples to run", file=sys.stderr)
        return 1

    if args.plots:
        failures = [f for ex in examples for f in plot(ex, args.plots)]
    else:
        failures = [f for ex in examples for f in check(ex)]
    for f in failures:
        print(f"error: {f}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
