set checkpoint "C:/Users/Mason/EAT_FPGA/rtl/build/vivado_diagnostics/20261130T014037737906Z_eat_streaming_attention_engine/synthesized.dcp"
set output "C:/Users/Mason/EAT_FPGA/rtl/build/vivado_isolated_route/20261130T045958633431Z_eat_streaming_attention_engine"
set top "eat_streaming_attention_engine"
set part "xck26-sfvc784-2LV-c"
open_checkpoint $checkpoint
if {[get_property PART [current_design]] ne $part || [get_property NAME [current_design]] ne $top} {
  error "Checkpoint part or design differs from verified synthesis"
}
set clocks [get_clocks -quiet]
if {[llength $clocks] != 1 || [get_property NAME $clocks] ne "core_clk" || [get_property PERIOD $clocks] != 5.0} {
  error "Expected exactly one checkpoint clock, core_clk at 5 ns"
}
write_xdc -force [file join $output checkpoint_constraints.xdc]
set failed [catch {
  opt_design
  place_design
  phys_opt_design
  route_design
} reason]
if {$failed} {puts stderr "Implementation failed: $reason"}
set report_failed 0
foreach {name command} {
  route_status.rpt {report_route_status}
  utilization.rpt {report_utilization -hierarchical}
  timing.rpt {report_timing_summary -delay_type min_max -report_unconstrained}
  drc.rpt {report_drc}
  methodology.rpt {report_methodology}
} {
  if {[catch {{*}$command -file [file join $output $name]} report_error]} {
    puts stderr "$name failed: $report_error"
    set report_failed 1
  }
}
if {$failed} {
  write_checkpoint -force [file join $output partial.dcp]
  error $reason
}
write_checkpoint -force [file join $output routed.dcp]
if {$report_failed} {error "One or more reports failed"}
puts "EAT_ISOLATED_ROUTE_COMMAND_COMPLETE"
