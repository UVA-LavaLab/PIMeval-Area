#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DRAM PIM Area Verify

Author: Deyuan Guo
Date: 08/02/2025
"""

from dram_model import DRAM
import dram_pim_area_analysis as model

def verify_ReDRAM():
    print("================\nVerify PIM: ReDRAM")
    dram = DRAM(num_banks=16*16,
                num_subarrays_per_bank=4*4,
                num_rows_per_subarray=1024,
                num_columns_per_subarray=256)
    salp = 16  # subarray-level parallelism
    model.analyze_ReDRAM(dram, salp)

    print("Results from Paper:")
    print(f"  Area Increase Ratio (Chip):       Expected 1.14 x")

def verify_DRISA_baseline():
    print("================\nVerify PIM: DRISA Baseline")
    dram = DRAM(num_banks=1024,
                num_subarrays_per_bank=16,
                num_rows_per_subarray=256,
                num_columns_per_subarray=2048)
    salp = 0  # subarray-level parallelism
    model.analyze_baseline(dram, salp)

    print("Results from Paper:")
    print(f"  Area of Chip:                    Expected 60.44 mm^2")

def verify_DRISA_3T1C():
    print("================\nVerify PIM: DRISA 3T1C")
    dram = DRAM(num_banks=256,
                num_subarrays_per_bank=16,
                num_rows_per_subarray=256,
                num_columns_per_subarray=2048,
                use_3T1C=True)
    salp = 16  # subarray-level parallelism
    model.analyze_DRISA_3T1C(dram, salp)

    print("Results from Paper:")
    print(f"  Area of Chip:                    Expected 64.58 mm^2")

def verify_DRISA_1T1C_nor():
    print("================\nVerify PIM: DRISA 1T1C-nor")
    dram = DRAM(num_banks=512,
                num_subarrays_per_bank=16,
                num_rows_per_subarray=256,
                num_columns_per_subarray=2048)
    salp = 16  # subarray-level parallelism
    model.analyze_DRISA_1T1C_nor(dram, salp)

    print("Results from Paper:")
    print(f"  Area of Chip:                    Expected 54.90 mm^2")

def verify_DRISA_1T1C_mixed():
    print("================\nVerify PIM: DRISA 1T1C-mixed")
    dram = DRAM(num_banks=512,
                num_subarrays_per_bank=16,
                num_rows_per_subarray=256,
                num_columns_per_subarray=2048)
    salp = 16  # subarray-level parallelism
    model.analyze_DRISA_1T1C_mixed(dram, salp)

    print("Results from Paper:")
    print(f"  Area of Chip:                    Expected 65.22 mm^2")

def verify_DRISA_1T1C_adder():
    print("================\nVerify PIM: DRISA 1T1C-adder")
    dram = DRAM(num_banks=512,
                num_subarrays_per_bank=16,
                num_rows_per_subarray=256,
                num_columns_per_subarray=2048)
    salp = 16  # subarray-level parallelism
    model.analyze_DRISA_1T1C_adder(dram, salp)

    print("Results from Paper:")
    print(f"  Area of Chip:                    Expected 90.91 mm^2")

def verify_Fulcrum_INT():
    print("================\nVerify PIM: Fulcrum INT")
    dram = DRAM(num_banks=64,
                num_subarrays_per_bank=32,
                num_rows_per_subarray=512,
                num_columns_per_subarray=8192,
                scale_factor=0.59) # technology scaling factor
    salp = 16  # subarray-level parallelism
    model.analyze_Fulcrum_INT(dram, salp)

    print("Results from Paper:")
    print(f"  Area of 8Gb layer:                Expected 34.95 mm^2")
    pct_walkers = 11.26 / 34.95
    print(f"  Area of Walkers:                  Expected 11.26 mm^2  (+{pct_walkers*100:.2f}%)")
    pct_alpu_optimistic = 5.53 / 34.95
    pct_alpu_pessimistic = 7.87 / 34.95
    print(f"  Area of INT ALPU:                 Expected 9.05 ~ 17.09 mm^2  (+{(pct_alpu_optimistic*100):.2f}% ~ {(pct_alpu_pessimistic*100):.2f}%)")
    print(f"  Area of chip:                     Expected 51.74 ~ 54 mm^2")
    pct_overall_optimistic = 1 + (pct_walkers + pct_alpu_optimistic)
    pct_overall_pessimistic = 1 + (pct_walkers + pct_alpu_pessimistic)
    print(f"  Overall Area Increase Ratio:      Expected {pct_overall_optimistic:.2f} ~ {pct_overall_pessimistic:.2f} x")

def verify_Fulcrum_INT_FP():
    print("================\nVerify PIM: Fulcrum INT+FP")
    dram = DRAM(num_banks=64,
                num_subarrays_per_bank=32,
                num_rows_per_subarray=512,
                num_columns_per_subarray=8192,
                scale_factor=0.59) # technology scaling factor
    salp = 16  # subarray-level parallelism
    model.analyze_Fulcrum_INT_FP(dram, salp)

    print("Results from Paper:")
    print(f"  Area of 8Gb layer:                Expected 34.95 mm^2")
    pct_walkers = 11.26 / 34.95
    print(f"  Area of Walkers:                  Expected 11.26 mm^2  (+{pct_walkers*100:.2f}%)")
    pct_alpu_optimistic = 9.05 / 34.95
    pct_alpu_pessimistic = 17.09 / 34.95
    print(f"  Area of INT+FP ALPU:              Expected 9.05 ~ 17.09 mm^2  (+{(pct_alpu_optimistic*100):.2f}% ~ {(pct_alpu_pessimistic*100):.2f}%)")
    print(f"  Area of chip:                     Expected 55.25 ~ 63.3 mm^2")
    pct_overall_optimistic = 1 + (pct_walkers + pct_alpu_optimistic)
    pct_overall_pessimistic = 1 + (pct_walkers + pct_alpu_pessimistic)
    print(f"  Overall Area Increase Ratio:      Expected {pct_overall_optimistic:.2f} ~ {pct_overall_pessimistic:.2f} x")

if __name__ == "__main__":
    verify_ReDRAM()
    verify_DRISA_baseline()
    verify_DRISA_1T1C_nor()
    verify_DRISA_1T1C_mixed()
    verify_DRISA_1T1C_adder()
    verify_Fulcrum_INT()
    verify_Fulcrum_INT_FP()

    #verify_DRISA_3T1C()
