# KV260 timing handoff, 9 December 2026 (Windows)

Where `ian/rmsnorm-collect-pipeline` stands, and what to pick up next.
Updated on the afternoon of 9 December. The overnight version is in git
history at `67c4408`.

## Verified on this branch

- **The integrated wrapper fits, with more room.** The latest synthesis
  (`bda8b00`) uses 46.76% of LUTs as logic. It was 57.19% on `f50fc47` and
  102.57% on 8 December. See
  [kv260_wrapper_synthesis_2026_12_09_bda8b00](../../validation/kv260_wrapper_synthesis_2026_12_09_bda8b00/README.md).
- **Setup timing still fails at 5 ns, but less.** WNS is −3.268 ns (it was
  −4.447 ns), TNS is −818.6 ns (−4,469.7 ns), and 1,220 endpoints fail
  (1,503). Hold passes.
- Three timing fixes, each tested before it went on this branch:

  | Commit | Fix | Target path | Result in the wrapper |
  | --- | --- | --- | --- |
  | `2d8c58d` | Tensor engine output scaling split into SCALE_MULTIPLY/WAIT/ROUND/WRITE | `unit_t` internal, −3.735 ns | No longer failing |
  | `f469c52` | Registered per-region model-memory base and limit tables | Model-memory accept decode | Arbiter → `model_ram` (−4.447 ns) no longer failing. New `model_ram` internal paths fail by −1.398 ns |
  | `bda8b00` | Shared streaming `eat_profile_checker` replaces the one-cycle `valid_profile` in the encoder | `profile_data` → status/phase/raw_word, −3.392 ns | No longer failing; the encoder fell by about 13,500 LUTs net of the checker |

  `a5ae73c` adds the checker to `RTL_OUTLINE.md`.
- Local Windows GHDL 6.0.0 on the combined three-fix RTL:
  - `check_vhdl`: 51 entities.
  - All 14 fast suites.
  - `test_core --case har_quality_seed17`: 6/6 exact logits, 13,439,392
    cycles (+3.66% against `f50fc47`).
  - `test_system --case har_energy_saver_seed17 --bank 2`: passed.
  - A scratch bench compared the loader with `valid_profile` over every
    single-word mutation of the four exported profiles, and they matched
    every time.
- Standalone 5 ns synthesis results (OOC, Vivado 2025.2.1), not rerun
  since the fixes:

  | Block | WNS |
  | --- | ---: |
  | RMSNorm | +1.079 ns |
  | PWL | +1.341 ns |
  | position | +1.480 ns |
  | constant loader | +1.354 ns |
  | mean pool | +1.839 ns |
  | model memory (`97a26e0`) | −0.410 ns |

## Remaining failing paths (wrapper, `bda8b00`)

| Worst | Paths | Destination ← source |
| ---: | ---: | --- |
| −3.268 ns | 6 | tensor engine ← sequencer (`cmd_i` dimension multiplies in IDLE) |
| −1.770 ns | 65 | tensor engine ← `attention_results` |
| −1.398 ns | 767 | `model_ram` internal: request address → `counts` enable, and `counts` → `region_limits` |
| −0.811 ns | 22 | encoder attention response ← `qkv_storage` |
| −0.155 ns and smaller | 360 | storage banks ← sequencer |

## In progress, not on this branch

- **Model-memory counts fix.** This moves the count-write capacity check and
  `counts` update off the accept cycle, and replaces the 9-deep prefix-sum
  chain with registered prefix sums. Each count write then takes about 4
  cycles instead of 2, and only during loading. The draft passes the
  model-memory benches: bank isolation at small and production depth, plus
  all four resident images. It has not been through the other suites or
  synthesis, so it is held back from this branch.
- **Loaded-platform kernel cycles.** These have not been re-measured against
  the 3 December comparison: quality on bank 0, balanced on bank 1, and
  energy-saver on bank 2 run twice.
- Hosted CI on the latest push had not finished when this was written.

## Next steps

1. Finish testing the model-memory counts fix: `check_vhdl`, all fast suites,
   `test_core`, one `test_system` case, and a standalone 5 ns
   `--diagnostic-top eat_model_memory` synthesis. Then commit it here.
2. Sequencer → tensor engine, then `attention_results` → tensor engine.
3. Re-measure loaded-platform cycles and re-run the wrapper synthesis. It
   needs about 15 GiB free.

After each local test run, restore `rtl/build` (`git restore -- rtl/build`).
