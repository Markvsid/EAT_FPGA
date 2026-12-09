# Target-specific evidence requires a confirmed part and a real Vivado installation.
# Usage: vivado -mode batch -source rtl/platform/vivado_ooc_candidate.tcl \
#        -tclargs eat_platform_wrapper <confirmed-part> <python-executable> [route]
# OOC timing does not establish PS/DMA/board timing or board power.
if {$argc < 3 || $argc > 4} {
  error "Required arguments: top, confirmed Vivado part, Python executable, optional route"
}
set top [lindex $argv 0]
set part [lindex $argv 1]
set python [lindex $argv 2]
set do_route [expr {$argc == 4}]
if {$do_route && [lindex $argv 3] ne "route"} {error "Fourth argument must be route"}
set root [file normalize [file join [file dirname [info script]] ../..]]
if {[catch {exec $python -E [file join $root rtl/scripts/check_scaffold.py] --require-implemented $top} reason]} {
  error "Implementation gate failed: $reason"
}
set output [file join $root rtl/build vivado $top]
if {[info exists ::env(EAT_VIVADO_OUTPUT_DIR)]} {
  set output [file normalize $::env(EAT_VIVADO_OUTPUT_DIR)]
}
set period 6.667
if {[info exists ::env(EAT_VIVADO_PERIOD_NS)]} {
  set period $::env(EAT_VIVADO_PERIOD_NS)
}
if {![string is double -strict $period] || $period <= 0} {error "Clock period must be positive"}
if {[llength [get_parts -quiet $part]] != 1} {error "Target part is not installed: $part"}
file mkdir $output
set metadata [open [file join $output run_metadata.txt] w]
puts $metadata "Vivado: [version -short]\nPart: $part\nTop: $top\nRoute requested: $do_route\nCandidate period: $period ns\nMode: out-of-context, no PS/DMA/board"
puts $metadata "Installed KV260 boards: [get_board_parts -quiet *kv260*]"
puts $metadata "Installed K26 SOM boards: [get_board_parts -quiet *k26*]"
close $metadata
set manifest [open [file join $root rtl/sources.f] r]
set sources [split [string trim [read $manifest]] "\n"]
close $manifest
foreach source $sources {read_vhdl -vhdl2008 [file join $root $source]}
set constraint_input [open [file join $root rtl/constraints/core_clock_candidate.xdc] r]
set constraint_text [read $constraint_input]
close $constraint_input
if {[regsub -- {-period[ \t]+[0-9.]+} $constraint_text "-period $period" effective_constraints] != 1} {
  error "Expected one explicit clock period in the candidate constraints"
}
set constraint_output [open [file join $output core_clock_effective.xdc] w]
puts $constraint_output $effective_constraints
close $constraint_output
read_xdc [file join $output core_clock_effective.xdc]
set synthesis_options {}
if {[info exists ::env(EAT_VIVADO_SYNTH_DIRECTIVE)]} {
  set directive $::env(EAT_VIVADO_SYNTH_DIRECTIVE)
  if {$directive ni {default RuntimeOptimized}} {error "Unsupported synthesis directive"}
  if {$directive ne "default"} {lappend synthesis_options -directive $directive}
}
set bank_options {}
if {$top eq "eat_encoder_lane_bank" && [info exists ::env(EAT_VIVADO_BANK_WORDS)]} {
  set words $::env(EAT_VIVADO_BANK_WORDS)
  set wide $::env(EAT_VIVADO_BANK_WIDE)
  if {![string is integer -strict $words] || $words <= 0 || $wide ni {true false}} {
    error "Invalid lane-bank diagnostic geometry"
  }
  set bank_options [list -generic [list G_WORDS=$words G_WIDE_READ=$wide]]
}
synth_design -mode out_of_context -top $top -part $part {*}$synthesis_options {*}$bank_options
write_checkpoint -force [file join $output synthesized.dcp]
report_utilization -hierarchical -file [file join $output synthesized_utilization.rpt]
report_timing_summary -file [file join $output synthesized_timing.rpt]
if {[llength [info commands report_ram_utilization]]} {
  report_ram_utilization -file [file join $output synthesized_ram.rpt]
} else {
  puts "WARNING: report_ram_utilization unavailable; inspect hierarchical utilization and checkpoint memories"
}
if {$do_route} {
  opt_design
  place_design
  phys_opt_design
  route_design
  report_route_status -file [file join $output route_status.rpt]
  report_utilization -hierarchical -file [file join $output routed_utilization.rpt]
  report_timing_summary -report_unconstrained -file [file join $output routed_timing.rpt]
  report_drc -file [file join $output routed_drc.rpt]
  report_methodology -file [file join $output routed_methodology.rpt]
  write_checkpoint -force [file join $output routed.dcp]
}
