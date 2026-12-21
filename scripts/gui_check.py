#!/usr/bin/env python3
"""Run every workbook tab in KiCad's simulator window, on a virtual display.

For each tab: open the example, run the tab, check that every trace's color appears in the
plot, save the workbook, and check that KiCad kept every trace. just test covers the
numbers; this covers what only the window shows. For a tab with no traces, such as an op
tab, it checks only that KiCad opens and saves the workbook, not that the run worked.

usage: gui_check.py OUT_DIR [EXAMPLE...]
OUT_DIR gets a screenshot per tab. Needs eeschema, kicad-cli, Xvfb, xdotool, ImageMagick and
the ngspice package, whose code models the regulator examples use.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 1600, 1000
# KiCad gives the simulator no default hotkey, and R would type into a focused text field.
HOTKEYS = {
    "eeschema.EditorControl.showSimulator": "F9",
    "eeschema.Simulation.runSimulation": "F8",
}
# A legend entry's sample of the line has 20 pixels. The least visible curve, V(In) in
# opamp-voltage-follower, has 45: it shows only at the peaks of the V(Out) that covers it.
MIN_PIXELS = 30
# Traces drawn exactly under a later one with the same values, by example and tab number.
HIDDEN = {("opamp-adding", 2): {"V(In1) (gain)"}}  # both inputs are 0 dB

XVFB_START = threading.Lock()


class Failure(Exception):
    pass


def write_config(home: Path, version: str) -> None:
    """A KiCad configuration that starts without the setup wizard."""
    config = home / ".".join(version.split(".")[:2])
    config.mkdir(parents=True)
    common = {
        "environment": {"show_warning_dialog": False},
        "do_not_show_again": {"data_collection_prompt": True, "update_check_prompt": True},
    }
    (config / "kicad_common.json").write_text(json.dumps(common), encoding="utf-8")
    for table in ("sym-lib-table", "fp-lib-table"):
        shutil.copy(Path("/usr/share/kicad/template") / table, config / table)
    (config / "design-block-lib-table").write_text("(design_block_lib_table\n\t(version 7)\n)\n", encoding="utf-8")
    (config / "user.hotkeys").write_text("".join(f"{k}\t{v}\n" for k, v in HOTKEYS.items()), encoding="utf-8")


class Display:
    """A virtual display with KiCad's schematic editor open on one schematic."""

    def __init__(self, tmp: Path):
        # Parallel copies collide on files KiCad creates in the home and temp directories.
        home = tmp / "home"
        self.env = {k: v for k, v in os.environ.items() if k != "DISPLAY" and not k.startswith("XDG_")}
        self.env |= {"HOME": str(home), "TMPDIR": str(tmp / "tmp"), "KICAD_CONFIG_HOME": str(tmp / "config")}
        home.mkdir()
        (tmp / "tmp").mkdir()
        self.log = open(tmp / "kicad.log", "w+", encoding="utf-8")
        self.procs: dict[str, subprocess.Popen] = {}

    def start(self, sch: Path) -> None:
        # Not -displayfd: it ignores lock files, and can take over a display already in use.
        # One at a time: Xvfbs competing for a display can wait for seconds before they give up.
        with XVFB_START:
            number = next((n for n in range(100, 1000) if self.start_xvfb(n)), None)
        if number is None:
            raise Failure("no free display from :100 to :999")
        self.env["DISPLAY"] = f":{number}"
        self.wait("the virtual display", 10, lambda: self.run("xdotool", "getdisplaygeometry"))
        self.spawn("eeschema", str(sch))

    def start_xvfb(self, number: int) -> bool:
        """Start Xvfb on this display, unless another X server has or gets it."""
        lock = Path(f"/tmp/.X{number}-lock")
        if lock.exists():
            return False
        # Without -noreset, Xvfb restarts when its last client leaves, and KiCad can fail to connect.
        self.spawn("Xvfb", f":{number}", "-noreset", "-screen", "0", f"{WIDTH}x{HEIGHT}x24")
        xvfb = self.procs["Xvfb"]
        end = time.monotonic() + 10
        while time.monotonic() < end:
            if lock.exists() and lock.read_text(encoding="ascii").strip() == str(xvfb.pid):
                return True
            if xvfb.poll() is not None:
                if lock.exists():
                    del self.procs["Xvfb"]
                    return False
                self.wait("the virtual display", 1, lambda: False)
            time.sleep(0.05)
        raise Failure(f"Xvfb did not lock display :{number} in 10 s")

    def spawn(self, *args: str, **kwargs) -> None:
        self.procs[args[0]] = subprocess.Popen(args, stdout=self.log, stderr=self.log, env=self.env, **kwargs)

    def run(self, *args: str) -> str:
        return subprocess.run(args, capture_output=True, text=True, check=False, env=self.env).stdout.strip()

    def close(self) -> None:
        for proc in reversed(self.procs.values()):
            proc.terminate()
            try:
                proc.wait(5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        self.log.close()

    def wait(self, what: str, timeout: float, ready):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            for name, proc in self.procs.items():
                if proc.poll() is not None:
                    self.log.seek(0)
                    raise Failure(
                        f"{name} exited with status {proc.returncode} while waiting for {what}; "
                        f"output: {self.log.read()[-500:].strip()!r}"
                    )
            if result := ready():
                return result
            time.sleep(0.2)
        raise Failure(f"timed out after {timeout} s waiting for {what}; windows: {self.titles()}")

    def windows(self) -> dict[str, str]:
        ids = self.run("xdotool", "search", "--onlyvisible", "--name", ".").split()
        return {self.run("xdotool", "getwindowname", i): i for i in ids}

    def titles(self) -> list[str]:
        return [title for title in self.windows() if title]

    def window(self, text: str, timeout: float) -> str:
        return self.wait(
            f"a window titled {text!r}",
            timeout,
            lambda: next((i for title, i in self.windows().items() if text in title), None),
        )

    def key(self, window: str, key: str) -> None:
        self.run("xdotool", "windowfocus", "--sync", window)
        self.run("xdotool", "key", key)

    def pixels(self) -> bytes:
        grab = ["import", "-window", "root", "-depth", "8", "rgb:-"]
        return subprocess.run(grab, check=True, capture_output=True, env=self.env).stdout

    def settle(self, quiet: float = 0.8, timeout: float = 15) -> None:
        last, since, end = self.pixels(), time.monotonic(), time.monotonic() + timeout
        while time.monotonic() < end and time.monotonic() - since < quiet:
            time.sleep(0.2)
            if (now := self.pixels()) != last:
                last, since = now, time.monotonic()


def color_count(pixels: bytes, color: tuple[int, ...]) -> int:
    """How many pixels in the plot half of the window have this color."""
    want, count = bytes(color), 0
    for y in range(HEIGHT):
        row = pixels[3 * y * WIDTH : 3 * (y * WIDTH + WIDTH // 2)]
        at = row.find(want)
        while at >= 0:
            count += at % 3 == 0
            at = row.find(want, at + 1)
    return count


def check_tab(example: Path, index: int, out: Path, version: str) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = Path(tmp_name)
        work = tmp / example.name
        shutil.copytree(example, work)
        (sch,), (wbk,) = work.glob("*.kicad_sch"), work.glob("*.wbk")
        # Give KiCad a workbook with this tab alone, so it opens on it.
        book = json.loads(wbk.read_text(encoding="utf-8"))
        tab = book["tabs"][index]
        book["tabs"] = [tab]
        wbk.write_text(json.dumps(book), encoding="utf-8")
        traces = {t["signal"]: tuple(map(int, re.findall(r"\d+", t["color"])[:3])) for t in tab.get("traces", [])}
        if len(set(traces.values())) < len(traces):
            return [f"traces share a color, so a missing one could go unseen: {traces}"]
        hidden = HIDDEN.get((example.name, index + 1), set())
        shot = out / f"{example.name}-{index + 1}-{tab['analysis'].lower()}.png"
        write_config(tmp / "config", version)
        display = Display(tmp)
        try:
            display.start(sch)
            editor = display.window(f"{sch.stem} ", 60)
            display.settle()
            display.key(editor, "F9")
            simulator = display.window("SPICE Simulator", 30)
            display.run("xdotool", "windowmove", simulator, "0", "0")
            display.run("xdotool", "windowsize", simulator, str(WIDTH), str(HEIGHT))
            display.settle()
            display.key(simulator, "F8")

            def undrawn() -> list[str]:
                pixels = display.pixels()
                return [s for s, color in traces.items() if s not in hidden and color_count(pixels, color) < MIN_PIXELS]

            errors = []
            try:
                display.wait("every trace to be drawn", 15, lambda: not undrawn())
            except Failure as failure:
                missing = undrawn()
                if not missing:
                    raise
                errors.append(f"not drawn: {missing} ({failure})")
            display.settle()
            stamp = wbk.stat().st_mtime_ns
            display.key(simulator, "ctrl+s")
            display.wait("the workbook to be saved", 10, lambda: wbk.stat().st_mtime_ns != stamp)
            time.sleep(0.3)
            saved = {t["signal"] for t in json.loads(wbk.read_text(encoding="utf-8"))["tabs"][0].get("traces", [])}
            if lost := sorted(set(traces) - saved):
                errors.append(f"deleted on save: {lost}")
            return errors
        except (Failure, OSError, ValueError, subprocess.SubprocessError) as failure:
            return [f"{type(failure).__name__}: {failure}"]
        finally:
            display.run("import", "-window", "root", str(shot))
            display.close()


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    missing = [t for t in ("eeschema", "kicad-cli", "Xvfb", "xdotool", "import") if shutil.which(t) is None]
    if missing:
        print(f"error: not found: {', '.join(missing)}", file=sys.stderr)
        return 1
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    examples = [ROOT / "simulations" / name for name in argv[1:]] or sorted(
        wbk.parent for wbk in (ROOT / "simulations").glob("*/*.wbk")
    )
    version = subprocess.run(["kicad-cli", "version"], check=True, capture_output=True, text=True).stdout.strip()
    tabs = []
    for example in examples:
        (wbk,) = example.glob("*.wbk")
        tabs += [(example, i) for i in range(len(json.loads(wbk.read_text(encoding="utf-8"))["tabs"]))]

    def run(job: tuple[Path, int]) -> bool:
        example, index = job
        start = time.monotonic()
        errors = check_tab(example, index, out, version)
        for error in errors or ["ok"]:
            print(f"{example.name} tab {index + 1}: {error} [{time.monotonic() - start:.0f} s]", flush=True)
        return not errors

    with ThreadPoolExecutor(len(os.sched_getaffinity(0))) as pool:
        results = list(pool.map(run, tabs))
    print(f"{sum(results)} of {len(results)} tabs ok")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
