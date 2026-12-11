# Integrated wrapper synthesis with staged model-memory count writes, 11 December 2026 UTC (Windows)

The fourth completed out-of-context synthesis of `eat_platform_wrapper` on
`xck26-sfvc784-2LV-c` at a requested 5 ns. It follows
[the 9 December run on `bda8b00`](../kv260_wrapper_synthesis_2026_12_09_bda8b00/README.md).
The only RTL difference is the staged model-memory count write
([standalone results](../kv260_model_memory_counts_2026_12_11/README.md)).
Setup still fails, but every `model_ram` path now passes. Failing endpoints fall
from 1,220 to **205**, TNS from −818.6 ns to **−338.4 ns**, and WNS from
−3.268 ns to **−2.842 ns**.

## Run

| Item | Value |
| --- | --- |
| Command | `synth_vivado_wrapper.py --vivado <2025.2.1 vivado.bat>`: default directive, 60-minute timeout, 6 GiB stop, 1 s sampling |
| Source | `cccb872` on `ian/model-memory-count-staging`, clean tree, `sources_unchanged: true` |
| Vivado | v2025.2.1 |
| Duration | 6 min 42 s |
| Vivado logged peak | 4,256 MB |
| Available physical memory | 22,963 MiB at start, minimum 13,167 MiB |
| Errors / critical warnings | 0 / 0 |

## Timing (synthesis estimate)

| | `bda8b00` | This run |
| --- | ---: | ---: |
| WNS | −3.268 ns | **−2.842 ns** |
| TNS | −818.592 ns | **−338.360 ns** |
| Failing setup endpoints | 1,220 | **205** |
| WHS | +0.027 ns | +0.022 ns |

Failing endpoints, grouped by block (`wrapper_failing_paths.tsv`):

| Worst | Paths | Destination ← source |
| ---: | ---: | --- |
| −2.842 | 6 | tensor engine (`unit_t`) ← sequencer |
| −2.649 | 121 | tensor engine ← `activation_banks[0]` |
| −0.811 | 1 | encoder `qkv_sat` ← `qkv_storage` |
| −0.785 | 21 | encoder attention response ← `qkv_storage` |
| −0.035 to −0.014 | 56 | `attention_results`, `raw_storage`, activation banks 2–3 ← sequencer |

The `model_ram` groups (767 paths, worst −1.398 ns) no longer fail. The
`activation_banks[0]` → tensor group is new in this form. On `bda8b00`, the
nearest group was `attention_results` → tensor engine (−1.770 ns, 65 paths).
Synthesis placement estimates can move these paths between runs, so treat the
group-level change as indicative.

## Resources (synthesis estimate)

| Resource | `bda8b00` | This run | Available | Utilization |
| --- | ---: | ---: | ---: | ---: |
| LUT as Logic | 54,760 | 54,677 | 117,120 | 46.68% |
| LUT as Memory | 10,896 | 10,896 | 57,600 | 18.92% |
| CLB Registers | 45,419 | 46,038 | 234,240 | 19.65% |
| CARRY8 | 3,028 | 2,977 | 14,640 | 20.33% |
| RAMB36 equivalents | 89 | 89 | 144 | 61.81% |
| URAM | 60 | 60 | 64 | 93.75% |
| DSP | 93 | 93 | 1,248 | 7.45% |

Files: `wrapper_synthesized_timing.rpt`, `wrapper_synthesized_utilization.rpt`
(hierarchical), `wrapper_device_utilization.rpt`, `wrapper_synthesized_ram.rpt`,
`wrapper_core_clock_effective.xdc` and `wrapper_failing_paths.tsv`. The TSV
comes from `get_timing_paths -setup -max_paths 5000 -nworst 1
-slack_lesser_than 0 -unique_pins` on the synthesized checkpoint. The host name
and workspace prefix are removed, and line endings are normalized.

This is not routed timing, and it is not an achieved clock.
