if {[version -short] ne "2025.2"} {error "Expected Vivado 2025.2"}
open_checkpoint "C:/Users/Mason/EAT_FPGA/rtl/build/vivado_memory_diagnostics/20261208T051650397890Z_eat_pwl_silu/synthesized.dcp"
set output "C:/Users/Mason/EAT_FPGA/rtl/build/vivado_report_recovery/20261208T055111476563Z_eat_pwl_silu"
if {[get_property PART [current_design]] ne "xck26-sfvc784-2LV-c"} {error "Wrong part"}
set clocks [get_clocks -quiet]
if {[llength $clocks] != 1 || [get_property NAME $clocks] ne "core_clk" || [get_property PERIOD $clocks] != 5.0} {
  error "Expected exactly one core_clk at 5 ns"
}
write_xdc -force [file join $output checkpoint_constraints.xdc]
report_utilization -hierarchical -file [file join $output synthesized_utilization.rpt]
report_ram_utilization -file [file join $output synthesized_ram.rpt]
report_utilization -file [file join $output device_utilization.rpt]
report_timing_summary -delay_type min_max -report_unconstrained -file [file join $output synthesized_timing.rpt]
report_timing -delay_type max -max_paths 10 -file [file join $output setup_paths.rpt]
puts "EAT_CHECKPOINT_REPORT_RECOVERY_COMPLETE"
