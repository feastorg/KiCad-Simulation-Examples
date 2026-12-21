#!/usr/bin/env python3
"""Check that every simulation folder has the files the docs build expects."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

from generate_sim_pages import OTHER_TITLES

ROOT = Path(__file__).resolve().parents[1]
# User-local KiCad state, or files no simulation uses.
UNTRACKED_SUFFIXES = (".kicad_prl", ".kicad_pcb")
# The tab setting that makes KiCad list each kind of signal, and the analyses it does so for.
SIGNAL_SETTINGS = {
    "V": (".save all", {"TRAN", "DC", "AC", "FFT"}),
    "I": (".probe alli", {"TRAN", "DC", "AC"}),
    "P": (".probe allp", {"TRAN", "DC"}),
}


def check_folder(sim_dir: Path) -> list[str]:
    errors = []
    for pattern in ("*.kicad_sch", "*.kicad_pro"):
        found = list(sim_dir.glob(pattern))
        if len(found) != 1:
            errors.append(f"{sim_dir.name}: expected one {pattern}, found {len(found)}")
    readme = sim_dir / "README.md"
    if not readme.is_file():
        errors.append(f"{sim_dir.name}: missing README.md")
    else:
        errors += [f"{sim_dir.name}: README.md {e}" for e in check_readme(readme.read_text(encoding="utf-8"))]
    return errors


def check_readme(text: str) -> list[str]:
    """What scripts/generate_sim_pages.py needs to build the example's page."""
    title, _, rest = text.partition("\n")
    first_paragraph = rest.strip().partition("\n\n")[0]
    errors = []
    if not re.match(r"# +\S", title):
        errors.append("must start with a '# ' title")
    if not first_paragraph or first_paragraph.startswith("#"):
        errors.append("must open with a paragraph saying what the circuit shows")
    elif "\n" in first_paragraph or "](" in first_paragraph:
        errors.append("must have a first paragraph of one line with no links: other pages repeat it")
    if "\n## How To Run\n" not in text:
        errors.append("must have a '## How To Run' section: the plots go before it")
    return errors


def check_titles(sim_dirs: list[Path], taken: set[str]) -> list[str]:
    """The site finds a page's parent by title, so no two pages may share one."""
    errors, owners = [], {title: "another page of the site" for title in taken}
    for sim_dir in sim_dirs:
        readme = sim_dir / "README.md"
        if not readme.is_file():
            continue
        title = readme.read_text(encoding="utf-8").partition("\n")[0].removeprefix("#").strip()
        if title in owners:
            errors.append(f"{sim_dir.name}: README.md title '{title}' is already used by {owners[title]}")
        owners.setdefault(title, sim_dir.name)
    return errors


def check_links(sim_dir: Path) -> list[str]:
    """A README links another example as ../<folder>/, which works on GitHub and on the site."""
    readme = sim_dir / "README.md"
    links = re.findall(r"\]\(([^)]+)\)", readme.read_text(encoding="utf-8")) if readme.is_file() else []
    return [
        f"{sim_dir.name}: README.md links {link}: use ../<example>/ for an existing example, or an https:// address"
        for link in links
        if not link.startswith("https://")
        and not (re.fullmatch(r"\.\./[a-z0-9-]+/", link) and (sim_dir / link / "README.md").is_file())
    ]


def check_traces(sim_dir: Path) -> list[str]:
    """KiCad drops a workbook trace whose signal it does not list, and saving then deletes it.

    It lists V(net), I(part) and P(part) when the tab's setting for that kind is on, the
    noise spectra on a NOISE tab, whatever a .save or .probe directive on the sheet names, in
    upper case, and the workbook's user-defined signals. Any other expression, such as
    V(a)-V(b), must be user-defined (rebuildSignalsList, simulator_frame_ui.cpp at tag 10.0.8).
    """
    named = set()
    for sch in sim_dir.glob("*.kicad_sch"):
        for text in re.findall(r'\(text "((?:[^"\\]|\\.)*)"', sch.read_text(encoding="utf-8")):
            for line in text.split("\\n"):
                directive, *params = line.upper().split() or [""]
                if directive in (".SAVE", ".PROBE"):
                    named.update(params)
    errors = []
    for wbk in sim_dir.glob("*.wbk"):
        book = json.loads(wbk.read_text(encoding="utf-8"))
        for tab in book["tabs"]:
            for trace in tab.get("traces", []):
                # An AC trace is a signal's gain or phase; KiCad adds the suffix itself.
                signal = re.sub(r" \((gain|phase)\)$", "", trace["signal"])
                if signal in named or signal in book["user_defined_signals"]:
                    continue
                if tab["analysis"] == "NOISE" and signal in ("inoise_spectrum", "onoise_spectrum"):
                    continue
                if single := re.fullmatch(r"([VIP])\([^()]*\)", signal):
                    setting, analyses = SIGNAL_SETTINGS[single[1]]
                    if setting in tab["commands"] and tab["analysis"] in analyses:
                        continue
                errors.append(
                    f"{sim_dir.name}: KiCad drops the {tab['analysis']} trace {signal}: no tab setting "
                    "lists it, no .save directive names it, and it is not a user-defined signal"
                )
    return errors


def read_chapters() -> list[dict]:
    return tomllib.loads((ROOT / "simulations" / "chapters.toml").read_text(encoding="utf-8"))["chapter"]


def check_chapters(names: set[str], chapters: list[dict]) -> list[str]:
    """Every example belongs to exactly one chapter, and every chapter entry exists."""
    listed: list[str] = []
    for chapter in chapters:
        listed += chapter["examples"]
    errors = [f"chapters.toml: {n} is listed {listed.count(n)} times" for n in sorted(set(listed)) if listed.count(n) > 1]
    errors += [f"chapters.toml: {n} is not an example folder" for n in sorted(set(listed) - names)]
    errors += [f"chapters.toml: {n} is in no chapter" for n in sorted(names - set(listed))]
    return errors


def tracked_files() -> list[str]:
    return subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "--", "simulations"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()


def main() -> int:
    tracked = tracked_files()
    # Folders come from git, so local leftovers that are not committed are ignored.
    sim_dirs = sorted({ROOT / Path(p).parent for p in tracked if Path(p).parent != Path("simulations")})
    if not sim_dirs:
        print("error: no simulation folders found", file=sys.stderr)
        return 1
    errors = [e for d in sim_dirs for e in check_folder(d) + check_links(d) + check_traces(d)]
    errors += [f"{p}: must not be tracked" for p in tracked if p.endswith(UNTRACKED_SUFFIXES)]
    chapters = read_chapters()
    errors += check_titles(sim_dirs, OTHER_TITLES | {c["title"] for c in chapters})
    errors += check_chapters({d.name for d in sim_dirs}, chapters)
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    if errors:
        return 1
    print(f"layout ok: {len(sim_dirs)} simulation folders")
    return 0


if __name__ == "__main__":
    sys.exit(main())
