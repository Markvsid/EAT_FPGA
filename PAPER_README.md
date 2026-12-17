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

The physical KV260 now processes the full official test partitions in all three
seed-17 modes: 2,947 HAR windows and 11,005 speech clips per mode, totaling
41,856 inferences. The reported exact-input comparisons cover 1,208,571 class
scores. Full-test accuracy and latency use build `0420fff` at approximately
100 MHz, with routed setup +0.856 ns and hold +0.010 ns.

| Mode | HAR board accuracy | Speech board accuracy | HAR kernel median | Speech kernel median |
| --- | ---: | ---: | ---: | ---: |
| Quality | 93.48% | 92.41% | 284.016 ms | 286.599 ms |
| Balanced | 93.69% | 91.14% | 267.263 ms | 269.854 ms |
| Energy-Saver | 93.59% | 91.11% | 122.378 ms | 124.974 ms |

Energy-Saver reduces median computation time by 56.91% HAR / 56.39% speech
relative to Quality. HAR differences are small for this seed; speech accuracy
falls by about 1.30 percentage points. These are separate from the earlier
three-seed software means.

The original frozen speech comparison differs on 93 clips per mode. Exact-input
replay removes those differences, and the full audit reports zero score
mismatches. The preparation root cause remains unresolved. The paper preserves
both comparisons and identifies the missing full replay arrays for the final
artifact.

The older `395aaba` image has measured SOM-rail energy on repeated fixtures:
Energy-Saver reduces median energy by 56.69% HAR / 56.17% speech, with power
near 3.18 W in each mode. This is not whole-board input energy and does not
measure energy for the newer full-test image. The same-board single-core Arm
reference comparison shows 1.19–1.29× lower FPGA host latency on six fixtures,
not superiority over an optimized multicore inference library.

Latest OOC synthesis (`b5c6743`) meets requested 5 ns with +0.016 ns setup
slack and zero failing endpoints. It uses 65,521 LUTs, 46,241 registers,
89 BRAM equivalents, 60 UltraRAM and 93 DSPs. A routed/measured 200 MHz
full-system operating point remains outstanding.

The [dated physical snapshots](paper/latex/data/physical_2026_12_16/provenance.json)
preserve original source hashes. `physical_evidence.py` generates the four new
result tables from those snapshots and parses the implementation reports.
The older `data/provenance.json` and `data/board_integration.json` retain their
historical software-only and unrun-flow scope; they are not current project
status. Refreshing the existing tables does not rewrite this dated physical
snapshot.

## Work still required

- Measure calibrated whole-board input energy on the full-test build, with
  independent windows and uncertainty analysis.
- Build controlled dense static W8A8/W4A8 baselines and isolate dropping,
  summaries and early-exit effects.
- Complete a fair optimized CPU comparison and full application timing,
  including preprocessing and model loading separately.
- Repeat board measurements across additional training seeds and archive
  full exact-input speech replay arrays and preparation provenance.
- Calibrate the architectural cycle model, finish fair prior-work comparison,
  and finalize authors/CCS/rights and submission review.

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

## December 17 analysis of archived measurements

The Evaluation section pairs each mode with Quality by input hash, index and
label. Run `python3 paper/latex/scripts/board_diagnostics.py` to verify the
derived snapshot against the six archived JSONL files. The project checker
also performs this comparison when both raw archives are present. Counter
percentages overlap. The energy ranges show five window means per case on
the earlier build. The two-block comparison is an arithmetic estimate only.
Historical synthesis and simulation details are in the appendix.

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
