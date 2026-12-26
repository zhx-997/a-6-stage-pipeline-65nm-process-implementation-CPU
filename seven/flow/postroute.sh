#!/usr/bin/env bash
set -eo pipefail
export CPU117_ROOT="${CPU117_ROOT:-$PWD}"
export WORK_HOME="${WORK_HOME:-$CPU117_ROOT/build/orfs}"
export TMPDIR="$WORK_HOME/scratch"
export TEMP="$TMPDIR" TMP="$TMPDIR"
export CPU117_RESULTS="$WORK_HOME/results/sky130hd/cpu117/base"
export CPU117_REPORTS="$WORK_HOME/reports/sky130hd/cpu117/base/readback"
mkdir -p "$TMPDIR" "$CPU117_REPORTS"
cd "${ORFS_ROOT:?Set ORFS_ROOT to the OpenROAD-flow-scripts checkout}"
source ./env.sh
export CPU117_LIB="$PWD/flow/platforms/sky130hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
set -u
cd "$CPU117_ROOT"
test -s "$CPU117_RESULTS/6_final.v"
test -s "$CPU117_LIB"
if [[ ${1:-all} == all ]]; then
    python3 seven/test/run.py | tee build/rtl-test.log
    yosys -Q -l build/proof.log -s seven/test/prove.ys
    yosys -Q -p "read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch $CPU117_LIB; write_verilog -noattr build/cells.v" > build/cells.log
    python3 seven/test/run.py --cells build/cells.v --netlist "$CPU117_RESULTS/1_2_yosys.v" | tee build/gate-synth.log
    python3 seven/test/run.py --cells build/cells.v --netlist "$CPU117_RESULTS/6_final.v" --vcd | tee build/gate-route.log
elif [[ $1 != analyze ]]; then
    echo "Use all or analyze" >&2
    exit 2
fi
test -s build/contest.vcd
openroad -no_init -exit seven/flow/postroute.tcl | tee "$CPU117_REPORTS/openroad.log"
grep -Fxq 'CPU117 postroute complete' "$CPU117_REPORTS/openroad.log"
python3 seven/flow/verify.py
