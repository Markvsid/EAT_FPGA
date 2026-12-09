puts "Vivado: [version]"
set part xck26-sfvc784-2LV-c
set parts [get_parts -quiet $part]
puts "Matching target parts: $parts"
puts "Installed KV260 boards: [get_board_parts -quiet *kv260*]"
puts "Installed K26 boards: [get_board_parts -quiet *k26*]"
if {[llength $parts] != 1} {error "K26 device support is missing; add it using the Vivado installer"}
puts "EAT_KV260_PREFLIGHT_PASS"
