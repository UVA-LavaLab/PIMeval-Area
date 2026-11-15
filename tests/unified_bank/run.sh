#!/usr/bin/env bash
# tests/unified_bank/run.sh - All PIM designs on one DRAM setup
# Author: Deyuan Guo
# Date: 11/14/2026
#
# Every design on dram_DDR4_4Gb_x8 (banks of 32 subarrays of 1024 x 8192) with
# SALP 1, at tr_ratio n = 20, 30, 40 (both tiers). With SALP 1, a bank holds
# one subarray's worth of subarray-level logic, so subarray-level and
# bank-level designs compare on the same bank. pim_arch_baseline is the
# template config. Run names: <design>_n<n>.

source "$(dirname "$0")/../common.sh"

DRAM="-dram_spec $CONFIGS/dram/dram_DDR4_4Gb_x8.cfg"

# design  pim_config
DESIGNS="
SIMDRAM         pim_SIMDRAM
ReDRAM          pim_ReDRAM
FlexiDRAM       pim_FlexiDRAM
DRISA_nor       pim_DRISA_1T1C_nor
DRISA_mixed     pim_DRISA_1T1C_mixed
DRISA_adder     pim_DRISA_1T1C_adder
DRAM_AP         pim_DRAM_AP_4reg
Fulcrum_int     pim_Fulcrum_int
Fulcrum_int_fp  pim_Fulcrum_int_fp
BankLevel       pim_BankLevel_int
AiM             pim_AiM
arch_baseline   pim_arch_baseline
"

for n in 20 30 40; do
    group "n$n"
    while read -r design pim; do
        [ -n "$design" ] || continue
        run "${design}_n$n" $DRAM -pim_spec "$CONFIGS/pim/$pim.cfg" -salp 1 --tr_ratio "$n"
    done <<< "$DESIGNS"
done

summarize
report
collect
