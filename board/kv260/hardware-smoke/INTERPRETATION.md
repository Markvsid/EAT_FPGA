# Interpretation of the first KV260 hardware results

Reviewed from `mason/kv260-hardware-results`, commit
`333bded199e7846cd106fe119f844fa30bb9b2c2`.
This review checks the archived evidence; it is not a new board execution.
Machine-readable values and source hashes are in [review_summary.json](review_summary.json).

> Historical review of the first two runs. The later [six-case matrix](matrix/README.md)
> extends coverage to both workloads and all three modes in three rounds
> (18 inferences, 369 exact logits, two unique input tensors). Its host timing
> measurements supersede the initial absence of host intervals below. The
> paper provenance checker was repaired on main in `f7a1673`.

## Main finding

The project has reached its first demonstrated on-board inference milestone:
the archived 100 MHz KV260 design loads a HAR Quality model and input through
the PS/PL DMA path, then returns all six expected integer class scores. The
author records two successful executions of the same saved input. This supports
correct end-to-end accelerator behavior for that case, including model loading,
arming, input transfer, compute and output transfer.

It covers **one unique input, one workload, one mode, one seed and one bank**.
The second execution checks repeatability of that case, not a second independent
dataset example. The test reloads and arms the model on each recorded execution.

## Recorded outputs and kernel execution

| Execution | Exact logits | Kernel cycles | Derived kernel time |
| --- | --- | ---: | ---: |
| First | 6 of 6 match | 28,303,677 | 283.0368 ms |
| Second | 6 of 6 match | 28,303,677 | 283.0368 ms |

Both produce:

```text
[-12257, -10602, -16288, 2821, 27439, -10878]
```

The maximum is class index 4, **STANDING**, which matches the first frozen HAR
test example's label. These are Q12 class scores, not probabilities. Matching
the entire vector is stronger than matching only its winning class.

The board record reports `pl0_ref = 99,999,999 Hz`. Therefore:

```text
kernel time = 28,303,677 / 99,999,999 seconds = 283.0367728 ms
```

This is derived from a hardware cycle counter and the reported clock rate.
It excludes model/input loading and does not measure full host/application
latency. Its reciprocal is approximately 3.53 kernel executions per second;
that arithmetic is not a measured sustained system-throughput result. Two
identical observations do not provide a useful latency distribution, p95 or
independent measurement uncertainty.

The comparable December 11 **loaded-peripheral** simulation on the older RTL
reports 28,303,681 cycles: hardware differs by only **four cycles** (about
0.000014%). The agreement is encouraging for the implemented schedule. The
precise four-cycle cause was not isolated and should not be presented as a
speedup. Do not compare this number directly with the core-only simulation or
newer pipelined RTL as if their boundaries/revisions were identical.

## Physical implementation results

The newly archived Vivado reports describe the **routed full board design**
`eat_kv260_bd_wrapper`, including PS/DMA integration, at a 10 ns / 100 MHz clock.

| Metric | Routed result |
| --- | ---: |
| Worst setup slack | +0.317 ns |
| Total negative setup slack | 0 ns |
| Failing setup endpoints | 0 |
| Worst hold slack | +0.010 ns |
| Failing hold endpoints | 0 |
| Fully routed nets | 128,567 of 128,567 |
| Routing errors | 0 |

The reports state that all specified timing constraints are met and show zero
unconstrained internal endpoints. The hold margin is only 10 ps, although it
passes the reported analysis. The report also says `report_methodology` was
not run before its timing summary; this is not a complete methodology-sign-off
record.

| Resource | Used / available | Utilization |
| --- | ---: | ---: |
| LUTs | 68,603 / 117,120 | 58.57% |
| Registers | 50,948 / 234,240 | 21.75% |
| BRAM tile equivalents | 94 / 144 | 65.28% |
| UltraRAM | 60 / 64 | 93.75% |
| DSPs | 93 / 1,248 | 7.45% |
| Occupied CLBs | 13,315 / 14,640 | 90.95% |

Use these routed figures when describing this board build, rather than the
earlier accelerator-wrapper OOC synthesis counts. UltraRAM and occupied CLBs
are much tighter than the total LUT percentage alone suggests. These are not
controlled resource-overhead ablations.

The tested bitstream is the archived build at `395aaba`, from board-design
source `ed09653` plus the carrier lookup patch. Later main RTL has additional
pipeline changes and a passing 5 ns **synthesis estimate**. This hardware test
does not demonstrate that newer RTL at 200 MHz.

## Checks performed on this machine

- Verified ZIP integrity and its published SHA-256.
- Parsed the supplied fixture with the reproduction script's own fixture reader.
- Checked its 1,152 input bytes and all six expected logits against the frozen
  HAR Quality seed-17 golden vectors; linked the vector to the first frozen test
  prediction and ground-truth label.
- Checked all 131,072 archived model-memory words against the current exported
  model. Only the eight opaque identity words differ when using the local LF
  manifest. Rebuilding with CRLF manifest bytes reproduces **every archived word
  exactly**, including the archived identity. Numeric constants are unchanged.
  Preserve the fixture's identity with its original bytes; do not substitute
  the LF export's identity into this archive.
- Parsed routed timing, utilization and route-status figures from the supplied
  reports, rather than relying only on the manuscript's description.
- Inspected the smoke-test path: it reads actual mapped accelerator/DMA registers,
  uses the supplied coherent DMA-buffer kernel helper and ARM MMIO barriers,
  receives output, then compares it with saved reference scores. It does not run
  the Python model in place of hardware inference.

The board results are preserved as console excerpts in [RESULTS.md](RESULTS.md).
The full original `eat-inference.log`, repeat log, Linux clock/overlay dumps and
a structured board-results JSON are not included. The Linux `.bit.bin` has a
reported hash but is not included here; the original `.bit` remains on the
separate build-evidence branch. This review does not independently rerun Vivado,
Bootgen or the physical board.

## What to report, and what remains

It is now supported to report **two recorded, numerically exact physical KV260
executions of one HAR Quality reference vector, with approximately 283.04 ms
kernel time at 100 MHz**, together with the archived routed resource/timing
results.

Still required: multiple distinct board inputs, all modes/workloads/seeds,
full-test accuracy, input-reuse and reset/error recovery, controlled kernel and
end-to-end latency distributions, CPU/static RTL baselines, mechanism ablations,
and measured whole-board power/energy. The 93.474% software HAR accuracy is not
a measured board-dataset accuracy, and this test does not establish an energy
benefit.

There is also a manuscript integration issue: `check_project.py` currently fails
because the old `data/board_integration.json` freezes an earlier hash of
`board/kv260/README.md`, which this results branch updates. That snapshot still
records the December 11 unrun status. Preserve it as historical evidence, add the
new board evidence with its own provenance, and reconcile the source checks and
remaining stale abstract/conclusion/timing claims before treating the paper as
updated. This source-check failure is separate from the reported hardware pass.
