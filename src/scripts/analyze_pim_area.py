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
    analyze_pim_area.py -dram_spec <cacti.json> -pim_spec <pim.cfg> [-salp N]

Example:
    analyze_pim_area.py \
        -dram_spec results_analysis/cacti_DDR4_4Gb_DRISA_1T1C.json \
        -pim_spec configs_pim_arch/pim_DRISA_1T1C_nor.cfg \
        -salp 1

Author: Deyuan Guo
Date: 02/15/2026
"""

import argparse
import configparser
import json
import os
import re
import sys


class PimAreaModel:
    """PIM Area Model for estimating area overhead."""

    def __init__(self):
        # Command line arguments
        self.dram_spec_path = ''
        self.pim_spec_path = ''
        self.yosys_results_path = ''
        self.output_path = ''
        self.salp = 1

        # DRAM parameters (from CACTI JSON)
        self.dram = {
            'tech_size_nm': 0,
            'num_banks': 0,
            'num_subarrays_per_bank': 0,
            'rows_in_subarray': 0,
            'columns_in_subarray': 0,
            'dram_cell_area_F2': 0.0,
            'logic_tr_area_um2': 0.0,
            'area_efficiency_pct': 0.0,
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
        parser.add_argument('-salp', type=int, default=1,
                            help='Subarray-level parallelism (default: 1)')
        parser.add_argument('-o', '--output', type=str, default='',
                            help='Output file path (default: stdout)')

        parsed = parser.parse_args(args)

        self.dram_spec_path = parsed.dram_spec
        self.pim_spec_path = parsed.pim_spec
        self.yosys_results_path = parsed.yosys_results
        self.salp = parsed.salp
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

        self.dram['tech_size_nm'] = params.get('tech_size_nm', 22)
        self.dram['num_banks'] = params.get('num_banks', 8)
        self.dram['rows_in_subarray'] = params.get('rows_in_subarray', 256)
        self.dram['columns_in_subarray'] = params.get('page_size_bits', 8192)
        self.dram['dram_cell_area_F2'] = derived.get('dram_cell_area_F2', 4.0)
        self.dram['logic_tr_area_um2'] = derived.get('logic_tr_area_um2', 0.0847)
        self.dram['area_efficiency_pct'] = params.get('area_efficiency_pct', 31.0)

        # Calculate subarrays per bank from total size and bank count
        total_size_gb = params.get('total_memory_size_gb', 4.0)
        total_bits = total_size_gb * 8 * 1024 * 1024 * 1024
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

        # Validate SALP
        num_subarrays = self.dram['num_subarrays_per_bank']
        if self.salp < 1 or self.salp > num_subarrays:
            raise ValueError(f"SALP must be between 1 and {num_subarrays}")
        if self.salp > num_subarrays // 2:
            print(f"Warning: High SALP ({self.salp}) may not be feasible for open-bitline DRAM", file=sys.stderr)

        # Technology parameters
        tech_nm = self.dram['tech_size_nm']
        F_um = tech_nm / 1000.0  # Feature size in um
        F2_um2 = F_um * F_um     # F^2 in um^2

        # Memory cell area
        cell_F2 = self.pim_memory_cell_F2 if self.pim_memory_cell_F2 else self.dram['dram_cell_area_F2']
        cell_area_um2 = cell_F2 * F2_um2

        # Logic transistor area (from CACTI)
        tr_area_um2 = self.dram['logic_tr_area_um2']

        # DRAM dimensions
        rows = self.dram['rows_in_subarray']
        cols = self.dram['columns_in_subarray']
        bits_per_subarray = rows * cols
        num_subarrays = self.dram['num_subarrays_per_bank']
        num_banks = self.dram['num_banks']

        # Area efficiency
        area_eff = self.dram['area_efficiency_pct'] / 100.0

        # Calculate baseline areas
        subarray_cell_area_um2 = bits_per_subarray * cell_area_um2
        subarray_area_um2 = subarray_cell_area_um2 / area_eff
        bank_area_um2 = subarray_area_um2 * num_subarrays
        chip_area_um2 = bank_area_um2 * num_banks / area_eff

        lines.append("=" * 60)
        lines.append(f" PIM Area Analysis: {self.pim_name}")
        lines.append("=" * 60)
        lines.append("")

        lines.append("Input Parameters:")
        lines.append(f"  DRAM Spec:                 {os.path.basename(self.dram_spec_path)}")
        lines.append(f"  PIM Spec:                  {os.path.basename(self.pim_spec_path)}")
        lines.append(f"  SALP:                      {self.salp}")
        lines.append("")

        lines.append("DRAM Specifications (from CACTI):")
        lines.append(f"  Technology Node:           {tech_nm:>12} nm")
        lines.append(f"  Feature Size (F):          {F_um:>12.4f} um")
        lines.append(f"  Memory Cell Area:          {cell_F2:>12.1f} F^2")
        lines.append(f"  Logic Transistor Area:     {tr_area_um2:>12.6f} um^2")
        lines.append(f"  Rows per Subarray:         {rows:>12}")
        lines.append(f"  Columns per Subarray:      {cols:>12}")
        lines.append(f"  Subarrays per Bank:        {num_subarrays:>12}")
        lines.append(f"  Banks per Rank:            {num_banks:>12}")
        lines.append(f"  Area Efficiency:           {area_eff * 100:>12.2f} %")
        lines.append("")

        lines.append("Baseline DRAM Area:")
        lines.append(f"  Subarray (cells only):     {subarray_cell_area_um2:>12.2f} um^2")
        lines.append(f"  Subarray (with overhead):  {subarray_area_um2:>12.2f} um^2")
        lines.append(f"  Bank:                      {bank_area_um2:>12.2f} um^2")
        lines.append(f"  Chip (rank):               {chip_area_um2:>12.2f} um^2")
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
                    pct = comp_area_um2 / subarray_area_um2 * 100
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

            # Calculate area
            comp_area_um2 = num_features * num_tr * tr_area_um2
            total_pim_area_per_subarray_um2 += comp_area_um2

            # Format output
            tr_source = f"({comp.get('rtl_module', 'explicit')})" if 'rtl_module' in comp else ""
            pct = comp_area_um2 / subarray_area_um2 * 100
            lines.append(f"  {name:<20} {comp_type:<18} {num_features:>8.0f} x {num_tr:>4}T = {comp_area_um2:>10.2f} um^2 ({pct:>5.2f}%) {tr_source}")

        lines.append("")

        # Calculate PIM overhead
        pim_subarray_area_um2 = subarray_area_um2 + total_pim_area_per_subarray_um2
        num_pim_subarrays = self.salp
        pim_bank_area_um2 = bank_area_um2 + total_pim_area_per_subarray_um2 * num_pim_subarrays
        pim_chip_area_um2 = chip_area_um2 + total_pim_area_per_subarray_um2 * num_pim_subarrays * num_banks

        lines.append("PIM Area Summary:")
        lines.append(f"  PIM Subarrays per Bank:    {num_pim_subarrays:>12}")
        lines.append(f"  PIM Area per Subarray:     {total_pim_area_per_subarray_um2:>12.2f} um^2")
        lines.append(f"  PIM Subarray Total:        {pim_subarray_area_um2:>12.2f} um^2")
        lines.append(f"  PIM Bank Total:            {pim_bank_area_um2:>12.2f} um^2")
        lines.append(f"  PIM Chip Total:            {pim_chip_area_um2:>12.2f} um^2")
        lines.append("")

        lines.append("Area Overhead:")
        subarray_overhead = (pim_subarray_area_um2 / subarray_area_um2 - 1) * 100
        chip_overhead = (pim_chip_area_um2 / chip_area_um2 - 1) * 100
        lines.append(f"  Subarray Overhead:         {subarray_overhead:>12.4f} %")
        lines.append(f"  Chip Overhead:             {chip_overhead:>12.4f} %")
        lines.append(f"  Subarray Area Ratio:       {pim_subarray_area_um2 / subarray_area_um2:>12.4f} x")
        lines.append(f"  Chip Area Ratio:           {pim_chip_area_um2 / chip_area_um2:>12.4f} x")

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
