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

Each component's logic area is N_T x tr_ratio x A_1T1C, where tr_ratio is the
area of one logic transistor in multiples of the 1T1C cell area. Components
are tier 1 (near-SA logic; default for row/bitline components) or tier 2
(standard-cell logic; default for subarray/bank components), set with
'tier = 1|2' in the PIM config. Both tiers use the same tr_ratio unless set
separately (--tr_ratio_t1, --tr_ratio_t2, or [tr_ratio] in a --calib file).

Optional calibration configs (configs/calibration/*.cfg, --calib, repeatable)
add explicit terms on top of tr_ratio, one feature per section:
    [tr_ratio]           tr_ratio per tier
    [tr_ratio_scale]     per-tier multiplier on any tr_ratio source
    [tech_node]          per-tier logic node relative to the memory-cell node
    [sram]               equivalent transistors per SRAM bit (1RW, 2R1W)
    [route_complexity]   routing transistor-equivalents from Yosys fanout
The component area is
    count x A_1T1C x R[tier] x (N_T + route_tr)
    R[tier] = tr_ratio[tier] x scale[tier] x (tier_tech / dram_tech)^2
N_T comes from Yosys (rtl_module, synthesized as is: registers are flip-flops),
an explicit count (num_transistors_per_feature), or an SRAM macro
(sram_bits x equivalent transistors per bit for sram_ports).

Optional features, imported only when used:
    cacti/cacti_dram_parser.py                 CACTI JSON DRAM specs (-dram_spec *.json)
    calibration/route_complexity_model.py      [route_complexity]

Usage:
    pim_area.py -dram_spec <dram.cfg|cacti.json> -pim_spec <pim.cfg> [-salp N|half|full]
                [--calib <calib.cfg> ...]
                [--rows N] [--bitlines N] [--keep subarrays|capacity]  (generic DRAM only)

Terminology: a bitline is one single-bit column of a subarray; 'column' is
reserved for the multi-bit DRAM column (access granularity).

Example:
    pim_area.py \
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
# Default values
# =============================================================================
DEFAULT_TR_RATIO = 30.0                 # Logic transistor area / 1T1C cell area, both tiers
# Component types whose logic defaults to tier 1 (near-SA); others default to tier 2
TIER1_TYPES = ('row_specific', 'bitline_specific', 'dual_contact_cell')
# Optional component 'category' values (function of the added hardware)
COMPONENT_CATEGORIES = ('register', 'shift', 'logic', 'in_sa_logic', 'row_activation')
DEFAULT_MCELL_TO_DIE_RATIO = 0.45       # Memory cell area / die area
DEFAULT_CORE_TO_DIE_RATIO = 0.75        # Core (subarray) area / die area
# Equivalent transistors per SRAM bit, priced at the component's tier tr_ratio.
# CACTI 1Mb SRAM at 22 nm: 165.5 F^2/bit (1RW) and 547.7 F^2/bit (2R1W), divided
# by the CACTI logic transistor (47.25 F^2) = 3.5 and 11.6, rounded up
# (make analyze-sram reports both).
SRAM_EQ_TR_PER_BIT = {'1RW': 4.0, '2R1W': 12.0}

# Calibration config (--calib) sections and their keys
CALIB_SECTIONS = {
    'tr_ratio': ('tier1', 'tier2'),
    'tr_ratio_scale': ('tier1', 'tier2'),
    'tech_node': ('dram_tech_nm', 'near_sa_tech_nm', 'peripheral_tech_nm'),
    'sram': ('eq_tr_per_bit_1rw', 'eq_tr_per_bit_2r1w'),
    'route_complexity': ('route_weight',),
}
REMOVED_CALIB_SECTIONS = {
    'linear_model': 'use configs/calibration/calib_route_*.cfg ([route_complexity])'
                    ' with a transistor-only tr_ratio',
    'flat_model': 'use configs/calibration/calib_tier2_6x.cfg ([tr_ratio_scale])',
}
# Generic DRAM config sections and their keys (capacity_Gb is an optional check)
DRAM_CONFIG_SECTIONS = {
    'organization': ('num_banks', 'subarrays_per_bank', 'rows_per_subarray',
                     'bitlines_per_subarray', 'capacity_Gb'),
    'physical': ('tech_nm', 'cell_area_F2', 'cell_to_subarray_ratio', 'core_to_die_ratio'),
}
# PIM config keys: [PIM], keys of every component, and keys per component type
PIM_SECTION_KEYS = ('name',)
PIM_COMPONENT_COMMON_KEYS = ('type', 'tier', 'category', 'rtl_module',
                             'num_transistors_per_feature', 'sram_bits', 'sram_ports')
# Transistor count sources; a component uses at most one
PIM_TRANSISTOR_SOURCES = ('rtl_module', 'num_transistors_per_feature', 'sram_bits')
PIM_COMPONENT_KEYS = {
    'bitline_specific': ('num_bitlines_per_feature',),
    'row_specific': ('num_rows_per_feature', 'num_features_per_subarray'),
    'subarray_specific': ('num_bitlines_per_feature', 'num_rows_per_feature',
                          'num_features_per_subarray'),
    'higher_level': ('num_bitlines_per_feature', 'num_features_per_bank',
                     'num_features_per_rank'),
    'dual_contact_cell': ('dcc_doubles_mem_cell_area',),
}
# PIM config fields that moved to calibration configs
REMOVED_PIM_FIELDS = {
    'peripheral_tech_nm': 'set [tech_node] in a calibration config (e.g. calib_tech_AiM.cfg)',
    'memory_cell_F2': 'use --mem_cell_ff for CACTI specs, or cell_area_F2 in a DRAM config',
    'sram_based_reg_file': 'describe the SRAM with sram_bits and sram_ports instead'
                           ' of rtl_module',
}


def check_config_keys(config, section, allowed, config_path):
    """Reject keys outside 'allowed'; configparser would silently ignore them,
    and a misspelled key would fall back to its default."""
    unknown = set(config.options(section)) - {key.lower() for key in allowed}
    if unknown:
        raise ValueError(f"{config_path}: unknown key(s) in [{section}]:"
                         f" {', '.join(sorted(unknown))}; expected {', '.join(allowed)}")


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
        self.bitlines_per_subarray = 0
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
        lines.append(f"  Bitlines per Subarray:     {self.bitlines_per_subarray:>12}")
        lines.append(f"  Subarrays per Bank:        {self.num_subarrays_per_bank:>12}")
        lines.append(f"  Banks per Die:             {self.num_banks:>12}")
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
    """Logic transistor area per tier. tr_ratio is the area of one logic
    transistor in multiples of the 1T1C cell area (the nominal cell footprint).
    Tier 1 is logic next to the sense amplifiers; tier 2 is standard-cell logic."""

    TIER_LABELS = {1: 'Tier 1 (near-SA) tr_ratio:', 2: 'Tier 2 (std. logic) tr_ratio:'}

    def __init__(self):
        self.cell_area_F2 = 0.0        # 1T1C cell area in F^2
        self.F2_um2 = 0.0              # F^2 to um^2 conversion factor
        self.tr_ratio = {1: 0.0, 2: 0.0}      # Base ratio before calibration terms
        self.source = {1: '', 2: ''}   # 'CLI', 'Calib config', 'CACTI', or 'Default'
        self.scale = {1: 1.0, 2: 1.0}         # [tr_ratio_scale]
        self.tech_factor = {1: 1.0, 2: 1.0}   # [tech_node] (tier_tech / dram_tech)^2
        self.tech_note = {1: '', 2: ''}
        self.tr_area_um2 = {1: 0.0, 2: 0.0}   # Effective area of one logic transistor
        self.detail_lines = []         # Extra report lines (CACTI transistor sizes)

    def effective_ratio(self, tier):
        """R[tier]: effective transistor area in multiples of the 1T1C cell."""
        return self.tr_ratio[tier] * self.scale[tier] * self.tech_factor[tier]

    def format_lines(self):
        """Format transistor area model as report lines."""
        cell_um2 = self.cell_area_F2 * self.F2_um2
        lines = []
        lines.append("Transistor Area Model:")
        lines.append(f"  {'1T1C Cell Area:':<36}{self.cell_area_F2:>8.2f} F^2  ({cell_um2:.6f} um^2)")
        for tier in (1, 2):
            if self.scale[tier] == 1.0 and self.tech_factor[tier] == 1.0:
                lines.append(f"  {self.TIER_LABELS[tier]:<36}{self.tr_ratio[tier]:>8.2f}"
                             f"      ({self.tr_area_um2[tier]:.6f} um^2, {self.source[tier]})")
                continue
            lines.append(f"  {self.TIER_LABELS[tier]:<36}{self.tr_ratio[tier]:>8.2f}"
                         f"      ({self.source[tier]})")
            terms = ''
            if self.scale[tier] != 1.0:
                terms += f" x {self.scale[tier]:g} (scale)"
            if self.tech_factor[tier] != 1.0:
                terms += f" x {self.tech_factor[tier]:.3f} ({self.tech_note[tier]})"
            lines.append(f"    {terms.strip()} = {self.effective_ratio(tier):.2f}"
                         f"  ({self.tr_area_um2[tier]:.6f} um^2)")
        lines += self.detail_lines
        lines.append("")
        return lines


class PimComponentResult:
    """Analysis result for a single PIM component."""

    DISPLAY_TYPE = {
        'row_specific': 'ROW',
        'bitline_specific': 'BL',
        'subarray_specific': 'SA',
        'higher_level': 'BANK',
        'dual_contact_cell': 'DCC',
    }

    def __init__(self, name, comp_type, tier, category=''):
        self.name = name
        self.comp_type = comp_type
        self.tier = tier
        self.category = category
        self.display_type = self.DISPLAY_TYPE.get(comp_type, comp_type)
        self.num_features = 0.0        # Per subarray (per bank for higher_level)
        self.display_count = 0         # Actual instance count for display
        self.num_transistors = 0       # Transistors per feature
        self.total_transistors = 0     # display_count * num_transistors
        self.area_um2 = 0.0           # Per subarray (per bank for higher_level)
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
                return (f"  {self.name:<20} {self.display_type:<6} {'-':<3}"
                        f" {'(2x cell area)':>22}"
                        f"  {self.area_um2:>10.2f} um^2"
                        f" ({self.pct_of_subarray:>5.2f}%)")
            return (f"  {self.name:<20} {self.display_type:<6} {'-':<3}"
                    f" {'(no area impact)':>22}")
        return (f"  {self.name:<20} {self.display_type:<6} {'T' + str(self.tier):<3}"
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
        self.has_bank_level = False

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
        if self.has_bank_level:
            lines.append("  Subarray: one-subarray equivalent, with all bank-level hardware in one"
                         " subarray.")
            lines.append("  Bank, Die: bank-level hardware counted once per bank.")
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
        self.json_path = ''
        self.salp = 1
        self.salp_str = '1'
        self.mem_cell_ff = 4

        # Optional organization override (--rows, --bitlines, --keep)
        self.rows_override = None
        self.bitlines_override = None
        self.keep = 'subarrays'
        self.org_override_note = ''

        # tr_ratio per tier from the CLI and calib configs (None = not set)
        self.tr_ratio_cli = {1: None, 2: None}
        self.tr_ratio_config = {1: None, 2: None}

        # Optional calibration terms (--calib), all neutral unless loaded
        self.calib_paths = []
        self.tr_ratio_scale = {1: 1.0, 2: 1.0}
        self.tech_node = None        # {'dram': nm, 1: nm, 2: nm} from [tech_node]
        self.sram_eq_tr = dict(SRAM_EQ_TR_PER_BIT)
        self.sram_eq_tr_source = 'default'
        self.route_model = None      # RouteComplexityModel from [route_complexity]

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
            'bitlines_per_subarray': 0,
            'cell_area_mm2': 0.0,
            'core_area_mm2': 0.0,
            'die_area_mm2': 0.0,
        }

        # PIM architecture
        self.pim_name = ''
        self.pim_components = []

        # Yosys data cache
        self.yosys_transistor_counts = {}
        self.yosys_fo2_capped = {}
        self.yosys_seq_transistors = {}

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
        parser.add_argument('--tr_ratio', type=float, default=None,
                            help='Logic transistor area / 1T1C cell area, for both tiers '
                                 f'(default: calib config, CACTI-derived, or {DEFAULT_TR_RATIO:g})')
        parser.add_argument('--tr_ratio_t1', type=float, default=None,
                            help='tr_ratio for tier-1 (near-SA) logic; overrides --tr_ratio')
        parser.add_argument('--tr_ratio_t2', type=float, default=None,
                            help='tr_ratio for tier-2 (standard-cell) logic; overrides --tr_ratio')
        parser.add_argument('--calib', type=str, action='append', default=[],
                            help='Optional calibration config, repeatable '
                                 '(e.g., configs/calibration/calib_tier2_6x.cfg)')
        parser.add_argument('--rows', type=int, default=None,
                            help='Override rows per subarray (generic DRAM configs only)')
        parser.add_argument('--bitlines', type=int, default=None,
                            help='Override bitlines per subarray (generic DRAM configs only)')
        parser.add_argument('--keep', choices=('subarrays', 'capacity'), default='subarrays',
                            help='With --rows/--bitlines, keep subarrays per bank (capacity changes) '
                                 'or bank capacity (subarray count changes) (default: subarrays)')
        parser.add_argument('--mem_cell_ff', type=int, default=6,
                            help='1T1C memory cell area in F^2 for CACTI specs; 4 = CACTI default, '
                                 '6 = commodity DRAM (default: 6). Ignored for generic DRAM configs.')
        parser.add_argument('-o', '--output', type=str, default='',
                            help='Output file path (default: stdout)')
        parser.add_argument('--json', type=str, default='',
                            help='Also write all inputs and results to this JSON file')

        parsed = parser.parse_args(args)
        self.json_path = parsed.json

        self.dram_spec_path = parsed.dram_spec
        self.pim_spec_path = parsed.pim_spec
        self.yosys_results_path = parsed.yosys_results
        self.salp_str = parsed.salp.lower()
        self.mem_cell_ff = parsed.mem_cell_ff
        self.output_path = parsed.output

        for key in ('rows', 'bitlines'):
            value = getattr(parsed, key)
            if value is not None and value <= 0:
                parser.error(f"--{key} must be positive, got {value}")
        self.rows_override = parsed.rows
        self.bitlines_override = parsed.bitlines
        self.keep = parsed.keep

        for tier, value in ((1, parsed.tr_ratio_t1), (2, parsed.tr_ratio_t2)):
            if value is None:
                value = parsed.tr_ratio
            if value is not None and value <= 0:
                parser.error(f"tr_ratio for tier {tier} must be positive, got {value:g}")
            self.tr_ratio_cli[tier] = value

        self.load_calib_configs(parsed.calib)

        if not self.yosys_results_path:
            base_dir = os.path.dirname(self.dram_spec_path)
            candidate = os.path.join(base_dir, 'yosys_analysis.log')
            if os.path.exists(candidate):
                self.yosys_results_path = candidate

    def load_calib_configs(self, config_paths):
        """Load optional calibration configs (--calib). Each section may appear
        in only one of the loaded files."""
        section_owner = {}
        seen = set()
        for config_path in config_paths:
            real_path = os.path.realpath(config_path)
            if real_path in seen:
                continue
            seen.add(real_path)
            if not os.path.exists(config_path):
                raise FileNotFoundError(f"Calibration config not found: {config_path}")

            config = configparser.ConfigParser(inline_comment_prefixes=('#', ';'))
            config.read(config_path)
            for section in config.sections():
                if section in REMOVED_CALIB_SECTIONS:
                    raise ValueError(f"{config_path}: [{section}] is no longer supported;"
                                     f" {REMOVED_CALIB_SECTIONS[section]}")
                if section not in CALIB_SECTIONS:
                    raise ValueError(f"{config_path}: unknown section [{section}]; expected one of"
                                     f" {', '.join(CALIB_SECTIONS)}")
                if section in section_owner:
                    raise ValueError(f"[{section}] is set in both {section_owner[section]}"
                                     f" and {config_path}")
                section_owner[section] = config_path
                check_config_keys(config, section, CALIB_SECTIONS[section], config_path)
            self.load_calib_sections(config, config_path)
            self.calib_paths.append(config_path)

    def load_calib_sections(self, config, config_path):
        """Apply the sections of one calibration config."""
        def positive(section, key, value):
            if value is not None and value <= 0:
                raise ValueError(f"{config_path}: [{section}] {key} must be positive")
            return value

        if config.has_section('tr_ratio'):
            tier1 = config.getfloat('tr_ratio', 'tier1', fallback=None)
            tier2 = config.getfloat('tr_ratio', 'tier2', fallback=tier1)
            self.tr_ratio_config[1] = positive('tr_ratio', 'tier1', tier1)
            self.tr_ratio_config[2] = positive('tr_ratio', 'tier2', tier2)

        if config.has_section('tr_ratio_scale'):
            for tier in (1, 2):
                key = f'tier{tier}'
                self.tr_ratio_scale[tier] = positive(
                    'tr_ratio_scale', key, config.getfloat('tr_ratio_scale', key, fallback=1.0))

        if config.has_section('tech_node'):
            if not config.has_option('tech_node', 'dram_tech_nm'):
                raise ValueError(f"{config_path}: [tech_node] needs dram_tech_nm")
            dram_nm = positive('tech_node', 'dram_tech_nm',
                               config.getfloat('tech_node', 'dram_tech_nm'))
            self.tech_node = {'dram': dram_nm}
            for tier, key in ((1, 'near_sa_tech_nm'), (2, 'peripheral_tech_nm')):
                self.tech_node[tier] = positive(
                    'tech_node', key, config.getfloat('tech_node', key, fallback=dram_nm))

        if config.has_section('sram'):
            for ports in self.sram_eq_tr:
                key = f'eq_tr_per_bit_{ports.lower()}'
                self.sram_eq_tr[ports] = positive(
                    'sram', key, config.getfloat('sram', key, fallback=self.sram_eq_tr[ports]))
            self.sram_eq_tr_source = os.path.basename(config_path)

        if config.has_section('route_complexity'):
            from .calibration.route_complexity_model import RouteComplexityModel
            self.route_model = RouteComplexityModel(config, config_path)

    def read_dram_spec(self):
        """Read DRAM specifications from a generic DRAM config or CACTI JSON."""
        if not os.path.exists(self.dram_spec_path):
            raise FileNotFoundError(f"DRAM spec file not found: {self.dram_spec_path}")

        if self.dram_spec_path.endswith('.cfg'):
            self.dram_source = 'generic'
            self.read_generic_dram_spec()
        elif self.rows_override is not None or self.bitlines_override is not None:
            raise ValueError("--rows/--bitlines apply to generic DRAM configs only; CACTI"
                             " areas belong to CACTI's own organization")
        else:
            from .cacti import cacti_dram_parser
            self.dram_source = 'cacti'
            cacti_dram_parser.read_cacti_dram_spec(self.dram_spec_path, self.dram)

    def read_generic_dram_spec(self):
        """Read a generic DRAM physical model config into self.dram.

        Areas follow from the organization and physical ratios:
          subarray cell area = rows * bitlines * cell_area_F2 * F^2
          subarray area      = subarray cell area / cell_to_subarray_ratio
          core area          = num_banks * subarrays_per_bank * subarray area
          die area           = core area / core_to_die_ratio
        """
        config = configparser.ConfigParser(inline_comment_prefixes=('#', ';'))
        config.read(self.dram_spec_path)
        for section in config.sections():
            if section not in DRAM_CONFIG_SECTIONS:
                raise ValueError(f"{self.dram_spec_path}: unknown section [{section}]; expected"
                                 f" one of {', '.join(DRAM_CONFIG_SECTIONS)}")
            check_config_keys(config, section, DRAM_CONFIG_SECTIONS[section], self.dram_spec_path)

        def get(section, key, conv=float, fallback=None):
            if config.has_option(section, key):
                return conv(config.get(section, key))
            if fallback is None:
                raise ValueError(f"{self.dram_spec_path}: missing [{section}] {key}")
            return fallback

        num_banks = get('organization', 'num_banks', int)
        subarrays_per_bank = get('organization', 'subarrays_per_bank', int)
        rows = get('organization', 'rows_per_subarray', int)
        bitlines = get('organization', 'bitlines_per_subarray', int)
        tech_nm = get('physical', 'tech_nm', int)
        cell_F2 = get('physical', 'cell_area_F2')
        cell_to_subarray = get('physical', 'cell_to_subarray_ratio')
        core_to_die = get('physical', 'core_to_die_ratio')
        for key, ratio in (('cell_to_subarray_ratio', cell_to_subarray),
                           ('core_to_die_ratio', core_to_die)):
            if not 0 < ratio <= 1:
                raise ValueError(f"{self.dram_spec_path}: {key} must be in (0, 1], got {ratio}")

        total_bits = num_banks * subarrays_per_bank * rows * bitlines
        total_size_Gb = total_bits / (1024 ** 3)
        capacity_Gb = get('organization', 'capacity_Gb', fallback=total_size_Gb)
        if abs(capacity_Gb - total_size_Gb) > 1e-9:
            raise ValueError(
                f"{self.dram_spec_path}: capacity_Gb = {capacity_Gb} does not match"
                f" the organization ({total_size_Gb:g} Gb)")

        if self.rows_override is not None or self.bitlines_override is not None:
            new_rows = self.rows_override or rows
            new_bitlines = self.bitlines_override or bitlines
            if self.keep == 'capacity':
                bank_bits = subarrays_per_bank * rows * bitlines
                if bank_bits % (new_rows * new_bitlines):
                    raise ValueError(
                        f"--keep capacity: bank of {bank_bits} bits is not a whole number of"
                        f" {new_rows} x {new_bitlines} subarrays")
                subarrays_per_bank = bank_bits // (new_rows * new_bitlines)
            rows, bitlines = new_rows, new_bitlines
            total_bits = num_banks * subarrays_per_bank * rows * bitlines
            total_size_Gb = total_bits / (1024 ** 3)
            self.org_override_note = (f"{rows} x {bitlines}, {subarrays_per_bank} subarrays/bank,"
                                      f" {total_size_Gb:g} Gb (keep {self.keep})")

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
        self.dram['bitlines_per_subarray'] = bitlines
        self.dram['cell_area_mm2'] = cell_area_mm2
        self.dram['core_area_mm2'] = core_area_mm2
        self.dram['die_area_mm2'] = die_area_mm2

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

        config = configparser.ConfigParser(inline_comment_prefixes=('#', ';'))
        config.read(self.pim_spec_path)

        for section in config.sections():
            for key, new_home in REMOVED_PIM_FIELDS.items():
                if config.has_option(section, key):
                    raise ValueError(f"{self.pim_spec_path}: [{section}] {key} is no longer"
                                     f" a PIM config field; {new_home}")
            if section == 'PIM':
                check_config_keys(config, section, PIM_SECTION_KEYS, self.pim_spec_path)
                self.pim_name = config.get(section, 'name', fallback='Unknown')
            elif section.startswith('component:'):
                name = section.split(':', 1)[1]
                comp_type = config.get(section, 'type', fallback='')
                if comp_type not in PIM_COMPONENT_KEYS:
                    raise ValueError(f"{self.pim_spec_path}: [{section}] type must be one of"
                                     f" {', '.join(PIM_COMPONENT_KEYS)}, got '{comp_type}'")
                check_config_keys(config, section,
                                  PIM_COMPONENT_COMMON_KEYS + PIM_COMPONENT_KEYS[comp_type],
                                  self.pim_spec_path)
                default_tier = 1 if comp_type in TIER1_TYPES else 2
                tier = config.getint(section, 'tier', fallback=default_tier)
                if tier not in (1, 2):
                    raise ValueError(f"{self.pim_spec_path}: [{section}] tier must be 1 or 2, got {tier}")
                category = config.get(section, 'category', fallback='')
                if category and category not in COMPONENT_CATEGORIES:
                    raise ValueError(f"{self.pim_spec_path}: [{section}] category must be one of"
                                     f" {', '.join(COMPONENT_CATEGORIES)}, got '{category}'")

                component = {
                    'name': name,
                    'type': comp_type,
                    'tier': tier,
                    'category': category,
                    'num_transistors': 0,
                }

                sources = [key for key in PIM_TRANSISTOR_SOURCES if config.has_option(section, key)]
                if len(sources) > 1:
                    raise ValueError(f"{self.pim_spec_path}: [{section}] sets {' and '.join(sources)};"
                                     f" use only one of {', '.join(PIM_TRANSISTOR_SOURCES)}")
                if config.has_option(section, 'sram_ports') != config.has_option(section, 'sram_bits'):
                    raise ValueError(f"{self.pim_spec_path}: [{section}] sram_bits and sram_ports"
                                     f" go together")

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
                        raise ValueError(f"{self.pim_spec_path}: [{section}] rtl_module"
                                         f" '{rtl_module}' is not in the Yosys results"
                                         f" ({self.yosys_results_path or 'none given'});"
                                         f" add it to RTL_MODULES and run 'make analyze-yosys'")
                elif config.has_option(section, 'num_transistors_per_feature'):
                    component['num_transistors'] = config.getint(section, 'num_transistors_per_feature')
                elif config.has_option(section, 'sram_bits'):
                    bits = config.getint(section, 'sram_bits')
                    ports = config.get(section, 'sram_ports').upper()
                    if bits <= 0:
                        raise ValueError(f"{self.pim_spec_path}: [{section}] sram_bits must be"
                                         f" positive, got {bits}")
                    if ports not in self.sram_eq_tr:
                        raise ValueError(f"{self.pim_spec_path}: [{section}] sram_ports must be one"
                                         f" of {', '.join(self.sram_eq_tr)}, got '{ports}'")
                    num_tr = bits * self.sram_eq_tr[ports]
                    component['num_transistors'] = int(num_tr) if num_tr.is_integer() else num_tr
                    component['sram'] = (bits, ports)

                if comp_type == 'bitline_specific':
                    component['num_bitlines_per_feature'] = config.getfloat(
                        section, 'num_bitlines_per_feature', fallback=1.0)
                elif comp_type == 'row_specific':
                    component['num_rows_per_feature'] = config.getfloat(
                        section, 'num_rows_per_feature', fallback=1.0)
                    if config.has_option(section, 'num_features_per_subarray'):
                        component['num_features_per_subarray'] = config.getint(
                            section, 'num_features_per_subarray')
                elif comp_type == 'subarray_specific':
                    if config.has_option(section, 'num_bitlines_per_feature'):
                        component['num_bitlines_per_feature'] = config.getfloat(
                            section, 'num_bitlines_per_feature')
                    elif config.has_option(section, 'num_rows_per_feature'):
                        component['num_rows_per_feature'] = config.getfloat(
                            section, 'num_rows_per_feature')
                    else:
                        component['num_features_per_subarray'] = config.getint(
                            section, 'num_features_per_subarray', fallback=1)
                elif comp_type == 'higher_level':
                    if config.has_option(section, 'num_bitlines_per_feature'):
                        component['num_bitlines_per_feature'] = config.getfloat(
                            section, 'num_bitlines_per_feature')
                    component['num_features_per_bank'] = config.getint(
                        section, 'num_features_per_bank', fallback=0)
                    component['num_features_per_rank'] = config.getint(
                        section, 'num_features_per_rank', fallback=0)
                elif comp_type == 'dual_contact_cell':
                    component['dcc_doubles_mem_cell_area'] = config.getboolean(
                        section, 'dcc_doubles_mem_cell_area', fallback=False)

                self.pim_components.append(component)
            else:
                raise ValueError(f"{self.pim_spec_path}: unknown section [{section}];"
                                 f" expected [PIM] or [component:<name>]")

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
        if self.salp_str == 'half' and num_subarrays % 2:
            print(f"Warning: SALP half of an odd {num_subarrays} subarrays per bank rounds down"
                  f" to {self.salp}", file=sys.stderr)
        if self.salp > num_subarrays // 2:
            print(f"Warning: SALP {self.salp} of {num_subarrays} subarrays exceeds alternate"
                  f" subarrays, which may not be feasible for open-bitline DRAM",
                  file=sys.stderr)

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
        spec.bitlines_per_subarray = self.dram['bitlines_per_subarray']

        spec.cell_area_F2 = self.dram['dram_cell_area_F2']
        cell_area_um2_nominal = spec.cell_area_F2 * spec.F2_um2
        spec.cell_area_um2 = (self.dram['dram_cell_area_um2']
                              if self.dram['dram_cell_area_um2'] > 0
                              else cell_area_um2_nominal)

        bits_per_subarray = spec.rows_in_subarray * spec.bitlines_per_subarray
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
            from .cacti import cacti_dram_parser
            cacti_um2, cacti_F2 = cacti_dram_parser.cacti_derived_cell_area_F2(self.dram)
            self.dram_baseline.cacti_derived_cell_um2 = cacti_um2
            self.dram_baseline.cacti_derived_cell_F2 = cacti_F2

    def apply_mem_cell_scaling(self):
        """For CACTI specs with mem_cell_ff != 4, scale memory cell areas and create
        a scaled DramSpec. Generic DRAM configs give the cell area directly."""
        if self.mem_cell_ff == 4 or self.dram_source == 'generic':
            self.dram_scaled = None
            return

        from .cacti import cacti_dram_parser
        cacti_dram_parser.apply_mem_cell_scaling(self.dram, self.mem_cell_ff)
        self.dram_scaled = self.build_dram_spec()

    def compute_transistor_model(self):
        """Resolve tr_ratio per tier and create the TransistorModel.
        Sources, highest priority first: CLI, calib config [tr_ratio],
        CACTI-derived (CACTI DRAM specs only), DEFAULT_TR_RATIO.
        The optional [tr_ratio_scale] and [tech_node] terms multiply the result."""
        spec = self.dram_scaled if self.dram_scaled else self.dram_baseline

        model = TransistorModel()
        model.F2_um2 = spec.F2_um2
        model.cell_area_F2 = spec.cell_area_F2
        cell_um2 = spec.cell_area_F2 * spec.F2_um2

        cacti_area_um2 = {1: 0.0, 2: 0.0}
        cacti_lines = {1: [], 2: []}
        if self.dram_source == 'cacti':
            from .cacti import cacti_dram_parser
            cacti_area_um2, cacti_lines = cacti_dram_parser.derived_tr_area_um2(
                self.dram, spec.F2_um2)

        for tier in (1, 2):
            if self.tr_ratio_cli[tier] is not None:
                ratio, source = self.tr_ratio_cli[tier], 'CLI'
            elif self.tr_ratio_config[tier] is not None:
                ratio, source = self.tr_ratio_config[tier], 'Calib config'
            elif cacti_area_um2[tier] > 0:
                ratio, source = None, 'CACTI'
                base_area_um2 = cacti_area_um2[tier]
                model.detail_lines += cacti_lines[tier]
            else:
                ratio, source = DEFAULT_TR_RATIO, 'Default'
            if ratio is not None:
                base_area_um2 = ratio * cell_um2
            else:
                ratio = base_area_um2 / cell_um2
            model.tr_ratio[tier] = ratio
            model.source[tier] = source

            model.scale[tier] = self.tr_ratio_scale[tier]
            if self.tech_node is not None:
                model.tech_factor[tier] = (self.tech_node[tier] / self.tech_node['dram']) ** 2
                model.tech_note[tier] = (f"tech {self.tech_node[tier]:g}/"
                                         f"{self.tech_node['dram']:g} nm")
            model.tr_area_um2[tier] = base_area_um2 * model.scale[tier] * model.tech_factor[tier]

        self.tr_model = model

    def analyze_pim_components(self):
        """Analyze each PIM component and create PimComponentResult list."""
        spec = self.dram_scaled if self.dram_scaled else self.dram_baseline
        tr = self.tr_model

        rows = spec.rows_in_subarray
        bitlines = spec.bitlines_per_subarray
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

            tier = comp['tier']
            result = PimComponentResult(name, comp_type, tier, comp['category'])
            result.num_transistors = num_tr
            result.rtl_module = comp.get('rtl_module', '')

            per_bank = per_rank = 0
            if comp_type == 'higher_level':
                if 'num_bitlines_per_feature' in comp:
                    per_bank = bitlines / comp['num_bitlines_per_feature']
                else:
                    per_bank = comp.get('num_features_per_bank', 0)
                    per_rank = comp.get('num_features_per_rank', 0)

            # --- Dual-contact cell: special handling ---
            if comp_type == 'dual_contact_cell':
                result.is_dcc = True
                if comp.get('dcc_doubles_mem_cell_area', False):
                    result.area_um2 = subarray_cell_area
                    result.pct_of_subarray = (result.area_um2 / subarray_area * 100
                                              if subarray_area > 0 else 0)
                    result.dcc_note = '2x cell area'
                    self.total_pim_per_subarray_um2 += result.area_um2
                    self.total_subarray_level_um2 += result.area_um2
                else:
                    result.dcc_note = 'no area impact'
                self.pim_results.append(result)
                continue

            # --- Number of features per subarray ---
            if comp_type == 'bitline_specific':
                bitlines_per_feature = comp.get('num_bitlines_per_feature', 1.0)
                num_features = bitlines / bitlines_per_feature
            elif comp_type == 'row_specific':
                if 'num_features_per_subarray' in comp:
                    num_features = comp['num_features_per_subarray']
                else:
                    rows_per_feature = comp.get('num_rows_per_feature', 1.0)
                    num_features = rows / rows_per_feature
            elif comp_type == 'subarray_specific':
                if 'num_bitlines_per_feature' in comp:
                    num_features = bitlines / comp['num_bitlines_per_feature']
                elif 'num_rows_per_feature' in comp:
                    num_features = rows / comp['num_rows_per_feature']
                else:
                    num_features = comp.get('num_features_per_subarray', 1)
            elif comp_type == 'higher_level':
                # One-subarray equivalent: all bank-level hardware is attributed
                # to one subarray; the bank and die totals count it once per bank.
                if per_bank > 0:
                    num_features = per_bank
                elif per_rank > 0:
                    num_features = per_rank / num_banks
                    result.display_type = 'die'
                else:
                    num_features = 0
            else:
                num_features = 0

            result.num_features = num_features

            # Display count: actual instances (per-bank or per-rank for higher_level)
            if comp_type == 'higher_level':
                result.display_count = per_bank or per_rank
            else:
                result.display_count = num_features

            # Transistor area: R[tier] per transistor, plus the optional
            # route transistor-equivalents
            tags = []
            route_tr = 0.0
            if self.route_model is not None and self.route_model.applies_to(comp):
                route_tr = self.route_model.route_transistors(comp)
                fo2_per_tr = self.route_model.fo2_per_tr(comp)
                eff_ratio = tr.effective_ratio(tier) * (1 + self.route_model.route_weight * fo2_per_tr)
                tags.append(f"route: fo2_per_tr {fo2_per_tr:.2f}, eff. tr_ratio {eff_ratio:.1f}")

            result.area_um2 = num_features * (num_tr + route_tr) * tr.tr_area_um2[tier]
            result.area_model = '+'.join(['tr_ratio'] + [t.split(':')[0] for t in tags])

            result.total_transistors = int(result.display_count * num_tr)
            result.pct_of_subarray = (result.area_um2 / subarray_area * 100
                                      if subarray_area > 0 else 0)

            # Source annotation
            model_tag = f" [{'; '.join(tags)}]" if tags else ''
            if result.rtl_module:
                bpf = comp.get('num_bitlines_per_feature', 0)
                rpf = comp.get('num_rows_per_feature', 0)
                seq_tr = comp.get('seq_transistors', 0)
                seq_note = f", seq {seq_tr}T" if seq_tr else ''
                if bpf > 1:
                    result.tr_source_note = (f"({result.rtl_module} per {int(bpf)} bitlines"
                                             f"{seq_note}){model_tag}")
                elif rpf > 1:
                    result.tr_source_note = (f"({result.rtl_module} per {int(rpf)} rows"
                                             f"{seq_note}){model_tag}")
                else:
                    result.tr_source_note = f"({result.rtl_module}{seq_note}){model_tag}"
            elif 'sram' in comp:
                bits, ports = comp['sram']
                result.tr_source_note = (f"(SRAM {bits} b x {self.sram_eq_tr[ports]:g} eq. T,"
                                         f" {ports})")
            elif model_tag:
                result.tr_source_note = model_tag.strip()

            # Accumulate area totals
            self.total_pim_per_subarray_um2 += result.area_um2

            if comp_type == 'higher_level':
                self.total_bank_level_um2 += result.area_um2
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
        summary.has_bank_level = any(res.comp_type == 'higher_level' for res in self.pim_results)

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
        if self.org_override_note:
            lines.append(f"  Organization Override:     {self.org_override_note}")
        lines.append(f"  PIM Spec:                  {os.path.basename(self.pim_spec_path)}")
        if self.salp_str in ('half', 'full'):
            lines.append(f"  SALP:                      {self.salp} ({self.salp_str})")
        else:
            lines.append(f"  SALP:                      {self.salp}")
        if self.dram_source == 'generic':
            lines.append(f"  Mem Cell (F^2):            {self.dram['dram_cell_area_F2']:g} (DRAM config)")
        else:
            lines.append(f"  Mem Cell (F^2):            {self.mem_cell_ff}")
        if self.calib_paths:
            names = ', '.join(os.path.basename(p) for p in self.calib_paths)
            lines.append(f"  Calibration:               {names}")
        if self.route_model is not None:
            lines.append(f"    {self.route_model.format_params()}")
        if any('sram' in comp for comp in self.pim_components):
            eq_tr = ', '.join(f"{ports} {value:g}" for ports, value in self.sram_eq_tr.items())
            lines.append(f"  SRAM eq. T per bit:        {eq_tr} ({self.sram_eq_tr_source})")
        lines.append("")
        return lines

    def format_per_bitline(self):
        """Format added transistors per bitline: subarray-level by category,
        bank-level hardware as one total per bank over one subarray's bitlines."""
        spec = self.dram_scaled if self.dram_scaled else self.dram_baseline
        bitlines = spec.bitlines_per_subarray
        by_category = {}
        bank_tr = 0.0
        for res in self.pim_results:
            if res.is_dcc:
                continue
            if res.comp_type == 'higher_level':
                bank_tr += res.num_features * res.num_transistors
            else:
                key = res.category or 'uncategorized'
                by_category[key] = by_category.get(key, 0.0) + res.num_features * res.num_transistors

        lines = [f"Added Transistors per Bitline ({bitlines} bitlines):"]
        order = list(COMPONENT_CATEGORIES) + ['uncategorized']
        for key in sorted(by_category, key=order.index):
            lines.append(f"  {key:<24} {by_category[key] / bitlines:>10.2f}")
        if by_category:
            lines.append(f"  {'subarray-level total':<24} {sum(by_category.values()) / bitlines:>10.2f}")
        if bank_tr:
            lines.append(f"  {'bank-level unit':<24} {bank_tr / bitlines:>10.2f}"
                         f"  (per bank over one subarray's {bitlines} bitlines)")
        if len(lines) == 1:
            lines.append("  (none)")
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
        lines += self.format_per_bitline()
        lines += self.area_summary.format_lines()

        return '\n'.join(lines)

    def results_dict(self):
        """All inputs and results of the last analyze(), for --json."""
        spec = self.dram_scaled if self.dram_scaled else self.dram_baseline
        tr = self.tr_model
        num_subarrays = spec.num_subarrays_per_bank

        components = []
        tr_per_bank = {1: 0.0, 2: 0.0}
        per_bitline = {}
        bank_level_tr = 0.0
        for res, comp in zip(self.pim_results, self.pim_components):
            bank_level = res.comp_type == 'higher_level'
            tr_per_subarray = res.num_features * res.num_transistors
            if bank_level:
                tr_bank = tr_per_subarray
                bank_level_tr += tr_bank
            else:
                tr_bank = tr_per_subarray * self.salp
                if not res.is_dcc:
                    key = res.category or 'uncategorized'
                    per_bitline[key] = (per_bitline.get(key, 0.0)
                                        + tr_per_subarray / spec.bitlines_per_subarray)
            tr_per_bank[res.tier] += tr_bank
            sram = comp.get('sram')
            components.append({
                'name': res.name,
                'type': res.comp_type,
                'level': 'bank' if bank_level else 'subarray',
                'tier': res.tier,
                'category': res.category,
                'source': ('rtl' if res.rtl_module else 'sram' if sram
                           else 'dcc' if res.is_dcc else 'count'),
                'rtl_module': res.rtl_module,
                'seq_transistors': comp.get('seq_transistors', 0),
                'sram_bits': sram[0] if sram else 0,
                'sram_ports': sram[1] if sram else '',
                'transistors_per_instance': res.num_transistors,
                'instances': res.display_count,
                'instances_per_subarray': res.num_features,
                'transistors_per_subarray': tr_per_subarray,
                'transistors_per_bitline': tr_per_subarray / spec.bitlines_per_subarray,
                'transistors_per_bank': tr_bank,
                'area_um2_per_subarray': res.area_um2,
                'pct_of_subarray': res.pct_of_subarray,
                'note': res.tr_source_note or res.dcc_note,
            })

        summary = self.area_summary
        levels = {}
        for label, baseline, pim in (('subarray', summary.subarray_baseline_um2, summary.subarray_pim_um2),
                                     ('bank', summary.bank_baseline_um2, summary.bank_pim_um2),
                                     ('die', summary.die_baseline_um2, summary.die_pim_um2)):
            levels[label] = {'baseline_um2': baseline, 'pim_um2': pim,
                             'pct': pim / baseline * 100 if baseline > 0 else 0}

        total_tr = tr_per_bank[1] + tr_per_bank[2]
        return {
            'inputs': {
                'dram_spec': os.path.basename(self.dram_spec_path),
                'dram_source': self.dram_source,
                'pim_spec': os.path.basename(self.pim_spec_path),
                'pim_name': self.pim_name,
                'salp': self.salp,
                'salp_str': self.salp_str,
                'calib': [os.path.basename(p) for p in self.calib_paths],
                'org_override': self.org_override_note,
                'mem_cell_ff': self.mem_cell_ff,
            },
            'dram': {
                'tech_nm': spec.tech_nm,
                'capacity_Gb': spec.total_size_Gb,
                'num_banks': spec.num_banks,
                'subarrays_per_bank': num_subarrays,
                'rows_per_subarray': spec.rows_in_subarray,
                'bitlines_per_subarray': spec.bitlines_per_subarray,
                'cell_area_F2': spec.cell_area_F2,
                'cell_area_um2': spec.cell_area_um2,
                'subarray_area_um2': spec.subarray_area_um2,
                'bank_area_um2': spec.bank_area_um2,
                'die_area_um2': spec.die_area_um2,
            },
            'tr_model': {
                f'tier{tier}': {
                    'tr_ratio': tr.tr_ratio[tier],
                    'source': tr.source[tier],
                    'scale': tr.scale[tier],
                    'tech_factor': tr.tech_factor[tier],
                    'effective_ratio': tr.effective_ratio(tier),
                    'tr_area_um2': tr.tr_area_um2[tier],
                } for tier in (1, 2)
            },
            'sram_eq_tr_per_bit': dict(self.sram_eq_tr),
            'components': components,
            'transistors_per_bitline': {
                **per_bitline,
                'subarray_level': sum(per_bitline.values()),
                'bank_level': bank_level_tr / spec.bitlines_per_subarray,
            },
            'transistors_per_bank': {
                'tier1': tr_per_bank[1],
                'tier2': tr_per_bank[2],
                'total': total_tr,
                'tier2_share': tr_per_bank[2] / total_tr if total_tr > 0 else 0,
            },
            'area': levels,
        }

    def run(self, args):
        """Run the PIM area analysis."""
        self.parse_args(args)
        self.read_dram_spec()
        self.read_yosys_results()
        self.read_pim_spec()
        result = self.analyze()

        if self.json_path:
            with open(self.json_path, 'w', encoding='utf-8') as f:
                json.dump(self.results_dict(), f, indent=2)
                f.write('\n')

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
