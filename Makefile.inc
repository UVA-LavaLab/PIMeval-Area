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
# PIM Area Analysis Parameters (can be overridden from command line)
# =============================================================================
# PIM SALP can be half, full, or a specific integer
# Usage: make analyze-pim PIM_SALP=1
PIM_SALP ?= half
# Logic transistor area / 1T1C cell area, the same for every run. TR_RATIO sets
# both tiers; TR_RATIO_T1 / TR_RATIO_T2 set one tier. Empty = the default (30).
# Usage: make analyze-pim TR_RATIO=20 or TR_RATIO_T1=30 TR_RATIO_T2=60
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
# Space-separated names, applied to every run; run-list entries can add more.
# None by default. Usage: make analyze-pim CALIB="calib_route_0p5GHz"
CALIB ?=
# ---- Optional: CACTI extraction (make cacti; DRAM=cacti_* in analyze-pim-single) ----
# 1T1C memory cell area in F^2 for CACTI specs (4 = CACTI default, 6 = commodity DRAM)
MEM_CELL_FF ?= 6

# =============================================================================
# PIM Area Analysis Configurations (generic DRAM configs, configs/dram/)
# =============================================================================
# Format: DRAM_CONFIG,PIM_CONFIG,SALP[,CALIB+CALIB...]
# - DRAM_CONFIG: DRAM config name in configs/dram/ (without .cfg extension)
# - PIM_CONFIG: PIM architecture config name (without .cfg extension)
# - SALP: N, half, or full; $(PIM_SALP) is defined above
# - CALIB: Optional calibration config names joined by '+', added to $(CALIB)
# CACTI-based reference runs are in tests/cacti_reference/run.sh (make cacti).

# Original setups (each paper's own DRAM organization and SALP)
PIM_ANALYSES_ORIGINAL := \
    dram_DDR4_4Gb_x8,pim_SIMDRAM,1 \
    dram_ReDRAM_1Gb,pim_ReDRAM,full \
    dram_DRISA_4Gb,pim_DRISA_1T1C_nor,full \
    dram_DRISA_4Gb,pim_DRISA_1T1C_mixed,full \
    dram_DRISA_4Gb,pim_DRISA_1T1C_adder,full \
    dram_DDR4_4Gb_x8,pim_DRAM_AP_4reg,half \
    dram_DDR4_4Gb_x8,pim_BankLevel_int,1 \
    dram_Fulcrum_8Gb,pim_Fulcrum_int,half \
    dram_Fulcrum_8Gb,pim_Fulcrum_int_fp,half \
    dram_DDR4_4Gb_x8,pim_AiM,1 \

# Unified baseline (DDR4 4Gb x8: banks of 32 subarrays of 1024 x 8192)
PIM_ANALYSES_UNIFIED := \
    dram_DDR4_4Gb_x8,pim_arch_baseline,1 \
    dram_DDR4_4Gb_x8,pim_SIMDRAM,$(PIM_SALP) \
    dram_DDR4_4Gb_x8,pim_ReDRAM,$(PIM_SALP) \
    dram_DDR4_4Gb_x8,pim_FlexiDRAM,$(PIM_SALP) \
    dram_DDR4_4Gb_x8,pim_DRISA_1T1C_nor,$(PIM_SALP) \
    dram_DDR4_4Gb_x8,pim_DRISA_1T1C_mixed,$(PIM_SALP) \
    dram_DDR4_4Gb_x8,pim_DRISA_1T1C_adder,$(PIM_SALP) \
    dram_DDR4_4Gb_x8,pim_DRAM_AP_4reg,$(PIM_SALP) \
    dram_DDR4_4Gb_x8,pim_Fulcrum_int,$(PIM_SALP) \
    dram_DDR4_4Gb_x8,pim_Fulcrum_int_fp,$(PIM_SALP) \
    dram_DDR4_4Gb_x8,pim_BankLevel_int,1 \
    dram_DDR4_4Gb_x8,pim_AiM,1 \

# SALP sensitivity sweep on the unified baseline, up to half the subarrays
# (alternate subarrays in an open-bitline array)
SALP_SWEEP_VALUES := 1 2 4 8 16
SALP_SWEEP_PIMS   := pim_DRISA_1T1C_mixed pim_Fulcrum_int pim_AiM
PIM_ANALYSES_SALP_SWEEP := $(foreach p,$(SALP_SWEEP_PIMS),$(foreach s,$(SALP_SWEEP_VALUES),dram_DDR4_4Gb_x8,$(p),$(s)))

