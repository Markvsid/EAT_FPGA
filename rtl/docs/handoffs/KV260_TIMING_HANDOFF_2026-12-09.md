# KV260 timing handoff, 9 December 2026 (Windows)

Where `ian/rmsnorm-collect-pipeline` stands, and what to pick up next.

## Verified on this branch (head `97a26e0`)

- **The integrated wrapper fits.** `f50fc47` synthesized at 57.19% LUT as
  Logic (102.57% on 8 December). See
  [kv260_wrapper_synthesis_2026_12_09](../../validation/kv260_wrapper_synthesis_2026_12_09/README.md).
- **Setup timing still fails at 5 ns.** WNS is −4.447 ns, with 1,503 failing
  endpoints (grouped in that README). Hold passes.
- Standalone 5 ns synthesis results (OOC, Vivado 2025.2.1):

  | Block | WNS |
  | --- | ---: |
  | RMSNorm | +1.079 ns |
  | PWL | +1.341 ns |
  | position | +1.480 ns |
  | constant loader | +1.354 ns |
  | mean pool | +1.839 ns |
  | model memory (`97a26e0`) | −0.410 ns |

- Local Windows GHDL 6.0.0 results:
  - `f50fc47`: `check_vhdl`; vector cases 30/30; loader and model_memory
    suites; full HAR-quality encoder 6/6 exact logits.
  - `97a26e0`: model_memory and loader suites; loaded-platform
    `har_energy_saver_seed17` bank 2 passed.
- Hosted CI: the `716d29d` run failed through job timeouts, not logit
  mismatches. `8fcc9ad` fixed the simulation slowdown behind them. The later
  runs had not finished when work paused.
- Not yet done:
  - `97a26e0` has not been through the wrapper synthesis.
  - The model_memory change adds one cycle per model-memory access; the cycle
    counts recorded against it are not yet updated.

## Unverified work, saved on `wip/kv260-timing-drafts`

The branch is one commit on top of `97a26e0`. It compiles, and `check_vhdl`
passes (51 entities). It was stopped during the fast suites, so **treat it as
untested**.

1. **Tensor engine output scaling** (`eat_tensor_engine.vhd`): the selected
   accumulator is registered. The bias is added while the multiplier is
   requested, and the product goes through two registers, then rounding. New
   phases SCALE_MULTIPLY/WAIT/ROUND/WRITE. Target: the −3.735 ns
   `unit_t` internal paths.
2. **Model memory region tables** (`eat_model_memory.vhd`): per-region
   physical base and limit are registered from the counts, so the accept
   decode is a lookup plus one add. Target: the −0.410 ns address decode.
3. **Shared profile checker** (new `rtl/memory/eat_profile_checker.vhd`): the
   loader's streaming `valid_profile` check moves into an entity. The encoder
   uses it instead of evaluating `valid_profile` over all 164 words in one
   cycle, and gains one wait phase. Target: the −3.39 ns `profile_data` →
   status/phase/raw_word paths.
   - Includes `profile_counts_t` in `eat_types_pkg`, the inventory entry, the
     `sources.f` order and a regenerated `IMPLEMENTATION_STATUS.md`.
   - `RTL_OUTLINE.md` is not updated yet.
4. `tb_profile_equivalence.vhd`: the scratch bench that mutates each profile
   word and compares the loader with `valid_profile`. To run it, analyze it
   after `sources.f` with generics G_MODE, G_WORKLOAD and
   G_PATH=`rtl/build/resident_images/<case>/`.

To continue, run these on the WIP branch:

- `check_vhdl.py`
- `test_rtl.py` (all fast suites)
- the equivalence bench on the four cases
- `test_core.py --case har_quality_seed17`
- one `test_system.py` case

Then:

1. Restore `rtl/build` (`git restore -- rtl/build`).
2. Commit each fix separately on the PR branch.
3. Re-run the integrated wrapper synthesis. It needs about 15 GiB free, so
   close other apps first.

Remaining timing work after that: sequencer → tensor engine (−3.389 ns,
`cmd_i` dimension multiplies in IDLE), activation bank → tensor engine
(−1.741 ns), and the smaller storage paths.
