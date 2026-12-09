# KV260 Windows machine and Vivado preflight record (8 December 2026)

This is the machine and preflight record required by section 2 of
[the Windows next-steps handoff](../../docs/handoffs/KV260_WINDOWS_NEXT_STEPS_2026-12-03.md).
It was recorded on the takeover machine before any new diagnostic synthesis.

## Preflight result

| Item | Value |
| --- | --- |
| Command | `.venv\Scripts\python.exe -E rtl/scripts/run_vivado.py --stage preflight --vivado C:\AMDDesignTools\2025.2.1\Vivado\bin\vivado.bat` |
| Result | Exit code 0, `EAT_KV260_PREFLIGHT_PASS` |
| Run | `rtl/build/vivado/20261209T025625462673Z_preflight` (local only; `rtl/build/` is ignored for new runs) |
| Started / finished (UTC) | 2026-12-09 02:56:25 / 02:56:38 |
| Git commit | `ee51e02f8b681797f873ab80509c4891b8291bb9` (`windows/kv260-build-evidence`) |
| Git state | Clean (`git_status` empty, `sources_unchanged: true`, empty `working_tree.patch`) |
| Target part | `xck26-sfvc784-2LV-c` found |
| KV260 board files | `xilinx.com:kv260_som:part0:1.2`, `1.3`, `1.4` |
| K26 board files | `k26c` and `k26i`, revisions 1.2, 1.3, 1.4 |

The preflight is out of context only. It does not cover PS/DMA integration,
bitstream generation, board timing or power.

## Tools

| Tool | Version and location |
| --- | --- |
| Vivado | **v2025.2.1** (64-bit), SW Build 6403652 (19 Mar 2026), `C:\AMDDesignTools\2025.2.1\Vivado\bin\vivado.bat` |
| Vivado Lab | 2025.2, `C:\AMDDesignTools\2025.2\Vivado_Lab` (programming only, cannot synthesize) |
| Old Vivado | 2018.2 in `C:\Xilinx`, which cannot target the K26 and is not used |
| Python | 3.12.10 (MSC v.1943, AMD64), fresh `.venv` made with `py -3.12 -m venv .venv` |
| Python dependencies | Not installed yet. Preflight and focused synthesis use only the standard library. |
| Git | 2.56.1.windows.2 |
| GHDL | Not installed on Windows. RTL regressions run on Linux or in hosted CI. |

**Tool build difference:** Earlier Windows evidence, including RMSNorm run
`20261208T214348841249Z`, used Vivado **v2025.2**, SW Build 6299465
(14 Nov 2025), from `C:\AMDDesignTools\2025.2\Vivado`. This machine has only
the **2025.2.1** update. Compare results across the two builds with that
difference stated.

## Machine

| Item | Value |
| --- | --- |
| OS | Windows 11 Home 10.0.26300 (build 26300) |
| CPU | Intel Core i7-14700KF, 20 cores / 28 logical processors |
| Installed RAM | 31.8 GiB visible to Windows |
| Available RAM at preflight | 17.5 GiB (17.6 GiB shortly after) |
| Disk | C: 99.8 GiB free of 927.7 GiB |
| Checkout path | `C:\Users\Ian\EAT_FPGA` |

At preflight, available memory was close to the ~16 GiB the stopped wrapper
run `20261201T230817799491Z_synth` started with. Close other applications
before integrated wrapper synthesis, then record available memory at the
start of that run.

## Original evidence availability

The tracked `rtl/build/` tree on `windows/kv260-build-evidence` includes the
earlier partner evidence. That includes the stopped wrapper folder
`rtl/build/vivado_wrapper/20261201T230817799491Z_synth` and the RMSNorm
diagnostic `rtl/build/vivado_memory_diagnostics/20261208T214348841249Z_eat_rmsnorm`
with its checkpoint, reports, `memory.jsonl` and provenance.
