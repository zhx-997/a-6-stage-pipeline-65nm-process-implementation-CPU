# Standalone layout for visualizing the six-stage datapath.
export DESIGN_NAME = riscv6_view
export DESIGN_NICKNAME = cpu117_six
export PLATFORM = nangate45
export VERILOG_FILES = $(CPU117_ROOT)/build/six-view/core.v
export SDC_FILE = $(CPU117_ROOT)/synth/illustration/core.sdc
export CORE_UTILIZATION = 40
export PLACE_DENSITY_LB_ADDON = 0.15
export TNS_END_PERCENT = 100
export HOLD_SLACK_MARGIN = 0.03
export SYNTH_MEMORY_MAX_BITS = 2048
export POST_CTS_TCL = $(CPU117_ROOT)/synth/illustration/clock.tcl
