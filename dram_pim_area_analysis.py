#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DRAM PIM Area Analysis

Author: Deyuan Guo
Date: 08/02/2025
"""

from dram_model import DRAM

def analyze_baseline(dram, salp):
    print("================\nPIM: Baseline")
    dram.analyze_pim_components(salp=salp)

def analyze_ComputeDRAM(dram, salp):
    print("================\nPIM: ComputeDRAM")
    dram.analyze_pim_components(salp=salp)

def analyze_SIMDRAM(dram, salp):
    print("================\nPIM: SIMDRAM")
    component1 = dram.PimRowComponent("Row Decoder", num_rows=8, num_gates=2)
    dram.analyze_pim_components(salp=salp, pim_components=[component1])

def analyze_SIMDRAM_DCC(dram, salp):
    print("================\nPIM: SIMDRAM-DCC")
    component1 = dram.PimRowComponent("Row Decoder", num_rows=8, num_gates=2)
    component2 = dram.PimDCCComponent("DCC", num_rows=2)
    dram.analyze_pim_components(salp=salp, pim_components=[component1, component2])

def analyze_ReDRAM(dram, salp):
    print("================\nPIM: ReDRAM")
    component1 = dram.PimRowComponent("Row Decoder", num_rows=8, num_gates=2)
    component2 = dram.PimColumnComponent("VTC-SA", num_transistors=30)
    dram.analyze_pim_components(salp=salp, pim_components=[component1, component2])

def analyze_FlexiDRAM(dram, salp):
    print("================\nPIM: FlexiDRAM")
    component1 = dram.PimRowComponent("Row Decoder", num_rows=5, num_gates=2)
    component2 = dram.PimColumnComponent("VTC-SA", num_transistors=16)
    dram.analyze_pim_components(salp=salp, pim_components=[component1, component2])

def analyze_DRISA_3T1C(dram, salp):
    print("================\nPIM: DRISA 3T1C")
    component1 = dram.PimColumnComponent("SHF", num_gates=1)
    dram.analyze_pim_components(salp=salp, pim_components=[component1])

def analyze_DRISA_1T1C_nor(dram, salp):
    print("================\nPIM: DRISA 1T1C-nor")
    component1 = dram.PimColumnComponent("SHF", num_gates=1)
    component2 = dram.PimColumnComponent("LU-nor", num_gates=5)
    dram.analyze_pim_components(salp=salp, pim_components=[component1, component2])

def analyze_DRISA_1T1C_mixed(dram, salp):
    print("================\nPIM: DRISA 1T1C-mixed")
    component1 = dram.PimColumnComponent("SHF", num_gates=1)
    component2 = dram.PimColumnComponent("LU-mixed", num_gates=8)
    dram.analyze_pim_components(salp=salp, pim_components=[component1, component2])

def analyze_DRISA_1T1C_adder(dram, salp):
    print("================\nPIM: DRISA 1T1C-adder")
    component1 = dram.PimColumnComponent("SHF", num_gates=1)
    component2 = dram.PimColumnComponent("LU-32bit-adder", num_gates=14)  # gates per column
    dram.analyze_pim_components(salp=salp, pim_components=[component1, component2])

def analyze_DRAM_AP(dram, salp):
    print("================\nPIM: DRAM-AP")
    component1 = dram.PimColumnComponent("Bit-serial LU", num_gates=40)
    dram.analyze_pim_components(salp=salp, pim_components=[component1])

def analyze_Fulcrum_INT(dram, salp):
    print("================\nPIM: Fulcrum INT")
    component1 = dram.PimColumnComponent("3x Walkers", num_gates=9)
    component2 = dram.PimSubarrayComponent("ALPU-INT", num_gates=45000)  # consider route impact
    dram.analyze_pim_components(salp=salp, pim_components=[component1, component2])

def analyze_Fulcrum_INT_FP(dram, salp):
    print("================\nPIM: Fulcrum INT+FP")
    component1 = dram.PimColumnComponent("3x Walkers", num_gates=9)
    component2 = dram.PimSubarrayComponent("ALPU-INT+FP", num_gates=90000)  # consider route impact
    dram.analyze_pim_components(salp=salp, pim_components=[component1, component2])


def analyze_pim_area(salp):
    dram = DRAM()
    analyze_baseline(dram, salp)
    analyze_ComputeDRAM(dram, salp)
    analyze_SIMDRAM(dram, salp)
    analyze_SIMDRAM_DCC(dram, salp)
    analyze_ReDRAM(dram, salp)
    analyze_FlexiDRAM(dram, salp)
    analyze_DRISA_1T1C_nor(dram, salp)
    analyze_DRISA_1T1C_mixed(dram, salp)
    analyze_DRISA_1T1C_adder(dram, salp)
    analyze_DRAM_AP(dram, salp)
    analyze_Fulcrum_INT(dram, salp)
    analyze_Fulcrum_INT_FP(dram, salp)

    #dram = DRAM(use_3T1C=True)
    #analyze_DRISA_3T1C(dram, salp)

if __name__ == "__main__":
    # Sweep SALP: subarray-level parallelism
    for salp in [1, 2, 4, 8, 16, 32]:
        print(f"========================================================== SALP = {salp}")
        analyze_pim_area(salp)
