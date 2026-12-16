# KV260 board build

This folder turns `eat_platform_wrapper` into something the KV260 can load.
Nothing in the repository was flashable before: `rtl/` is VHDL source, and
`rtl/pkg/eat_image_pkg.vhd` is a package compiled *into* the design (it defines
the model-image format). The model weights themselves are not in the
bitstream; the host streams them in over DMA after the bitstream is loaded
(see `rtl/docs/HOST_PROGRAMMING.md` and `rtl/scripts/export_image.py`).

## What it builds

```
PS (KV260 preset) ──HPM0_FPD──► SmartConnect ──► eat_accel_0  s_axi   @ 0xA000_0000
                                              └─► axi_dma_0 S_AXI_LITE @ 0xA001_0000
axi_dma_0 MM2S (128-bit) ──► eat_accel_0 s_axis
eat_accel_0 m_axis ──► axi_dma_0 S2MM (128-bit)
axi_dma_0 M_AXI_MM2S/S2MM ──► SmartConnect ──► PS S_AXI_HP0_FPD (DDR)
pl_ps_irq0[0] accelerator, [1] DMA MM2S, [2] DMA S2MM
Everything on pl_clk0 (default 100 MHz), reset by proc_sys_reset.
```

- `eat_kv260_bd_top.vhd`: a plain VHDL-93 shim that renames the wrapper's
  ports to standard AXI names and tags the interfaces for IP integrator. It
  is needed because a module reference cannot use a VHDL-2008 file as its top.
  It lives outside `rtl/` so `check_scaffold.py` does not count it as an
  unlisted entity.
- `build_bitstream.tcl`: the project, block design, synthesis, implementation,
  routed timing gate, bitstream and exports.

## Run

Needs Vivado on Linux or Windows (not macOS), with the KV260 SOM and carrier
board files installed (Tools ▸ Vivado Store ▸ Boards). The 9 December wrapper
synthesis peaked at about 4 GiB; give the full build at least 16 GiB.

```bash
vivado -mode batch -source board/kv260/build_bitstream.tcl -tclargs --clk-mhz 100 --jobs 8
```

Check the block design without the long build first:

```bash
vivado -mode batch -source board/kv260/build_bitstream.tcl -tclargs --bd-only
```

Outputs go to `rtl/build/kv260_bitstream/` (git-ignored):

| File | Use |
| --- | --- |
| `eat_kv260.bit` + `eat_kv260.hwh` | PYNQ `Overlay("eat_kv260.bit")` |
| `eat_kv260.bit.bin` | Linux FPGA manager (`fpgautil -b`, or `xmutil` with a device-tree overlay) |
| `eat_kv260.xsa` | PetaLinux / Vitis platform |
| `routed_timing.rpt`, `routed_utilization.rpt`, `build_summary.txt` | evidence |
| `eat_kv260_bd_recreate.tcl` | the generated block design, for review |

The script refuses to write a bitstream if routed setup or hold timing fails.
`--allow-timing-fail` overrides this, but such a bitstream can produce wrong
logits.

## Known risks

- The 5 ns wrapper synthesis on `bda8b00` had WNS −3.268 ns, about 120 MHz
  before routing. 100 MHz should close; 150 MHz will not until the remaining
  paths in `rtl/docs/handoffs/KV260_TIMING_HANDOFF_2026-12-09.md` are fixed.
- The wrapper already uses 60 of 64 URAM blocks. The DMA and interconnect
  use BRAM and LUTs, not URAM, but placement is tighter.
- The archived 100 MHz build used Vivado 2025.2 and a carrier board-file
  lookup patch. The hardware results below identify the tested revision.

## Verified Linux hardware smoke test

See the [reproduction instructions](hardware-smoke/README.md) and
[hardware results](hardware-smoke/RESULTS.md) for the two on-board HAR Quality
runs on the archived 100 MHz bitstream.
