# Mason's KV260 bring-up: laptop first

For continuation after the RAM migration and Mac verification, use the
[December 3 Windows next-steps handoff](handoffs/KV260_WINDOWS_NEXT_STEPS_2026-12-03.md).
The historical starting procedure below supplies additional setup context.

The laptop has Vivado 2025.2 and 32 GB RAM; the desktop has 24 GB RAM. Start on
the laptop. Available RAM makes it a reasonable first build machine, but actual
peak memory and runtime must be observed. The KV260 has not yet been unboxed.
The original handoff describes the November 12 baseline; the progress text
under `rtl/docs/handoffs/` records the later RAM migration and follow-up. This guide follows
the controlling Word plan and ABI2 contract without changing trained models,
arithmetic, ports, or host register definitions.

## 1. Get the repository now

In PowerShell, choose a short local directory with adequate free disk space:

```powershell
git clone https://github.com/Markvsid/EAT_FPGA.git
cd EAT_FPGA
git status --short
git rev-parse HEAD
```

For an existing clone, first preserve any work shown by `git status`. Once the
working tree is clean, `git pull --ff-only` updates the current branch without
creating a merge. Do not reset or discard groupmates' changes. The inspected
remote `main` was `4f3e1519c12943f113e1cd76e36207861f02c040`, newer than the
handoff's `0c97aed` baseline. Its board update is already committed.

The partner's implementation is now published as `origin/mason/kv260-bringup`
(commit `fa9bf43`). Follow-up verification and portability fixes are on
`origin/mark/kv260-verification`. Fetch and review that branch rather than
reapplying the historical delivery patch:

```powershell
git fetch origin
git switch --track origin/mark/kv260-verification
git status --short
git rev-parse HEAD
```

If the local branch already exists, switch to it and use `git pull --ff-only`.
Preserve any local work before switching. The follow-up branch includes the
partner commit; remote `main` is not assumed to contain either branch yet.
See `rtl/docs/handoffs/KV260_progress.txt` for the latest verification outcome.
Detailed Vivado checkpoints and logs under ignored `rtl/build/` do not transfer
through Git. Copy the original evidence archive separately before attempting to
reuse a synthesis checkpoint; the route launcher verifies source fingerprints.

## 2. Check the installed K26 support

Open Vivado 2025.2. No project and no connected board are needed. In its Tcl
Console run:

```tcl
version -short
puts $env(XILINX_VIVADO)
get_parts -quiet xck26-sfvc784-2LV-c
get_board_parts -quiet *kv260*
get_board_parts -quiet *k26*
```

The part query must return `xck26-sfvc784-2LV-c`. If empty, use the AMD installer
to add Kria/K26 device support to this installation before synthesis. Empty
board queries are a separate issue: device-only OOC synthesis does not need a
board preset, while the later PS/DDR/carrier integration does. Use compatible
installed SOM/carrier definitions, not a hardcoded tutorial revision.

Keep the console output. The environment-variable output gives the Vivado
installation root; append `\bin\vivado.bat` for the launcher path below.
AMD's [2025.2 device-support table](https://docs.amd.com/r/2025.2-English/ug973-vivado-release-notes-install-license/Supported-Devices)
includes Kria devices in both ML editions.

## 3. Run preflight, then synthesis on the laptop

Python 3.12 must be installed on the laptop. For these two steps the launcher
and inventory gate use Python's standard library; training dependencies and
datasets are not needed. In PowerShell at the repository root:

```powershell
py -3.12 --version
$vivado = 'C:\REPLACE_WITH_YOUR_INSTALL_ROOT\bin\vivado.bat'
py -3.12 rtl/scripts/run_vivado.py --stage preflight --vivado $vivado
```

Replace the example path using step 2. Preflight must print
`EAT_KV260_PREFLIGHT_PASS`. It checks installed tool/device/board definitions,
not compilation or a hardware connection. Then run:

```powershell
py -3.12 rtl/scripts/run_vivado.py --stage synth --period-ns 5.0 --vivado $vivado
```

This starts at the Word plan's approximately 200 MHz target. If the reports
justify trying a relaxed target, make a separate recorded run at 6.667 ns:

```powershell
py -3.12 rtl/scripts/run_vivado.py --stage synth --period-ns 6.667 --vivado $vivado
```

The launcher creates a new timestamped `rtl/build/vivado/...` directory for
each run. Keep the entire folder, including `vivado.log`, `vivado.jou`, source
hashes/dirty-state record, patches/untracked sources, metadata, reports and DCP.
It does not overwrite earlier runs. Its `command_completed_review_reports`
status means Vivado returned zero; it does not certify device fit or timing.
The requested clock is not an achieved frequency.

Inspect synthesis errors/warnings, hierarchical LUT/FF/DSP/BRAM/URAM usage,
RAM inference and critical paths. The three model banks alone reserve
2,162,688 bytes; activation storage and physical fragmentation are additional.
Do not infer fit from the logical byte count. A synthesis timing estimate is
not routed timing.

**Next handoff to ChatGPT:** send the complete run folder as a ZIP, or first
send the Vivado log and synthesized utilization/RAM/timing reports. If it fails,
send the failure log rather than changing RTL or retraining models to work
around it. This session had no Vivado installation, so the launcher/Tcl changes
are prepared for the first real Vivado run and are not claimed as validated
target synthesis.

## 4. When to use the board

| Stage | Use the KV260? | Evidence needed to advance |
| --- | --- | --- |
| Clone, simulator checks, OOC synthesis | No | Exact tests and target resource/memory reports |
| Stock board bring-up | Yes, separately from the accelerator | Compatible boot firmware/SD image, serial console and network access |
| OOC placement/routing | No | Reviewed fit, setup/hold timing, DRC and constraints |
| PS/AXI/DMA integration | Needed for hardware validation | Complete board design, clocks/resets, address map, host software and bitstream |
| First accelerator run | Yes | Control/transfer smoke checks, then exact frozen HAR logits |
| Research measurements | Yes | Repeat/reset recovery, broader correctness, controlled builds and power instrument |

You can unbox and prepare a stock boot while synthesis work continues; no need
to wait for accelerator completion to verify the kit. First check that you
have its appropriate power supply, a microSD card and reader, a Micro-USB data
cable for UART/JTAG, and Ethernet. AMD's
[KV260 boot guide](https://xilinx.github.io/kria-apps-docs/kv260/2022.1/linux_boot/ubuntu_24_04/build/html/docs/intro.html)
lists a 12 V / 3 A supply and 16 GB UHS-I microSD as baseline accessories.
Choose the OS image and compatible boot firmware together using AMD's
[Kria image/firmware compatibility table](https://xilinx-wiki.atlassian.net/wiki/spaces/A/pages/1641152513/Kria+SOMs+Starter+Kits).
The boxed board's firmware revision has not been established. Record it before
deciding whether an update is required.

**Do not try to program this OOC peripheral directly as a complete board
application.** The repository does not yet contain the complete PS/DDR/AXI DMA
block design or deployed driver. Next integration must connect PS AXI-Lite,
128-bit DMA input/output, completion interrupt, DDR access and compatible common
clock/reset; assign addresses; implement the complete system and export its
hardware files. The chosen host OS determines DMA allocation/cache handling,
timeouts and recovery. See `HOST_PROGRAMMING.md` for the existing ABI2.

First board acceptance is: read ABI 0x00020000 and numeric version 2; load and
arm one frozen HAR image; transfer 1,152 input bytes; receive six exact signed
integer logits; repeat; verify reset recovery. Broader models, performance and
power measurements follow. Never substitute a simulated cycle count for a
measured board result.

## 5. What remains after the first synthesis report

Resolve mapping/fit and critical paths before speculative throughput changes.
Then route the reviewed candidate with `--stage route` at the declared period;
this still excludes the final PS/DMA design. Preserve exact regressions after
any RTL changes. Cycle-model calibration, full-test board equivalence, the five
controlled hardware builds, Cortex-A53 baseline, power measurements and final
paper gates remain open as listed in the original handoff.
