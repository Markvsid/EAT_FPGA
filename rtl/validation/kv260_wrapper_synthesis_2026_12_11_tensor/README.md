# Integrated wrapper synthesis with tensor-engine command checks and activation pipelining, 11 December 2026 UTC (Windows)

The fifth completed out-of-context synthesis of `eat_platform_wrapper` on
`xck26-sfvc784-2LV-c` at a requested 5 ns. It follows
[the model-memory run](../kv260_wrapper_synthesis_2026_12_11_model_memory/README.md)
and adds two tensor-engine changes (`3a1556d`):

- IDLE only registers the command. `CHECK_PRODUCTS` registers the two dimension
  products, and `CHECK_LIMITS` does the bounds checks. This adds two cycles
  per tensor command.
- An accepted activation word is registered, then shifted and saturated in the
  next cycle. This adds no cycles.

WNS improves from −2.842 ns to **−0.778 ns**, and TNS from −338.4 ns to
**−98.9 ns**. More endpoints fail (367, up from 205), but each by much less.
Setup timing still fails.

## Run

| Item | Value |
| --- | --- |
| Command | `synth_vivado_wrapper.py --vivado <2025.2.1 vivado.bat>`: default directive, 60-minute timeout, 6 GiB stop, 1 s sampling |
| Source | `3a1556d` on `ian/tensor-cmd-check`. `sources_unchanged: true`, and all 56 recorded source hashes match that commit. |
| Vivado | v2025.2.1 |
| Duration | 6 min 7 s |
| Vivado logged peak | 4,214 MB |
| Available physical memory | 22,853 MiB at start, minimum 13,224 MiB |
| Errors / critical warnings | 0 / 0 |

## Timing (synthesis estimate)

| | `bda8b00` (9 Dec) | + model memory (`cccb872`) | + tensor (`3a1556d`) |
| --- | ---: | ---: | ---: |
| WNS | −3.268 ns | −2.842 ns | **−0.778 ns** |
| TNS | −818.592 ns | −338.360 ns | **−98.940 ns** |
| Failing setup endpoints | 1,220 | 205 | 367 |
| WHS | +0.027 ns | +0.022 ns | +0.027 ns |

Failing endpoints, grouped by block (`wrapper_failing_paths.tsv`):

| Worst | Paths | Destination ← source |
| ---: | ---: | --- |
| −0.778 | 22 | encoder attention response / `qkv_sat` ← `qkv_storage` |
| −0.656 | 57 | tensor engine internal: `command.activation_shift` → `acts` (variable shift plus saturation in one cycle) |
| −0.404 | 56 | `activation_banks[0]` ← sequencer |
| −0.391 | 80 | `activation_banks[2]` ← sequencer |
| −0.129 to −0.110 | 152 | `raw_storage`, `activation_banks[3]`, `attention_results` ← sequencer |

Both tensor-engine target groups are gone: sequencer → tensor (−2.842 ns) and
`activation_banks[0]` → tensor (−2.649 ns). The tensor-internal group is what
remains of the activation path.

## Resources (synthesis estimate)

| Resource | + model memory | This run | Available | Utilization |
| --- | ---: | ---: | ---: | ---: |
| LUT as Logic | 54,677 | 54,618 | 117,120 | 46.63% |
| LUT as Memory | 10,896 | 10,896 | 57,600 | 18.92% |
| CLB Registers | 46,038 | 46,182 | 234,240 | 19.72% |
| CARRY8 | 2,977 | 2,978 | 14,640 | 20.34% |
| RAMB36 / URAM / DSP | 89 / 60 / 93 | 89 / 60 / 93 | 144 / 64 / 1,248 | 61.81% / 93.75% / 7.45% |

## Functional checks at `3a1556d` (local GHDL 6.0.0)

| Check | Result |
| --- | --- |
| `check_vhdl.py` | 51 entities and 5 packages analyze/elaborate |
| `test_rtl.py` (14 fast suites) | all pass |
| `test_core.py --case har_quality_seed17` | 6/6 exact logits, 13,439,433 cycles (+41 from two cycles per tensor command) |
| `test_system.py --case har_energy_saver_seed17 --bank 2` | 6/6 exact logits, 12,198,603 kernel cycles (+29) |
| `test_system.py --case speech_energy_saver_seed17 --bank 1 --input-pattern checkerboard` | 35/35 exact logits, 320 boundary saturations (unchanged), 12,459,279 kernel cycles (+12) |

MAC and saturation counts are unchanged in all three cases. The stress case exercises the moved saturation counter.

Files: `wrapper_synthesized_timing.rpt`, `wrapper_synthesized_utilization.rpt`,
`wrapper_device_utilization.rpt`, `wrapper_synthesized_ram.rpt`,
`wrapper_core_clock_effective.xdc` and `wrapper_failing_paths.tsv`. The host name
and workspace prefix are removed, and line endings are normalized. This is not
routed timing, and it is not an achieved clock.
