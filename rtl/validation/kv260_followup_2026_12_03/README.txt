December 3, 2026: current-source local verification

Scope: Mac GHDL simulation and synthesis front-end checks only. No new RTL,
trained weights, arithmetic, ABI, Vivado fit/timing or board claims.

Core / simulated services:
  speech_energy_saver_seed17_checkerboard: 5,371,915 cycles, 35 exact logits, 7,516,544 MACs, 320 saturations
  har_quality_seed17: 12,535,588 cycles, 6 exact logits, 17,974,016 MACs, 0 saturations
  har_energy_saver_seed17: 5,269,240 cycles, 6 exact logits, 7,332,608 MACs, 0 saturations

Loaded production-depth model RAM / AXI peripheral:
  har_quality_seed17 bank 0 golden: 1 inference(s), 6 exact logits each; kernel cycles [22441272]
  speech_energy_saver_seed17 bank 1 checkerboard: 1 inference(s), 35 exact logits each; kernel cycles [9838180]
  har_energy_saver_seed17 bank 2 golden: 2 inference(s), 6 exact logits each; kernel cycles [9630219, 9630218]
  har_balanced_seed17 bank 1 golden: 1 inference(s), 6 exact logits each; kernel cycles [21007779]

Total: three core inferences / 47 logits; five loaded inferences / 59 logits.
All 106 logits match exactly. This is saved-example/stress coverage, not full
dataset accuracy or vendor RAM primitive equivalence.

All 14 functional suites, five production RAM configurations, 50-entity/
five-package structural checks, 13 primitive/eight integration GHDL synthesis
tops, and 46 Python tests plus two launch subtests pass.

Reproduction commands and Windows next steps: ../../docs/handoffs/KV260_progress.txt
Reports retain RTL source fingerprints, input/image identities and counters.
evidence_index.json hashes reports and current test sources. Ancillary evidence
is listed separately. Reports are preserved separately from implementation_v2.
schedule_comparison.json preserves and compares the original uncalibrated
analytical estimates; errors remain far outside the template tolerance.
handoff_hash_audit.json explains historical CRLF-dependent hashes/identities.

Remaining: vendor RAM/collision proof, integrated mapping memory demand,
resident/vector timing, integrated fit/route, PS/DMA/board, full test partitions,
calibrated prediction, controlled baselines, power/energy and paper gates.
