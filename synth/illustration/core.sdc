# Timing assumptions for the illustration. The contest SRAM models are external.
create_clock -name clk -period 10.0 [get_ports clk]
set_clock_uncertainty -setup 0.20 [get_clocks clk]
set_clock_uncertainty -hold 0.05 [get_clocks clk]
set_input_delay -clock clk -max 1.0 [get_ports {U_DM_RD* rst}]
set_input_delay -clock clk -min 0.20 [get_ports {U_DM_RD* rst}]
set inst_data [get_ports {U_IM_Ins[*]}]
if {[llength $inst_data] != 32} {error "Expected 32 instruction bits"}
set_input_delay -clock clk -clock_fall -max 1.0 $inst_data
set_input_delay -clock clk -clock_fall -min 0.20 $inst_data
set_output_delay -clock clk -clock_fall -max 0.5 [get_ports {U_IM_addr* U_IM_InsMemRW}]
set_output_delay -clock clk -clock_fall -min -0.05 [get_ports {U_IM_addr* U_IM_InsMemRW}]
set_output_delay -clock clk -max 0.5 [get_ports {U_DM_Addr* U_DM_DMCtrl U_DM_WD* RFWrite_WB WD* WR_WB*}]
set_output_delay -clock clk -min -0.05 [get_ports {U_DM_Addr* U_DM_DMCtrl U_DM_WD* RFWrite_WB WD* WR_WB*}]
set_input_transition 0.10 [all_inputs -no_clock]
set_load 0.01 [all_outputs]
