set argv [list "eat_attention_result_bank" "xck26-sfvc784-2LV-c" "C:/Users/Mason/AppData/Local/Python/pythoncore-3.12-64/python.exe"]
set argc [llength $argv]
if {[version -short] ne "2025.2"} {error "Expected Vivado 2025.2"}
source "C:/Users/Mason/EAT_FPGA/rtl/platform/vivado_ooc_candidate.tcl"
report_utilization -file [file join $output device_utilization.rpt]
puts "EAT_WRAPPER_SYNTHESIS_COMMAND_COMPLETE"
