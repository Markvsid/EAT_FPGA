# Integrated wrapper synthesis meets the requested 5 ns, 11 December 2026 UTC (Windows)

This is the seventh completed out-of-context synthesis of `eat_platform_wrapper`
on `xck26-sfvc784-2LV-c`, at a requested 5 ns (200 MHz). It is the **first with
no failing setup endpoints**: worst setup slack is **+0.016 ns**, total negative
slack is 0, and worst hold slack is +0.025 ns.

It follows
[the staged activation/QKV run](../kv260_wrapper_synthesis_2026_12_11_qkv/README.md)
and adds one change, `b5c6743`. In that run, `t_read_legal` multiplied
`matrix_cmd.rows*matrix_cmd.reduction` combinationally, from the sequencer, on
the way to the activation-bank read enables and addresses. That product is now
registered every cycle. The tensor engine's first read comes at least three
cycles after it accepts a command, so the one-cycle lag is never observed and
no cycles are added.

**This is a synthesis estimate, not routed timing or an achieved clock.** The
margin is thin. Placement and routing of the complete PS/DMA design at 5 ns
have not been run. The only routed board build so far
(`395aaba` on `windows/kv260-build-evidence`) requested 100 MHz on older RTL.

## Run

| Item | Value |
| --- | --- |
| Command | `synth_vivado_wrapper.py --vivado <2025.2.1 vivado.bat>`: default directive, 60-minute timeout, 6 GiB stop, 1 s sampling |
| Source | `b5c6743` on `ian/tensor-cmd-check`. `sources_unchanged: true`, and all 56 recorded source hashes match. |
| Vivado | v2025.2.1 |
| Duration | 6 min 19 s |
| Vivado logged peak | 4,307 MB |
| Available physical memory | 23,052 MiB at start, minimum 13,350 MiB |
| Errors / critical warnings | 0 / 0 |

## Timing progression on 11 December (all at a requested 5 ns)

| Revision | Change | WNS (ns) | TNS (ns) | Failing |
| --- | --- | ---: | ---: | ---: |
| `bda8b00` (9 Dec) | baseline | −3.268 | −818.592 | 1,220 |
| `cccb872` | staged model-memory count writes | −2.842 | −338.360 | 205 |
| `3a1556d` | tensor command checks, activation shift stage | −0.778 | −98.940 | 367 |
| `5080881` | activation saturation stage, two QKV read stages | −0.413 | −14.308 | 168 |
| **`b5c6743`** | **registered tensor read limit** | **+0.016** | **0** | **0** |

The near-critical paths, with slack under 0.2 ns (`wrapper_near_critical_paths.tsv`), are 26 endpoints:

| Worst | Paths | Destination ← source |
| ---: | ---: | --- |
| +0.016 | 16 | `activation_banks[0]`, `activation_banks[2]` enable ← tensor engine `command` |
| +0.151 | 2 | `model_arbiter` ← `model_ram` |
| +0.194 | 8 | `qkv_storage` ← attention engine |

## Resources (synthesis estimate)

| Resource | Used | Available | Utilization |
| --- | ---: | ---: | ---: |
| LUT as Logic | 54,625 | 117,120 | 46.64% |
| LUT as Memory | 10,896 | 57,600 | 18.92% |
| CLB Registers | 46,241 | 234,240 | 19.74% |
| CARRY8 | 2,975 | 14,640 | 20.32% |
| RAMB36 equivalents | 89 | 144 | 61.81% |
| URAM | 60 | 64 | 93.75% |
| DSP | 93 | 1,248 | 7.45% |

## Functional checks at `b5c6743` (local GHDL 6.0.0)

| Check | Result |
| --- | --- |
| `check_vhdl.py` | 51 entities and 5 packages analyze/elaborate |
| `test_rtl.py` (14 fast suites) | all pass |
| `test_core.py --case har_quality_seed17` | 6/6 exact logits, 13,537,710 cycles |
| `test_system.py --case speech_energy_saver_seed17 --bank 1 --input-pattern checkerboard` | 35/35 exact logits, 320 saturations, 12,499,215 kernel cycles |
| `test_system.py --case har_energy_saver_seed17 --bank 2` | 6/6 exact logits, 12,238,536 kernel cycles |

These cycle counts are identical to `5080881`, and the MAC and saturation counts are unchanged.
Across all of 11 December's changes, core Quality rose from 13,439,392 to 13,537,710
cycles (+0.73%), and loaded Energy-Saver from 12,198,568 to 12,238,536 (+0.33%).

Files: `wrapper_synthesized_timing.rpt`, `wrapper_synthesized_utilization.rpt`,
`wrapper_device_utilization.rpt`, `wrapper_synthesized_ram.rpt`,
`wrapper_core_clock_effective.xdc` and `wrapper_near_critical_paths.tsv`. The TSV
comes from `get_timing_paths -setup -max_paths 5000 -nworst 1 -slack_lesser_than 0.2
-unique_pins`. The host name and workspace prefix are removed, and line endings
are normalized.
