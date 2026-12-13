#!/usr/bin/env bash
# tests/whatif_drisa_rows/run.sh - What if DRISA subarrays had other row counts
# Author: Deyuan Guo
# Date: 11/14/2026
#
# The three DRISA 1T1C variants on dram_DRISA_4Gb (published SALP half) with
# --rows overridden from 128 to 4096, keeping subarrays per bank (so the
# capacity changes), at tr_ratio n = 20, 30, 40 (both tiers). The logic per
# bitline stays fixed, so the subarray overhead falls as 1 / rows.
# Run names: DRISA_<variant>_r<rows>_n<n>.

source "$(dirname "$0")/../common.sh"

DRAM="-dram_spec $CONFIGS/dram/dram_DRISA_4Gb.cfg"

for n in 20 30 40; do
    group "n$n"
    for variant in nor mixed adder; do
        for rows in 128 256 384 512 768 1024 1536 2048 4096; do
            run "DRISA_${variant}_r${rows}_n$n" $DRAM \
                -pim_spec "$CONFIGS/pim/pim_DRISA_1T1C_$variant.cfg" \
                -salp half --rows "$rows" --tr_ratio "$n"
        done
    done
done

summarize
report
collect
