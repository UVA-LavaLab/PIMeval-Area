#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PIM Area Model - Analyze PIM architecture area overhead.

Copyright (c) 2025-2026 University of Virginia
This file is licensed under the MIT License.
See the LICENSE file in the root of this repository for more details.

This script estimates the area overhead of Processing-In-Memory (PIM)
components based on DRAM specifications from CACTI and PIM architecture
configurations.

Usage:
    analyze_pim_area.py -dram_spec <cacti.json> -pim_spec <pim.cfg> [-salp N|half|full]

Example:
    analyze_pim_area.py \
        -dram_spec results_analysis/cacti_DDR4_4Gb_DRISA_1T1C.json \
        -pim_spec configs_pim_arch/pim_DRISA_1T1C_nor.cfg \
        -salp 1

SALP options:
    N     - Specific number of subarrays with PIM per bank
    half  - Half of subarrays in a bank have PIM
    full  - All subarrays in a bank have PIM (may not be feasible for open-bitline DRAM)

Author: Deyuan Guo
Date: 02/15/2026
"""

import argparse
import configparser
import json
import os
import re
import sys

# =============================================================================
# Default values (fallbacks when CACTI data is unavailable)
# =============================================================================
DEFAULT_CELL_AREA_F2 = 4.0              # DRAM cell area in F^2 (placeholder for non-1T1C)
DEFAULT_LOGIC_TR_1T1C_RATIO = 12.0      # Logic transistor area / 1T1C cell area
DEFAULT_STD_LOGIC_TR_1T1C_RATIO = 45.0  # Std logic transistor area / 1T1C cell area
DEFAULT_MCELL_TO_DIE_RATIO = 0.45       # Memory cell area / die area
DEFAULT_CORE_TO_DIE_RATIO = 0.75        # Core (subarray) area / die area


class PimAreaModel:
    """PIM Area Model for estimating area overhead."""

    def __init__(self):
        # Command line arguments
        self.dram_spec_path = ''
        self.pim_spec_path = ''
        self.yosys_results_path = ''
        self.output_path = ''
        self.salp = 1  # Will be resolved to numeric value after reading DRAM spec
        self.salp_str = '1'  # Original string value for display
        self.sa_tr_area_factor = 1.0   # Area multiplier for row/col transistors
        self.std_tr_area_factor = 4.0  # Area multiplier for std transistors

        # DRAM parameters (from CACTI JSON)
        self.dram = {
            # Memory cell parameters
            'tech_size_nm': 0,
            'dram_cell_area_F2': 0.0,
            'dram_cell_area_um2': 0.0,
            # DRAM dimensions
            'num_banks': 0,
            'num_subarrays_per_bank': 0,
            'rows_in_subarray': 0,
            'columns_in_subarray': 0,
            # DRAM area breakdown
            'cell_area_mm2': 0.0,           # Total 1T1C cell area
            'core_area_mm2': 0.0,           # Total subarray area
            'die_area_mm2': 0.0,            # Total chip area
            # Logic transistor areas
            'logic_tr_area_um2': 0.0,       # For row/column-specific logic
            'std_logic_tr_area_um2': 0.0,   # For subarray/higher-level logic
        }

        # PIM architecture
        self.pim_name = ''
        self.pim_memory_cell_F2 = None  # Override from config, or use CACTI value
        self.pim_components = []

        # Yosys transistor counts cache
        self.yosys_transistor_counts = {}

    def parse_args(self, args):
        """Parse command line arguments."""
        parser = argparse.ArgumentParser(
            description='PIM Area Model - Estimate PIM architecture area overhead.')
        parser.add_argument('-dram_spec', type=str, required=True,
                            help='CACTI JSON output file (e.g., results_analysis/cacti_*.json)')
        parser.add_argument('-pim_spec', type=str, required=True,
                            help='PIM architecture config file (e.g., configs_pim_arch/pim_*.cfg)')
        parser.add_argument('-yosys_results', type=str, default='',
                            help='Yosys transistor results file (default: auto-detect)')
        parser.add_argument('-salp', type=str, default='1',
                            help='Subarray-level parallelism: N, half, or full (default: 1)')
        parser.add_argument('-sa_tr_area_factor', type=float, default=1.0,
                            help='Area multiplier for row/col transistors within subarray (default: 1.0)')
        parser.add_argument('-std_tr_area_factor', type=float, default=4.0,
                            help='Area multiplier for standard transistors at subarray or higher level (default: 4.0)')
        parser.add_argument('-o', '--output', type=str, default='',
                            help='Output file path (default: stdout)')

        parsed = parser.parse_args(args)

        self.dram_spec_path = parsed.dram_spec
        self.pim_spec_path = parsed.pim_spec
        self.yosys_results_path = parsed.yosys_results
        self.salp_str = parsed.salp.lower()
        self.sa_tr_area_factor = parsed.sa_tr_area_factor
        self.std_tr_area_factor = parsed.std_tr_area_factor
        self.output_path = parsed.output

        # Auto-detect yosys results path
        if not self.yosys_results_path:
            # Try to find it relative to dram_spec
            base_dir = os.path.dirname(self.dram_spec_path)
            candidate = os.path.join(base_dir, 'transistor_results.log')
            if os.path.exists(candidate):
                self.yosys_results_path = candidate

    def read_dram_spec(self):
        """Read DRAM specifications from CACTI JSON output."""
        if not os.path.exists(self.dram_spec_path):
            raise FileNotFoundError(f"DRAM spec file not found: {self.dram_spec_path}")

        with open(self.dram_spec_path, 'r') as f:
            data = json.load(f)

        params = data.get('params', {})
        derived = data.get('derived', {})

        # Memory cell parameters
        self.dram['tech_size_nm'] = params.get('tech_size_nm', 22)
        self.dram['dram_cell_area_F2'] = derived.get('dram_cell_area_F2', DEFAULT_CELL_AREA_F2)
        self.dram['dram_cell_area_um2'] = derived.get('dram_cell_area_um2', 0.0)
        # DRAM dimensions
        self.dram['num_banks'] = params.get('num_banks', 8)
        self.dram['rows_in_subarray'] = params.get('rows_in_subarray', 1024)
        self.dram['columns_in_subarray'] = params.get('page_size_bits', 8192)
        # DRAM area breakdown
        self.dram['cell_area_mm2'] = params.get('dram_cell_area_mm2', 0.0)
        self.dram['core_area_mm2'] = params.get('dram_core_area_mm2', 0.0)
        self.dram['die_area_mm2'] = params.get('dram_area_per_die_mm2', 0.0)
        # Logic transistor areas
        self.dram['logic_tr_area_um2'] = derived.get('logic_tr_area_um2', 0.0)
        self.dram['std_logic_tr_area_um2'] = derived.get('std_logic_tr_area_um2', 0.0)

        # Calculate subarrays per bank from total size and bank count
        total_size_Gb = params.get('total_memory_size_Gb', 8.0)
        total_bits = total_size_Gb * 1024 * 1024 * 1024
        bits_per_subarray = self.dram['rows_in_subarray'] * self.dram['columns_in_subarray']
        bits_per_bank = total_bits / self.dram['num_banks']
        self.dram['num_subarrays_per_bank'] = int(bits_per_bank / bits_per_subarray)

    def read_yosys_results(self):
        """Read Yosys transistor counts from log file."""
        if not self.yosys_results_path or not os.path.exists(self.yosys_results_path):
            return

        with open(self.yosys_results_path, 'r') as f:
            content = f.read()

        # Parse format: "=== module_name ===" followed by "TOTAL : N transistors"
        pattern = r'=== (\w+) ===.*?TOTAL\s+:\s+(\d+) transistors'
        matches = re.findall(pattern, content, re.DOTALL)

        for module_name, transistor_count in matches:
            self.yosys_transistor_counts[module_name] = int(transistor_count)

    def read_pim_spec(self):
        """Read PIM architecture specification from config file."""
        if not os.path.exists(self.pim_spec_path):
            raise FileNotFoundError(f"PIM spec file not found: {self.pim_spec_path}")

        config = configparser.ConfigParser()
        config.read(self.pim_spec_path)

        for section in config.sections():
            if section == 'PIM':
                self.pim_name = config.get(section, 'name', fallback='Unknown')
                if config.has_option(section, 'memory_cell_F2'):
                    self.pim_memory_cell_F2 = config.getfloat(section, 'memory_cell_F2')
            elif section.startswith('component:'):
                name = section.split(':', 1)[1]
                comp_type = config.get(section, 'type', fallback='unknown')

                component = {
                    'name': name,
                    'type': comp_type,
                    'num_transistors': 0,
                }

                # Get transistor count - either explicit or from RTL module
                if config.has_option(section, 'rtl_module'):
                    rtl_module = config.get(section, 'rtl_module')
                    if rtl_module in self.yosys_transistor_counts:
                        component['num_transistors'] = self.yosys_transistor_counts[rtl_module]
                        component['rtl_module'] = rtl_module
                    else:
                        print(f"Warning: RTL module '{rtl_module}' not found in Yosys results",
                              file=sys.stderr)
                elif config.has_option(section, 'num_transistors_per_feature'):
                    component['num_transistors'] = config.getint(section, 'num_transistors_per_feature')

                # Get scaling factors based on component type
                if comp_type == 'column_specific':
                    component['num_columns_per_feature'] = config.getfloat(
                        section, 'num_columns_per_feature', fallback=1.0)
                elif comp_type == 'row_specific':
                    component['num_rows_per_feature'] = config.getfloat(
                        section, 'num_rows_per_feature', fallback=1.0)
                    # Optional: explicit feature count overrides row-based calculation
                    if config.has_option(section, 'num_features_per_subarray'):
                        component['num_features_per_subarray'] = config.getint(
                            section, 'num_features_per_subarray')
                elif comp_type == 'subarray_specific':
                    component['num_features_per_subarray'] = config.getint(
                        section, 'num_features_per_subarray', fallback=1)
                elif comp_type == 'higher_level':
                    component['num_features_per_bank'] = config.getint(
                        section, 'num_features_per_bank', fallback=0)
                    component['num_features_per_rank'] = config.getint(
                        section, 'num_features_per_rank', fallback=0)
                elif comp_type == 'dual_contact_cell':
                    # DCC doubles the memory cell area for affected rows
                    component['dcc_doubles_mem_cell_area'] = config.getboolean(
                        section, 'dcc_doubles_mem_cell_area', fallback=False)

                self.pim_components.append(component)

    def analyze(self):
        """Analyze PIM area overhead and return formatted results."""
        lines = []

        # Resolve and validate SALP
        num_subarrays = self.dram['num_subarrays_per_bank']
        if self.salp_str == 'full':
            self.salp = num_subarrays
        elif self.salp_str == 'half':
            self.salp = num_subarrays // 2
        else:
            try:
                self.salp = int(self.salp_str)
            except ValueError:
                raise ValueError(f"Invalid SALP value: {self.salp_str}. Use a number, 'half', or 'full'.")

        if self.salp < 1 or self.salp > num_subarrays:
            raise ValueError(f"SALP must be between 1 and {num_subarrays}")
        if self.salp > num_subarrays // 2 and self.salp_str not in ('half', 'full'):
            print(f"Warning: High SALP ({self.salp}) may not be feasible for open-bitline DRAM", file=sys.stderr)

        # Technology parameters
        tech_nm = self.dram['tech_size_nm']
        F_um = tech_nm / 1000.0  # Feature size in um
        F2_um2 = F_um * F_um     # F^2 in um^2

        # Memory cell area
        cell_F2 = self.pim_memory_cell_F2 if self.pim_memory_cell_F2 else self.dram['dram_cell_area_F2']
        cell_area_um2 = cell_F2 * F2_um2
        dram_cell_area_um2 = self.dram['dram_cell_area_um2'] if self.dram['dram_cell_area_um2'] > 0 else cell_area_um2

        # Logic transistor areas (from CACTI or computed from ratios)
        # - logic_tr_area: for row/column-specific logic (near memory array)
        # - std_logic_tr_area: for subarray/higher-level logic (standard cells)
        logic_tr_area_um2 = self.dram['logic_tr_area_um2']
        std_logic_tr_area_um2 = self.dram['std_logic_tr_area_um2']
        if logic_tr_area_um2 <= 0:
            logic_tr_area_um2 = dram_cell_area_um2 * DEFAULT_LOGIC_TR_1T1C_RATIO
        if std_logic_tr_area_um2 <= 0:
            std_logic_tr_area_um2 = dram_cell_area_um2 * DEFAULT_STD_LOGIC_TR_1T1C_RATIO

        # DRAM dimensions
        rows = self.dram['rows_in_subarray']
        cols = self.dram['columns_in_subarray']
        bits_per_subarray = rows * cols
        num_banks = self.dram['num_banks']

        # Use CACTI areas directly if available
        core_area_mm2 = self.dram.get('core_area_mm2', 0.0)
        die_area_mm2 = self.dram.get('die_area_mm2', 0.0)
        cell_area_mm2 = self.dram.get('cell_area_mm2', 0.0)

        if core_area_mm2 > 0 and die_area_mm2 > 0:
            # Use CACTI's reported areas
            core_area_um2 = core_area_mm2 * 1e6
            chip_area_um2 = die_area_mm2 * 1e6
            core_to_die_ratio = core_area_mm2 / die_area_mm2
            # Derive subarray/bank from core area
            bank_area_um2 = core_area_um2 / num_banks
            subarray_area_um2 = bank_area_um2 / num_subarrays
            subarray_cell_area_um2 = (cell_area_mm2 * 1e6) / (num_banks * num_subarrays) if cell_area_mm2 > 0 else bits_per_subarray * cell_area_um2
        else:
            # Fallback: compute from cell area and ratios
            if cell_area_mm2 > 0 and die_area_mm2 > 0:
                mcell_to_die_ratio = cell_area_mm2 / die_area_mm2
            else:
                mcell_to_die_ratio = DEFAULT_MCELL_TO_DIE_RATIO
            core_to_die_ratio = DEFAULT_CORE_TO_DIE_RATIO
            # mcell_to_core = (cell/die) / (core/die) = cell/core
            mcell_to_core_ratio = mcell_to_die_ratio / core_to_die_ratio
            subarray_cell_area_um2 = bits_per_subarray * cell_area_um2
            subarray_area_um2 = subarray_cell_area_um2 / mcell_to_core_ratio
            bank_area_um2 = subarray_area_um2 * num_subarrays
            core_area_um2 = bank_area_um2 * num_banks
            chip_area_um2 = core_area_um2 / core_to_die_ratio

        lines.append("=" * 60)
        lines.append(f" PIM Area Analysis: {self.pim_name}")
        lines.append("=" * 60)
        lines.append("")

        lines.append("Input Parameters:")
        lines.append(f"  DRAM Spec:                 {os.path.basename(self.dram_spec_path)}")
        lines.append(f"  PIM Spec:                  {os.path.basename(self.pim_spec_path)}")
        if self.salp_str in ('half', 'full'):
            lines.append(f"  SALP:                      {self.salp} ({self.salp_str})")
        else:
            lines.append(f"  SALP:                      {self.salp}")
        if self.sa_tr_area_factor != 1.0 or self.std_tr_area_factor != 4.0:
            lines.append(f"  SA Tr Area Factor:         {self.sa_tr_area_factor}")
            lines.append(f"  Std Tr Area Factor:        {self.std_tr_area_factor}")
        lines.append("")

        # Compute key ratios
        mcell_to_die_ratio = cell_area_mm2 / die_area_mm2 if die_area_mm2 > 0 else 0
        logic_tr_1t1c_ratio = logic_tr_area_um2 / dram_cell_area_um2 if dram_cell_area_um2 > 0 else 0
        std_logic_tr_1t1c_ratio = std_logic_tr_area_um2 / dram_cell_area_um2 if dram_cell_area_um2 > 0 else 0

        lines.append("DRAM Specifications (from CACTI):")
        lines.append(f"  Technology Node:           {tech_nm:>12} nm")
        lines.append(f"  Feature Size (F):          {F_um:>12.4f} um")
        lines.append(f"  Memory Cell Area:          {cell_F2:>12.1f} F^2 ({dram_cell_area_um2:.6f} um^2)")
        lines.append(f"  Rows per Subarray:         {rows:>12}")
        lines.append(f"  Columns per Subarray:      {cols:>12}")
        lines.append(f"  Subarrays per Bank:        {num_subarrays:>12}")
        lines.append(f"  Banks per Rank:            {num_banks:>12}")
        lines.append("")

        lines.append("Key Area Ratios:")
        lines.append(f"  MCell/Die Ratio:           {mcell_to_die_ratio * 100:>12.2f} %")
        lines.append(f"  Core/Die Ratio:            {core_to_die_ratio * 100:>12.2f} %")
        lines.append(f"  Logic Tr (row/col) / 1T1C: {logic_tr_1t1c_ratio:>12.2f} x ({logic_tr_area_um2:.6f} um^2)")
        lines.append(f"  Logic Tr (std cell) / 1T1C:{std_logic_tr_1t1c_ratio:>12.2f} x ({std_logic_tr_area_um2:.6f} um^2)")
        lines.append("")

        lines.append("Baseline DRAM Area:")
        lines.append(f"  Memory Cells (per subarray): {subarray_cell_area_um2:>14.2f} um^2")
        lines.append(f"  Single Subarray:             {subarray_area_um2:>14.2f} um^2")
        lines.append(f"  Single Bank:                 {bank_area_um2:>14.2f} um^2 ({num_subarrays} subarrays)")
        lines.append(f"  Core (all subarrays):        {core_area_um2:>14.2f} um^2")
        lines.append(f"  Chip (die):                  {chip_area_um2:>14.2f} um^2")
        lines.append("")

        # Analyze PIM components
        lines.append("PIM Components:")
        total_pim_area_per_subarray_um2 = 0.0

        for comp in self.pim_components:
            name = comp['name']
            comp_type = comp['type']
            num_tr = comp['num_transistors']

            # Calculate number of features and area based on component type
            if comp_type == 'dual_contact_cell':
                # DCC doubles the memory cell area for entire subarray
                if comp.get('dcc_doubles_mem_cell_area', False):
                    comp_area_um2 = subarray_cell_area_um2  # doubles cell area
                    pct = comp_area_um2 / subarray_area_um2 * 100 if subarray_area_um2 > 0 else 0
                    lines.append(f"  {name:<20} {comp_type:<18} {'(2x cell area)':>17} = {comp_area_um2:>10.2f} um^2 ({pct:>5.2f}%)")
                    total_pim_area_per_subarray_um2 += comp_area_um2
                else:
                    lines.append(f"  {name:<20} {comp_type:<18} {'(no area impact)':>17}")
                continue

            # Calculate number of features
            if comp_type == 'column_specific':
                cols_per_feature = comp.get('num_columns_per_feature', 1.0)
                num_features = cols / cols_per_feature
            elif comp_type == 'row_specific':
                # Use explicit count if specified, otherwise calculate from rows
                if 'num_features_per_subarray' in comp:
                    num_features = comp['num_features_per_subarray']
                else:
                    rows_per_feature = comp.get('num_rows_per_feature', 1.0)
                    num_features = rows / rows_per_feature
            elif comp_type == 'subarray_specific':
                num_features = comp.get('num_features_per_subarray', 1)
            elif comp_type == 'higher_level':
                # Distribute to subarrays
                per_bank = comp.get('num_features_per_bank', 0)
                per_rank = comp.get('num_features_per_rank', 0)
                if per_bank > 0:
                    num_features = per_bank / num_subarrays
                elif per_rank > 0:
                    num_features = per_rank / (num_subarrays * num_banks)
                else:
                    num_features = 0
            else:
                num_features = 0

            # Calculate area using appropriate transistor area
            # - row/column-specific: use logic_tr_area (near memory array)
            # - subarray/higher-level: use std_logic_tr_area (standard cells)
            if comp_type in ('row_specific', 'column_specific'):
                tr_area = logic_tr_area_um2 * self.sa_tr_area_factor
            else:
                tr_area = std_logic_tr_area_um2 * self.std_tr_area_factor

            comp_area_um2 = num_features * num_tr * tr_area
            total_pim_area_per_subarray_um2 += comp_area_um2

            # Format output
            tr_source = ""
            if 'rtl_module' in comp:
                rtl_name = comp['rtl_module']
                if comp_type == 'column_specific' and comp.get('num_columns_per_feature', 1.0) > 1:
                    tr_source = f"({rtl_name} per {int(comp['num_columns_per_feature'])} columns)"
                elif comp_type == 'row_specific' and comp.get('num_rows_per_feature', 1.0) > 1:
                    tr_source = f"({rtl_name} per {int(comp['num_rows_per_feature'])} rows)"
                else:
                    tr_source = f"({rtl_name})"
            pct = comp_area_um2 / subarray_area_um2 * 100 if subarray_area_um2 > 0 else 0
            lines.append(f"  {name:<20} {comp_type:<18} {num_features:>8.0f} x {num_tr:>4}T = {comp_area_um2:>10.2f} um^2 ({pct:>5.2f}%) {tr_source}")

        lines.append("")

        # Calculate PIM overhead
        # Subarray overhead: for one PIM-enabled subarray (amortized for bank/higher-level)
        pim_subarray_area_um2 = subarray_area_um2 + total_pim_area_per_subarray_um2
        subarray_overhead_pct = total_pim_area_per_subarray_um2 / subarray_area_um2 * 100 if subarray_area_um2 > 0 else 0

        # Chip overhead: considers SALP (not all subarrays have PIM)
        num_pim_subarrays_per_bank = self.salp
        total_pim_area_chip_um2 = total_pim_area_per_subarray_um2 * num_pim_subarrays_per_bank * num_banks
        chip_overhead_pct = total_pim_area_chip_um2 / chip_area_um2 * 100 if chip_area_um2 > 0 else 0

        lines.append("PIM Area Summary:")
        lines.append(f"  PIM Area per Subarray:     {total_pim_area_per_subarray_um2:>12.2f} um^2 (amortized)")
        lines.append(f"  PIM Subarray Size:         {pim_subarray_area_um2:>12.2f} um^2 (1 subarray w/ PIM)")
        lines.append(f"  PIM Subarrays per Bank:    {num_pim_subarrays_per_bank:>12} (SALP)")
        lines.append(f"  Total PIM Area per Chip:   {total_pim_area_chip_um2:>12.2f} um^2")
        lines.append("")

        lines.append("Area Overhead:")
        lines.append(f"  Subarray Overhead:         {subarray_overhead_pct:>12.4f} % (per PIM subarray)")
        salp_display = f"{num_pim_subarrays_per_bank} ({self.salp_str})" if self.salp_str in ('half', 'full') else str(num_pim_subarrays_per_bank)
        lines.append(f"  Chip Overhead:             {chip_overhead_pct:>12.4f} % (with SALP={salp_display})")

        return '\n'.join(lines)

    def run(self, args):
        """Run the PIM area analysis."""
        self.parse_args(args)
        self.read_dram_spec()
        self.read_yosys_results()
        self.read_pim_spec()
        result = self.analyze()

        if self.output_path:
            with open(self.output_path, 'w') as f:
                f.write(result)
            print(f"Written: {self.output_path}")
        else:
            print(result)


def main():
    model = PimAreaModel()
    model.run(sys.argv[1:])


if __name__ == '__main__':
    main()

