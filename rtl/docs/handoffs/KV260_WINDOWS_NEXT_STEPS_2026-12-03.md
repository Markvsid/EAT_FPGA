# KV260 Windows and Vivado next steps

Prepared 3 December 2026 for the group member continuing physical implementation.
The next deliverable is a completed, auditable integrated synthesis checkpoint
with resource and timing reports. The immediate blockers are host memory demand
during Technology Mapping and the resident-memory/vector critical paths.

The [December 8 progress handoff](KV260_PROGRESS_HANDOFF_2026-12-08.txt) records
the latest local simulation and synthesis evidence and what remains open.
The takeover branch includes the RMSNorm pipeline, report-recovery script,
and `RuntimeOptimized` launcher changes. The [December 8 evidence archive](../../validation/kv260_followup_2026_12_08/README.md)
contains the vector regression results and RMSNorm synthesis reports.
Checkpoints and full run directories under `rtl/build/` remain local. The
checked-in combined encoder and connected baseline evidence is under
`rtl/validation/kv260_followup_2026_12_03/`.

The [controlling Word plan](../../../Report_Template/FPGA_Energy_Efficient_Transformer_Research_Plan_2-Month_Extended.docx),
especially Sections 14.7, 14.8 and 17, takes priority. Preserve the approved
[ABI2 integration contract](../INTEGRATION_CONTRACT_V2.md). Model retraining is
not a prerequisite for this handoff.

## 1. Start from the verified branch

The verified implementation baseline is **e66cc76** on
**mark/kv260-verification**, including the partner's **fa9bf43** RAM migration.
This handoff is a later documentation change on that branch. Review is tracked
in [draft PR #1](https://github.com/Markvsid/EAT_FPGA/pull/1); do not assume that
`main` contains these changes. Preserve any local edits before switching.

From the repository root in PowerShell:

```powershell
git status --short
git fetch origin
git switch --track origin/mark/kv260-verification
git pull --ff-only
git rev-parse HEAD
```

If the branch already exists locally, use `git switch mark/kv260-verification`
instead of the `--track` command. Create a work branch after updating:

```powershell
git switch -c windows/kv260-physical-followup
```

Do not apply the historical delivery patch or rerun the old `fix_*.py` rewrite
helpers on the migrated sources.

### What has passed

| Check | December 3 local result |
| --- | --- |
| Structural | 50 entities and five packages analyze/elaborate; no stubs |
| Functional | All 14 suites; five production RAM-bank configurations |
| GHDL synthesis front end | 13 primitives and eight integration tops, including the platform |
| Python | 46 tests and two platform-launch subtests |
| Complete inference | Three core cases / 47 exact logits; five loaded-platform inferences / 59 exact logits |

The [current evidence archive](../../validation/kv260_followup_2026_12_03/README.txt)
contains 24 passing reports, logs, source fingerprints, and the identity audit.
The loaded tests use the real loader, parameter store, arbiter, production-depth
resident RAM, encoder and serializer with simulated AXI masters. This establishes
selected connected behavior, not full-dataset or board correctness.

| Loaded case | Bank | Exact logits | Kernel cycles, excluding loading |
| --- | ---: | ---: | ---: |
| HAR Quality | 0 | 6 | 22,441,272 |
| HAR Balanced | 1 | 6 | 21,007,779 |
| HAR Energy-Saver, repeated | 2 | 6 each | 9,630,219; 9,630,218 |
| Speech Energy-Saver, checkerboard | 1 | 35 | 9,838,180 |

Core Quality/Energy/speech-checkerboard cycles are 12,535,588 / 5,269,240 /
5,371,915. MAC and saturation counts match, including 320 speech stress
saturations. Core benches use simulated parameter services and have a different
cycle boundary from the loaded platform. These cycle counts are not measured
milliseconds, achieved clock frequency or energy.

Check live PR status before merging. The full hosted RTL matrix passed for
`d5620e1` in [run 47218104313](https://github.com/Markvsid/EAT_FPGA/actions/runs/47218104313).
Later commits have separate checks; their completion is not implied by that run.

## 2. Recover the physical evidence and establish the machine

Obtain the original partner's ignored `rtl/build/` evidence archive separately.
Git transfers the summaries, not the detailed checkpoints and logs. In particular,
retain the final attention/compactor route folders, memory-diagnostic folders,
`kv260_core_budget.txt`, and failed wrapper folder
`vivado_wrapper/20261201T230817799491Z_synth`.

That wrapper attempt stopped after 50m 12s at the first physical-memory sample
below 6,144 MiB: 6,079 MiB, after 6,208 MiB. It reached Technology Mapping but
produced no final synthesis checkpoint or complete utilization/RAM/timing report.
Review its `vivado.log`, `console.log`, `memory.jsonl` and `provenance.json`
before choosing the next experiment.

Use **Vivado 2025.2**, **Python 3.12**, and part **xck26-sfvc784-2LV-c** for the
existing monitored flow. Record Windows version, installed RAM, available RAM,
Vivado installation, device support, Git commit and dirty state. Use a short
checkout path and record available disk space. Board presets are queried from
the installed definitions; do not copy an assumed revision from an old tutorial.

On a fresh Windows checkout, create a Windows environment; do not reuse a copied
Mac virtual environment. If a working Windows environment already exists, point
`$eatPython` at it instead of recreating it.

```powershell
py -3.12 -m venv .venv
$eatPython = (Resolve-Path '.\.venv\Scripts\python.exe').Path
$eatVivado = 'C:\REPLACE_WITH_INSTALL_ROOT\bin\vivado.bat'
& $eatPython --version
& $eatPython -E rtl/scripts/run_vivado.py --stage preflight --vivado $eatVivado
```

Replace the Vivado path. Require exit code zero and `EAT_KV260_PREFLIGHT_PASS`.
Preflight and focused synthesis use the standard library. Simulation and identity
audits also need the recorded Python dependencies. Install them when needed:

```powershell
& $eatPython -m pip install -r requirements.lock
& $eatPython -E rtl/scripts/audit_handoff_sources.py
```

Historical source-byte differences are explained by CRLF/LF: the encoder report
has 4 exact and 17 CRLF-only matches; the wrapper has 4 exact and 51 CRLF-only
matches. Temporary CRLF manifests reproduce all three partner image identities.
No weights or frozen exports were changed. New Git attributes stabilize source
line endings and preserve frozen manifest/evidence bytes. The route guard still
requires its original exact-byte fingerprints: this audit does not authorize
checkpoint reuse. Re-synthesize current sources when historical provenance does
not match. Transfer each model image with its own matching identity.

**Complete when:** the machine/preflight record exists and the original evidence
is available, or its absence is explicitly recorded before fresh diagnostics.

## 3. Run focused diagnostics and fix the evidenced paths

Run **one Vivado job at a time**. Keep the monitor's **6 GiB cutoff**, **one-second
sampling**, and **20-minute diagnostic / 60-minute wrapper timeout**. Inspect
`$LASTEXITCODE` and the output folder after each command; stop the sequence on a
failure. A larger machine is useful only if observed memory supports the run.

```powershell
& $eatPython -E synth_vivado_wrapper.py --vivado $eatVivado --diagnostic-top eat_model_memory
& $eatPython -E synth_vivado_wrapper.py --vivado $eatVivado --diagnostic-top eat_rmsnorm
& $eatPython -E synth_vivado_wrapper.py --vivado $eatVivado --diagnostic-top eat_position_add
& $eatPython -E synth_vivado_wrapper.py --vivado $eatVivado --diagnostic-top eat_pwl_silu
```

These commands create timestamped `rtl/build/vivado_memory_diagnostics/` folders
and request 5 ns OOC timing. The following are **partner-reported synthesis**
paths to investigate, not new routed results:

| Block | Reported WNS at 5 ns | Path to inspect |
| --- | ---: | --- |
| Resident store | -4.612 ns | Profile count through address/decode into URAM cascade enable |
| RMSNorm | -10.881 ns | Feature register to result LUTRAM input |
| Position | -4.202 ns | Feature register to result LUTRAM input |
| PWL | -3.956 ns | Input base to feature/phase control |

December 8 local RMSNorm synthesis of the pipeline candidate improved
WNS from -10.881 ns to -4.455 ns at 5 ns. The completed reports and checkpoint live
in `rtl/build/vivado_memory_diagnostics/20261208T214348841249Z_eat_rmsnorm`.
The new worst setup path is from `input_base_reg[5]` through the `COLLECT`
sum-of-squares chain to the status `busy` register enable. It has 16 CARRY8
segments and 9.329 ns estimated data delay. Use this path when choosing the next
RMSNorm change. All 30 vector cases passed for the candidate. The archived
full-encoder and loaded-platform results predate this pipeline.

Use fresh paths and memory reports to choose a scoped change. Pipelining decode,
registering address selection, or changing storage structure are hypotheses to
test against those reports. Preserve capacities, masks, old-data collision
semantics, reset validity, accepted-transfer ordering and held responses. If
latency changes, verify the connected request/response schedule and counters.

Partner isolated planning totals are 30,771 LUTs, 10,016 FFs, 148 DSPs,
89 RAMB36 equivalents and 60 URAMs. They exclude unmeasured integration logic
and cannot establish whole-design fit. The earlier attention/compactor isolated
routes passed 5 ns; their missing I/O delays and OOC scope exclude board signoff.

If memory geometry changes, repeat the corresponding production-depth diagnostic:

```powershell
& $eatPython -E synth_vivado_wrapper.py --vivado $eatVivado --diagnostic-top eat_encoder_lane_bank --bank-words 320
& $eatPython -E synth_vivado_wrapper.py --vivado $eatVivado --diagnostic-top eat_encoder_lane_bank --bank-words 1536
& $eatPython -E synth_vivado_wrapper.py --vivado $eatVivado --diagnostic-top eat_encoder_lane_bank --bank-words 512 --bank-wide
& $eatPython -E synth_vivado_wrapper.py --vivado $eatVivado --diagnostic-top eat_encoder_lane_bank --bank-words 1024 --bank-wide
```

**Complete when:** the chosen changes have current mapping/path evidence and pass
the regressions below. If the guard stops a run, retain it as a failed attempt.

## 4. Regress changes before another integrated attempt

Use a verified GHDL on PATH, or have the group run these in the supported
Mac/Linux environment and hosted CI. The repository's ignored Mac GHDL is not a
Windows installation. The commands below use the configured Python environment:

```powershell
ghdl --version
& $eatPython -m pytest -q
& $eatPython rtl/scripts/check_vhdl.py
& $eatPython rtl/scripts/test_rtl.py
& $eatPython rtl/scripts/test_core.py --case har_quality_seed17 --case har_energy_saver_seed17 --build-name win_core
& $eatPython rtl/scripts/test_core.py --case speech_energy_saver_seed17 --input-pattern checkerboard --build-name win_core_stress
& $eatPython rtl/scripts/test_system.py --case har_quality_seed17 --bank 0 --build-name win_quality
& $eatPython rtl/scripts/test_system.py --case har_balanced_seed17 --bank 1 --build-name win_balanced
& $eatPython rtl/scripts/test_system.py --case har_energy_saver_seed17 --bank 2 --repeat 2 --build-name win_repeat
& $eatPython rtl/scripts/test_system.py --case speech_energy_saver_seed17 --bank 1 --input-pattern checkerboard --build-name win_stress
```

Retain exact logits, MAC/saturation counts, protocol assertions and input/model
identities. Legitimate pipeline changes can change cycles; explain the change
instead of rewriting the old results. Retain separate per-layer/full-dataset
verification as remaining work. Do not change the golden model to make RTL pass.

**Complete when:** affected unit tests, the three core cases and all four loaded
configurations pass against the current source fingerprints. Run the broader
hosted inference matrix before merging; these local cases are selected coverage.

## 5. Obtain integrated synthesis, then route its checkpoint

Choose the next integrated experiment only after reviewing focused evidence and
the prior Technology Mapping failure. Record what changed or why the new host
has sufficient headroom. The guarded wrapper command is:

```powershell
& $eatPython -E synth_vivado_wrapper.py --vivado $eatVivado
```

For a one-variable comparison with the stopped default-strategy run, add
`--synthesis-directive RuntimeOptimized`. The launcher records the directive in
provenance and uses the same 5 ns period, 60-minute synthesis timeout, and 6 GiB
physical-memory guard. Compare the Technology Mapping progress and minimum
available memory with the prior run. Wrapper memory savings and timing under
this directive remain unmeasured.

Require `synthesized.dcp`, `synthesized_utilization.rpt`, `synthesized_ram.rpt`,
`synthesized_timing.rpt`, `device_utilization.rpt`, `core_clock_effective.xdc`
and complete provenance/memory logs. Inspect RAM/DSP mapping, capacity,
warnings and the critical paths. Neither a partial inference message nor a
zero exit code alone proves acceptable fit/timing. If stopped, preserve the
attempt and investigate; do not proceed to implementation.

Once a completed current-source wrapper checkpoint establishes plausible fit,
route that exact checkpoint with the guarded launcher:

```powershell
$eatSynthDir = 'C:\REPLACE_WITH_REPO\rtl\build\vivado_wrapper\REPLACE_TIMESTAMP_synth'
& $eatPython -E route_vivado_block.py --vivado $eatVivado --synthesis-dir $eatSynthDir --timeout-minutes 35
```

Select an actually completed folder, not simply the newest attempt. Require
`routed.dcp`, `timing.rpt`, `setup_paths.rpt`, `route_status.rpt`, `utilization.rpt`,
`drc.rpt`, `methodology.rpt`, checkpoint constraints and provenance. Review setup
and hold, unconstrained paths, routing completeness and DRC/methodology findings.
The existing route launcher accepts 5 ns checkpoints and selected tops only.

Use `run_vivado.py --stage preflight` for environment checks; its direct
`--stage synth/route` paths do not provide the shared physical-memory watchdog.
Use the monitored commands above for the expensive runs.

The plan starts near 200 MHz and allows a disclosed fallback around/below
150 MHz under its gate decision. The repository XDC is a 6.667 ns candidate;
the monitored flow explicitly requests 5 ns. A fallback needs a separately
reviewed, guarded flow and recorded constraints: changing only the XDC will not
override the launcher's 5 ns request. Preserve failures and do not add unsupported
timing exceptions. OOC timing still excludes final PS/DMA/board integration.

**Complete when:** current-source integrated mapping and routed setup/hold are
documented at the declared clock, with remaining violations/fallbacks explicit.

## 6. Board work after physical feasibility

Build the Zynq PS/DDR, AXI-Lite control, 128-bit MM2S/S2MM DMA, interrupt, common
clock/reset and address map around the peripheral. Retain block-design Tcl,
constraints, tool/board-file versions, bitstream/XSA and host software. The OOC
peripheral is not a complete board design or deployed driver.

Follow [host programming](../HOST_PROGRAMMING.md): read ABI `0x00020000` and
numeric version `2`, load PROFILE before payloads, verify/arm the matching model
identity, load 1,152 HAR input bytes, and compare all six signed integer logits.
Then verify repeat inference, reset/reload and framing recovery. Reset invalidates
residency even if RAM contents remain. DMA/cache handling, timeouts and completion
boundaries must be implemented for the chosen OS.

Later gates require both workloads, all modes/seeds and full test partitions;
separate dense/static and Cortex-A53 baselines; the five hardware ablation builds;
and repeat-window latency/power/energy measurements under the
[measurement protocol](../../../host/measurement_protocol.md). The old analytical
schedule still underpredicts comparable simulations by 18.06–33.94 times; it needs
an independently validated model, not a fitted scale factor.

## 7. Return a reproducible handoff

Return the work branch and commit, clean/dirty state, source/config/model/input
hashes, environment details, experiment rationale, pass/fail results, and the
remaining issues. For each Vivado run, transfer the complete timestamped folder
with logs, memory samples, effective XDC, reports, checkpoint and provenance.
Keep large ignored artifacts in a shared archive with checksums and a recorded
location; do not assume `git push` transfers them.

Update this handoff or add a dated successor, the progress text, completion
checklist and lab notebook. Use a new validation archive name; the archiver
rejects overwriting prior evidence. Regenerate `results/artifact_manifest.json`
after final edits. Push source changes and open/update a PR for review. Include
the observed CI status and unresolved violations; retain negative attempts.

The first return milestone is a defensible integrated synthesis result and
diagnosis, even if the result is another bounded failure. Bitstream, board and
paper measurement gates are separate subsequent deliverables.
