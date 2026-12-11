# Loaded-platform kernel cycles after the timing fixes, 11 December 2026 (Windows)

This archive re-runs the four loaded AXI/platform simulations from
[the 3 December archive](../kv260_followup_2026_12_03/README.txt) on the current
timing-fix RTL. The VHDL sources are identical at `a5ae73c`, `edcdca8` and `main`
`aa10b89`, and every source hash recorded in the result files matches that tree.
The 3 December archive is left unchanged.

All four cases pass and every logit matches exactly. Every kernel cycle count is
**26–27% higher** than on 3 December. The MAC counts and saturation counts are
the same, so the arithmetic did not change; only the schedule did.

| Case | Bank | Input | Logits | 3 December | 11 December | Ratio |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| `har_quality_seed17` | 0 | golden | 6 exact | 22,441,272 | **28,303,681** | 1.261 |
| `har_balanced_seed17` | 1 | golden | 6 exact | 21,007,779 | **26,642,439** | 1.268 |
| `har_energy_saver_seed17`, 2 inferences | 2 | golden | 6 + 6 exact | 9,630,219 / 9,630,218 | **12,198,568 / 12,198,571** | 1.267 |
| `speech_energy_saver_seed17` | 1 | checkerboard | 35 exact | 9,838,180 | **12,459,267** | 1.266 |

Active MAC products are unchanged: 17,974,016, 15,351,552, 7,332,608 and
7,516,544. Boundary saturations are unchanged: 0, 0, 0 and 320.

## Interpretation

Over the same period, the core-only Quality count (simulated services, not
the compact model RAM) rose only from 12,535,588 to 13,439,392 (+7.2%).
So most of the loaded-platform increase comes from outside the encoder core.
The likely cause is the added latency of model-memory parameter reads: requests
are now registered on entry, and RAM access is split into accept and access
stages (`583a2ab`, `a0583f0`, `97a26e0`, `f469c52`). **That attribution has not
been measured.** No per-commit bisection was run.

These are simulated cycles. They are not latency at an achieved clock, and they
are not board measurements. A shorter combinational path with more cycles can
still be a net gain or a net loss in wall-clock time. That depends on the clock
the design reaches, which is not established here.

## Run

| Item | Value |
| --- | --- |
| Commands | `test_system.py --case har_quality_seed17 --bank 0`; `--case har_balanced_seed17 --bank 1`; `--case har_energy_saver_seed17 --bank 2 --repeat 2`; `--case speech_energy_saver_seed17 --bank 1 --input-pattern checkerboard`. Build names `cycles_dec11_{quality,balanced,repeat,stress}`. |
| Simulator | GHDL 6.0.0 (mcode, official Windows build), run locally |
| Wall time | 23 min, 21 min, 19 min and 10 min, run one after another |
| Scope | Complete PL peripheral with a testbench AXI master and DMA streams. No PS block design, routed Fmax, board data or power. |

## Files

- `{quality,balanced,repeat,stress}_results.json`: the `system_results.json`
  written by each run, unchanged. These include tool identity, per-case
  image/input hashes, diagnostic counters and all RTL source hashes.
- `logs/<run>/`: the analysis and simulation logs, with the workspace path
  prefix removed and line endings normalized.
- `cycle_comparison.json`: the table above in machine-readable form.

Diagnostic wait counters overlap, so do not add them together as a breakdown of
total cycles.
