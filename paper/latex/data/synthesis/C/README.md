# Integrated wrapper synthesis after three timing fixes, 9 December 2026 UTC (Windows)

This is the third completed out-of-context synthesis of `eat_platform_wrapper`
on `xck26-sfvc784-2LV-c` at a requested 5 ns. It follows
[the first fitting run](../kv260_wrapper_synthesis_2026_12_09/README.md) on
`f50fc47`. Three fixes landed since then: tensor engine output-scaling stages,
registered model-memory region tables and a shared streaming profile checker.
Setup timing still fails, but WNS improved from −4.447 ns to **−3.268 ns**, and
LUT as Logic fell from 57.19% to **46.76%**.

## Run

| Item | Value |
| --- | --- |
| Run folder (local, ignored) | `rtl/build/vivado_wrapper/20261209T154542623646Z_synth` |
| Command | `synth_vivado_wrapper.py --vivado <2025.2.1 vivado.bat>`: default directive, 60-minute timeout, 6 GiB stop, 1 s sampling |
| Source | `bda8b00` on `ian/rmsnorm-collect-pipeline`, clean tree, `sources_unchanged: true`. The RTL is identical at `a5ae73c` (all recorded source and flow hashes match). |
| Vivado | v2025.2.1 |
| Duration | 5 min 49 s in total; `synth_design` took 4 min 54 s |
| Vivado logged peak | 4,251 MB (3,769 MB during `synth_design`) |
| Available physical memory | 23,338 MiB at start, minimum 14,010 MiB |
| Errors / critical warnings | 0 / 0 |

Archived here, with the machine name and workspace prefix removed and line
endings normalized: `wrapper_synthesized_timing.rpt`,
`wrapper_synthesized_utilization.rpt` (hierarchical),
`wrapper_device_utilization.rpt`, `wrapper_synthesized_ram.rpt`,
`wrapper_core_clock_effective.xdc` and `wrapper_failing_paths.tsv`. The last
file lists the slack, start pin and end pin of every failing setup endpoint.
It comes from `get_timing_paths -setup -max_paths 5000 -nworst 1
-slack_lesser_than 0 -unique_pins` on the synthesized checkpoint.

## Resources (synthesis estimate)

| Resource | Previous (`f50fc47`) | This run (`bda8b00`) | Available | Utilization |
| --- | ---: | ---: | ---: | ---: |
| LUT as Logic | 66,979 | **54,760** | 117,120 | **46.76%** |
| LUT as Memory | 10,896 | 10,896 | 57,600 | 18.92% |
| CLB Registers | 44,194 | 45,419 | 234,240 | 19.39% |
| CARRY8 | 4,439 | 3,028 | 14,640 | 20.68% |
| Block RAM tiles | 89 | 89 | 144 | 61.81% |
| URAM | 60 | 60 | 64 | 93.75% |
| DSP | 95 | 93 | 1,248 | 7.45% |

| Instance | Previous LUTs / FFs | Now LUTs / FFs | Change |
| --- | ---: | ---: | --- |
| `encoder` own logic | 17,234 / 15,195 | 2,351 / 15,241 | `valid_profile` over all 164 words in one cycle replaced by `encoder/checker` (1,129 / 361) |
| `model_ram` | 750 / 1,112 | 3,717 / 1,748 | Registered per-region base and limit tables |
| `model_arbiter` | 1,647 / 170 | 234 / 170 | Request decode no longer merged into the arbiter's logic |
| `encoder/unit_t` (tensor) | 11,127 / 8,310 | 11,155 / 8,523 | Output-scaling pipeline registers |
| `encoder/sequencer` | 2,531 / 70 | 3,045 / 76 | Not changed in source; synthesis result only |
| `loader` | 5,528 / 5,809 | 5,466 / 5,809 | Its profile check now sits in `loader/checker` (1,248 / 500) |

## Timing (setup at 5 ns)

WNS −3.268 ns, TNS −818.592 ns, 1,220 failing endpoints of 210,243. Hold
WNS is +0.027 ns, with no failures. Every failing endpoint, grouped by
destination and source block:

| Worst slack | Paths | Destination ← source | Previous run |
| ---: | ---: | --- | --- |
| −3.268 ns | 6 | `encoder/unit_t` ← `encoder/sequencer` | −3.389 ns (7) |
| −1.770 ns | 65 | `encoder/unit_t` ← `encoder/attention_results` | likely the same group as `activation_banks[2]` → `unit_t`, −1.741 ns (64) |
| −1.398 ns | 767 | `model_ram` internal: `r_req.address` → `counts` CE (486, −1.398); `counts` → `region_limits` D/R (279, −1.046); `counts_settled`, `a_error` (2, −0.563) | new as a group |
| −0.811 ns | 22 | encoder attention response (`a_rsp`, `qkv_sat`) ← `qkv_storage` | −0.762 ns (22) |
| −0.155 to −0.117 ns | 360 | activation banks, attention results, raw storage ← `encoder/sequencer` | −0.345 to −0.022 ns (288) |

Resolved since the previous run:

- `model_ram` ← `model_arbiter` (−4.447 ns, 494 paths). The request is now
  registered on entry (`97a26e0`), and the decode uses registered region
  tables (`f469c52`).
- Tensor engine internal paths (−3.735 ns, 609) were fixed by `2d8c58d`.
- Encoder `status_o`/`phase`/`raw_word` ← `profile_data` (−3.392 ns, 19)
  was fixed by `bda8b00`.

No path into the constant loader, vector engines or mean pool fails.

## Verification of the synthesized source

All on local Windows GHDL 6.0.0 (mcode) with the combined three-fix RTL:

- `check_vhdl.py`: 51 entities, 5 packages, no stubs.
- All 14 fast `test_rtl.py` suites.
- `test_core.py --case har_quality_seed17`: 6/6 exact logits, 17,974,016 MAC
  products and 0 saturations, as expected. **13,439,392 cycles**, against
  12,965,145 on `f50fc47` (+3.66%). This is expected from the added pipeline
  phases. The run was not broken down per change.
- `test_system.py --case har_energy_saver_seed17 --bank 2`: passed.
- A scratch bench fed the loader every single-word mutation of the four
  exported profiles (about 1,700 loads per case). Its accept/reject matched
  `eat_image_pkg.valid_profile` every time.

Loaded-platform kernel cycle counts for the 3 December comparison
(`kv260_followup_2026_12_03`) have not been re-measured on this source yet.

## Next steps

1. `model_ram` internal: move the count-write capacity check and `counts`
   update off the accept cycle, and replace the 9-deep prefix-sum chain with
   registered prefix sums. A draft passes the model-memory benches but is not
   yet fully tested.
2. Sequencer → tensor engine (`cmd_i` dimension multiplies in IDLE), then
   `attention_results` → tensor engine.
3. Re-measure loaded-platform kernel cycles, then re-synthesize.
