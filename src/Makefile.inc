# Makefile.inc - Configuration lists for PIM Area Model
# Author: Deyuan Guo
# Date: 02/15/2026
#
# This file contains lists that developers may extend locally.
# It is included by the main Makefile.

# =============================================================================
# Yosys RTL Modules (explicit list, in order for analysis output)
# =============================================================================
# Add new RTL modules here. Each module should have:
#   - src/pim_rtl/<module>/<module>.v
#   - src/pim_rtl/<module>/synth.ys
RTL_MODULES := \
    single_latch \
    single_dff \
    drisa_1t1c_nor \
    drisa_1t1c_mixed \
    int_add32 \
    int_mul32 \
    int_mul32_truncated \
    fulcrum_bitwise \
    fulcrum_int_add32 \
    fulcrum_int_mul32 \
    fulcrum_fp_add32 \
    fulcrum_fp_mul32 \
    fulcrum_regfile \
    aim_bf16_mul \
    aim_ex_cmp \
    aim_ma_shifter \
    aim_adder_tree \
    aim_accumulator \
    aim_global_buffer \

# =============================================================================
# PIM Area Analysis Parameters (can be overridden from command line)
# =============================================================================
# PIM SALP can be half, full, or a specific integer
# Usage: make analyze-pim PIM_SALP=full
PIM_SALP ?= half
# Area multiplier for row/col transistors within subarray
# Usage: make analyze-pim PIM_SA_TR_AREA_FACTOR=2.0
PIM_SA_TR_AREA_FACTOR ?= 1.0
# Area multiplier for standard transistors at subarray or higher level
# Usage: make analyze-pim PIM_STD_TR_AREA_FACTOR=2.0
PIM_STD_TR_AREA_FACTOR ?= 4.0
# 1T1C memory cell area in F^2 (4 = CACTI default, 6 = commodity DRAM)
# Usage: make analyze-pim MEM_CELL_FF=6
MEM_CELL_FF ?= 6

# =============================================================================
# PIM Area Analysis Configurations
# =============================================================================
# Format: DRAM_CONFIG,PIM_CONFIG,SALP
# - DRAM_CONFIG: CACTI config name (without .cfg extension)
# - PIM_CONFIG: PIM architecture config name (without .cfg extension)
# - SALP: Uses $(PIM_SALP) variable defined above
PIM_ANALYSES := \
    cacti_DDR4_8Gb_x16_3200,pim_arch_baseline,$(PIM_SALP) \
    cacti_DDR4_1Gb_ReDRAM,pim_ReDRAM,$(PIM_SALP) \
    cacti_DDR4_4Gb_DRISA_1T1C,pim_DRISA_1T1C_nor,$(PIM_SALP) \
    cacti_DDR4_4Gb_DRISA_1T1C,pim_DRISA_1T1C_mixed,$(PIM_SALP) \
    cacti_DDR4_4Gb_DRISA_1T1C,pim_DRISA_1T1C_adder,$(PIM_SALP) \
    cacti_DDR4_8Gb_Fulcrum,pim_Fulcrum_int,$(PIM_SALP) \
    cacti_DDR4_8Gb_Fulcrum,pim_Fulcrum_int_fp,$(PIM_SALP) \
    cacti_DDR4_8Gb_x16_3200,pim_ReDRAM,$(PIM_SALP) \
    cacti_DDR4_8Gb_x16_3200,pim_FlexiDRAM,$(PIM_SALP) \
    cacti_DDR4_8Gb_x16_3200,pim_DRISA_1T1C_nor,$(PIM_SALP) \
    cacti_DDR4_8Gb_x16_3200,pim_DRISA_1T1C_mixed,$(PIM_SALP) \
    cacti_DDR4_8Gb_x16_3200,pim_DRISA_1T1C_adder,$(PIM_SALP) \
    cacti_DDR4_8Gb_x16_3200,pim_Fulcrum_int,$(PIM_SALP) \
    cacti_DDR4_8Gb_x16_3200,pim_Fulcrum_int_fp,$(PIM_SALP) \
    cacti_DDR4_4Gb_AiM,pim_AiM,1 \
