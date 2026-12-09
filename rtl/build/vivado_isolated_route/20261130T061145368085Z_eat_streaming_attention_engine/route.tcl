set checkpoint "C:/Users/Mason/EAT_FPGA/rtl/build/vivado_diagnostics/20261130T060613443864Z_eat_streaming_attention_engine/synthesized.dcp"
set output "C:/Users/Mason/EAT_FPGA/rtl/build/vivado_isolated_route/20261130T061145368085Z_eat_streaming_attention_engine"
open_checkpoint $checkpoint
puts "Opened design object: [current_design]"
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
if {$failed} {
  write_checkpoint -force [file join $output partial.dcp]
} else {
  write_checkpoint -force [file join $output routed.dcp]
}
set report_failed 0
foreach {name command} {
  route_status.rpt {report_route_status}
  utilization.rpt {report_utilization -hierarchical}
  timing.rpt {report_timing_summary -delay_type min_max -report_unconstrained}
  setup_paths.rpt {report_timing -delay_type max -max_paths 20}
  drc.rpt {report_drc}
  methodology.rpt {report_methodology}
} {
  if {[catch {{*}$command -file [file join $output $name]} report_error]} {
    puts stderr "$name failed: $report_error"
    set report_failed 1
  }
}
if {$failed} {error $reason}
if {$report_failed} {error "One or more reports failed"}
puts "EAT_ISOLATED_ROUTE_COMMAND_COMPLETE"
