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

## Update, 11 December: synthesis timing met at 5 ns

**The integrated wrapper now meets the requested 5 ns in synthesis:** WNS
+0.016 ns, TNS 0, no failing endpoints, WHS +0.025 ns
([kv260_wrapper_synthesis_2026_12_11_timing_met](../../validation/kv260_wrapper_synthesis_2026_12_11_timing_met/README.md)).
It is a synthesis estimate with a thin margin, not routed timing.

| Revision | Change | WNS (ns) | TNS (ns) | Failing |
| --- | --- | ---: | ---: | ---: |
| `bda8b00` | 9 December baseline | −3.268 | −818.6 | 1,220 |
| `cccb872` | Staged model-memory count writes (PR #7) | −2.842 | −338.4 | 205 |
| `3a1556d` | Tensor command checks from the registered command; activation shift stage | −0.778 | −98.9 | 367 |
| `5080881` | Activation saturation stage; QKV read word and shift stages | −0.413 | −14.3 | 168 |
| `b5c6743` | Registered tensor read limit | **+0.016** | **0** | **0** |

The last four rows are PR #8, which is stacked on #7.

- Functional checks at `b5c6743`: `check_vhdl`, all 14 fast suites, `test_core
  har_quality_seed17` (13,537,710 cycles), speech checkerboard stress
  (12,499,215, 320 saturations) and `har_energy_saver_seed17` bank 2
  (12,238,536). All logits are exact. Today's changes cost +0.73% core cycles
  and +0.33% loaded cycles, all from the two QKV read stages.
- **Loaded-platform kernel cycles were re-measured on the 9 December RTL** (PR #6,
  [kv260_loaded_cycles_2026_12_11](../../validation/kv260_loaded_cycles_2026_12_11/README.md)).
  Every case is 26–27% higher than on 3 December, while the core count rose
  only 7.2%. Model-memory read latency is the likely cause, but it is unconfirmed.
- **The board build routed at 100 MHz** (Mason, `395aaba` on
  `windows/kv260-build-evidence`). Setup is +0.317 ns and hold is +0.010 ns,
  on older RTL (`ed09653`).

## Next steps

1. Route the full PS/DMA board design with the new RTL. Start at the 100 MHz
   default, then try a faster PL clock. Synthesis WNS at 5 ns is only
   +0.016 ns, so expect routing to need margin.
2. The near-critical paths are tensor `command` → activation-bank enables
   (+0.016 ns), `model_ram` → arbiter (+0.151 ns) and attention → `qkv_storage`
   (+0.194 ns).
3. Find where the extra loaded-platform cycles come from: bisect between
   `kv260_followup_2026_12_03` and `a5ae73c`, or count model-memory request
   latency directly.

After each local test run, restore `rtl/build` (`git restore -- rtl/build`).
