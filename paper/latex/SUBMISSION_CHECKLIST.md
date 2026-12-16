# TRETS submission preparation

Journal guide checked 9 December 2026:
<https://trets.cse.sc.edu/tretsauthors.php>. Recheck the live portal before submission.
The controlling Word research plan remains authoritative for project evidence.

## Journal and format

- [ ] Keep the ACM small journal format and select TRETS. Review/remove draft-only
  `nonacm`, anonymous review settings and internal writing notes as required by
  the portal; retain standard class geometry and fonts.
- [ ] Supply the confirmed title, author names/affiliations and correspondence.
  Anonymous referees do not by themselves require anonymous author metadata.
- [ ] Keep the abstract between 150 and 200 words; rewrite around final results.
- [ ] Aim for no more than 22 published pages, including figures, tables and
  references. Decide on online supplementary material for lengthy appendices.
- [ ] Select author-approved CCS terms with ACM's classification tool. The linked
  guide mentions legacy primary/secondary categories; check the portal's current
  classification fields and use the `acmart` CCSXML/ccsdesc mechanism correctly.
  No sample/template concept IDs are supplied as real classifications.
- [ ] Verify references, standard metrics/test protocols and justified statistical
  comparisons. Seed SD alone is not a significance test.
- [ ] Resolve overlapping/prior publication disclosures and required permissions;
  document substantive extensions if applicable. Final rights/DOI/issue metadata
  must come from ACM rather than template demonstration values.

## Project evidence still required

- [ ] Complete the current novelty/nearest-work and patent review.
- [x] Demonstrate full-system resource feasibility and post-route timing at 100 MHz.
- [ ] Archive controlled per-block costs, particularly RTS and mode control.
- [x] Establish full-test board correctness and accuracy for both workloads in all
  seed-17 modes, retaining the original Speech discrepancy and same-input audit.
- [ ] Repeat board tests across additional seeds and archive complete Speech replay
  input/reference arrays and the preparation root cause.
- [x] Measure full-partition FPGA latency in all modes and a six-fixture single-core
  Cortex-A53 reference comparison.
- [ ] Measure dense static RTL and a fair optimized CPU baseline.
- [ ] Measure board ablations (a)–(e) for precision, dropping, RTS and early exit.
- [ ] Report declared accelerator/end-to-end boundaries, median/p95 latency,
  whole-board watts/joules and repeat-window uncertainty with raw traces.
- [ ] Calibrate the cycle model; preserve the original estimates and the recorded
  discrepancies (about 18–34 times at the December 3 boundaries).
- [ ] Report effective operation counts and avoid summing overlapping stall classes.
- [ ] Retain limitations, negative results, previously observed-test disclosure and
  unmatched training-budget caveats. No energy-saving claim follows from MACs.
- [ ] Complete the research plan Section 17 checklist, two outside-team mock reviews,
  authorship/CRediT, institutional and venue policy requirements.

Run `python3 scripts/check_project.py --submission` from this directory after
removing placeholders. It intentionally fails today and does not replace human
scientific, accessibility, reference or policy review.

## Evidence already populated in this writing draft

- [x] Frozen three-seed software accuracy, shared-HAR tradeoff and robustness.
- [x] Training/calibration, independent fixed-point forward and gradient limits.
- [x] Historical numerical-stage and paired-seed software ablation results.
- [x] Version-separated core/loaded simulation coverage, counters and cycles.
- [x] Historical synthesis progression, latest 5 ns synthesis pass, and routed
  100 MHz full-system resources and timing.
- [x] Full HAR/Speech board accuracy, kernel medians and host median/p95 latency.
- [x] Older-build SOM-rail power/energy across five repeated-fixture windows per case.
- [x] Same-board single-core Arm fixture comparison with matched class scores.
- [x] Hashed source snapshots, generated tables and two reproducible vector plots.
- [x] Explicit negative results, previously observed-test disclosure and limits.

These checks record manuscript content, not passage of the research gates.
Whole-board energy, controlled baselines and ablations remain described as a
protocol. SOM energy has a narrower rail/build/input boundary. Author identities
remain deferred.

## December 11 source and board-flow update

- [x] Consolidate the supplied ACM Small template into root `EAT_FPGA_Lite.tex`,
  with embedded bibliography and editable figures for a one-file Overleaf transfer.
- [x] Record the new PS/DMA block-design/build source at `ed09653` as unrun.
- [x] Subsequent dated evidence validates complete 100 MHz routes and physical
  operation. Preserve the December 11 source-only snapshot as historical.
