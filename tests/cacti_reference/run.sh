#!/usr/bin/env bash
# tests/cacti_reference/run.sh - CACTI-based reference runs (optional feature)
# Author: Deyuan Guo
# Date: 11/14/2026
#
# DRAM areas and transistor sizes from CACTI, with the tier-2 6x scale
# (calib_tier2_6x) and the AiM tech-node and SRAM calibrations.
# Needs the CACTI JSON results: make cacti (or make test-cacti_reference).

source "$(dirname "$0")/../common.sh"

D=$CACTI_RESULTS
P=$CONFIGS/pim
K=$CONFIGS/calibration
CACTI_ARGS="--mem_cell_ff 6 --calib $K/calib_tier2_6x.cfg"
AIM_SRAM="--calib $K/calib_sram_AiM.cfg"
AIM_TECH="--calib $K/calib_tech_AiM.cfg"

# Original paper setups (each paper's own CACTI config)
group original
run orig_ReDRAM          -dram_spec $D/cacti_DDR4_1Gb_ReDRAM.json     -pim_spec $P/pim_ReDRAM.cfg           -salp full $CACTI_ARGS
run orig_DRISA_nor       -dram_spec $D/cacti_DDR4_4Gb_DRISA_1T1C.json -pim_spec $P/pim_DRISA_1T1C_nor.cfg   -salp full $CACTI_ARGS
run orig_DRISA_mixed     -dram_spec $D/cacti_DDR4_4Gb_DRISA_1T1C.json -pim_spec $P/pim_DRISA_1T1C_mixed.cfg -salp full $CACTI_ARGS
run orig_DRISA_adder     -dram_spec $D/cacti_DDR4_4Gb_DRISA_1T1C.json -pim_spec $P/pim_DRISA_1T1C_adder.cfg -salp full $CACTI_ARGS
run orig_Fulcrum_int     -dram_spec $D/cacti_DDR4_8Gb_Fulcrum.json    -pim_spec $P/pim_Fulcrum_int.cfg      -salp half $CACTI_ARGS
run orig_Fulcrum_int_fp  -dram_spec $D/cacti_DDR4_8Gb_Fulcrum.json    -pim_spec $P/pim_Fulcrum_int_fp.cfg   -salp half $CACTI_ARGS
run orig_DRAM_AP         -dram_spec $D/cacti_DDR4_8Gb_PIMbench.json   -pim_spec $P/pim_DRAM_AP_4reg.cfg     -salp half $CACTI_ARGS
run orig_PIMbench_Fulcrum -dram_spec $D/cacti_DDR4_8Gb_PIMbench.json  -pim_spec $P/pim_Fulcrum_int.cfg      -salp half $CACTI_ARGS
run orig_BankLevel       -dram_spec $D/cacti_DDR4_8Gb_PIMbench.json   -pim_spec $P/pim_BankLevel_int.cfg    -salp 1    $CACTI_ARGS
run orig_AiM             -dram_spec $D/cacti_DDR4_4Gb_AiM.json        -pim_spec $P/pim_AiM_original.cfg     -salp 1    $CACTI_ARGS $AIM_TECH $AIM_SRAM

# Unified baseline (CACTI DDR4 8Gb x16)
U=$D/cacti_DDR4_8Gb_x16_3200.json
group unified
run unified_baseline      -dram_spec $U -pim_spec $P/pim_arch_baseline.cfg     -salp 1    $CACTI_ARGS
run unified_ReDRAM        -dram_spec $U -pim_spec $P/pim_ReDRAM.cfg            -salp half $CACTI_ARGS
run unified_FlexiDRAM     -dram_spec $U -pim_spec $P/pim_FlexiDRAM.cfg         -salp half $CACTI_ARGS
run unified_DRISA_nor     -dram_spec $U -pim_spec $P/pim_DRISA_1T1C_nor.cfg    -salp half $CACTI_ARGS
run unified_DRISA_mixed   -dram_spec $U -pim_spec $P/pim_DRISA_1T1C_mixed.cfg  -salp half $CACTI_ARGS
run unified_DRISA_adder   -dram_spec $U -pim_spec $P/pim_DRISA_1T1C_adder.cfg  -salp half $CACTI_ARGS
run unified_DRAM_AP       -dram_spec $U -pim_spec $P/pim_DRAM_AP_4reg.cfg      -salp half $CACTI_ARGS
run unified_Fulcrum_int   -dram_spec $U -pim_spec $P/pim_Fulcrum_int.cfg       -salp half $CACTI_ARGS
run unified_Fulcrum_int_fp -dram_spec $U -pim_spec $P/pim_Fulcrum_int_fp.cfg   -salp half $CACTI_ARGS
run unified_BankLevel     -dram_spec $U -pim_spec $P/pim_BankLevel_int.cfg     -salp 1    $CACTI_ARGS
run unified_AiM           -dram_spec $U -pim_spec $P/pim_AiM.cfg               -salp 1    $CACTI_ARGS $AIM_SRAM

# SALP sweep (CACTI DDR4 8Gb x16)
group salp_sweep
for k in 1 2 4 8 16 32; do run salp_DRISA_mixed_k$k -dram_spec $U -pim_spec $P/pim_DRISA_1T1C_mixed.cfg -salp $k $CACTI_ARGS; done
for k in 1 2 4 8 16 32; do run salp_Fulcrum_int_k$k -dram_spec $U -pim_spec $P/pim_Fulcrum_int.cfg       -salp $k $CACTI_ARGS; done
for k in 1 2 4 8 16 32; do run salp_AiM_k$k         -dram_spec $U -pim_spec $P/pim_AiM.cfg               -salp $k $CACTI_ARGS $AIM_SRAM; done

summarize
report
