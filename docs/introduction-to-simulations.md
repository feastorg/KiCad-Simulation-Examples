---
layout: default
title: Getting Started
nav_order: 2
---

# Getting Started

KiCad's schematic editor has a circuit simulator built in. You draw a circuit, choose an
analysis, and KiCad hands both to [ngspice](https://ngspice.sourceforge.io/), a SPICE engine
that ships with it, and plots what comes back.
{: .fs-5 .fw-300 }

## Run an example

All you need is KiCad 10.

1. [Download the full kit]({{ site.baseurl }}/assets/downloads/schematics-kit.zip) and unzip
   it, or clone [the repository](https://github.com/feastorg/KiCad-Simulation-Examples).
2. Open `RC-Lowpass.kicad_sch` from the `rc-lowpass` folder.
3. Choose **Inspect > Simulator**. The analyses are already set up, one per tab.
4. Pick the **AC** tab and press **R** to run it.

![KiCad's simulator after running the RC low-pass example: the AC tab's plot, with V(Out) falling above about 10 kHz, the list of signals on the right and ngspice's messages below]({{ site.baseurl }}/assets/images/simulator.png){: .screenshot }

The plot shows the input's gain flat at 0 dB and the output's falling away. Now test it:
tick **Cursor 1** beside V(Out) and drag the cursor to where the gain reads −3 dB. The
[example's page]({{ site.baseurl }}/simulations/rc-lowpass/) says that should be 15.9 kHz, and
shows why.

The list on the right holds every signal the run saved. Tick **Plot** beside one to draw it.
The console underneath shows ngspice's own messages, and is the first place to look when a
run fails.

## Change something

Go back to the schematic, change R1 from `10` to `100`, and run again. The
corner drops tenfold. Most examples end with changes like this one to try, and say what each
should do.

## Which analysis?

An analysis is a question about the circuit. These are the ones the library uses:

| Question | Analysis | Example |
|---|---|---|
| What are the voltages when nothing changes? | Operating point, `.op` | [DC Operating Point]({{ site.baseurl }}/simulations/simulation-dc-operating-point/) |
| What happens as I step a source, a resistor or the temperature? | DC sweep, `.dc` | [DC Sweep]({{ site.baseurl }}/simulations/simulation-dc-sweep/) |
| How does it respond at each frequency? | AC sweep, `.ac` | [AC Sweep]({{ site.baseurl }}/simulations/simulation-ac-sweep/) |
| What does it do over time? | Transient, `.tran` | [Transient with a Pulse]({{ site.baseurl }}/simulations/simulation-transient-pulse/) |
| How much noise does it make? | Noise, `.noise` | [RC Thermal Noise]({{ site.baseurl }}/simulations/simulation-noise-rc/) |
| Where are its poles? | Pole-zero, `.pz` | [Pole-Zero Analysis]({{ site.baseurl }}/simulations/simulation-pole-zero/) |
| What are its DC gain and its input and output impedance? | Transfer function, `.tf` | [Transfer Function]({{ site.baseurl }}/simulations/simulation-transfer-function/) |

KiCad 10.0.8 runs the last two but doesn't show their results. Their pages explain how to read
them by running ngspice yourself, which is a separate install.

## Simulate your own circuit

A schematic drawn for a board usually needs three things before it will run.

**A ground.** SPICE measures every voltage from node 0, which in KiCad is the `GND` symbol.

**A source.** A connector supplies nothing in a simulation. Add a source from the
`Simulation_SPICE` symbol library, such as `VDC`, `VSIN` or `VPULSE`.

**A model for every part, or no part.** Connectors, mounting holes and the like have no model,
and one of them is enough to stop the run. Open each one's properties and tick
**Exclude from simulation**. Resistors, capacitors and inductors get an ideal model from their
value. Anything else needs a model: open the symbol's properties and click
**Simulation Model**. Choose one of KiCad's built-in models, or load a file from the part's
manufacturer, as [Vendor Models]({{ site.baseurl }}/simulations/simulation-vendor-model/) does.

![The Simulation Model Editor for a sine source: a built-in voltage source of type Sine, with its amplitude set to 1 V and its frequency to 15.9 kHz]({{ site.baseurl }}/assets/images/simulation-model-editor.png){: .screenshot width="420" }

Then open the simulator and add an analysis with **Simulation > New Analysis Tab**. Save
the tabs with **File > Save Workbook**: they live in a `.wbk` file beside the schematic, and
KiCad loads it again the next time you open the simulator.

## When it goes wrong

**A value is off by a factor of a billion.** In a part's value or model fields, `M` is mega
and `m` is milli. ngspice ignores case, so in a text directive such as `.ac dec 10 1 1M` both
mean milli. Write `Meg` there.

**A signal has a slash in its name.** A net named by a local label is `V(/Out)`; one named by
a global label is `V(Out)`. An expression in a behavioral source must use the exact name.

**A trace is missing.** KiCad draws only the signals a tab saves, and saving the workbook
deletes any other trace. Turn on **Save all currents** or **Save all power dissipations** in
the tab's settings, or name the signal in a `.save` directive on the sheet.

**The run stops with "timestep too small".** Scroll up in the console before anything else.
If an earlier line says `singular matrix: check node`, it names the node or source at fault. Look there
for an unconnected pin, a misspelled net name, or two voltage sources in parallel. If there is
no such line, check the pin assignments of your models and that every supply is connected.
Fast switching can cause it too: the
[buck converter]({{ site.baseurl }}/simulations/buck-converter-open-loop/) shows one case and
its fix. If the run finishes despite a singular matrix warning, check that node's voltage
before you trust the result.

**The result looks wrong and you can't see why.** Run an operating point first. If a
bias voltage is wrong there, the AC and transient results built on it are wrong too.

## Read more

- [KiCad's simulator manual](https://docs.kicad.org/10.0/en/eeschema/eeschema.html#simulator)
- [The ngspice manual](https://ngspice.sourceforge.io/docs.html)
- [The command cheat sheet]({{ site.baseurl }}/simulations/kicad-simulation-commands/), for
  sources and analyses written as SPICE text
