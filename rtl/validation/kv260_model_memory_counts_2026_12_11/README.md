# Model-memory count writes staged over three cycles, 11 December 2026 (Windows)

The 9 December wrapper synthesis
([bda8b00](../kv260_wrapper_synthesis_2026_12_09_bda8b00/README.md)) left 767
failing endpoints inside `model_ram` (worst −1.398 ns). They split into two
groups: `r_req.address` → `counts` clock enable, and `counts` → `region_limits`.
This change takes the count-write capacity check and the 9-deep prefix-sum
chain off the accept cycle (`rtl/memory/eat_model_memory.vhd`):

| Cycle | Work |
| --- | --- |
| N | Accept: decode only. A count write (profile words 16–24) or a clear (word 0) is held as pending. |
| N+1 | Capacity check, `counts`/`totals` update and response error. The request moves to the access stage. |
| N+2 | Registered prefix sums move by that one count's change. |
| N+3 | Region bases and limits registered from the prefix sums. Acceptance resumes. |

Each count write takes about 4 cycles instead of 2. This happens only while
the profile loads.

## Standalone 5 ns synthesis of `eat_model_memory`

Both runs used `synth_vivado_wrapper.py --diagnostic-top eat_model_memory`
(OOC, default directive, Vivado 2025.2.1, `xck26-sfvc784-2LV-c`, requested 5 ns).
Each run had a clean tree with `sources_unchanged: true`. The only difference
between them is this file.

| | Before (`main` `aa10b89`) | After (this change) |
| --- | ---: | ---: |
| Worst setup slack | −1.059 ns | **+0.177 ns** |
| Total negative slack | −326.622 ns | **0** |
| Failing setup endpoints | 766 | **0** |
| Worst hold slack | +0.106 ns | +0.106 ns |
| Worst path | `counts` → `region_limits` D | `p_bank` → `counts` CE |
| LUT as Logic | 3,874 | 3,633 |
| CLB registers | 1,787 | 2,393 |
| CARRY8 | 350 | 299 |
| URAM / RAMB36 / DSP | 60 / 48 / 0 | 60 / 48 / 0 |
| Errors / critical warnings | 0 / 0 | 0 / 0 |
| Wall time | 1 min 35 s | 1 min 49 s |

The 766 failing endpoints before the change are nearly the same set as the 767
`model_ram` endpoints in the integrated run. This is the block on its own, not
the integrated wrapper, so it does not show the wrapper's WNS. The next
wrapper synthesis is needed for that.

The "before" run's minimum sampled free memory was 6,617 MiB, near the
6 GiB stop, because GHDL simulations were running at the same time. It
finished normally.

Files: `{base,fix}_synthesized_timing.rpt`, `_synthesized_utilization.rpt`
(hierarchical), `_device_utilization.rpt`, `_synthesized_ram.rpt` and
`_core_clock_effective.xdc`. The host name and workspace prefix are removed,
and line endings are normalized.

## Functional checks with this change

| Check | Result |
| --- | --- |
| `check_vhdl.py` | 51 entities and 5 packages analyze/elaborate |
| `test_model_memory.py` | bank isolation at small and production depth, and all four resident images |
| `test_rtl.py` (14 fast suites) | all pass |
| `test_core.py --case har_quality_seed17` | 6/6 exact logits, **13,439,392** cycles (identical to before the change) |
| `test_system.py --case har_energy_saver_seed17 --bank 2` | 6/6 exact logits, **12,198,574** kernel cycles (unchanged RTL: 12,198,568 / 12,198,571; see [the 11 December cycle archive](../kv260_loaded_cycles_2026_12_11/README.md)) |

Loading takes a few cycles longer. Kernel cycles are within 6 of the unchanged
RTL, which is about the same as the 3-cycle variation between repeated inferences.
