# KiCad Simulation Examples

[![CI](https://github.com/feastorg/KiCad-Simulation-Examples/actions/workflows/ci.yml/badge.svg)](https://github.com/feastorg/KiCad-Simulation-Examples/actions/workflows/ci.yml)

58 circuits to open, run and change in KiCad 10's built-in SPICE simulator, from a resistor
divider to a buck converter. Each one works out by hand what the circuit should do, then shows
what the simulation gives.

**[Browse the examples](https://feastorg.github.io/KiCad-Simulation-Examples/)** ·
[Getting started](https://feastorg.github.io/KiCad-Simulation-Examples/introduction-to-simulations/) ·
[Download them all](https://feastorg.github.io/KiCad-Simulation-Examples/assets/downloads/schematics-kit.zip)

<p align="center">
  <img src="https://feastorg.github.io/KiCad-Simulation-Examples/assets/simulations/rlc-step-response/schematic.png" alt="Schematic: one voltage step drives two series RLC circuits, one with a 10 ohm resistor and one with 63.2 ohms" width="49%">
  <img src="https://feastorg.github.io/KiCad-Simulation-Examples/assets/simulations/rlc-step-response/tran.svg" alt="Plot: with 10 ohms the output overshoots to 1.6 V and rings; with 63.2 ohms it rises to 1 V without overshoot" width="49%">
</p>

*[RLC Step Response](https://feastorg.github.io/KiCad-Simulation-Examples/simulations/rlc-step-response/):
the same step into two circuits that differ only in R. The damping formula predicts a 1.605 V
peak for the 10 Ω one, and the simulation gives 1.605 V.*

## Run one

You need [KiCad 10](https://www.kicad.org/download/). Two examples, pole-zero and transfer
function, also need ngspice on its own, because KiCad 10.0.8 does not show their results.

1. Clone this repository, or download and unzip the examples.
2. Open a schematic, such as `RC-Lowpass.kicad_sch` in the `rc-lowpass` folder.
3. Choose **Inspect > Simulator**, pick a tab and press **R**. The analyses are already set up.

## What's inside

| Chapter | Examples | Covers |
|---|---|---|
| [Simulator Basics](https://feastorg.github.io/KiCad-Simulation-Examples/chapters/simulator-basics/) | 7 | Operating point, DC sweep, AC sweep, transient, behavioral sources |
| [Passive RC and RL](https://feastorg.github.io/KiCad-Simulation-Examples/chapters/passive-rc-rl/) | 7 | Time constants, filters, phase |
| [Resonance and Magnetics](https://feastorg.github.io/KiCad-Simulation-Examples/chapters/resonance-magnetics/) | 5 | LC resonance, damping, transformers |
| [Diodes and Rectifiers](https://feastorg.github.io/KiCad-Simulation-Examples/chapters/diodes-rectifiers/) | 5 | The diode curve, half-wave to three-phase rectifiers |
| [Transistors](https://feastorg.github.io/KiCad-Simulation-Examples/chapters/transistors/) | 8 | Output curves, switches, amplifiers, current mirror, differential pair |
| [Op-Amps](https://feastorg.github.io/KiCad-Simulation-Examples/chapters/op-amps/) | 12 | Amplifiers, filter, integrator, comparator, Schmitt trigger, oscillator |
| [Power Supplies](https://feastorg.github.io/KiCad-Simulation-Examples/chapters/power-supplies/) | 7 | Linear regulators, supply protection, buck converter |
| [Analysis Techniques](https://feastorg.github.io/KiCad-Simulation-Examples/chapters/analysis-techniques/) | 7 | Temperature, noise, pole-zero, transfer function, vendor models, Multi Run |

## How the numbers are checked

On every pull request, CI exports each circuit from KiCad, runs its analyses in ngspice, and
compares the key figures in its README, listed in its `expect.toml`, with the result. It also
opens every workbook in KiCad and confirms that its traces are drawn. One example, the
[command cheat sheet](simulations/kicad-simulation-commands/), has no analysis set up and so
nothing to check.

## Contributing

Fixes are welcome as pull requests, and ideas for new examples as issues. Start with
[Contributing an Example](https://feastorg.github.io/KiCad-Simulation-Examples/contributing/);
[CONTRIBUTING.md](CONTRIBUTING.md) has the commands and rules.

## Credits and license

Ole Johan (OJStuff on GitHub) created the original examples and published them in the
OJStuff/Schematics-Examples repository, which is no longer on GitHub. This collection continues
from its last commit, `03500e1` (2025-04-03), and keeps its history.

Everything here is released under CC0 1.0, except third-party SPICE models, which keep their
authors' terms. See [LICENSE.md](LICENSE.md).
