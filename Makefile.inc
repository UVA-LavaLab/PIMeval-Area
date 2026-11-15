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
# Logic transistor area / 1T1C cell area. TR_RATIO sets both tiers;
# TR_RATIO_T1 / TR_RATIO_T2 set one tier. Empty = calib config, CACTI-derived,
# or the default (30).
# Usage: make analyze-pim-single TR_RATIO=20 or TR_RATIO_T1=30 TR_RATIO_T2=60
TR_RATIO    ?=
TR_RATIO_T1 ?=
TR_RATIO_T2 ?=
# Subarray organization override for generic DRAM configs (empty = config).
# KEEP=subarrays (default) keeps subarrays per bank; KEEP=capacity keeps bank capacity.
# Usage: make analyze-pim-single DRAM=dram_DDR4_8Gb_x16_3200 ROWS=256 COLUMNS=2048
ROWS    ?=
COLUMNS ?=
KEEP    ?=

# ---- Optional: calibration configs (configs/calibration/<name>.cfg) ----
# Space-separated names, applied to every run; run-list entries can add more.
# Usage: make analyze-pim CALIB="calib_tier2_6x calib_route_0p5GHz"
CALIB ?= calib_tier2_6x
# ---- Optional: CACTI extraction ----
# 1T1C memory cell area in F^2 for CACTI specs (4 = CACTI default, 6 = commodity DRAM)
# Usage: make analyze-pim MEM_CELL_FF=6
MEM_CELL_FF ?= 6

# =============================================================================
# PIM Area Analysis Configurations
# =============================================================================
# Format: DRAM_CONFIG,PIM_CONFIG,SALP[,CALIB+CALIB...]
# - DRAM_CONFIG: CACTI config name (without .cfg extension)
# - PIM_CONFIG: PIM architecture config name (without .cfg extension)
# - SALP: Uses $(PIM_SALP) variable defined above
# - CALIB: Optional calibration config names joined by '+', added to $(CALIB)
#   (calib_sram_AiM is valid only with CACTI DRAM specs, as used here)

# Original Paper Reproduction (each paper's own DRAM config)
PIM_ANALYSES_ORIGINAL := \
    cacti_DDR4_1Gb_ReDRAM,pim_ReDRAM,full \
    cacti_DDR4_4Gb_DRISA_1T1C,pim_DRISA_1T1C_nor,full \
    cacti_DDR4_4Gb_DRISA_1T1C,pim_DRISA_1T1C_mixed,full \
    cacti_DDR4_4Gb_DRISA_1T1C,pim_DRISA_1T1C_adder,full \
    cacti_DDR4_8Gb_Fulcrum,pim_Fulcrum_int,half \
    cacti_DDR4_8Gb_Fulcrum,pim_Fulcrum_int_fp,half \
    cacti_DDR4_8Gb_PIMbench,pim_DRAM_AP_4reg,half \
    cacti_DDR4_8Gb_PIMbench,pim_Fulcrum_int,half \
    cacti_DDR4_8Gb_PIMbench,pim_BankLevel_int,1 \
    cacti_DDR4_4Gb_AiM,pim_AiM_original,1,calib_tech_AiM+calib_sram_AiM \

# Unified Baseline (DDR4 8Gb)
PIM_ANALYSES_UNIFIED := \
    cacti_DDR4_8Gb_x16_3200,pim_arch_baseline,1 \
    cacti_DDR4_8Gb_x16_3200,pim_ReDRAM,$(PIM_SALP) \
    cacti_DDR4_8Gb_x16_3200,pim_FlexiDRAM,$(PIM_SALP) \
    cacti_DDR4_8Gb_x16_3200,pim_DRISA_1T1C_nor,$(PIM_SALP) \
    cacti_DDR4_8Gb_x16_3200,pim_DRISA_1T1C_mixed,$(PIM_SALP) \
    cacti_DDR4_8Gb_x16_3200,pim_DRISA_1T1C_adder,$(PIM_SALP) \
    cacti_DDR4_8Gb_x16_3200,pim_DRAM_AP_4reg,$(PIM_SALP) \
    cacti_DDR4_8Gb_x16_3200,pim_Fulcrum_int,$(PIM_SALP) \
    cacti_DDR4_8Gb_x16_3200,pim_Fulcrum_int_fp,$(PIM_SALP) \
    cacti_DDR4_8Gb_x16_3200,pim_BankLevel_int,1 \
    cacti_DDR4_8Gb_x16_3200,pim_AiM,1,calib_sram_AiM \

# SALP Sensitivity Sweep (DDR4 8Gb, SALP = 1, 2, 4, 8, 16, 32)
SALP_SWEEP_VALUES := 1 2 4 8 16 32
SALP_SWEEP_PIMS   := pim_DRISA_1T1C_mixed pim_Fulcrum_int pim_AiM
SALP_SWEEP_CALIB_pim_AiM := calib_sram_AiM
PIM_ANALYSES_SALP_SWEEP := $(foreach p,$(SALP_SWEEP_PIMS),$(foreach s,$(SALP_SWEEP_VALUES),cacti_DDR4_8Gb_x16_3200,$(p),$(s),$(SALP_SWEEP_CALIB_$(p))))

