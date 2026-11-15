#!/usr/bin/env bash
# tests/whatif_salp/run.sh - What if more subarrays per bank had PIM logic
# Author: Deyuan Guo
# Date: 11/14/2026
#
# Subarray-level designs on dram_DDR4_4Gb_x8 (32 subarrays per bank) with
# SALP k = 1, 2, 4, 8, 16, 32 at tr_ratio 30 (both tiers). k = 16 (half) is
# the limit for an open-bitline array, where neighbor subarrays share sense
# amplifiers; k = 32 (full) is included for reference. Bank-level designs
# (BankLevel, AiM) do not depend on SALP and run at k = 1 for comparison.
# The overhead is proportional to tr_ratio, so other n scale linearly.
# Run names: <design>_k<k>.

source "$(dirname "$0")/../common.sh"

DRAM="-dram_spec $CONFIGS/dram/dram_DDR4_4Gb_x8.cfg"
N=30

# design  pim_config
SUBARRAY_DESIGNS="
SIMDRAM         pim_SIMDRAM
ReDRAM          pim_ReDRAM
FlexiDRAM       pim_FlexiDRAM
DRISA_nor       pim_DRISA_1T1C_nor
DRISA_mixed     pim_DRISA_1T1C_mixed
DRISA_adder     pim_DRISA_1T1C_adder
DRAM_AP         pim_DRAM_AP_4reg
Fulcrum_int     pim_Fulcrum_int
Fulcrum_int_fp  pim_Fulcrum_int_fp
"

for k in 1 2 4 8 16 32; do
    group "k$k"
    while read -r design pim; do
        [ -n "$design" ] || continue
        run "${design}_k$k" $DRAM -pim_spec "$CONFIGS/pim/$pim.cfg" -salp "$k" --tr_ratio $N
    done <<< "$SUBARRAY_DESIGNS"
done

group bank_level
run BankLevel_k1 $DRAM -pim_spec "$CONFIGS/pim/pim_BankLevel_int.cfg" -salp 1 --tr_ratio $N
run AiM_k1 $DRAM -pim_spec "$CONFIGS/pim/pim_AiM.cfg" -salp 1 --tr_ratio $N

summarize
report
collect
