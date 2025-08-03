#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
DRAM Area Model

Author: Deyuan Guo
Date: 08/02/2025
"""

class DRAM:
    """
    DRAM model for PIM area estimation.
    """

    F = 0.000022  # mm
    AREA_1T1C = 6.0 * F * F  # mm^2
    AREA_TRANSISTOR = 0.0001 * 0.0004  # 100nm * 400nm
    RATIO_TRANSISTOR_1T1C = AREA_TRANSISTOR / AREA_1T1C
    RATIO_GATE_TRANSISTOR = 6.0
    RATIO_GATE_1T1C = RATIO_GATE_TRANSISTOR * RATIO_TRANSISTOR_1T1C
    AREA_GATE = AREA_1T1C * RATIO_GATE_1T1C
    RATIO_3T1C_1T1C = 5.0
    RATIO_MEM_SUBARRAY = 0.6  # 60% of subarray area is memory cells
    RATIO_SUBARRAYS_CHIP = 0.7  # 70% of chip area is subarrays
    RATIO_MEM_CHIP = RATIO_MEM_SUBARRAY * RATIO_SUBARRAYS_CHIP

    def __init__(self,
                num_banks=8,
                num_subarrays_per_bank=128,
                num_rows_per_subarray=1024,
                num_columns_per_subarray=8192,
                use_3T1C=False,
                scale_factor=1.0
                ):
        """ Initialize the DRAM model """
        # Note: No sanity checks for now. Parameters should be set correctly.

        self.num_banks = num_banks
        self.num_subarrays_per_bank = num_subarrays_per_bank
        self.num_rows_per_subarray = num_rows_per_subarray
        self.num_columns_per_subarray = num_columns_per_subarray

        self.bits_per_subarray = self.num_rows_per_subarray * self.num_columns_per_subarray
        self.bits_per_bank = self.bits_per_subarray * self.num_subarrays_per_bank
        self.bits_per_chip = self.bits_per_bank * self.num_banks

        self.area_cell = (self.AREA_1T1C * self.RATIO_3T1C_1T1C if use_3T1C else self.AREA_1T1C) * scale_factor
        self.area_transistor = self.AREA_TRANSISTOR * scale_factor
        self.area_gate = self.AREA_GATE * scale_factor
        self.area_of_subarray = self.area_cell * self.bits_per_subarray / self.RATIO_MEM_SUBARRAY
        self.area_of_bank = self.area_of_subarray * self.num_subarrays_per_bank
        self.area_of_chip = self.area_of_bank * self.num_banks / self.RATIO_SUBARRAYS_CHIP

        print(f"DRAM Dimensions:")
        print(f"  Number of Banks:                {self.num_banks:>15d}")
        print(f"  Number of Subarrays per Bank:   {self.num_subarrays_per_bank:>15d}")
        print(f"  Number of Rows per Subarray:    {self.num_rows_per_subarray:>15d}")
        print(f"  Number of Columns per Subarray: {self.num_columns_per_subarray:>15d}")
        print(f"DRAM Capacity:")
        print(f"  Capacity of Subarray:           {self.bits_per_subarray:>15d} bits")
        print(f"  Capacity of Bank:               {self.bits_per_bank:>15d} bits")
        print(f"  Capacity of Chip:               {self.bits_per_chip:>15d} bits")
        print(f"DRAM Area:")
        print(f"  Area of Mem Cell:               {self.area_cell:>15.12f} mm^2")
        print(f"  Area of Subarray:               {self.area_of_subarray:>15.12f} mm^2")
        print(f"  Area of Bank:                   {self.area_of_bank:>15.12f} mm^2")
        print(f"  Area of Chip:                   {self.area_of_chip:>15.12f} mm^2")
        print(f"DRAM Model Parameters:")
        print(f"  Transistor Area Ratio (1T1C):   {self.RATIO_TRANSISTOR_1T1C:>15.3f}")
        print(f"  Gate Area Ratio (1T1C):         {self.RATIO_GATE_1T1C:>15.3f}")
        print(f"  3T1C to 1T1C Area Ratio:        {self.RATIO_3T1C_1T1C:>15.3f}")
        print(f"  Memory Subarray Area Ratio:     {self.RATIO_MEM_SUBARRAY * 100:>15.3f} %")
        print(f"  Subarrays Chip Area Ratio:      {self.RATIO_SUBARRAYS_CHIP * 100:>15.3f} %")
        print(f"  Memory Chip Area Ratio:         {self.RATIO_MEM_CHIP * 100:>15.3f} %")

    class PimComponent:
        """ PIM component base class """
        def __init__(self, name, type="PIM Component"):
            self.name = name
            self.type = type

    class PimDCCComponent(PimComponent):
        """ PIM dual contact cell component class """
        def __init__(self, name, num_rows=0):
            super().__init__(name, "Dual Contact Cell Rows")
            self.num_rows = num_rows

    class PimRowComponent(PimComponent):
        """ PIM row component class """
        def __init__(self, name, num_rows=0, num_transistors=0, num_gates=0):
            super().__init__(name, "Row Component")
            self.num_rows = num_rows
            self.num_transistors = num_transistors
            self.num_gates = num_gates

    class PimColumnComponent(PimComponent):
        """ PIM column component class """
        def __init__(self, name, num_cells=0, num_transistors=0, num_gates=0):
            super().__init__(name, "Column Component")
            self.num_cells = num_cells  # equivalent row height
            self.num_transistors = num_transistors
            self.num_gates = num_gates

    class PimSubarrayComponent(PimComponent):
        """ PIM subarray component class """
        def __init__(self, name, num_transistors=0, num_gates=0):
            super().__init__(name, "Subarray Component")
            self.num_transistors = num_transistors
            self.num_gates = num_gates

    def analyze_pim_components(self, salp=0, pim_components=[]):
        """ Analyze PIM components in the DRAM model """
        # Note: No sanity checks for now. Parameters should be set correctly.
        num_pim_subarrays_per_bank = salp  # subarray-level parallelism

        # Analyze the area of PIM components
        print(f"PIM Subarray Area Analysis:")
        subarray_area_increase = 0.0
        for component in pim_components:
            if isinstance(component, self.PimDCCComponent):
                # Each DCC row replaces two 1T1C rows, and double the width of entire mat
                area_increase = self.area_cell * self.bits_per_subarray * (2.0 - 1.0)
                print(f"  {component.name + ' -- ' + component.type:<39} {area_increase / self.area_of_subarray * 100:>7.3f} %")
                subarray_area_increase += area_increase
            elif isinstance(component, self.PimRowComponent):
                # Row components
                area_increase = component.num_rows * (component.num_transistors * self.area_transistor + component.num_gates * self.area_gate)
                print(f"  {component.name + ' -- ' + component.type:<39} {area_increase / self.area_of_subarray * 100:>7.3f} %")
                subarray_area_increase += area_increase
            elif isinstance(component, self.PimColumnComponent):
                # Column components
                area_increase = self.num_columns_per_subarray * (component.num_cells * self.area_cell + component.num_transistors * self.area_transistor + component.num_gates * self.area_gate)
                print(f"  {component.name + ' -- ' + component.type:<39} {area_increase / self.area_of_subarray * 100:>7.3f} %")
                subarray_area_increase += area_increase
            elif isinstance(component, self.PimSubarrayComponent):
                # Subarray components
                area_increase = component.num_transistors * self.area_transistor + component.num_gates * self.area_gate
                print(f"  {component.name + ' -- ' + component.type:<39} {area_increase / self.area_of_subarray * 100:>7.3f} %")
                subarray_area_increase += area_increase
            else:
                print(f"  {component.name + ' -- ' + component.type:<39} UNKNOWN")


        # Calculate the area of PIM components
        area_of_pim_subarray = self.area_of_subarray + subarray_area_increase
        area_of_pim_bank = self.area_of_bank + subarray_area_increase * num_pim_subarrays_per_bank
        #area_of_pim_chip = area_of_pim_bank * self.num_banks / self.RATIO_SUBARRAYS_CHIP
        area_of_pim_chip = self.area_of_chip + subarray_area_increase * num_pim_subarrays_per_bank * self.num_banks

        print(f"PIM Area Summary:")
        print(f"  Num PIM Subarrays per Bank:     {num_pim_subarrays_per_bank:>15d}")
        print(f"  Area of Subarray:               {area_of_pim_subarray:>15.12f} mm^2")
        print(f"  Area of Bank:                   {area_of_pim_bank:>15.12f} mm^2")
        print(f"  Area of Chip:                   {area_of_pim_chip:>15.12f} mm^2")
        print(f"  Area Increase Ratio (Subarray): {area_of_pim_subarray / self.area_of_subarray:>15.2f} x")
        print(f"  Area Increase Ratio (Chip):     {area_of_pim_chip / self.area_of_chip:>15.2f} x")
