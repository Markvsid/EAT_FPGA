# Integrated wrapper synthesis, 8 December 2026 (Windows)

First completed out-of-context synthesis of `eat_platform_wrapper` on
`xck26-sfvc784-2LV-c` at a requested 5 ns (200 MHz). This is the first return
milestone in section 7 of
[the Windows next-steps handoff](../../docs/handoffs/KV260_WINDOWS_NEXT_STEPS_2026-12-03.md):
a completed checkpoint with resource and timing reports. It is a **bounded
failure**: the design does not fit (LUT as Logic 102.57%) and misses 5 ns by
4.561 ns. Implementation (place and route) was not attempted, as the handoff
requires plausible fit first.

## Run

| Item | Value |
| --- | --- |
| Run folder (local, ignored) | `rtl/build/vivado_wrapper/20261209T041924405601Z_synth` |
| Command | `synth_vivado_wrapper.py --vivado <2025.2.1 vivado.bat>` (default directive, 60-minute timeout, 6 GiB physical-memory stop, 1 s sampling) |
| Source | `a0583f0` on `ian/rmsnorm-collect-pipeline`, clean tree, `sources_unchanged: true` |
| Vivado | v2025.2.1, SW Build 6403652 |
| Duration | 15 min 31 s in total; `synth_design` 14 min 31 s (Technology Mapping finished at 12 min 29 s) |
| Vivado logged peak | 4,902 MB |
| Available physical memory | 21,127 MiB at start, **minimum 6,869 MiB** at 11 min 29 s (during Technology Mapping), 725 MiB above the stop |
| Outputs | `synthesized.dcp`, all four reports, effective XDC, provenance and `memory.jsonl` all present (`EAT_WRAPPER_SYNTHESIS_COMMAND_COMPLETE`) |

Available memory fell by about 14.3 GiB while Vivado's logged peak was 4.9 GB.
The difference was not attributed. Assume an integrated run needs about 15 GiB
of free memory, and close other applications first.

Archived here, with the machine name and workspace prefix removed and line
endings normalized: `wrapper_synthesized_timing.rpt`,
`wrapper_synthesized_utilization.rpt` (hierarchical),
`wrapper_device_utilization.rpt`, `wrapper_synthesized_ram.rpt` and
`wrapper_core_clock_effective.xdc`. The checkpoint stays local.

## Resources (synthesis estimate)

| Resource | Used | Available | Utilization |
| --- | ---: | ---: | ---: |
| LUT as Logic | 120,131 | 117,120 | **102.57%** |
| LUT as Memory | 10,416 | 57,600 | 18.08% |
| CLB Registers | 78,890 | 234,240 | 33.68% |
| CARRY8 | 6,093 | 14,640 | 41.62% |
| Block RAM tiles | 89 (65 RAMB36 + 48 RAMB18) | 144 | 61.81% |
| URAM | 60 | 64 | 93.75% |
| DSP | 97 | 1,248 | 7.77% |

Largest logic consumers (total LUTs / FFs):

| Instance | LUTs | FFs | Notes |
| --- | ---: | ---: | --- |
| `encoder/unit_m` (`eat_mean_pool`) | 41,471 | 25,134 | Includes a 7,241-LUT divider. Biggest lever for fit. |
| `loader` (`eat_constant_loader`) | 20,172 | 15,759 | |
| `encoder` (own logic) | 17,516 | 15,185 | |
| `encoder/unit_a` (attention) | 11,214 | 3,802 | 41 DSP |
| `encoder/unit_t` (tensor engine) | 11,094 | 8,313 | |
| `encoder/unit_c` (token compactor) | 5,321 | 1,338 | |
| `encoder/unit_n` (RMSNorm) | 4,633 | 1,428 | 28 DSP |

The partner's isolated planning total of 30,771 LUTs did not cover these
integrated blocks.

## Timing (setup at 5 ns)

WNS −4.561 ns, TNS −9,172.942 ns, 2,999 failing endpoints of 282,379. Hold
WNS is +0.027 ns. Every failing endpoint, grouped by destination and source block:

| Worst slack | Paths | Destination ← source |
| ---: | ---: | --- |
| −4.561 ns | 493 | `model_ram` ← `model_arbiter`: arbiter request register, then model memory accept decode and profile-count update, ending at `counts` CE (33 levels) |
| −3.735 ns | 609 | `encoder/unit_t` ← `encoder/unit_t` (tensor engine internal) |
| −3.394 ns | ~20 | `encoder` status/`raw_word`/`phase` ← `encoder/profile_data_reg` |
| −3.391 ns | 7 | `encoder/unit_t` ← `encoder/sequencer` |
| −3.181 ns | 1,459 | `loader` ← `loader` (constant loader internal) |
| −1.451 ns | 64 | `encoder/unit_t` ← `encoder/raw_storage` |
| −1.006 ns | ~23 | `encoder` attention response ← `encoder/qkv_storage` |
| −0.678 to −0.093 ns | ~320 | activation banks, raw storage, attention results ← `encoder/sequencer` |

No vector-engine (RMSNorm, position, PWL) or mean-pool path fails.

## Focused diagnostics on the same branch (OOC, 5 ns, Vivado 2025.2.1)

| Block | Partner-reported WNS | Current WNS | Run |
| --- | ---: | ---: | --- |
| `eat_rmsnorm` | −10.881 ns | **+1.079 ns** | `20261209T041643820897Z` (`a0583f0`) |
| `eat_position_add` | −4.202 ns | **+1.480 ns** | `20261209T033846996321Z` (`3bb6e24`) |
| `eat_pwl_silu` | −3.956 ns | **+1.509 ns** | `20261209T033746126704Z` (`3bb6e24`) |
| `eat_model_memory` | −4.612 ns | −0.394 ns | `20261209T041757018660Z` (`a0583f0`) |

The vector engine has not changed since `3bb6e24` apart from the RMSNorm-only
phases, which the generics guard. The remaining standalone model memory path is
`counts` through the profile-count total check into the `counts` enable.

## Verification status of the synthesized source

- Local Windows GHDL 6.0.0 (mcode): `check_vhdl.py`; `test_vectors.py`
  30/30 exact; `test_model_memory.py`; loader suite. All 14 `test_rtl.py`
  suites passed on `583a2ab`.
- Hosted CI (`VHDL checks`) for the core and system full-inference
  regressions on `a0583f0` was pending when this was written. Treat this
  synthesis as provisional until it passes.
- Vector cycle counts grew (about 2.3 per RMSNorm value and 5.8 per PWL value
  in `test_vectors.py`, plus a few cycles per RMSNorm row). Resident-memory
  accesses take one more cycle. Earlier cycle results are not rewritten.

## Next steps

1. **Fit:** cut LUTs by at least 3k, with margin for placement. `eat_mean_pool`
   (41k LUTs, 25k FFs) is the first candidate. Check how its accumulators and
   divider are implemented before choosing a change.
2. **Timing:** register the request between `model_arbiter` and
   `model_ram`'s accept decode, and move the profile-count total check off the
   `counts` enable. Then address the tensor engine, constant loader and
   `profile_data` paths.
3. Re-run integrated synthesis with about 15 GiB free, then route only once
   the checkpoint shows plausible fit.
