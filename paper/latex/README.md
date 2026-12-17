# TRETS paper support files

**The canonical editable manuscript is [EAT_FPGA_Lite.tex](../../EAT_FPGA_Lite.tex)
at repository root.** Start with [PAPER_README.md](../../PAPER_README.md) for the
current results, remaining work and the single-file Overleaf workflow.

The root file was adapted from the user's ACM Small Standard Format LaTeX sample
on 11 December 2026. It embeds all narrative, tables, TikZ/PGFPlots figures and
BibTeX records. The old section files, author metadata and standalone bibliography
were consolidated into that file; use Git history for their earlier versions.
Do not create a second editable manuscript here. `main.tex` is a compatibility
wrapper that includes the root file; the build helper stages a complete copy.

## Supporting files

| Path | Purpose |
| --- | --- |
| `data/` | Frozen numerical evidence, provenance and original synthesis reports |
| `data/physical_2026_12_16/` | Dated full-test, CPU, rail-power and implementation snapshots with source hashes |
| `scripts/board_diagnostics.py` | Checks paired correctness and overlapping counters against all six archived board logs and `diagnostics.json` |
| `scripts/physical_evidence.py` | Generates current physical result tables and checks source provenance |
| `data/board_integration.json` | 11 December snapshot: unrun status of the PS/DMA build flow and its source hashes at `source_revision` |
| `tables/` | Generated reference tables checked against the root's embedded blocks |
| `scripts/inline_figures.py` | Deterministic PGFPlots code from frozen accuracy/synthesis data |
| `scripts/plot_results.py`, `figures/` | Earlier equivalent Matplotlib plots and their provenance |
| `scripts/check_project.py` | Single-file, citation, abstract and numerical-evidence checks |
| `scripts/build.py` | Real LaTeX compilation with diagnostics |
| `scripts/package_overleaf.py` | Portable ZIP containing the full root source as `main.tex` |
| `CONTRIBUTING.md` | Git and manual Overleaf round trips |
| `SUBMISSION_CHECKLIST.md` | Remaining scientific and journal preparation requirements |

## Check, build and package

From repository root, with Python 3.12 or newer:

```sh
python3 paper/latex/scripts/check_project.py
python3 paper/latex/scripts/build.py
python3 paper/latex/scripts/package_overleaf.py
```

Or use `make -C paper/latex check`, `pdf`, and `package`. Builds select Tectonic
0.17.0 when available, then latexmk/XeLaTeX. Use `--engine tectonic` or
`--engine latexmk` to choose explicitly. Standard `acmart`, fonts, TikZ and
PGFPlots must be available; Tectonic downloads standard resources when needed.
The ignored `.tools/tectonic/0.17.0/tectonic` is detected if installed locally.

Outputs in ignored `build/` include `main.pdf`, compiler logs, a build report,
a staged source copy, `EAT_FPGA_Lite_TRETS_Overleaf.zip`, and its hash report.
The package's `main.tex` is byte-for-byte identical to the root manuscript and
can compile without research datasets or other source files. The package also
contains small evidence/support files so its checker can validate the snapshots.
The historical reference PDF records acmart 2.19/TeX Live 2026; the build report
records the actual compiler/class used locally. Record the group's final
Overleaf TeX Live release and review the final rendering there as well.

## Refresh numerical blocks intentionally

From a full research checkout:

```sh
python3 paper/latex/scripts/refresh_evidence.py
python3 paper/latex/scripts/check_project.py
```

Refresh updates reference tables and **only marked numerical blocks** in the root
file. Narrative, bibliography, metadata and the hand-drawn architecture are not
generated. Do not alter numerical entries independently of their frozen sources.
Existing source snapshots have original paths, Git revisions and SHA-256 hashes;
new evidence must be imported deliberately with an appropriate revision boundary.
Original historical hashes are retained rather than rewritten.

The historical Matplotlib plots can be regenerated with the pinned dependencies:

```sh
.venv/bin/python paper/latex/scripts/plot_results.py
```

A normal manuscript build needs neither Matplotlib nor raw datasets. No scripts
implicitly train a model or replace software/simulation evidence with hardware
measurements. Run `check_project.py --submission` when preparing to submit; it
intentionally fails while draft metadata and missing CCS remain.
