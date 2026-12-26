create_clock -name clk -period 12.50 [get_ports clk]
set_clock_uncertainty -setup 0.25 [get_clocks clk]
set_clock_uncertainty -hold 0.05 [get_clocks clk]
set inputs [all_inputs -no_clock]
set_input_delay -max 2.00 -clock clk $inputs
set_input_delay -min 0.30 -clock clk $inputs
set_output_delay -max 1.00 -clock clk [all_outputs]
set_output_delay -min -0.05 -clock clk [all_outputs]
set_input_transition 0.12 $inputs
set_load 0.02 [all_outputs]
