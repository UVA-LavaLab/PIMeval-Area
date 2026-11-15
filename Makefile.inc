# Makefile.inc - Configuration lists for PIM Area Model
# Author: Deyuan Guo
# Date: 02/15/2026
#
# This file contains lists that developers may extend locally.
# It is included by flow.mk.

# =============================================================================
# Yosys RTL Modules (explicit list, in order for analysis output)
# =============================================================================
# Add new RTL modules here. Each module should have:
#   - rtl/<family>/<module>/<module>.v
#   - rtl/<family>/<module>/synth.ys
RTL_MODULES := \
    common/single_latch \
    common/single_dff \
    common/add_int8 \
    common/add_int16 \
    common/add_int32 \
    common/mul_int8 \
    common/mul_int8_truncated \
    common/mul_int16 \
    common/mul_int16_truncated \
    common/mul_int32 \
    common/mul_int32_truncated \
    drisa/drisa_1t1c_nor \
    drisa/drisa_1t1c_mixed \
    dram_ap/dram_ap_4reg \
    fulcrum/fulcrum_bitwise \
    fulcrum/fulcrum_int_add32 \
    fulcrum/fulcrum_int_mul32 \
    fulcrum/fulcrum_fp_add32 \
    fulcrum/fulcrum_fp_mul32 \
    fulcrum/fulcrum_regfile \
    aim/aim_bf16_mul \
    aim/aim_ex_cmp \
    aim/aim_ma_shifter \
    aim/aim_adder_tree \
    aim/aim_accumulator \
    aim/aim_global_buffer \

# =============================================================================
# analyze-pim-single parameters (can be overridden from command line)
# =============================================================================
# The batch runs and studies are in tests/<name>/run.sh (make test).
# PIM and DRAM config names (configs/pim/, configs/dram/ or a cacti_* result)
PIM  ?= pim_DRISA_1T1C_nor
DRAM ?= dram_DDR4_4Gb_x8
# Subarray-level parallelism: half, full, or a specific integer
SALP ?= 1
# Logic transistor area / 1T1C cell area. TR_RATIO sets both tiers;
# TR_RATIO_T1 / TR_RATIO_T2 set one tier. Empty = the default (30).
# Usage: make analyze-pim-single TR_RATIO=20 or TR_RATIO_T1=30 TR_RATIO_T2=60
TR_RATIO    ?=
TR_RATIO_T1 ?=
TR_RATIO_T2 ?=
# What-if subarray shape override for analyze-pim-single (empty = DRAM config).
# KEEP=subarrays (default) keeps subarrays per bank; KEEP=capacity keeps bank capacity.
# Usage: make analyze-pim-single DRAM=dram_DRISA_4Gb ROWS=1024
ROWS     ?=
BITLINES ?=
KEEP     ?=

# ---- Optional: calibration configs (configs/calibration/<name>.cfg) ----
# Space-separated names. None by default.
# Usage: make analyze-pim-single CALIB="calib_route_0p5GHz"
CALIB ?=
# ---- Optional: CACTI extraction (make cacti; DRAM=cacti_* in analyze-pim-single) ----
# 1T1C memory cell area in F^2 for CACTI specs (4 = CACTI default, 6 = commodity DRAM)
MEM_CELL_FF ?= 6

