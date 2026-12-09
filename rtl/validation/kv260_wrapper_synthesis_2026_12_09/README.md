# Integrated wrapper synthesis that fits, 9 December 2026 UTC (Windows)

This is the second completed out-of-context synthesis of `eat_platform_wrapper`
on `xck26-sfvc784-2LV-c` at a requested 5 ns. It is the first one that **fits**
(LUT as Logic 57.19%, against 102.57% in
[the first attempt](../kv260_wrapper_synthesis_2026_12_08/README.md)). Setup
timing still fails: WNS is −4.447 ns, with 1,503 failing endpoints.

## Run

| Item | Value |
| --- | --- |
| Run folder (local, ignored) | `rtl/build/vivado_wrapper/20261209T053649156856Z_synth` |
| Command | `synth_vivado_wrapper.py --vivado <2025.2.1 vivado.bat>`: default directive, 60-minute timeout, 6 GiB stop, 1 s sampling |
| Source | `f50fc47` on `ian/rmsnorm-collect-pipeline`, clean tree, `sources_unchanged: true` |
| Vivado | v2025.2.1, SW Build 6403652 |
| Duration | 5 min 56 s in total. `synth_design` took 5 min 08 s, and Technology Mapping finished at 4 min 12 s. |
| Vivado logged peak | 3,816 MB |
| Available physical memory | 20,575 MiB at start, minimum 11,131 MiB |

Archived here, with the machine name and workspace prefix removed and line
endings normalized: `wrapper_synthesized_timing.rpt`,
`wrapper_synthesized_utilization.rpt` (hierarchical),
`wrapper_device_utilization.rpt`, `wrapper_synthesized_ram.rpt` and
`wrapper_core_clock_effective.xdc`.

## Resources (synthesis estimate)

| Resource | 8 Dec (`a0583f0`) | This run (`f50fc47`) | Available | Utilization |
| --- | ---: | ---: | ---: | ---: |
| LUT as Logic | 120,131 | **66,979** | 117,120 | **57.19%** |
| LUT as Memory | 10,416 | 10,896 | 57,600 | 18.92% |
| CLB Registers | 78,890 | 44,194 | 234,240 | 18.87% |
| CARRY8 | 6,093 | 4,439 | 14,640 | 30.32% |
| Block RAM tiles | 89 | 89 | 144 | 61.81% |
| URAM | 60 | 60 | 64 | 93.75% |
| DSP | 97 | 95 | 1,248 | 7.61% |

Two changes made the difference:

| Instance | 8 Dec LUTs / FFs | Now LUTs / FFs | Change |
| --- | ---: | ---: | --- |
| `encoder/unit_m` (`eat_mean_pool`) | 41,471 / 25,134 | 3,566 / 393 | Sums moved to per-lane distributed RAM (`f41b746`) |
| `loader` (`eat_constant_loader`) | 20,172 / 15,759 | 5,528 / 5,809 | Profile checked while it streams in (`35b85fa`, `20dda00`, `f50fc47`) |

The largest blocks now are the encoder's own logic (17,234 LUTs / 15,195 FFs),
attention (11,208 / 3,803, 41 DSP), the tensor engine (11,127 / 8,310) and the
token compactor (5,318 / 1,337).

## Timing (setup at 5 ns)

WNS −4.447 ns, TNS −4,469.736 ns, 1,503 failing endpoints of 208,614. Hold
WNS is +0.027 ns. Every failing endpoint, grouped by destination and source block:

| Worst slack | Paths | Destination ← source |
| ---: | ---: | --- |
| −4.447 ns | 494 | `model_ram` ← `model_arbiter`: arbiter request, then model memory accept decode and profile-count update, ending at the `counts` CE |
| −3.735 ns | 609 | `encoder/unit_t` ← `encoder/unit_t` (tensor engine internal) |
| −3.392 ns | 19 | encoder `status_o`, `phase`, `raw_word` ← `encoder/profile_data` |
| −3.389 ns | 7 | `encoder/unit_t` ← `encoder/sequencer` |
| −1.741 ns | 64 | `encoder/unit_t` ← `activation_banks[2]` |
| −0.762 ns | 22 | encoder attention response ← `qkv_storage` |
| −0.345 to −0.022 ns | 288 | activation banks, attention results, raw storage ← `encoder/sequencer` |

No path into the constant loader, vector engines or mean pool fails.

## Focused diagnostics on the same sources (OOC, 5 ns, Vivado 2025.2.1)

| Block | Partner-reported WNS | Current WNS | Run |
| --- | ---: | ---: | --- |
| `eat_rmsnorm` | −10.881 ns | +1.079 ns | `20261209T052650382215Z` |
| `eat_pwl_silu` | −3.956 ns | +1.341 ns | `20261209T052802886215Z` |
| `eat_position_add` | −4.202 ns | +1.480 ns | `20261209T033846996321Z` (`3bb6e24`; later vector-engine commits change RMSNorm/PWL phases and clock enables, so this was not rerun) |
| `eat_constant_loader` | not reported | +1.354 ns | `20261209T052902497275Z` |
| `eat_mean_pool` | not reported | +1.839 ns | `20261209T045442449955Z` (`f41b746`) |
| `eat_model_memory` | −4.612 ns | −0.394 ns | `20261209T041757018660Z` (`a0583f0`) |

## Verification of the synthesized source

- Local Windows GHDL 6.0.0 (mcode): `check_vhdl.py`; `test_vectors.py`
  30/30 exact; loader and `model_memory` suites; all 14 `test_rtl.py` suites
  on `583a2ab`.
- Full HAR-quality encoder (`test_core.py --case har_quality_seed17`):
  6/6 exact logits, 17,974,016 MAC products and 0 saturations, as expected.
  12,965,145 cycles (12,535,588 at the December 3 baseline, +3.4% from the
  added pipeline stages).
- A scratch bench loaded 6,913 single-word mutations of the four exported
  profiles into the loader. Its accept/reject matched
  `eat_image_pkg.valid_profile` every time.
- Hosted CI on `f50fc47` was queued when this was written. The earlier
  `716d29d` run failed through job timeouts, not logit mismatches, after its
  vector pipelines multiplied every cycle in simulation. `8fcc9ad` fixes that.

## Next steps

1. Register the request between `model_arbiter` and the model memory accept
   decode, and move the profile-count total check off the `counts` enable.
2. Tensor engine internal paths, `profile_data` → status/control, and
   sequencer → tensor engine.
3. Re-synthesize. Then, with plausible fit established, route this kind of
   checkpoint with `route_vivado_block.py`.
