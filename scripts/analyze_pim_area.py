#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PIM Area Model - Analyze PIM architecture area overhead.

Copyright (c) 2025-2026 University of Virginia
This file is licensed under the MIT License.
See the LICENSE file in the root of this repository for more details.

This script estimates the area overhead of Processing-In-Memory (PIM)
components based on a DRAM specification and PIM architecture
configurations. The DRAM specification is either a generic DRAM physical
model (configs/dram/*.cfg) or a CACTI result (results/cacti/*.json).

Usage:
    analyze_pim_area.py -dram_spec <dram.cfg|cacti.json> -pim_spec <pim.cfg> [-salp N|half|full]

Example:
    analyze_pim_area.py \
        -dram_spec results/cacti/cacti_DDR4_4Gb_DRISA_1T1C.json \
        -pim_spec configs/pim/pim_DRISA_1T1C_nor.cfg \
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


# =============================================================================
# Data structures for analysis results
# =============================================================================

class DramSpec:
    """DRAM area specification, either baseline (from CACTI) or scaled."""

    def __init__(self):
        self.tech_nm = 0
        self.F_um = 0.0
        self.F2_um2 = 0.0
        self.total_size_Gb = 0.0
        self.num_banks = 0
        self.num_subarrays_per_bank = 0
        self.rows_in_subarray = 0
        self.columns_in_subarray = 0
        self.cell_area_F2 = 0.0
        self.cell_area_um2 = 0.0
        self.cacti_derived_cell_um2 = None
        self.cacti_derived_cell_F2 = None
        self.subarray_cell_area_um2 = 0.0
        self.subarray_area_um2 = 0.0
        self.bank_area_um2 = 0.0
        self.core_area_um2 = 0.0
        self.die_area_um2 = 0.0
        self.mcell_to_die_ratio = 0.0
        self.core_to_die_ratio = 0.0

    def format_lines(self, title="DRAM Specifications"):
        """Format DRAM spec as report lines."""
        lines = []
        lines.append(f"{title}:")
        lines.append(f"  Technology Node:           {self.tech_nm:>12} nm")
        lines.append(f"  Feature Size (F):          {self.F_um:>12.4f} um")
        lines.append(f"  Capacity:                  {self.total_size_Gb:>12.1f} Gb")
        lines.append(f"  Memory Cell Area:          {self.cell_area_F2:>12.1f} F^2 ({self.cell_area_um2:.6f} um^2)")
        lines.append(f"  Rows per Subarray:         {self.rows_in_subarray:>12}")
        lines.append(f"  Columns per Subarray:      {self.columns_in_subarray:>12}")
        lines.append(f"  Subarrays per Bank:        {self.num_subarrays_per_bank:>12}")
        lines.append(f"  Banks per Rank:            {self.num_banks:>12}")
        if self.cacti_derived_cell_um2 is not None and self.cacti_derived_cell_F2 is not None:
            lines.append(f"  CACTI-derived 1T1C:        {self.cacti_derived_cell_um2:>12.6f} um^2 ({self.cacti_derived_cell_F2} F^2)")
        lines.append(f"  Area Hierarchy:")
        lines.append(f"    Memory Cells (per SA):   {self.subarray_cell_area_um2:>14.2f} um^2")
        lines.append(f"    Single Subarray:         {self.subarray_area_um2:>14.2f} um^2")
        lines.append(f"    Single Bank:             {self.bank_area_um2:>14.2f} um^2 ({self.num_subarrays_per_bank} subarrays)")
        lines.append(f"    Core (all subarrays):    {self.core_area_um2:>14.2f} um^2")
        lines.append(f"    Die:                     {self.die_area_um2:>14.2f} um^2")
        lines.append(f"  Key Ratios:")
        lines.append(f"    MCell/Die:               {self.mcell_to_die_ratio * 100:>12.2f} %")
        lines.append(f"    Core/Die:                {self.core_to_die_ratio * 100:>12.2f} %")
        lines.append("")
        return lines


class TransistorModel:
    """Transistor area model for PIM logic on DRAM, in F^2 units."""

    def __init__(self):
        self.logic_tr_F2 = 0.0         # Row/col near-array peripheral, in F^2
        self.std_logic_tr_F2 = 0.0     # Standard cell, in F^2
        self.F2_um2 = 0.0              # F^2 to um^2 conversion factor
        self.cell_area_F2 = 0.0        # 1T1C cell area in F^2
        self.sa_tr_area_factor = 1.0
        self.std_tr_area_factor = 4.0
        self.logic_tr_source = 'CACTI'    # 'CACTI', 'Config', or 'Default'
        self.std_logic_tr_source = 'CACTI'

    def format_lines(self):
        """Format transistor area model as report lines."""
        raw_sa_um2 = self.logic_tr_F2 * self.F2_um2
        raw_std_um2 = self.std_logic_tr_F2 * self.F2_um2
        raw_sa_eq = self.logic_tr_F2 / self.cell_area_F2 if self.cell_area_F2 > 0 else 0
        raw_std_eq = self.std_logic_tr_F2 / self.cell_area_F2 if self.cell_area_F2 > 0 else 0
        eff_sa_F2 = self.logic_tr_F2 * self.sa_tr_area_factor
        eff_std_F2 = self.std_logic_tr_F2 * self.std_tr_area_factor
        eff_sa_um2 = eff_sa_F2 * self.F2_um2
        eff_std_um2 = eff_std_F2 * self.F2_um2
        eff_sa_eq = eff_sa_F2 / self.cell_area_F2 if self.cell_area_F2 > 0 else 0
        eff_std_eq = eff_std_F2 / self.cell_area_F2 if self.cell_area_F2 > 0 else 0
        lines = []
        lines.append("Transistor Area Model:")
        sa_label = f"{self.logic_tr_source} Min Logic Tr (INV/2):"
        std_label = f"{self.std_logic_tr_source} Min Std-H Logic Tr:"
        lines.append(f"  {sa_label:<36}{self.logic_tr_F2:>8.2f} F^2  ({raw_sa_um2:.6f} um^2, Equiv. 1T1C {raw_sa_eq:.2f})")
        lines.append(f"  {std_label:<36}{self.std_logic_tr_F2:>8.2f} F^2  ({raw_std_um2:.6f} um^2, Equiv. 1T1C {raw_std_eq:.2f})")
        lines.append(f"  Scale Factor (Near-SA):             {self.sa_tr_area_factor:>8.1f} x")
        lines.append(f"  Scale Factor (Std. Logic):          {self.std_tr_area_factor:>8.1f} x")
        lines.append(f"  Est. Near-SA Logic Tr:              {eff_sa_F2:>8.2f} F^2  ({eff_sa_um2:.6f} um^2, Equiv. 1T1C {eff_sa_eq:.2f})")
        lines.append(f"  Est. Std Logic Tr (w/ Phys. Impl.): {eff_std_F2:>8.2f} F^2  ({eff_std_um2:.6f} um^2, Equiv. 1T1C {eff_std_eq:.2f})")
        lines.append("")
        return lines


class PimComponentResult:
    """Analysis result for a single PIM component."""

    DISPLAY_TYPE = {
        'row_specific': 'ROW',
        'column_specific': 'COL',
        'subarray_specific': 'SA',
        'higher_level': 'BANK',
        'dual_contact_cell': 'DCC',
    }

    def __init__(self, name, comp_type):
        self.name = name
        self.comp_type = comp_type
        self.display_type = self.DISPLAY_TYPE.get(comp_type, comp_type)
        self.num_features = 0.0        # Per subarray (amortized for higher_level)
        self.display_count = 0         # Actual instance count for display
        self.num_transistors = 0       # Transistors per feature
        self.total_transistors = 0     # display_count * num_transistors
        self.area_um2 = 0.0           # Per subarray
        self.pct_of_subarray = 0.0
        self.rtl_module = ''
        self.tr_source_note = ''
        self.area_model = ''
        self.is_dcc = False
        self.dcc_note = ''

    def format_line(self):
        """Format one component row for the PIM components table."""
        if self.is_dcc:
            if self.dcc_note == '2x cell area':
                return (f"  {self.name:<20} {self.display_type:<6}"
                        f" {'(2x cell area)':>22}"
                        f"  {self.area_um2:>10.2f} um^2"
                        f" ({self.pct_of_subarray:>5.2f}%)")
            return (f"  {self.name:<20} {self.display_type:<6}"
                    f" {'(no area impact)':>22}")
        return (f"  {self.name:<20} {self.display_type:<6}"
                f" {self.display_count:>6.0f} x {self.num_transistors:>5}T"
                f" = {self.total_transistors:>8}T"
                f"  {self.area_um2:>10.2f} um^2"
                f" ({self.pct_of_subarray:>5.2f}%)"
                f" {self.tr_source_note}")


class AreaSummary:
    """Multi-level area overhead summary (subarray / bank / die)."""

    def __init__(self):
        self.subarray_baseline_um2 = 0.0
        self.subarray_pim_um2 = 0.0
        self.bank_baseline_um2 = 0.0
        self.bank_pim_um2 = 0.0
        self.die_baseline_um2 = 0.0
        self.die_pim_um2 = 0.0
        self.salp = 1
        self.salp_str = '1'
        self.num_banks = 0

    def format_lines(self):
        """Format area summary table with subarray/bank/die levels."""
        if self.salp_str in ('half', 'full'):
            salp_display = f"{self.salp} ({self.salp_str})"
        else:
            salp_display = str(self.salp)
        lines = []
        lines.append(f"Area Summary (SALP = {salp_display}, {self.num_banks} banks):")
        lines.append(f"  {'Level':<12}"
                     f" {'Baseline (um^2)':>16}"
                     f"  {'PIM (um^2)':>14}"
                     f"  {'Total (um^2)':>16}"
                     f"  {'Overhead (%)':>12}")
        for label, baseline, pim in [
            ('Subarray', self.subarray_baseline_um2, self.subarray_pim_um2),
            ('Bank', self.bank_baseline_um2, self.bank_pim_um2),
            ('Die', self.die_baseline_um2, self.die_pim_um2),
        ]:
            total = baseline + pim
            pct = pim / baseline * 100 if baseline > 0 else 0
            lines.append(f"  {label:<12}"
                         f" {baseline:>16.2f}"
                         f"  {pim:>14.2f}"
                         f"  {total:>16.2f}"
                         f"  {pct:>12.4f}")
        lines.append("")
        return lines


# =============================================================================
# PIM Area Model
# =============================================================================

class PimAreaModel:
    """PIM Area Model for estimating area overhead."""

    def __init__(self):
        # Command line arguments
        self.dram_spec_path = ''
        self.pim_spec_path = ''
        self.yosys_results_path = ''
        self.output_path = ''
        self.salp = 1
        self.salp_str = '1'
        self.sa_tr_area_factor = 1.0
        self.std_tr_area_factor = 4.0
        self.mem_cell_ff = 4

        # DRAM parameters (from a generic DRAM config or raw from CACTI JSON)
        self.dram_source = 'cacti'   # 'generic' or 'cacti'
        self.dram = {
            'tech_size_nm': 0,
            'total_size_Gb': 0.0,
            'dram_cell_area_F2': 0.0,
            'dram_cell_area_um2': 0.0,
            'num_banks': 0,
            'num_subarrays_per_bank': 0,
            'rows_in_subarray': 0,
            'columns_in_subarray': 0,
            'cell_area_mm2': 0.0,
            'core_area_mm2': 0.0,
            'die_area_mm2': 0.0,
            'logic_tr_area_um2': 0.0,
            'std_logic_tr_area_um2': 0.0,
            'logic_tr_F2': 0.0,
            'std_logic_tr_F2': 0.0,
        }

        # PIM architecture
        self.pim_name = ''
        self.pim_memory_cell_F2 = None
        self.pim_components = []

        # Model config
        self.model_config_path = ''

        # Yosys data cache
        self.yosys_transistor_counts = {}
        self.yosys_fo2_capped = {}
        self.yosys_seq_transistors = {}

        # PIM architecture parameters
        self.peripheral_tech_nm = None

        # Linear model parameters (from model config)
        self.has_linear_model = False
        self.synthesis_tech_nm = 14
        self.gate_slope = 0.0
        self.inter_slope = 0.0
        self.pnr_multiplier = 1.0

        # Analysis results (populated by compute steps)
        self.dram_baseline = None    # DramSpec
        self.dram_scaled = None      # DramSpec or None
        self.tr_model = None         # TransistorModel
        self.pim_results = []        # [PimComponentResult]
        self.area_summary = None     # AreaSummary
        self.total_pim_per_subarray_um2 = 0.0
        self.total_subarray_level_um2 = 0.0
        self.total_bank_level_um2 = 0.0

    # -----------------------------------------------------------------
    # Input parsing and data loading
    # -----------------------------------------------------------------

    def parse_args(self, args):
        """Parse command line arguments."""
        parser = argparse.ArgumentParser(
            description='PIM Area Model - Estimate PIM architecture area overhead.')
        parser.add_argument('-dram_spec', type=str, required=True,
                            help='Generic DRAM config (configs/dram/dram_*.cfg) or '
                                 'CACTI JSON output file (results/cacti/cacti_*.json)')
        parser.add_argument('-pim_spec', type=str, required=True,
                            help='PIM architecture config file (e.g., configs/pim/pim_*.cfg)')
        parser.add_argument('-yosys_results', type=str, default='',
                            help='Yosys transistor results file (default: auto-detect)')
        parser.add_argument('-salp', type=str, default='1',
                            help='Subarray-level parallelism: N, half, or full (default: 1)')
        parser.add_argument('--model_config', type=str, default='',
                            help='Area model config file (e.g., configs/model/area_model_optimistic.cfg)')
        parser.add_argument('--mem_cell_ff', type=int, default=4,
                            help='1T1C memory cell area in F^2 for CACTI specs; 4 = CACTI default, '
                                 '6 = commodity DRAM (default: 4). Ignored for generic DRAM configs.')
        parser.add_argument('-o', '--output', type=str, default='',
                            help='Output file path (default: stdout)')

        parsed = parser.parse_args(args)

        self.dram_spec_path = parsed.dram_spec
        self.pim_spec_path = parsed.pim_spec
        self.yosys_results_path = parsed.yosys_results
        self.salp_str = parsed.salp.lower()
        self.mem_cell_ff = parsed.mem_cell_ff
        self.output_path = parsed.output

        if parsed.model_config:
            self.load_model_config(parsed.model_config)

        if not self.yosys_results_path:
            base_dir = os.path.dirname(self.dram_spec_path)
            candidate = os.path.join(base_dir, 'yosys_analysis.log')
            if os.path.exists(candidate):
                self.yosys_results_path = candidate

    def load_model_config(self, config_path):
        """Load area model parameters from config file."""
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"Model config not found: {config_path}")

        config = configparser.ConfigParser()
        config.read(config_path)

        if config.has_section('linear_model'):
            self.has_linear_model = True
            self.synthesis_tech_nm = config.getint('linear_model', 'synthesis_tech_nm', fallback=14)
            self.gate_slope = config.getfloat('linear_model', 'gate_slope', fallback=0.0)
            self.inter_slope = config.getfloat('linear_model', 'inter_slope', fallback=0.0)
            self.pnr_multiplier = config.getfloat('linear_model', 'pnr_multiplier', fallback=1.0)

        if config.has_section('flat_model'):
            self.sa_tr_area_factor = config.getfloat('flat_model', 'sa_tr_area_factor', fallback=1.0)
            self.std_tr_area_factor = config.getfloat('flat_model', 'std_tr_area_factor', fallback=6.0)

        self.model_config_path = config_path

    def read_dram_spec(self):
        """Read DRAM specifications from a generic DRAM config or CACTI JSON."""
        if not os.path.exists(self.dram_spec_path):
            raise FileNotFoundError(f"DRAM spec file not found: {self.dram_spec_path}")

        if self.dram_spec_path.endswith('.cfg'):
            self.dram_source = 'generic'
            self.read_generic_dram_spec()
        else:
            self.dram_source = 'cacti'
            self.read_cacti_dram_spec()

    def read_generic_dram_spec(self):
        """Read a generic DRAM physical model config into self.dram.

        Areas follow from the organization and physical ratios:
          subarray cell area = rows * columns * cell_area_F2 * F^2
          subarray area      = subarray cell area / cell_to_subarray_ratio
          core area          = num_banks * subarrays_per_bank * subarray area
          die area           = core area / core_to_die_ratio
        """
        config = configparser.ConfigParser(inline_comment_prefixes=('#', ';'))
        config.read(self.dram_spec_path)

        def get(section, key, conv=float, fallback=None):
            if config.has_option(section, key):
                return conv(config.get(section, key))
            if fallback is None:
                raise ValueError(f"{self.dram_spec_path}: missing [{section}] {key}")
            return fallback

        num_banks = get('organization', 'num_banks', int)
        subarrays_per_bank = get('organization', 'subarrays_per_bank', int)
        rows = get('organization', 'rows_per_subarray', int)
        cols = get('organization', 'columns_per_subarray', int)
        tech_nm = get('physical', 'tech_nm', int)
        cell_F2 = get('physical', 'cell_area_F2')
        cell_to_subarray = get('physical', 'cell_to_subarray_ratio')
        core_to_die = get('physical', 'core_to_die_ratio')
        for key, ratio in (('cell_to_subarray_ratio', cell_to_subarray),
                           ('core_to_die_ratio', core_to_die)):
            if not 0 < ratio <= 1:
                raise ValueError(f"{self.dram_spec_path}: {key} must be in (0, 1], got {ratio}")

        total_bits = num_banks * subarrays_per_bank * rows * cols
        total_size_Gb = total_bits / (1024 ** 3)
        capacity_Gb = get('organization', 'capacity_Gb', fallback=total_size_Gb)
        if abs(capacity_Gb - total_size_Gb) > 1e-9:
            raise ValueError(
                f"{self.dram_spec_path}: capacity_Gb = {capacity_Gb} does not match"
                f" the organization ({total_size_Gb:g} Gb)")

        F_um = tech_nm / 1000.0
        cell_um2 = cell_F2 * F_um * F_um
        cell_area_mm2 = total_bits * cell_um2 / 1e6
        core_area_mm2 = cell_area_mm2 / cell_to_subarray
        die_area_mm2 = core_area_mm2 / core_to_die

        self.dram['tech_size_nm'] = tech_nm
        self.dram['total_size_Gb'] = total_size_Gb
        self.dram['dram_cell_area_F2'] = cell_F2
        self.dram['dram_cell_area_um2'] = cell_um2
        self.dram['num_banks'] = num_banks
        self.dram['num_subarrays_per_bank'] = subarrays_per_bank
        self.dram['rows_in_subarray'] = rows
        self.dram['columns_in_subarray'] = cols
        self.dram['cell_area_mm2'] = cell_area_mm2
        self.dram['core_area_mm2'] = core_area_mm2
        self.dram['die_area_mm2'] = die_area_mm2
        # Optional; 0 selects the defaults in compute_transistor_model()
        self.dram['logic_tr_F2'] = get('transistor', 'logic_tr_F2', fallback=0.0)
        self.dram['std_logic_tr_F2'] = get('transistor', 'std_logic_tr_F2', fallback=0.0)

    def read_cacti_dram_spec(self):
        """Read DRAM specifications from CACTI JSON output."""
        with open(self.dram_spec_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        params = data.get('params', {})
        derived = data.get('derived', {})

        self.dram['tech_size_nm'] = params.get('tech_size_nm', 22)
        self.dram['dram_cell_area_F2'] = derived.get('dram_cell_area_F2', DEFAULT_CELL_AREA_F2)
        self.dram['dram_cell_area_um2'] = derived.get('dram_cell_area_um2', 0.0)
        self.dram['num_banks'] = params.get('num_banks', 8)
        self.dram['rows_in_subarray'] = params.get('rows_in_subarray', 1024)
        self.dram['columns_in_subarray'] = params.get('page_size_bits', 8192)
        self.dram['cell_area_mm2'] = params.get('dram_cell_area_mm2', 0.0)
        self.dram['core_area_mm2'] = params.get('dram_core_area_mm2', 0.0)
        self.dram['die_area_mm2'] = params.get('dram_area_per_die_mm2', 0.0)
        self.dram['logic_tr_area_um2'] = derived.get('logic_tr_area_um2', 0.0)
        self.dram['std_logic_tr_area_um2'] = derived.get('std_logic_tr_area_um2', 0.0)
        self.dram['logic_tr_F2'] = derived.get('logic_tr_F2', 0.0)
        self.dram['std_logic_tr_F2'] = derived.get('std_logic_tr_F2', 0.0)

        total_size_Gb = params.get('total_memory_size_Gb', 8.0)
        self.dram['total_size_Gb'] = total_size_Gb
        total_bits = total_size_Gb * 1024 * 1024 * 1024
        bits_per_subarray = self.dram['rows_in_subarray'] * self.dram['columns_in_subarray']
        if self.dram['num_banks'] <= 0 or bits_per_subarray <= 0:
            raise ValueError(
                f"Invalid DRAM spec: num_banks={self.dram['num_banks']},"
                f" rows={self.dram['rows_in_subarray']},"
                f" columns={self.dram['columns_in_subarray']}")
        bits_per_bank = total_bits / self.dram['num_banks']
        self.dram['num_subarrays_per_bank'] = int(bits_per_bank / bits_per_subarray)
        assert self.dram['num_subarrays_per_bank'] > 0, (
            f"Derived num_subarrays_per_bank is 0"
            f" (bits_per_bank={bits_per_bank},"
            f" bits_per_subarray={bits_per_subarray})")

    def read_yosys_results(self):
        """Read Yosys transistor counts and netlist features from log file."""
        if not self.yosys_results_path or not os.path.exists(self.yosys_results_path):
            return

        with open(self.yosys_results_path, 'r', encoding='utf-8') as f:
            content = f.read()

        pattern = r'=== (\w+) ===.*?TOTAL\s+:\s+(\d+) transistors'
        matches = re.findall(pattern, content, re.DOTALL)

        for module_name, transistor_count in matches:
            self.yosys_transistor_counts[module_name] = int(transistor_count)

        cur = None
        for line in content.splitlines():
            line = line.strip()
            if line.startswith('===') and line.endswith('==='):
                cur = line.strip('= ')
            elif cur and line.startswith('Sum FO^2 Capped'):
                val = line.split(':')[-1].strip()
                self.yosys_fo2_capped[cur] = int(val)
            elif cur and line.startswith('Seq Transistors'):
                val = line.split(':')[-1].strip()
                self.yosys_seq_transistors[cur] = int(val)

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
                if config.has_option(section, 'peripheral_tech_nm'):
                    self.peripheral_tech_nm = config.getint(section, 'peripheral_tech_nm')
            elif section.startswith('component:'):
                name = section.split(':', 1)[1]
                comp_type = config.get(section, 'type', fallback='unknown')

                component = {
                    'name': name,
                    'type': comp_type,
                    'num_transistors': 0,
                }

                if config.has_option(section, 'sram_based_reg_file'):
                    component['sram_based_reg_file'] = config.getboolean(
                        section, 'sram_based_reg_file')

                if config.has_option(section, 'rtl_module'):
                    rtl_module = config.get(section, 'rtl_module')
                    if rtl_module in self.yosys_transistor_counts:
                        component['num_transistors'] = self.yosys_transistor_counts[rtl_module]
                        component['rtl_module'] = rtl_module
                        if rtl_module in self.yosys_fo2_capped:
                            component['fo2_capped'] = self.yosys_fo2_capped[rtl_module]
                        if rtl_module in self.yosys_seq_transistors:
                            component['seq_transistors'] = self.yosys_seq_transistors[rtl_module]
                    else:
                        print(f"Warning: RTL module '{rtl_module}' not found in Yosys results",
                              file=sys.stderr)
                elif config.has_option(section, 'num_transistors_per_feature'):
                    component['num_transistors'] = config.getint(section, 'num_transistors_per_feature')

                if comp_type == 'column_specific':
                    component['num_columns_per_feature'] = config.getfloat(
                        section, 'num_columns_per_feature', fallback=1.0)
                elif comp_type == 'row_specific':
                    component['num_rows_per_feature'] = config.getfloat(
                        section, 'num_rows_per_feature', fallback=1.0)
                    if config.has_option(section, 'num_features_per_subarray'):
                        component['num_features_per_subarray'] = config.getint(
                            section, 'num_features_per_subarray')
                elif comp_type == 'subarray_specific':
                    if config.has_option(section, 'num_columns_per_feature'):
                        component['num_columns_per_feature'] = config.getfloat(
                            section, 'num_columns_per_feature')
                    elif config.has_option(section, 'num_rows_per_feature'):
                        component['num_rows_per_feature'] = config.getfloat(
                            section, 'num_rows_per_feature')
                    else:
                        component['num_features_per_subarray'] = config.getint(
                            section, 'num_features_per_subarray', fallback=1)
                elif comp_type == 'higher_level':
                    component['num_features_per_bank'] = config.getint(
                        section, 'num_features_per_bank', fallback=0)
                    component['num_features_per_rank'] = config.getint(
                        section, 'num_features_per_rank', fallback=0)
                elif comp_type == 'dual_contact_cell':
                    component['dcc_doubles_mem_cell_area'] = config.getboolean(
                        section, 'dcc_doubles_mem_cell_area', fallback=False)

                self.pim_components.append(component)

    # -----------------------------------------------------------------
    # Computation steps
    # -----------------------------------------------------------------

    def resolve_salp(self):
        """Resolve SALP string to numeric value and validate."""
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
            print(f"Warning: High SALP ({self.salp}) may not be feasible for open-bitline DRAM",
                  file=sys.stderr)

    def cacti_derived_cell_area_F2(self):
        """Compute 1T1C cell area from CACTI: (subarray cell area) / (subarray bits).
        Returns (area_um2, snapped_F2). F^2 snapped to even: [4,6)->4, [6,8)->6, etc.
        Uses raw CACTI values before any mem_cell_ff scaling.
        """
        cell_mm2 = self.dram.get('cell_area_mm2', 0.0)
        num_banks = self.dram.get('num_banks', 1)
        num_subarrays = self.dram.get('num_subarrays_per_bank', 1)
        rows = self.dram.get('rows_in_subarray', 0)
        cols = self.dram.get('columns_in_subarray', 0)
        if not (cell_mm2 > 0 and num_banks > 0 and num_subarrays > 0 and rows > 0 and cols > 0):
            return None, None
        bits_per_subarray = rows * cols
        subarray_cell_um2 = (cell_mm2 * 1e6) / (num_banks * num_subarrays)
        area_per_cell_um2 = subarray_cell_um2 / bits_per_subarray
        tech_nm = self.dram['tech_size_nm']
        F_um = tech_nm / 1000.0
        F2_um2 = F_um * F_um
        raw_F2 = area_per_cell_um2 / F2_um2 if F2_um2 > 0 else None
        if raw_F2 is None or raw_F2 <= 0:
            return area_per_cell_um2, None
        snapped_F2 = max(2, 2 * int(raw_F2 // 2))
        return area_per_cell_um2, snapped_F2

    def build_dram_spec(self):
        """Build a DramSpec from the current self.dram dict state."""
        spec = DramSpec()
        tech_nm = self.dram['tech_size_nm']
        spec.tech_nm = tech_nm
        spec.F_um = tech_nm / 1000.0
        spec.F2_um2 = spec.F_um * spec.F_um
        spec.total_size_Gb = self.dram.get('total_size_Gb', 0.0)
        spec.num_banks = self.dram['num_banks']
        spec.num_subarrays_per_bank = self.dram['num_subarrays_per_bank']
        spec.rows_in_subarray = self.dram['rows_in_subarray']
        spec.columns_in_subarray = self.dram['columns_in_subarray']

        spec.cell_area_F2 = (self.pim_memory_cell_F2
                             if self.pim_memory_cell_F2 is not None
                             else self.dram['dram_cell_area_F2'])
        cell_area_um2_nominal = spec.cell_area_F2 * spec.F2_um2
        spec.cell_area_um2 = (self.dram['dram_cell_area_um2']
                              if self.dram['dram_cell_area_um2'] > 0
                              else cell_area_um2_nominal)

        bits_per_subarray = spec.rows_in_subarray * spec.columns_in_subarray
        num_banks = spec.num_banks
        num_subarrays = spec.num_subarrays_per_bank

        core_area_mm2 = self.dram.get('core_area_mm2', 0.0)
        die_area_mm2 = self.dram.get('die_area_mm2', 0.0)
        cell_area_mm2 = self.dram.get('cell_area_mm2', 0.0)

        if core_area_mm2 > 0 and die_area_mm2 > 0:
            spec.core_area_um2 = core_area_mm2 * 1e6
            spec.die_area_um2 = die_area_mm2 * 1e6
            spec.core_to_die_ratio = core_area_mm2 / die_area_mm2
            spec.bank_area_um2 = spec.core_area_um2 / num_banks
            spec.subarray_area_um2 = spec.bank_area_um2 / num_subarrays
            if cell_area_mm2 > 0:
                spec.subarray_cell_area_um2 = (cell_area_mm2 * 1e6) / (num_banks * num_subarrays)
            else:
                spec.subarray_cell_area_um2 = bits_per_subarray * cell_area_um2_nominal
        else:
            if cell_area_mm2 > 0 and die_area_mm2 > 0:
                mcell_to_die = cell_area_mm2 / die_area_mm2
            else:
                mcell_to_die = DEFAULT_MCELL_TO_DIE_RATIO
            spec.core_to_die_ratio = DEFAULT_CORE_TO_DIE_RATIO
            mcell_to_core = mcell_to_die / spec.core_to_die_ratio
            spec.subarray_cell_area_um2 = bits_per_subarray * cell_area_um2_nominal
            spec.subarray_area_um2 = spec.subarray_cell_area_um2 / mcell_to_core
            spec.bank_area_um2 = spec.subarray_area_um2 * num_subarrays
            spec.core_area_um2 = spec.bank_area_um2 * num_banks
            spec.die_area_um2 = spec.core_area_um2 / spec.core_to_die_ratio

        spec.mcell_to_die_ratio = cell_area_mm2 / die_area_mm2 if die_area_mm2 > 0 else 0

        return spec

    def compute_dram_spec(self):
        """Create baseline DramSpec from the DRAM spec (before any CACTI cell scaling)."""
        self.dram_baseline = self.build_dram_spec()
        if self.dram_source == 'cacti':
            cacti_um2, cacti_F2 = self.cacti_derived_cell_area_F2()
            self.dram_baseline.cacti_derived_cell_um2 = cacti_um2
            self.dram_baseline.cacti_derived_cell_F2 = cacti_F2

    def apply_mem_cell_scaling(self):
        """For CACTI specs with mem_cell_ff != 4, scale memory cell areas and create
        a scaled DramSpec. Generic DRAM configs give the cell area directly."""
        if self.mem_cell_ff == 4 or self.dram_source == 'generic':
            self.dram_scaled = None
            return

        scale = self.mem_cell_ff / 4.0
        orig_cell_mm2 = self.dram['cell_area_mm2']
        self.dram['cell_area_mm2'] = orig_cell_mm2 * scale
        if self.dram['dram_cell_area_um2'] > 0:
            self.dram['dram_cell_area_um2'] *= scale
        if self.dram['dram_cell_area_F2'] > 0:
            self.dram['dram_cell_area_F2'] *= scale
        delta_mm2 = orig_cell_mm2 * (scale - 1.0)
        if self.dram['core_area_mm2'] > 0:
            self.dram['core_area_mm2'] += delta_mm2
        if self.dram['die_area_mm2'] > 0:
            self.dram['die_area_mm2'] += delta_mm2

        self.dram_scaled = self.build_dram_spec()

    def compute_transistor_model(self):
        """Create TransistorModel from the active DramSpec."""
        spec = self.dram_scaled if self.dram_scaled else self.dram_baseline

        model = TransistorModel()
        model.F2_um2 = spec.F2_um2
        model.cell_area_F2 = spec.cell_area_F2

        logic_tr_F2 = self.dram.get('logic_tr_F2', 0.0)
        if logic_tr_F2 <= 0 and self.dram['logic_tr_area_um2'] > 0 and spec.F2_um2 > 0:
            logic_tr_F2 = self.dram['logic_tr_area_um2'] / spec.F2_um2
        if logic_tr_F2 <= 0:
            logic_tr_F2 = spec.cell_area_F2 * DEFAULT_LOGIC_TR_1T1C_RATIO
        model.logic_tr_F2 = logic_tr_F2

        std_logic_tr_F2 = self.dram.get('std_logic_tr_F2', 0.0)
        if std_logic_tr_F2 <= 0 and self.dram['std_logic_tr_area_um2'] > 0 and spec.F2_um2 > 0:
            std_logic_tr_F2 = self.dram['std_logic_tr_area_um2'] / spec.F2_um2
        if std_logic_tr_F2 <= 0:
            std_logic_tr_F2 = spec.cell_area_F2 * DEFAULT_STD_LOGIC_TR_1T1C_RATIO

        model.std_logic_tr_F2 = std_logic_tr_F2
        if self.dram_source == 'generic':
            model.logic_tr_source = 'Config' if self.dram['logic_tr_F2'] > 0 else 'Default'
            model.std_logic_tr_source = 'Config' if self.dram['std_logic_tr_F2'] > 0 else 'Default'
        model.sa_tr_area_factor = self.sa_tr_area_factor
        model.std_tr_area_factor = self.std_tr_area_factor

        self.tr_model = model

    def analyze_pim_components(self):
        """Analyze each PIM component and create PimComponentResult list."""
        spec = self.dram_scaled if self.dram_scaled else self.dram_baseline
        tr = self.tr_model

        rows = spec.rows_in_subarray
        cols = spec.columns_in_subarray
        num_subarrays = spec.num_subarrays_per_bank
        num_banks = spec.num_banks
        subarray_area = spec.subarray_area_um2
        subarray_cell_area = spec.subarray_cell_area_um2

        self.pim_results = []
        self.total_pim_per_subarray_um2 = 0.0
        self.total_subarray_level_um2 = 0.0
        self.total_bank_level_um2 = 0.0

        for comp in self.pim_components:
            name = comp['name']
            comp_type = comp['type']
            num_tr = comp['num_transistors']

            result = PimComponentResult(name, comp_type)
            result.num_transistors = num_tr
            result.rtl_module = comp.get('rtl_module', '')

            # --- Dual-contact cell: special handling ---
            if comp_type == 'dual_contact_cell':
                result.is_dcc = True
                if comp.get('dcc_doubles_mem_cell_area', False):
                    result.area_um2 = subarray_cell_area
                    result.pct_of_subarray = (result.area_um2 / subarray_area * 100
                                              if subarray_area > 0 else 0)
                    result.dcc_note = '2x cell area'
                    self.total_pim_per_subarray_um2 += result.area_um2
                else:
                    result.dcc_note = 'no area impact'
                self.pim_results.append(result)
                continue

            # --- Number of features per subarray ---
            if comp_type == 'column_specific':
                cols_per_feature = comp.get('num_columns_per_feature', 1.0)
                num_features = cols / cols_per_feature
            elif comp_type == 'row_specific':
                if 'num_features_per_subarray' in comp:
                    num_features = comp['num_features_per_subarray']
                else:
                    rows_per_feature = comp.get('num_rows_per_feature', 1.0)
                    num_features = rows / rows_per_feature
            elif comp_type == 'subarray_specific':
                if 'num_columns_per_feature' in comp:
                    num_features = cols / comp['num_columns_per_feature']
                elif 'num_rows_per_feature' in comp:
                    num_features = rows / comp['num_rows_per_feature']
                else:
                    num_features = comp.get('num_features_per_subarray', 1)
            elif comp_type == 'higher_level':
                per_bank = comp.get('num_features_per_bank', 0)
                per_rank = comp.get('num_features_per_rank', 0)
                if per_bank > 0:
                    num_features = per_bank / num_subarrays
                elif per_rank > 0:
                    num_features = per_rank / (num_subarrays * num_banks)
                    result.display_type = 'die'
                else:
                    num_features = 0
            else:
                num_features = 0

            result.num_features = num_features

            # Display count: actual instances (per-bank or per-rank for higher_level)
            if comp_type == 'higher_level':
                result.display_count = (comp.get('num_features_per_bank', 0)
                                        or comp.get('num_features_per_rank', 0))
            else:
                result.display_count = num_features

            # Transistor area depends on component placement and model
            use_linear = (self.has_linear_model
                          and comp_type not in ('row_specific', 'column_specific')
                          and 'fo2_capped' in comp)

            use_sram_regfile = (use_linear
                                and comp.get('sram_based_reg_file')
                                and comp.get('seq_transistors', 0) > 0)

            if comp_type in ('row_specific', 'column_specific'):
                tr_area = tr.logic_tr_F2 * tr.F2_um2 * tr.sa_tr_area_factor
                result.area_um2 = num_features * num_tr * tr_area
                result.area_model = 'flat'
            elif use_sram_regfile:
                # Model sequential logic (flip-flops) at tier-1 density.
                # One flip-flop (12T) at tier-1 ≈ 12 × ~47 F² ≈ 564 F²/bit,
                # which aligns with CACTI 1Mb SRAM 2R1W area (~548 F²/bit).
                # Please see analyze_sram_area.py for more details.
                seq_tr = comp['seq_transistors']
                comb_tr = num_tr - seq_tr
                assert comb_tr >= 0, (
                    f"Component '{comp_name}': seq_transistors ({seq_tr})"
                    f" exceeds total transistors ({num_tr})")
                target_tech_nm = self.peripheral_tech_nm or self.dram['tech_size_nm']
                tech_scale = (target_tech_nm / self.synthesis_tech_nm) ** 2
                seq_area = seq_tr * tr.logic_tr_F2 * tr.F2_um2 * tr.sa_tr_area_factor
                gate_area = self.gate_slope * comb_tr * tech_scale
                inter_area = self.inter_slope * comp['fo2_capped'] * tech_scale
                comb_area = self.pnr_multiplier * (gate_area + inter_area)
                result.area_um2 = num_features * (seq_area + comb_area)
                result.area_model = 'linear+sram'
            elif use_linear:
                target_tech_nm = self.peripheral_tech_nm or self.dram['tech_size_nm']
                tech_scale = (target_tech_nm / self.synthesis_tech_nm) ** 2
                gate_area = self.gate_slope * num_tr * tech_scale
                inter_area = self.inter_slope * comp['fo2_capped'] * tech_scale
                result.area_um2 = num_features * self.pnr_multiplier * (gate_area + inter_area)
                result.area_model = 'linear'
            else:
                tr_area = tr.std_logic_tr_F2 * tr.F2_um2 * tr.std_tr_area_factor
                result.area_um2 = num_features * num_tr * tr_area
                result.area_model = 'flat'

            result.total_transistors = int(result.display_count * num_tr)
            result.pct_of_subarray = (result.area_um2 / subarray_area * 100
                                      if subarray_area > 0 else 0)

            # Source annotation
            if use_sram_regfile:
                model_tag = ' [linear+sram]'
            elif use_linear:
                model_tag = ' [linear]'
            else:
                model_tag = ''
            if result.rtl_module:
                cpf = comp.get('num_columns_per_feature', 0)
                rpf = comp.get('num_rows_per_feature', 0)
                if cpf > 1:
                    result.tr_source_note = f"({result.rtl_module} per {int(cpf)} columns){model_tag}"
                elif rpf > 1:
                    result.tr_source_note = f"({result.rtl_module} per {int(rpf)} rows){model_tag}"
                else:
                    result.tr_source_note = f"({result.rtl_module}){model_tag}"
            elif model_tag:
                result.tr_source_note = model_tag.strip()

            # Accumulate area totals
            self.total_pim_per_subarray_um2 += result.area_um2

            if comp_type == 'higher_level':
                per_bank = comp.get('num_features_per_bank', 0)
                per_rank = comp.get('num_features_per_rank', 0)
                if per_bank > 0:
                    self.total_bank_level_um2 += result.area_um2 * num_subarrays
                elif per_rank > 0:
                    self.total_bank_level_um2 += result.area_um2 * num_subarrays
            else:
                self.total_subarray_level_um2 += result.area_um2

            self.pim_results.append(result)

    def compute_area_summary(self):
        """Compute area summary at subarray / bank / die levels."""
        spec = self.dram_scaled if self.dram_scaled else self.dram_baseline

        summary = AreaSummary()
        summary.salp = self.salp
        summary.salp_str = self.salp_str
        summary.num_banks = spec.num_banks

        summary.subarray_baseline_um2 = spec.subarray_area_um2
        summary.subarray_pim_um2 = self.total_pim_per_subarray_um2

        summary.bank_baseline_um2 = spec.bank_area_um2
        summary.bank_pim_um2 = (self.total_subarray_level_um2 * self.salp
                                + self.total_bank_level_um2)

        summary.die_baseline_um2 = spec.die_area_um2
        summary.die_pim_um2 = summary.bank_pim_um2 * spec.num_banks

        self.area_summary = summary

    # -----------------------------------------------------------------
    # Report formatting
    # -----------------------------------------------------------------

    def format_input_params(self):
        """Format input parameters section."""
        lines = []
        lines.append("Input Parameters:")
        lines.append(f"  DRAM Spec:                 {os.path.basename(self.dram_spec_path)}")
        lines.append(f"  PIM Spec:                  {os.path.basename(self.pim_spec_path)}")
        if self.salp_str in ('half', 'full'):
            lines.append(f"  SALP:                      {self.salp} ({self.salp_str})")
        else:
            lines.append(f"  SALP:                      {self.salp}")
        if self.dram_source == 'generic':
            lines.append(f"  Mem Cell (F^2):            {self.dram['dram_cell_area_F2']:g} (DRAM config)")
        else:
            lines.append(f"  Mem Cell (F^2):            {self.mem_cell_ff}")
        if self.peripheral_tech_nm:
            lines.append(f"  Peripheral Tech:           {self.peripheral_tech_nm} nm")
        if self.has_linear_model:
            lines.append(f"  Area Model:                {os.path.basename(self.model_config_path)}")
            lines.append(f"    Linear: gate={self.gate_slope:.6f} inter={self.inter_slope:.6f} "
                         f"pnr={self.pnr_multiplier:.1f}x synth={self.synthesis_tech_nm}nm")
            lines.append(f"    Flat:   sa_factor={self.sa_tr_area_factor:.1f} "
                         f"std_factor={self.std_tr_area_factor:.1f}")
        else:
            lines.append(f"  SA Tr Area Factor:         {self.sa_tr_area_factor}")
            lines.append(f"  Std Tr Area Factor:        {self.std_tr_area_factor}")
        lines.append("")
        return lines

    # -----------------------------------------------------------------
    # Analysis pipeline
    # -----------------------------------------------------------------

    def analyze(self):
        """Run the full analysis pipeline and return formatted report."""
        # Step 1: Resolve parameters
        self.resolve_salp()

        # Step 2: Build DRAM baseline spec
        self.compute_dram_spec()

        # Step 3: Scale CACTI memory cells if mem_cell_ff != 4
        self.apply_mem_cell_scaling()

        # Step 4: Compute transistor area model
        self.compute_transistor_model()

        # Step 5: Analyze PIM components
        self.analyze_pim_components()

        # Step 6: Compute area summary at all levels
        self.compute_area_summary()

        # Format report
        lines = []
        lines.append("=" * 60)
        lines.append(f" PIM Area Analysis: {self.pim_name}")
        lines.append("=" * 60)
        lines.append("")
        lines += self.format_input_params()
        source = 'generic DRAM config' if self.dram_source == 'generic' else 'CACTI'
        lines += self.dram_baseline.format_lines(f"DRAM Baseline (from {source})")
        if self.dram_scaled:
            lines += self.dram_scaled.format_lines(
                f"Scaled DRAM (mem_cell = {self.mem_cell_ff} F^2)")
        lines += self.tr_model.format_lines()
        lines.append("PIM Components:")
        for comp in self.pim_results:
            lines.append(comp.format_line())
        lines.append("")
        lines += self.area_summary.format_lines()

        return '\n'.join(lines)

    def run(self, args):
        """Run the PIM area analysis."""
        self.parse_args(args)
        self.read_dram_spec()
        self.read_yosys_results()
        self.read_pim_spec()
        result = self.analyze()

        if self.output_path:
            with open(self.output_path, 'w', encoding='utf-8') as f:
                f.write(result)
            print(f"Written: {self.output_path}")
        else:
            print(result)


def main():
    model = PimAreaModel()
    model.run(sys.argv[1:])


if __name__ == '__main__':
    main()
