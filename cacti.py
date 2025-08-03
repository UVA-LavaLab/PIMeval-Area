#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CACTI Area Breakdown

Author: Deyuan Guo
Date: 08/02/2025
"""

class Model:
    def __init__(self, die_area,
                 num_banks, num_subarrays, num_rows, num_cols,
                 core_area, mem_area, wl_driver_area, sa_area
                 ):
        self.die_area = die_area
        self.num_banks = num_banks
        self.num_subarrays = num_subarrays
        self.num_rows = num_rows
        self.num_cols = num_cols
        self.core_area = core_area
        self.mem_area = mem_area
        self.wl_driver_area = wl_driver_area
        self.sa_area = sa_area

    def analyze(self):
        print(f"Unit-----------------: mm^2")
        print(f"DRAM die area (tool) : {self.die_area}")
        print(f"Num banks            : {self.num_banks}")
        print(f"Num subarrays        : {self.num_subarrays}")
        print(f"Num rows / subarray  : {self.num_rows}")
        print(f"Num cols / subarray  : {self.num_cols}")
        print(f"DRAM core area       : {self.core_area} ({self.core_area / self.die_area * 100:.2f}% of die)")
        print(f"DRAM mem cell area   : {self.mem_area} ({self.mem_area / self.core_area * 100:.2f}% of core)")
        print(f"Local WL driver      : {self.wl_driver_area} ({self.wl_driver_area / self.core_area * 100:.2f}% of core)")
        print(f"Sense amp            : {self.sa_area} ({self.sa_area / self.core_area * 100:.2f}% of core)")
        other_area = self.core_area - self.mem_area - self.wl_driver_area - self.sa_area
        print(f"Other core area      : {other_area} ({other_area / self.core_area * 100:.2f}% of core)")
        print(f"Area efficiency      : {self.mem_area / self.die_area * 100:.4f}%  -->  mem area / die area")
        print(f"Unit-----------------: um^2")
        subarray_area = self.core_area / self.num_banks / self.num_subarrays * 1000000
        subarray_mem_area = self.mem_area / self.num_banks / self.num_subarrays * 1000000
        subarray_wl_area = self.wl_driver_area / self.num_banks / self.num_subarrays * 1000000
        subarray_sa_area = self.sa_area / self.num_banks / self.num_subarrays * 1000000
        print(f"Subarray area        : {subarray_area}")
        print(f"Subarray mem area    : {subarray_mem_area}")
        print(f"Subarray wl area     : {subarray_wl_area}")
        print(f"Subarray sa area     : {subarray_sa_area}")
        mem_cell_area = subarray_mem_area / self.num_rows / self.num_cols
        print(f"Mem cell area        : {mem_cell_area}")
        print(f"WL/row area          : {subarray_wl_area / self.num_rows}")
        print(f"WL/row area/mem-cell : {subarray_wl_area / self.num_rows / mem_cell_area}")
        sa_per_col_area = subarray_sa_area / self.num_cols
        print(f"SA/col area          : {sa_per_col_area}")
        print(f"SA / mem-cell ratio  : {sa_per_col_area / mem_cell_area}")
        print(f"#Transistors / SA    : {8}")
        print(f"Tr / mem area ratio  : {sa_per_col_area / 8 / mem_cell_area}")

def analyze_1():
    """ CACTI: Samsung 2Gb 80nm DDR2 """
    print('-------------------------')
    print('Samsung 2Gb 80nm DDR2:')
    model = Model(
            198.336,
            16, 4096, 512, 64,
            143.478, 84.3961, 40.9221, 13.8278
            )
    model.analyze()

def analyze_2():
    """ CACTI: Micron 1Gb 78nm DDR3 """
    print('-------------------------')
    print('Micron 1Gb 78nm DDR3')
    model = Model(
            101.992,
            8, 256, 512, 1024,
            72.5955, 45.226, 12.4504, 11.394
            )
    model.analyze()

if __name__ == '__main__':
    analyze_1()
    analyze_2()
