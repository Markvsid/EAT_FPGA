if {[version -short] ne "2025.2"} {error "Expected Vivado 2025.2"}
read_vhdl -vhdl2008 "C:/Users/Mason/EAT_FPGA/rtl/pkg/eat_config_pkg.vhd"
read_vhdl -vhdl2008 "C:/Users/Mason/EAT_FPGA/rtl/pkg/eat_types_pkg.vhd"
read_vhdl -vhdl2008 "C:/Users/Mason/EAT_FPGA/rtl/pkg/eat_math_pkg.vhd"
read_vhdl -vhdl2008 "C:/Users/Mason/EAT_FPGA/rtl/pkg/eat_image_pkg.vhd"
read_vhdl -vhdl2008 "C:/Users/Mason/EAT_FPGA/rtl/build/vivado_core_storage/20261201T081052515873Z_qkv_lane0/eat_storage_qkv_lane0.vhd"
read_xdc "C:/Users/Mason/EAT_FPGA/rtl/build/vivado_core_storage/20261201T081052515873Z_qkv_lane0/clock.xdc"
synth_design -mode out_of_context -top eat_storage_qkv_lane0 -part xck26-sfvc784-2LV-c -directive RuntimeOptimized
write_checkpoint synthesized.dcp
report_utilization -hierarchical -file utilization.rpt
report_ram_utilization -file ram.rpt
report_timing_summary -report_unconstrained -file timing.rpt
