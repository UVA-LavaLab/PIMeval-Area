#!/usr/bin/env bash
# tests/whatif_aim_tech/run.sh - What if AiM's tier-2 logic used another node
# Author: Deyuan Guo
# Date: 11/14/2026
#
# AiM on dram_DDR4_4Gb_x8 (SALP 1) with 18 nm memory cells and peripheral
# (tier-2) logic at 18, 22, 28, 40, 50 nm; tier-2 transistor area scales by
# (peripheral_tech_nm / 18)^2. 50 nm matches configs/calibration/
# calib_tech_AiM.cfg (AiM, ISSCC 2022). tr_ratio n = 20, 30, 40 (both tiers).
# The calibration configs are generated in outputs/.
# Run names: AiM_p<peripheral_nm>_n<n>.

source "$(dirname "$0")/../common.sh"

DRAM="-dram_spec $CONFIGS/dram/dram_DDR4_4Gb_x8.cfg"
PIM="-pim_spec $CONFIGS/pim/pim_AiM.cfg"
NODES="18 22 28 40 50"

for nm in $NODES; do
    printf '[tech_node]\ndram_tech_nm = 18\nperipheral_tech_nm = %s\n' "$nm" \
        > "$OUT_DIR/calib_tech_p$nm.cfg"
done

for n in 20 30 40; do
    group "n$n"
    for nm in $NODES; do
        run "AiM_p${nm}_n$n" $DRAM $PIM -salp 1 --tr_ratio "$n" \
            --calib "$OUT_DIR/calib_tech_p$nm.cfg"
    done
done

summarize
report
collect
