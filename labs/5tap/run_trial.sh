#!/bin/bash
# 5-tap (or 7-tap) what-if trial: RTL tests -> harden -> GL tests -> compare with the 3-tap release.
# Run from the COPY folder root (~/ccen621/ternary9_5tap), never from ~/ccen621/ternary9.
# Usage: bash labs/5tap/run_trial.sh [TAPS] [DENSITY]   (defaults: 5 45)
T=${1:-5}; D=${2:-45}
set -o pipefail; OUT=labs/5tap/T${T}_d${D}; mkdir -p $OUT; L=$OUT/trial.log; : > $L
log(){ echo "[$(date +%H:%M:%S)] $*" | tee -a $L; }
case "$PWD" in */ternary9) echo "STOP: you are in the release folder. cd ~/ccen621/ternary9_5tap first."; exit 1;; esac
export TAPS=$T
G="GATES=yes PDK_ROOT=$HOME/ccen621/pdk/ciel/gf180mcu/versions/54435919abffb937387ec956209f9cf5fd2dfbee"
sed -i -E "s/localparam TAPS = [0-9]+,/localparam TAPS = $T,/" src/project.v
sed -i -E "s/\"PL_TARGET_DENSITY_PCT\": [0-9]+/\"PL_TARGET_DENSITY_PCT\": $D/" src/config.json
log "TAPS=$T  PL_TARGET_DENSITY_PCT=$D  ($(grep -o 'localparam TAPS = [0-9]*' src/project.v))"
(cd test && make -B 2>&1 | grep "TESTS=") | sed 's/^/RTL main: /' | tee -a $L
(cd test && make -B COCOTB_TEST_MODULES=test_bringup 2>&1 | grep "TESTS=") | sed 's/^/RTL bringup: /' | tee -a $L
log "harden start (about 5-15 min)"
./tt/tt_tool.py --create-user-config --pdk gf180mcuD && ./tt/tt_tool.py --harden --pdk gf180mcuD > $OUT/harden.log 2>&1
RC=$?; tail -3 $OUT/harden.log | tee -a $L
if [ $RC -ne 0 ] || [ ! -f runs/wokwi/final/metrics.json ]; then
  log "HARDEN FAILED (exit $RC). Errors:"; grep -iE "error|GPL-0302|suggest" $OUT/harden.log | tail -8 | tee -a $L
  exit 1
fi
cp runs/wokwi/final/metrics.json $OUT/metrics.json
cp runs/wokwi/final/pnl/tt_um_ccen621_5tap.pnl.v test/gate_level_netlist.v
(cd test && make -B $G 2>&1 | grep "TESTS=") | sed 's/^/GL main: /' | tee -a $L
(cd test && make -B $G COCOTB_TEST_MODULES=test_bringup 2>&1 | grep "TESTS=") | sed 's/^/GL bringup: /' | tee -a $L
python3 labs/5tap/compare.py $OUT | tee $OUT/compare.txt
log "done -> $OUT/compare.txt"
