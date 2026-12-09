# KV260 block design and bitstream build for eat_platform_wrapper.
#
# Builds: Zynq UltraScale+ PS (KV260 board preset) + AXI DMA (simple mode,
# 128-bit streams) + the accelerator, all on one PL clock, then synthesizes,
# implements, checks routed timing and writes the bitstream, .hwh and .xsa.
#
# Usage (from the repository root, Vivado 2025.2 or a release with KV260
# board files installed):
#   vivado -mode batch -source board/kv260/build_bitstream.tcl \
#          -tclargs [--clk-mhz 100] [--jobs 8] [--out DIR] \
#                   [--allow-timing-fail] [--bd-only]
#
#   --clk-mhz            PL clock (pl_clk0) request in MHz. Default 100. The
#                        9 Dec synthesis estimate supports roughly 120 MHz at best.
#   --jobs               Parallel Vivado jobs. Default 4.
#   --out                Output folder. Default rtl/build/kv260_bitstream
#                        (ignored by git through rtl/build/).
#   --allow-timing-fail  Write a bitstream even if routed setup/hold timing fails.
#                        Such a bitstream may compute wrong logits; do not use it
#                        for evidence.
#   --bd-only            Create and validate the block design, then stop.
#
# Address map (PS M_AXI_HPM0_FPD):
#   0xA000_0000  64 KiB  accelerator AXI-Lite registers (HOST_PROGRAMMING.md)
#   0xA001_0000  64 KiB  AXI DMA control (simple/direct register mode)
# Interrupts (pl_ps_irq0, Linux GIC SPI 89 + bit index):
#   bit 0 accelerator (level, sticky done/error), bit 1 DMA MM2S, bit 2 DMA S2MM

set clk_mhz 100
set jobs 4
set allow_timing_fail 0
set bd_only 0
set root [file normalize [file join [file dirname [info script]] ../..]]
set out [file join $root rtl build kv260_bitstream]

for {set i 0} {$i < $argc} {incr i} {
  set arg [lindex $argv $i]
  switch -- $arg {
    --clk-mhz { incr i; set clk_mhz [lindex $argv $i] }
    --jobs { incr i; set jobs [lindex $argv $i] }
    --out { incr i; set out [file normalize [lindex $argv $i]] }
    --allow-timing-fail { set allow_timing_fail 1 }
    --bd-only { set bd_only 1 }
    default { error "Unknown argument: $arg" }
  }
}
if {![string is double -strict $clk_mhz] || $clk_mhz <= 0 || $clk_mhz > 333} {
  error "--clk-mhz must be a number in (0, 333]"
}
if {![string is integer -strict $jobs] || $jobs < 1} { error "--jobs must be a positive integer" }

set part xck26-sfvc784-2LV-c
set proj_name eat_kv260
set proj_dir [file join $out project]
set bd_name eat_kv260_bd
file mkdir $out

# ---------------------------------------------------------------- board files
proc latest_board_part {pattern} {
  set parts [get_board_parts -quiet -latest_file_version $pattern]
  if {[llength $parts] == 0} { return "" }
  return [lindex [lsort -dictionary $parts] end]
}
set som_part [latest_board_part {*:kv260_som:*}]
set carrier_part [latest_board_part {*:kv260_carrier:*}]
if {$som_part eq "" || $carrier_part eq ""} {
  error "KV260 board files are not installed. In Vivado: Tools > Vivado Store > Boards,\
install the Kria KV260 Vision AI Starter Kit (SOM and carrier), then rerun."
}
lassign [split $carrier_part :] carrier_vendor carrier_name _ carrier_version
set carrier_connection "$carrier_vendor:$carrier_name:som240_1_connector:$carrier_version"
puts "INFO: SOM board part $som_part, carrier connection $carrier_connection"

# -------------------------------------------------------------------- project
create_project -force $proj_name $proj_dir -part $part
set_property board_part $som_part [current_project]
set_property board_connections [list som240_1_connector $carrier_connection] [current_project]
set_property target_language VHDL [current_project]

# The accelerator: the same ordered VHDL-2008 manifest CI and the OOC flow use.
set manifest [open [file join $root rtl sources.f] r]
set rtl_sources {}
foreach rel [split [string trim [read $manifest]] "\n"] {
  set rel [string trim $rel]
  if {$rel ne ""} { lappend rtl_sources [file join $root $rel] }
}
close $manifest
add_files -norecurse -fileset sources_1 $rtl_sources
set_property file_type {VHDL 2008} [get_files $rtl_sources]
# Module-reference top must not be VHDL-2008; the shim is plain VHDL-93.
set shim [file join $root board kv260 eat_kv260_bd_top.vhd]
add_files -norecurse -fileset sources_1 $shim
set_property file_type VHDL [get_files $shim]
update_compile_order -fileset sources_1

# --------------------------------------------------------------- block design
create_bd_design $bd_name

set ps [create_bd_cell -type ip -vlnv xilinx.com:ip:zynq_ultra_ps_e zynq_ultra_ps_e_0]
apply_bd_automation -rule xilinx.com:bd_rule:zynq_ultra_ps_e -config {apply_board_preset "1"} $ps
set_property -dict [list \
  CONFIG.PSU__USE__M_AXI_GP0 {1} \
  CONFIG.PSU__MAXIGP0__DATA_WIDTH {32} \
  CONFIG.PSU__USE__M_AXI_GP1 {0} \
  CONFIG.PSU__USE__M_AXI_GP2 {0} \
  CONFIG.PSU__USE__S_AXI_GP2 {1} \
  CONFIG.PSU__SAXIGP2__DATA_WIDTH {128} \
  CONFIG.PSU__USE__IRQ0 {1} \
  CONFIG.PSU__FPGA_PL0_ENABLE {1} \
  CONFIG.PSU__CRL_APB__PL0_REF_CTRL__FREQMHZ $clk_mhz \
] $ps

set accel [create_bd_cell -type module -reference eat_kv260_bd_top eat_accel_0]

set dma [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_dma axi_dma_0]
set_property -dict [list \
  CONFIG.c_include_sg {0} \
  CONFIG.c_sg_length_width {26} \
  CONFIG.c_addr_width {40} \
  CONFIG.c_include_mm2s {1} \
  CONFIG.c_include_s2mm {1} \
  CONFIG.c_m_axi_mm2s_data_width {128} \
  CONFIG.c_m_axis_mm2s_tdata_width {128} \
  CONFIG.c_m_axi_s2mm_data_width {128} \
  CONFIG.c_s_axis_s2mm_tdata_width {128} \
  CONFIG.c_mm2s_burst_size {16} \
  CONFIG.c_s2mm_burst_size {16} \
] $dma

set rst [create_bd_cell -type ip -vlnv xilinx.com:ip:proc_sys_reset rst_pl_clk0]

set smc_ctrl [create_bd_cell -type ip -vlnv xilinx.com:ip:smartconnect smc_ctrl]
set_property -dict [list CONFIG.NUM_SI {1} CONFIG.NUM_MI {2}] $smc_ctrl
set smc_data [create_bd_cell -type ip -vlnv xilinx.com:ip:smartconnect smc_data]
set_property -dict [list CONFIG.NUM_SI {2} CONFIG.NUM_MI {1}] $smc_data

set irq_concat [create_bd_cell -type ip -vlnv xilinx.com:ip:xlconcat irq_concat]
set_property CONFIG.NUM_PORTS {3} $irq_concat

# Single clock domain: the accelerator assumes one clock for AXI-Lite and streams.
set clk [get_bd_pins zynq_ultra_ps_e_0/pl_clk0]
connect_bd_net $clk \
  [get_bd_pins zynq_ultra_ps_e_0/maxihpm0_fpd_aclk] \
  [get_bd_pins zynq_ultra_ps_e_0/saxihp0_fpd_aclk] \
  [get_bd_pins eat_accel_0/aclk] \
  [get_bd_pins axi_dma_0/s_axi_lite_aclk] \
  [get_bd_pins axi_dma_0/m_axi_mm2s_aclk] \
  [get_bd_pins axi_dma_0/m_axi_s2mm_aclk] \
  [get_bd_pins smc_ctrl/aclk] \
  [get_bd_pins smc_data/aclk] \
  [get_bd_pins rst_pl_clk0/slowest_sync_clk]
connect_bd_net [get_bd_pins zynq_ultra_ps_e_0/pl_resetn0] [get_bd_pins rst_pl_clk0/ext_reset_in]
connect_bd_net [get_bd_pins rst_pl_clk0/peripheral_aresetn] \
  [get_bd_pins eat_accel_0/aresetn] \
  [get_bd_pins axi_dma_0/axi_resetn] \
  [get_bd_pins smc_ctrl/aresetn] \
  [get_bd_pins smc_data/aresetn]

# Control path: PS -> {accelerator registers, DMA registers}
connect_bd_intf_net [get_bd_intf_pins zynq_ultra_ps_e_0/M_AXI_HPM0_FPD] [get_bd_intf_pins smc_ctrl/S00_AXI]
connect_bd_intf_net [get_bd_intf_pins smc_ctrl/M00_AXI] [get_bd_intf_pins eat_accel_0/s_axi]
connect_bd_intf_net [get_bd_intf_pins smc_ctrl/M01_AXI] [get_bd_intf_pins axi_dma_0/S_AXI_LITE]

# Data path: DMA <-> DDR through HP0, DMA <-> accelerator streams
connect_bd_intf_net [get_bd_intf_pins axi_dma_0/M_AXI_MM2S] [get_bd_intf_pins smc_data/S00_AXI]
connect_bd_intf_net [get_bd_intf_pins axi_dma_0/M_AXI_S2MM] [get_bd_intf_pins smc_data/S01_AXI]
connect_bd_intf_net [get_bd_intf_pins smc_data/M00_AXI] [get_bd_intf_pins zynq_ultra_ps_e_0/S_AXI_HP0_FPD]
connect_bd_intf_net [get_bd_intf_pins axi_dma_0/M_AXIS_MM2S] [get_bd_intf_pins eat_accel_0/s_axis]
connect_bd_intf_net [get_bd_intf_pins eat_accel_0/m_axis] [get_bd_intf_pins axi_dma_0/S_AXIS_S2MM]

# Interrupts
connect_bd_net [get_bd_pins eat_accel_0/interrupt] [get_bd_pins irq_concat/In0]
connect_bd_net [get_bd_pins axi_dma_0/mm2s_introut] [get_bd_pins irq_concat/In1]
connect_bd_net [get_bd_pins axi_dma_0/s2mm_introut] [get_bd_pins irq_concat/In2]
connect_bd_net [get_bd_pins irq_concat/dout] [get_bd_pins zynq_ultra_ps_e_0/pl_ps_irq0]

# Addresses
set ps_data [get_bd_addr_spaces zynq_ultra_ps_e_0/Data]
assign_bd_address -target_address_space $ps_data -offset 0xA0000000 -range 64K \
  [get_bd_addr_segs -of_objects [get_bd_intf_pins eat_accel_0/s_axi]]
assign_bd_address -target_address_space $ps_data -offset 0xA0010000 -range 64K \
  [get_bd_addr_segs -of_objects [get_bd_intf_pins axi_dma_0/S_AXI_LITE]]
assign_bd_address

validate_bd_design
save_bd_design
write_bd_tcl -force [file join $out ${bd_name}_recreate.tcl]

set actual_mhz [get_property CONFIG.PSU__CRL_APB__PL0_REF_CTRL__ACT_FREQMHZ $ps]
puts "INFO: pl_clk0 requested $clk_mhz MHz, actual $actual_mhz MHz"

set bd_file [get_files ${bd_name}.bd]
set wrapper [make_wrapper -files $bd_file -top]
add_files -norecurse -fileset sources_1 $wrapper
set_property top ${bd_name}_wrapper [get_filesets sources_1]
update_compile_order -fileset sources_1

if {$bd_only} {
  puts "INFO: --bd-only: block design validated; project in $proj_dir"
  return
}

# ------------------------------------------------------------ synth and impl
proc run_ok {run} {
  set status [get_property STATUS [get_runs $run]]
  if {[get_property PROGRESS [get_runs $run]] ne "100%" || [string match "*ERROR*" $status] || [string match "*failed*" $status]} {
    error "$run did not complete: $status (see [get_property DIRECTORY [get_runs $run]]/runme.log)"
  }
}

launch_runs synth_1 -jobs $jobs
wait_on_run synth_1
run_ok synth_1

launch_runs impl_1 -to_step route_design -jobs $jobs
wait_on_run impl_1
run_ok impl_1

open_run impl_1
report_timing_summary -max_paths 20 -report_unconstrained -file [file join $out routed_timing.rpt]
report_utilization -hierarchical -file [file join $out routed_utilization.rpt]
report_utilization -file [file join $out routed_device_utilization.rpt]
report_drc -file [file join $out routed_drc.rpt]
report_route_status -file [file join $out route_status.rpt]
set setup_paths [get_timing_paths -setup -max_paths 1 -nworst 1]
set hold_paths [get_timing_paths -hold -max_paths 1 -nworst 1]
set wns [expr {[llength $setup_paths] ? [get_property SLACK $setup_paths] : 0}]
set whs [expr {[llength $hold_paths] ? [get_property SLACK $hold_paths] : 0}]
close_design

set summary [open [file join $out build_summary.txt] w]
puts $summary "Vivado: [version -short]\nPart: $part\nBoard: $som_part / $carrier_connection"
puts $summary "pl_clk0 requested: $clk_mhz MHz\npl_clk0 actual: $actual_mhz MHz"
puts $summary "Routed WNS: $wns ns\nRouted WHS: $whs ns"
puts $summary "Accelerator registers: 0xA0000000 (64 KiB)\nAXI DMA registers: 0xA0010000 (64 KiB)"
close $summary
puts "INFO: routed WNS $wns ns, WHS $whs ns at $actual_mhz MHz"

if {$wns < 0 || $whs < 0} {
  if {!$allow_timing_fail} {
    error "Routed timing fails (WNS $wns ns, WHS $whs ns). No bitstream written.\
Lower --clk-mhz or fix the paths in [file join $out routed_timing.rpt]."
  }
  puts "CRITICAL WARNING: writing a bitstream that FAILS timing (--allow-timing-fail)"
}

launch_runs impl_1 -next_step -jobs $jobs
wait_on_run impl_1
run_ok impl_1

# ------------------------------------------------------------------- outputs
set impl_dir [get_property DIRECTORY [get_runs impl_1]]
set bit_src [file join $impl_dir ${bd_name}_wrapper.bit]
if {![file exists $bit_src]} { error "Bitstream not found: $bit_src" }
file copy -force $bit_src [file join $out eat_kv260.bit]

# PYNQ expects the .hwh next to the .bit with the same base name.
set hwh [lindex [glob -nocomplain [file join $proj_dir *.gen sources_1 bd $bd_name hw_handoff ${bd_name}.hwh]] 0]
if {$hwh ne ""} {
  file copy -force $hwh [file join $out eat_kv260.hwh]
} else {
  puts "WARNING: ${bd_name}.hwh not found; PYNQ overlays need it"
}

write_hw_platform -fixed -include_bit -force -file [file join $out eat_kv260.xsa]

# .bit.bin for the Linux FPGA manager (xmutil/fpgautil on Kria Ubuntu/PetaLinux).
set bootgen [auto_execok bootgen]
if {$bootgen ne ""} {
  set bif [file join $out eat_kv260.bif]
  set f [open $bif w]
  puts $f "all:\n{\n  [file join $out eat_kv260.bit]\n}"
  close $f
  if {[catch {exec {*}$bootgen -arch zynqmp -image $bif -process_bitstream bin -w on} msg]} {
    puts "WARNING: bootgen failed, .bit.bin not created: $msg"
  }
} else {
  puts "WARNING: bootgen not on PATH; .bit.bin for xmutil/fpgautil not created"
}

puts "INFO: outputs in $out"
