---
layout: default
title: Contributing an Example
nav_order: 100
---

# Contributing an Example

A good example shows one idea, on the smallest circuit that shows it, and says beforehand
what the simulation will give. Open an
[issue](https://github.com/feastorg/KiCad-Simulation-Examples/issues) before you build one, so
we can agree on what it should teach.
{: .fs-5 .fw-300 }

## The folder

Each example is a folder under `simulations/`, named in lowercase with hyphens, such as
`rc-lowpass`. It holds:

| File | What it is |
|---|---|
| `*.kicad_sch`, `*.kicad_pro` | The schematic and its project, saved in KiCad 10 |
| `*.wbk` | The simulator workbook: one tab per analysis, with its traces |
| `README.md` | The text of the example's page |
| `expect.toml` | The figures the checks hold the simulation to |
| `*.lib` and other models | Any SPICE models the circuit uses, named by a relative path |

Leave out the `*.kicad_prl` file, which only holds your window layout. Then add the folder's
name to one chapter in `simulations/chapters.toml`, at the point where a reader should meet it.

## The README

The site builds the example's page from this file, and adds the schematic, the plots and the
download links. Copy the outline below and keep its headings, since the plots go in just
before *How To Run*. [RC Charge]({{ site.baseurl }}/simulations/rc-charge/) is a short example
to follow.

```markdown
# Title

One sentence: what the circuit shows, with its key figure. The chapter page repeats it, so
it must be on one line and can't contain a link.

## Circuit

The source, the parts and their values, which node is Out, and what each tab runs.

## What To Look For

Each figure the simulation should show, with the formula and the values behind it.
End with the numbers the simulation gives.

## How To Run

Open `<name>.kicad_sch` in KiCad, choose **Inspect > Simulator**, and run the <type> tab.
Say what each tab plots.

## Try This

A change to make, and what it should do by the same formulas.
```

Work the numbers out from the schematic first, then compare. If the two disagree, say why, or
fix the circuit. Link another example as `[RC charge](../rc-charge/)`, which works on GitHub
and on the site. Leave images out: the page already gets the schematic and the plots.

## The checks

Put each key figure in `expect.toml`, with a tolerance, and state every figure you put there in
the README too. This is the low-pass filter's:

```toml
# R1 = 10 Ω, C1 = 1 µF: fc = 1 / (2π · 10 · 1e-6) = 15.92 kHz.
# The AC source has amplitude 1, so V(Out) in dB is the gain.
[[measure]]
name = "fc"
analysis = "ac"
meas = "when vdb(out)=-3"
expect = 15.92e3
rtol = 0.02
```

Then run `just check` and `just test`. [CONTRIBUTING.md](https://github.com/feastorg/KiCad-Simulation-Examples/blob/main/CONTRIBUTING.md)
in the repository lists the tools they need and the rules for workbooks and measurements.
