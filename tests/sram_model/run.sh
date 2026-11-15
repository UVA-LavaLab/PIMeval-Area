#!/usr/bin/env bash
# tests/sram_model/run.sh - SRAM components (sram_bits, sram_ports)
# Author: Deyuan Guo
# Date: 11/14/2026
#
# Checks the SRAM area, sram_bits x eq. T per bit x R[tier] x A_1T1C, on
# dram_DDR4_4Gb_x8 (A_1T1C = 6 x 0.022^2 = 0.002904 um^2, 32 subarrays per
# bank, 8,192 bitlines) with tr_ratio 20 (tier 1) and 40 (tier 2), the
# [sram] calibration override, and the config errors.

source "$(dirname "$0")/../common.sh"

DRAM="-dram_spec $CONFIGS/dram/dram_DDR4_4Gb_x8.cfg"
TOY=$TEST_DIR/pim_sram_toy.cfg
TR="--tr_ratio_t1 20 --tr_ratio_t2 40"

group default
run sram_default $DRAM -pim_spec $TOY -salp 1 $TR
expect sram_default 'SRAM eq\. T per bit: +1RW 4, 2R1W 12 \(default\)'
# 1000 b x 4 = 4000 T; 4000 x 40 x A_1T1C / 32 subarrays = 14.52 um^2 per subarray
expect sram_default 'buf_1rw +BANK +T2 +1 x +4000T = +4000T +14\.52 um\^2 .*\(SRAM 1000 b x 4 eq\. T, 1RW\)'
# Same at tier 1: 4000 x 20 x A_1T1C / 32 = 7.26 um^2
expect sram_default 'buf_t1 +BANK +T1 +1 x +4000T = +4000T +7\.26 um\^2'
# 8192 / 1024 = 8 per subarray; 10 b x 12 = 120 T; 8 x 120 x 20 x A_1T1C = 55.76 um^2
expect sram_default 'buf_2r1w +BL +T1 +8 x +120T = +960T +55\.76 um\^2 .*\(SRAM 10 b x 12 eq\. T, 2R1W\)'

group calib
run sram_calib $DRAM -pim_spec $TOY -salp 1 $TR --calib $TEST_DIR/calib_sram_eq_tr6.cfg
expect sram_calib 'SRAM eq\. T per bit: +1RW 6, 2R1W 12 \(calib_sram_eq_tr6\.cfg\)'
expect sram_calib 'buf_1rw +BANK +T2 +1 x +6000T = +6000T +21\.78 um\^2'
expect sram_calib 'buf_t1 +BANK +T1 +1 x +6000T = +6000T +10\.89 um\^2'
expect sram_calib 'buf_2r1w +BL +T1 +8 x +120T = +960T +55\.76 um\^2'

# Config errors
{ cat $TOY; echo "rtl_module = add_int8"; } > $OUT_DIR/bad_two_sources.cfg   # added to buf_2r1w
run_fails err_two_sources 'sets rtl_module and sram_bits' $DRAM -pim_spec $OUT_DIR/bad_two_sources.cfg
sed '/^sram_ports = 2R1W/d' $TOY > $OUT_DIR/bad_no_ports.cfg
run_fails err_no_ports 'sram_bits and sram_ports go together' $DRAM -pim_spec $OUT_DIR/bad_no_ports.cfg
sed 's/^sram_ports = 2R1W/sram_ports = 3R2W/' $TOY > $OUT_DIR/bad_ports.cfg
run_fails err_bad_ports "sram_ports must be one of 1RW, 2R1W, got '3R2W'" $DRAM -pim_spec $OUT_DIR/bad_ports.cfg
printf '[sram]\nrtl_modules = aim_global_buffer\n' > $OUT_DIR/calib_old_sram.cfg
run_fails err_old_calib 'unknown key\(s\) in \[sram\]: rtl_modules' $DRAM -pim_spec $TOY --calib $OUT_DIR/calib_old_sram.cfg

summarize
echo "  All SRAM model checks passed"
