#!/usr/bin/env bash
# tests/whatif_tier2/run.sh - What if tier-2 logic costs more than tier-1 logic
# Author: Deyuan Guo
# Date: 11/14/2026
#
# All designs on dram_DDR4_4Gb_x8 with tier-1 tr_ratio n1 = 30 and tier-2
# tr_ratio n2 = 30, 45, 60, 90, 120 (1x to 4x). Subarray-level designs run at
# SALP k = 1 and 16; bank-level designs (BankLevel, AiM) at k = 1. Designs
# without tier-2 logic stay flat. runs.csv has the tier-2 transistor share.
# Run names: <design>_k<k>_t2_<n2>.

source "$(dirname "$0")/../common.sh"

DRAM="-dram_spec $CONFIGS/dram/dram_DDR4_4Gb_x8.cfg"
N1=30

# design  pim_config  salp values
DESIGNS="
SIMDRAM         pim_SIMDRAM           1 16
ReDRAM          pim_ReDRAM            1 16
FlexiDRAM       pim_FlexiDRAM         1 16
DRISA_nor       pim_DRISA_1T1C_nor    1 16
DRISA_mixed     pim_DRISA_1T1C_mixed  1 16
DRISA_adder     pim_DRISA_1T1C_adder  1 16
DRAM_AP         pim_DRAM_AP_4reg      1 16
Fulcrum_int     pim_Fulcrum_int       1 16
Fulcrum_int_fp  pim_Fulcrum_int_fp    1 16
BankLevel       pim_BankLevel_int     1
AiM             pim_AiM               1
"

for n2 in 30 45 60 90 120; do
    group "t2_$n2"
    while read -r design pim salps; do
        [ -n "$design" ] || continue
        for k in $salps; do
            run "${design}_k${k}_t2_$n2" $DRAM -pim_spec "$CONFIGS/pim/$pim.cfg" -salp "$k" \
                --tr_ratio_t1 $N1 --tr_ratio_t2 "$n2"
        done
    done <<< "$DESIGNS"
done

summarize
report
collect
