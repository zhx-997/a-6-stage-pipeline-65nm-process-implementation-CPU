#!/usr/bin/env bash
set -eo pipefail
export CPU117_ROOT="${CPU117_ROOT:-$PWD}"
export WORK_HOME="$CPU117_ROOT/build/six-view"
export DESIGN_CONFIG="$CPU117_ROOT/synth/illustration/config.mk"
export TMPDIR="$WORK_HOME/scratch"
export TMP="$TMPDIR" TEMP="$TMPDIR"
export NUM_CORES="${NUM_CORES:-4}"
export LEC_CHECK=1
mkdir -p "$TMPDIR"
cd "${ORFS_ROOT:?Set ORFS_ROOT to your OpenROAD-flow-scripts directory}"
source ./env.sh
export FLOW_HOME="$PWD/flow"
cd "$CPU117_ROOT"
set -u
yosys -Q -l "$WORK_HOME/extract.log" -s synth/illustration/expose.ys
cd "$FLOW_HOME"
make finish
make drc
results="$WORK_HOME/results/nangate45/cpu117_six/base"
for ext in v def odb gds; do
    test -s "$results/6_final.$ext"
done
grep -Fx '0' "$WORK_HOME/reports/nangate45/cpu117_six/base/6_drc_count.rpt"
for step in 4_rsz 6_final; do
    grep -F 'Circuits are IDENTICAL' "$WORK_HOME/logs/nangate45/cpu117_six/base/${step}_lec_check.log"
done
yosys -Q -p "read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch $FLOW_HOME/platforms/nangate45/lib/NangateOpenCellLibrary_typical.lib; write_verilog -noattr $WORK_HOME/cells.v" > "$WORK_HOME/cells.log"
