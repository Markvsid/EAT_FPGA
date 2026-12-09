# Isolated block diagnostic. No board programming or RTL edits.
set root "C:/Users/Mason/EAT_FPGA"
set output "C:/Users/Mason/EAT_FPGA/rtl/build/vivado_diagnostics/20261129T172049401925Z_eat_streaming_attention_engine"
set top "eat_streaming_attention_engine"
set part xck26-sfvc784-2LV-c
set python "C:/Users/Mason/AppData/Local/Python/pythoncore-3.12-64/python.exe"
if {[llength [get_parts -quiet $part]] != 1} {error "Target part is not installed"}
if {[catch {exec $python -E [file join $root rtl/scripts/check_scaffold.py] --require-implemented $top} reason]} {
  error "Implementation gate failed: $reason"
}
puts $reason
set metadata [open [file join $output run_metadata.txt] w]
puts $metadata "Vivado: [version -short]"
puts $metadata "Part: $part; isolated top: $top; requested period: 5 ns"
puts $metadata "Diagnostic only: no full-platform fit, routing, bitstream or board result"
close $metadata
set manifest [open [file join $root rtl/sources.f] r]
set sources [split [read $manifest] "\n"]
close $manifest
foreach source $sources {
  set source [string trim $source]
  if {$source eq "" || [string index $source 0] eq "#"} {continue}
  read_vhdl -vhdl2008 [file join $root $source]
}
read_xdc [file join $output clock.xdc]
synth_design -mode out_of_context -top $top -part $part
report_utilization -hierarchical -file [file join $output utilization.rpt]
if {[llength [info commands report_ram_utilization]]} {
  report_ram_utilization -file [file join $output ram.rpt]
}
write_checkpoint -force [file join $output synthesized.dcp]
report_timing_summary -report_unconstrained -file [file join $output timing.rpt]
puts "EAT_BLOCK_PROBE_COMMAND_COMPLETE: review resource and memory reports"
