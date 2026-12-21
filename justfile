# KiCad Simulation Examples task runner

set dotenv-load := false

# Show available recipes
default:
    @just --list

# Lint the shell and Python scripts, test the harness, check the example folders (CI-equivalent; needs uv and shellcheck)
check:
    shellcheck scripts/*.sh
    uv run --locked python -m py_compile scripts/*.py
    uv run --locked python -m unittest discover -s tests
    uv run --locked python scripts/check_layout.py

# Check every expect.toml, then simulate and plot every example into build/plots (needs uv, kicad-cli, ngspice)
test:
    uv run --locked python scripts/simulate.py
    uv run --locked python scripts/simulate.py --plots build/plots

# Run every workbook tab in KiCad's simulator window on a virtual display, with screenshots in build/gui (needs KiCad, ngspice, Xvfb, xdotool, ImageMagick)
gui:
    python3 scripts/gui_check.py build/gui

# Build the docs site artifacts under docs/ (needs uv, KiCad, ngspice and rsvg-convert)
docs:
    uv run --locked bash scripts/build_docs.sh
