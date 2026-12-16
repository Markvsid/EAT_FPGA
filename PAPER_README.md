# EAT-FPGA Lite paper

**Edit [EAT_FPGA_Lite.tex](EAT_FPGA_Lite.tex) at repository root.** This is the
canonical manuscript, adapted from the ACM Small Standard Format source supplied
on 11 December 2026. It replaces the previous modular writing source. All ten
research-plan sections, the abstract, results tables, three figures, and twelve
BibTeX records are in this one file. The bibliography is embedded in a
`filecontents*` block; figures use TikZ/PGFPlots rather than external images.

**New collaborators:** follow the
[paper editing handoff](PAPER_COLLABORATION_HANDOFF.md) for repository access,
branch/commit/push commands, Windows Python commands, PDF review, pull requests,
conflict resolution and the coordinated Overleaf transfer.

The controlling scientific instructions remain
[the Word research plan](Report_Template/FPGA_Energy_Efficient_Transformer_Research_Plan_2-Month_Extended.docx),
particularly Paper 1 scope in Section 14 and the evidence checklist in Section 17.
The LaTeX sample supplies formatting, not author identities or experimental facts.
Its fictional authors, JACM metadata, DOI, dates, CCS examples and sample content
have been removed. The draft retains `acmsmall,screen,anonymous,review`, with
`nonacm` suppressing unassigned publication metadata. Verify anonymity and final
rights settings against the submission portal before submitting. Author details
remain deferred; this is an internal results draft, not a submission-ready paper.

## Edit and transfer to Overleaf

1. Pull the latest Git revision before editing. Coordinate section ownership and
   use branches/pull requests for concurrent writing.
2. Edit `EAT_FPGA_Lite.tex`. Narrative, equations, architecture, bibliography and
   metadata are all there. Keep the `% BEGIN/END EVIDENCE` markers intact.
3. Check and build from repository root:

   ```sh
   python3 paper/latex/scripts/check_project.py
   python3 paper/latex/scripts/build.py
   ```

4. Review `paper/latex/build/main.pdf`. Commit and push the `.tex` change and any
   supporting evidence changes; generated compiler files stay out of Git.
5. When the group is ready, paste the **entire** root file into Overleaf's
   `main.tex`, select **XeLaTeX**, and recompile. No separate `.bib`, section or
   figure upload is required. Alternatively, generate the upload ZIP with:

   ```sh
   python3 paper/latex/scripts/package_overleaf.py
   ```

If Overleaf shows stale references after a change, use its recompile-from-scratch
option. The bibliography file is regenerated from the embedded records during
compilation. For a local TeX installation, use `latexmk -xelatex EAT_FPGA_Lite.tex`
or the build helper above; a single bare engine pass will not resolve references.
Do not independently edit Git and Overleaf without coordinating a round trip:
copy reviewed Overleaf changes back into the root file before the next Git edit.
No live Overleaf connection or sharing settings were changed by this update.

## Results documented

Frozen software test accuracy, mean ± sample SD over seeds 17, 29 and 43:

| Mode | UCI HAR | Speech Commands v2, 35 classes |
| --- | ---: | ---: |
| Quality | 93.474 ± 0.255% | 92.328 ± 0.103% |
| Balanced | 93.055 ± 0.553% | 90.998 ± 0.247% |
| Energy-Saver | 93.360 ± 0.207% | 90.586 ± 0.518% |

The manuscript explains local training from scratch, validation selection,
calibration, alignment, independent/shared training budgets, historical
ablations and robustness. Test partitions were already observed earlier;
these are not fresh untouched-test results.

Selected RTL simulations remain separated by revision. The latest OOC synthesis
(`b5c6743`, Vivado 2025.2.1) uses 65,521 LUTs, 46,241 registers, 89 BRAM
equivalents, 60 UltraRAM and 93 DSPs. At requested 5 ns, WNS is +0.016 ns,
TNS zero and no setup endpoints fail. This is synthesis only.

The older complete PS/DMA build (`395aaba`, source `ed09653`) meets routed
100 MHz timing (setup +0.317 ns, hold +0.010 ns). On KV260, six workload/mode
cases passed three rounds: 18 inferences and 369 exact logit comparisons.
HAR kernel times are 283.037 / 266.424 / 121.986 ms for Quality / Balanced /
Energy-Saver; speech times are 285.614 / 269.019 / 124.583 ms.
Host input-to-logits and model-load medians are separately reported in the paper.
These tests cover two unique input tensors, not full-dataset board accuracy.
Raw measurements: [board matrix](board/kv260/hardware-smoke/matrix/README.md).
Paper provenance: [December 15 snapshot](paper/latex/data/physical_results_2026_12_15.json).
Historical frozen snapshots retain their original date and scope.

## Work still required

- Route and test newer RTL at the chosen target clock; do not transfer the
  100 MHz board results to the newer synthesis revision.
- Run full-test board predictions against the integer reference in every mode.
- Measure batch-one end-to-end median/p95 latency, whole-board power, energy
  per inference and uncertainty over independent measurement windows.
- Evaluate dense static W8A8, static W4A8 and dropping/RTS/exit ablations,
  plus the same-board Cortex-A53 INT8 baseline.
- Calibrate the inaccurate cycle model and complete fair prior-work comparisons.
- Finalize authors/CCS/rights and submission review. Energy efficiency remains
  unmeasured.

## Evidence and tooling

[paper/latex/](paper/latex/README.md) retains frozen data, deterministic table and
plot generators, build/package helpers and the submission checklist.
`paper/latex/main.tex` is only a compatibility wrapper for the root source.
Previous editable sections and the separate bibliography have moved into the
root file; their earlier versions remain in Git history. Historical Matplotlib
PDF plots remain as evidence views; the manuscript uses equivalent inline plots.

Numerical blocks are compared with frozen evidence by the source checker. To
intentionally refresh them, run `python3 paper/latex/scripts/refresh_evidence.py`
and review the source/evidence diff. Refreshing does not train models or conduct
new experiments. CI compiles the root manuscript and packages the exact same
source as Overleaf `main.tex`.

## Validation of the December 11 draft

The source/evidence checks pass, including the 189-word abstract, twelve citation
records, embedded numerical blocks and board-flow source hashes. Tectonic 0.17.0
compiled an 18-page PDF with zero overfull text boxes and no unresolved citations
or references. All pages were rendered and reviewed, with closer inspection of
the plots, architecture and readiness table. The exported ZIP was extracted
outside the repository and independently checked/compiled; its `main.tex` matched
the root manuscript exactly. Refreshing unchanged evidence leaves the manuscript
unchanged. The strict submission check correctly rejects the remaining writing
tasks rather than declaring this draft ready to submit.
