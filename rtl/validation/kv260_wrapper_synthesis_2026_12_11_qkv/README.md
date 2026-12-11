# Integrated wrapper synthesis with staged activation and QKV read paths, 11 December 2026 UTC (Windows)

The sixth completed out-of-context synthesis of `eat_platform_wrapper` on
`xck26-sfvc784-2LV-c` at a requested 5 ns. It follows
[the tensor-engine run](../kv260_wrapper_synthesis_2026_12_11_tensor/README.md)
and adds three commits:

| Commit | Change | Cycle cost |
| --- | --- | --- |
| `5f073b2` | Tensor activations are saturated one stage after the variable shift | none |
| `62fc869` | QKV read words are registered before the response shift | one cycle per QKV read |
| `5080881` | QKV read responses are saturated one stage after the shift | one cycle per QKV read |

WNS improves from −0.778 ns to **−0.413 ns**, TNS from −98.9 ns to
**−14.3 ns**, and failing endpoints from 367 to **168**. Setup timing still
fails at 5 ns.

## Run

| Item | Value |
| --- | --- |
| Command | `synth_vivado_wrapper.py --vivado <2025.2.1 vivado.bat>`: default directive, 60-minute timeout, 6 GiB stop, 1 s sampling |
| Source | `5080881` on `ian/tensor-cmd-check`. `sources_unchanged: true`, and all 56 recorded source hashes match. |
| Vivado | v2025.2.1 |
| Duration | 6 min 27 s |
| Vivado logged peak | 4,280 MB |
| Available physical memory | 22,740 MiB at start, minimum 12,896 MiB |
| Errors / critical warnings | 0 / 0 |

An intermediate run with only the first QKV stage (`62fc869`; folder
`20261211T225212606509Z_synth`, not archived) gave WNS −0.440 ns, TNS
−27.753 ns and 302 failing endpoints. Its worst group was the remaining
`qkv_read_shift` → `a_rsp` path, which `5080881` then split.

## Timing (synthesis estimate)

| | `bda8b00` | + model memory | + tensor | **This run** |
| --- | ---: | ---: | ---: | ---: |
| WNS | −3.268 ns | −2.842 ns | −0.778 ns | **−0.413 ns** |
| TNS | −818.592 ns | −338.360 ns | −98.940 ns | **−14.308 ns** |
| Failing setup endpoints | 1,220 | 205 | 367 | **168** |
| WHS | +0.027 ns | +0.022 ns | +0.027 ns | +0.023 ns |

Failing endpoints, grouped by block (`wrapper_failing_paths.tsv`):

| Worst | Paths | Destination ← source |
| ---: | ---: | --- |
| −0.413 | 40 | `activation_banks[0]` address/enable ← sequencer `ctx.workload` |
| −0.109 | 88 | `activation_banks[3]` port B address/enable ← sequencer `ctx.workload` |
| −0.092 | 40 | `activation_banks[2]` address/enable ← sequencer `ctx.workload` |

All remaining paths start at the sequencer's `ctx.workload`. The `qkv_storage`
and tensor-internal groups no longer fail. The sequencer-to-bank groups were
already in the previous run (worst −0.404 ns there, −0.413 ns here).
Synthesis estimates move between runs, so read group-level changes of about
0.1 ns or less as noise.

## Resources (synthesis estimate)

| Resource | + tensor | This run | Available | Utilization |
| --- | ---: | ---: | ---: | ---: |
| LUT as Logic | 54,618 | 55,104 | 117,120 | 47.05% |
| LUT as Memory | 10,896 | 10,896 | 57,600 | 18.92% |
| CLB Registers | 46,182 | 46,245 | 234,240 | 19.74% |
| CARRY8 | 2,978 | 2,975 | 14,640 | 20.32% |
| RAMB36 / URAM / DSP | 89 / 60 / 93 | 89 / 60 / 93 | 144 / 64 / 1,248 | 61.81% / 93.75% / 7.45% |

## Functional checks at `5080881` (local GHDL 6.0.0)

| Check | Result | Cycles vs `3a1556d` |
| --- | --- | ---: |
| `check_vhdl.py` | 51 entities and 5 packages analyze/elaborate | — |
| `test_rtl.py` (14 fast suites) | all pass | — |
| `test_core.py --case har_quality_seed17` | 6/6 exact logits | 13,537,710 (+98,277, +0.73%) |
| `test_system.py --case speech_energy_saver_seed17 --bank 1 --input-pattern checkerboard` | 35/35 exact logits, 320 saturations | 12,499,215 (+39,936, +0.32%) |
| `test_system.py --case har_energy_saver_seed17 --bank 2` | 6/6 exact logits | 12,238,536 (+39,933, +0.33%) |

MAC and saturation counts are unchanged in all three. The activation split
(`5f073b2`) was also tested on its own, and its cycle counts were identical
to `3a1556d`. The cycle increase comes from the two QKV stages.

Files: `wrapper_synthesized_timing.rpt`, `wrapper_synthesized_utilization.rpt`,
`wrapper_device_utilization.rpt`, `wrapper_synthesized_ram.rpt`,
`wrapper_core_clock_effective.xdc` and `wrapper_failing_paths.tsv`. The host name
and workspace prefix are removed, and line endings are normalized. This is not
routed timing, and it is not an achieved clock.
