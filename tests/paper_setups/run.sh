#!/usr/bin/env bash
# tests/paper_setups/run.sh - Each PIM design on its own paper's DRAM setup
# Author: Deyuan Guo
# Date: 11/14/2026
#
# Every design that publishes a DRAM organization, on that organization and
# its paper's SALP, at tr_ratio n = 20, 30, 40 (both tiers). FlexiDRAM has no
# published organization and ReDRAM no published SALP; see unified_bank.
# SIMDRAM publishes no SALP either; its SALP 1 is a placeholder, and its
# counted area is zero at any SALP.
# Run names: <design>_n<n>.

source "$(dirname "$0")/../common.sh"

# design  dram_config  pim_config  salp
SETUPS="
SIMDRAM         dram_DDR4_4Gb_x8   pim_SIMDRAM           1
DRISA_nor       dram_DRISA_4Gb     pim_DRISA_1T1C_nor    half
DRISA_mixed     dram_DRISA_4Gb     pim_DRISA_1T1C_mixed  half
DRISA_adder     dram_DRISA_4Gb     pim_DRISA_1T1C_adder  half
DRAM_AP         dram_DDR4_4Gb_x8   pim_DRAM_AP_4reg      half
BankLevel       dram_DDR4_4Gb_x8   pim_BankLevel_int     1
Fulcrum_int     dram_Fulcrum_8Gb   pim_Fulcrum_int       half
Fulcrum_int_fp  dram_Fulcrum_8Gb   pim_Fulcrum_int_fp    half
AiM             dram_DDR4_4Gb_x8   pim_AiM               1
"

for n in 20 30 40; do
    group "n$n"
    while read -r design dram pim salp; do
        [ -n "$design" ] || continue
        run "${design}_n$n" -dram_spec "$CONFIGS/dram/$dram.cfg" \
            -pim_spec "$CONFIGS/pim/$pim.cfg" -salp "$salp" --tr_ratio "$n"
    done <<< "$SETUPS"
done

summarize
report
collect
