#!/usr/bin/env bash
set -eo pipefail
export CPU117_ROOT="${CPU117_ROOT:-$PWD}"
test -f "$CPU117_ROOT/seven/rtl/riscv7.sv"
export WORK_HOME="${WORK_HOME:-$CPU117_ROOT/build/orfs}"
export TMPDIR="$WORK_HOME/scratch"
export TEMP="$TMPDIR" TMP="$TMPDIR"
export NUM_CORES="${NUM_CORES:-4}"
export LEC_CHECK=1
export DESIGN_CONFIG="$CPU117_ROOT/seven/flow/config.mk"
mkdir -p "$TMPDIR"
cd "${ORFS_ROOT:?Set ORFS_ROOT to the OpenROAD-flow-scripts checkout}"
source ./env.sh
cd flow
export FLOW_HOME="$PWD"
set -u
openroad -version
yosys -V
if (( $# )); then
    make "$@"
    exit 0
fi
make finish
make drc
make lvs
base="sky130hd/cpu117/base"
reports="$WORK_HOME/reports/$base"
results="$WORK_HOME/results/$base"
for ext in v odb def gds spef sdc; do
    test -s "$results/6_final.$ext"
done
grep -Fx '0' "$reports/6_drc_count.rpt"
grep -F 'Netlists match' "$WORK_HOME/logs/$base/6_lvs.log"
for step in 4_rsz 6_final; do
    grep -F 'Circuits are IDENTICAL' "$WORK_HOME/logs/$base/${step}_lec_check.log"
done
