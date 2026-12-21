# KiCad Simulation Examples task runner

set dotenv-load := false

# Show available recipes
default:
    @just --list

# Lint the shell and Python scripts, test the harness, check the example folders (CI-equivalent)
check:
    shellcheck scripts/*.sh
    python3 -m py_compile scripts/*.py
    python3 -m unittest discover -s tests
    python3 scripts/check_layout.py

# Check every expect.toml, then simulate and plot every example into build/plots (needs kicad-cli, ngspice, matplotlib)
test:
    python3 scripts/simulate.py
    python3 scripts/simulate.py --plots build/plots

# Run every workbook tab in KiCad's simulator window on a virtual display, with screenshots in build/gui (needs KiCad, ngspice, Xvfb, xdotool, ImageMagick)
gui:
    python3 scripts/gui_check.py build/gui

# Build the docs site artifacts under docs/ (needs KiCad, ngspice, matplotlib, rsvg-convert and Pillow)
docs:
    bash scripts/build_docs.sh
