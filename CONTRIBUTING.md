# Contributing

Fixes are welcome as pull requests. For a new example, or a change to what an existing
circuit does, open an issue first so we can agree on what it should teach.

## Working on it

```sh
just check   # lint and test the scripts, check the example folders and their links
just test    # check each expect.toml, then simulate and plot every example
just gui     # run every workbook tab in KiCad's simulator window, on a virtual display
just docs    # build the site's generated pages and images under docs/
```

The recipes need [uv](https://docs.astral.sh/uv/), which installs the Python packages locked in
`uv.lock` into `.venv` the first time you run one. `check` also needs shellcheck. `test` needs
`kicad-cli` and ngspice, and `docs` needs rsvg-convert as well. `gui` needs KiCad, ngspice, Xvfb,
xdotool and ImageMagick, but not uv.

Run `just check && just test` before every commit. The examples target KiCad 10; open
and save them in KiCad 10.

How to lay out an example and what its README needs is on the site:
[Contributing an Example](https://feastorg.github.io/KiCad-Simulation-Examples/contributing/).

## Rules

### Examples

- Do not commit `.kicad_prl` files. They hold your local window state, KiCad rewrites
  them on every open, and they are gitignored.
- After editing a schematic, export its SPICE netlist before and after the change and
  compare them. The difference should be the change you meant and nothing else:

  ```sh
  kicad-cli sch export netlist --format spice -o before.cir <example>.kicad_sch
  ```

- A README's first paragraph is one line with no links, since other pages repeat it, and its
  headings include `## How To Run`, which the plots go before.
- Link another example as `[RC charge](../rc-charge/)`, and anything else by its `https://`
  address. `just check` refuses other links, and images, which the site does not copy.
- SPICE models sit next to the schematic that uses them and are referenced by a path
  relative to the project.

### Expected results

- A README states numbers worked out from the schematic, such as the cutoff, gain or
  ripple, and the formula behind them. The example's `expect.toml` checks the key ones,
  and every figure it checks is stated in the README.
- In `expect.toml`, each `[[measure]]` names an analysis from the `.wbk`, an ngspice
  `meas` expression, the expected value and a tolerance: `rtol`, relative, or `atol`,
  absolute, for a value that should be near zero. For an `op`, `noise`, `pz` or `tf`
  analysis, `meas` is an expression such as `v(out)`, `onoise_total`,
  `real(pole(1))` or `transfer_function`. It must be real: a complex value, such as
  a pole, fails the check, so take `real()` or `imag()` of it.
  See `simulations/rc-lowpass/expect.toml`.
- A measure may also set `alter`, such as `alter = "@R1=2000"`, to run with a part's
  value changed. The check sends `alter @R1=2000` before that measure's run, the command
  KiCad's tuner sends for each step of a Multi Run, and fails if ngspice refuses it.

### Workbooks

- A workbook tab holds one analysis command. Besides it, only the settings lines KiCad
  writes itself (`.kicad adjustpaths`, `.kicad esavenone`, `.save all`, `.probe alli`,
  `.probe allp`) may appear: KiCad 10 joins any other entry onto the analysis line
  with no separator, so the harness refuses the tab. Put other directives, such as
  `.options`, in a text directive on the schematic.
- Every trace in a workbook tab must translate to an ngspice expression in
  `scripts/simulate.py`, or `just test` fails, naming the example, the tab and the
  traces. This holds when only some of a tab's traces fail to translate: the published
  plot would otherwise be missing a curve the workbook shows. For a new trace form,
  teach `trace_expression` to translate it.
- KiCad drops a workbook trace whose signal it does not list, and saving the workbook
  then deletes it, so `just check` refuses one. KiCad lists V(net), I(part) and P(part)
  when the tab has `.save all`, `.probe alli` or `.probe allp`. When a circuit can't run
  with one of these, name the signal in a `.save` text directive on the schematic, as
  `simulations/buck-converter-open-loop` does for I(L1). List any other expression, such
  as `V(In1)-V(In2)`, in the workbook's `user_defined_signals`, as
  `simulations/rectifier-4d` does.
- `just gui` opens each workbook tab in KiCad, runs it, and fails if a trace's color does
  not appear in the plot or a trace is gone after a save. For a tab with no plot, such as
  `op`, `pz` or `tf`, it checks only that KiCad opens and saves the workbook, not that the
  run worked. Give each trace in a tab its own color, or the tab fails. If one curve
  exactly covers another, add the covered trace to `HIDDEN` in `scripts/gui_check.py`. CI
  runs this and uploads a screenshot of every tab.

### The site

- `docs/index.md`, `docs/chapters/`, `docs/simulations/`, `docs/assets/simulations/` and
  `docs/assets/downloads/` are generated and not committed. Change the example's README,
  `simulations/chapters.toml` or the scripts instead.

## Pull requests

Branch from `main` and open a pull request against it. Pull requests are squash-merged,
and the title and description become the commit, so say what changed and how you know
it works. Titles follow [Conventional Commits](https://www.conventionalcommits.org):
`type(scope): description`.

## Reporting a problem

Open an issue naming the example, your KiCad and ngspice versions, what you expected to
see, and what the simulator showed instead.

## License

The examples are CC0 1.0, and a contribution is made under the same terms. A
third-party SPICE model keeps its own license: say where it came from in the example's
README.
