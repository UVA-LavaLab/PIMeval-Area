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

# =============================================================================
# PIM Area Analysis Configurations
# =============================================================================
# Format: DRAM_CONFIG,PIM_CONFIG,SALP
# - DRAM_CONFIG: CACTI config name (without .cfg extension)
# - PIM_CONFIG: PIM architecture config name (without .cfg extension)
# - SALP: Subarray-level parallelism (half of #subarray by default)
PIM_ANALYSES := \
    cacti_DDR4_8Gb_x16_3200,pim_arch_baseline,half \
    cacti_DDR4_1Gb_ReDRAM,pim_ReDRAM,half \
    cacti_DDR4_4Gb_DRISA_1T1C,pim_DRISA_1T1C_nor,half \
    cacti_DDR4_4Gb_DRISA_1T1C,pim_DRISA_1T1C_mixed,half \
    cacti_DDR4_4Gb_DRISA_1T1C,pim_DRISA_1T1C_adder,half \
    cacti_DDR4_8Gb_Fulcrum,pim_Fulcrum_int,half \
    cacti_DDR4_8Gb_Fulcrum,pim_Fulcrum_int_fp,half \
    cacti_DDR4_8Gb_x16_3200,pim_ReDRAM,half \
    cacti_DDR4_8Gb_x16_3200,pim_FlexiDRAM,half \
    cacti_DDR4_8Gb_x16_3200,pim_DRISA_1T1C_nor,half \
    cacti_DDR4_8Gb_x16_3200,pim_DRISA_1T1C_mixed,half \
    cacti_DDR4_8Gb_x16_3200,pim_DRISA_1T1C_adder,half \
    cacti_DDR4_8Gb_x16_3200,pim_Fulcrum_int,half \
    cacti_DDR4_8Gb_x16_3200,pim_Fulcrum_int_fp,half \
