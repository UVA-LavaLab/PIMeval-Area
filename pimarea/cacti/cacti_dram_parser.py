#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CACTI DRAM parser - DRAM physical parameters from CACTI results.

Copyright (c) 2025-2026 University of Virginia
This file is licensed under the MIT License.
See the LICENSE file in the root of this repository for more details.

Optional feature, used by pim_area_model.py when -dram_spec is a CACTI JSON
file (results/cacti/cacti_*.json, written by cacti_result_analyzer.py).
The functions fill and update the same DRAM dict that a generic DRAM config
fills, so the rest of the area model is shared. Unless a tr_ratio is given,
the per-tier logic transistor area is derived from CACTI transistor sizes.

Author: Deyuan Guo
Date: 02/15/2026
"""

import json

DEFAULT_CELL_AREA_F2 = 4.0              # DRAM cell area in F^2 (placeholder for non-1T1C)


def read_cacti_dram_spec(dram_spec_path, dram):
    """Read DRAM specifications from CACTI JSON output into the dram dict."""
    with open(dram_spec_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    params = data.get('params', {})
    derived = data.get('derived', {})

    dram['tech_size_nm'] = params.get('tech_size_nm', 22)
    dram['dram_cell_area_F2'] = derived.get('dram_cell_area_F2', DEFAULT_CELL_AREA_F2)
    dram['dram_cell_area_um2'] = derived.get('dram_cell_area_um2', 0.0)
    dram['num_banks'] = params.get('num_banks', 8)
    dram['rows_in_subarray'] = params.get('rows_in_subarray', 1024)
    dram['columns_in_subarray'] = params.get('page_size_bits', 8192)
    dram['cell_area_mm2'] = params.get('dram_cell_area_mm2', 0.0)
    dram['core_area_mm2'] = params.get('dram_core_area_mm2', 0.0)
    dram['die_area_mm2'] = params.get('dram_area_per_die_mm2', 0.0)
    dram['logic_tr_area_um2'] = derived.get('logic_tr_area_um2', 0.0)
    dram['std_logic_tr_area_um2'] = derived.get('std_logic_tr_area_um2', 0.0)
    dram['logic_tr_F2'] = derived.get('logic_tr_F2', 0.0)
    dram['std_logic_tr_F2'] = derived.get('std_logic_tr_F2', 0.0)

    total_size_Gb = params.get('total_memory_size_Gb', 8.0)
    dram['total_size_Gb'] = total_size_Gb
    total_bits = total_size_Gb * 1024 * 1024 * 1024
    bits_per_subarray = dram['rows_in_subarray'] * dram['columns_in_subarray']
    if dram['num_banks'] <= 0 or bits_per_subarray <= 0:
        raise ValueError(
            f"Invalid DRAM spec: num_banks={dram['num_banks']},"
            f" rows={dram['rows_in_subarray']},"
            f" columns={dram['columns_in_subarray']}")
    bits_per_bank = total_bits / dram['num_banks']
    dram['num_subarrays_per_bank'] = int(bits_per_bank / bits_per_subarray)
    assert dram['num_subarrays_per_bank'] > 0, (
        f"Derived num_subarrays_per_bank is 0"
        f" (bits_per_bank={bits_per_bank},"
        f" bits_per_subarray={bits_per_subarray})")


def cacti_derived_cell_area_F2(dram):
    """Compute 1T1C cell area from CACTI: (subarray cell area) / (subarray bits).
    Returns (area_um2, snapped_F2). F^2 snapped to even: [4,6)->4, [6,8)->6, etc.
    Uses raw CACTI values before any mem_cell_ff scaling.
    """
    cell_mm2 = dram.get('cell_area_mm2', 0.0)
    num_banks = dram.get('num_banks', 1)
    num_subarrays = dram.get('num_subarrays_per_bank', 1)
    rows = dram.get('rows_in_subarray', 0)
    cols = dram.get('columns_in_subarray', 0)
    if not (cell_mm2 > 0 and num_banks > 0 and num_subarrays > 0 and rows > 0 and cols > 0):
        return None, None
    bits_per_subarray = rows * cols
    subarray_cell_um2 = (cell_mm2 * 1e6) / (num_banks * num_subarrays)
    area_per_cell_um2 = subarray_cell_um2 / bits_per_subarray
    tech_nm = dram['tech_size_nm']
    F_um = tech_nm / 1000.0
    F2_um2 = F_um * F_um
    raw_F2 = area_per_cell_um2 / F2_um2 if F2_um2 > 0 else None
    if raw_F2 is None or raw_F2 <= 0:
        return area_per_cell_um2, None
    snapped_F2 = max(2, 2 * int(raw_F2 // 2))
    return area_per_cell_um2, snapped_F2


def apply_mem_cell_scaling(dram, mem_cell_ff):
    """Scale CACTI's 4F^2 memory cell areas to mem_cell_ff F^2 in the dram dict.
    The core and die areas grow by the added cell area."""
    scale = mem_cell_ff / 4.0
    orig_cell_mm2 = dram['cell_area_mm2']
    dram['cell_area_mm2'] = orig_cell_mm2 * scale
    if dram['dram_cell_area_um2'] > 0:
        dram['dram_cell_area_um2'] *= scale
    if dram['dram_cell_area_F2'] > 0:
        dram['dram_cell_area_F2'] *= scale
    delta_mm2 = orig_cell_mm2 * (scale - 1.0)
    if dram['core_area_mm2'] > 0:
        dram['core_area_mm2'] += delta_mm2
    if dram['die_area_mm2'] > 0:
        dram['die_area_mm2'] += delta_mm2


def transistor_sizes_F2(dram, F2_um2):
    """CACTI minimum logic and standard-cell transistor sizes, in F^2.
    Returns (logic_tr_F2, std_logic_tr_F2); 0 where CACTI gives no value."""
    logic_tr_F2 = dram.get('logic_tr_F2', 0.0)
    if logic_tr_F2 <= 0 and dram['logic_tr_area_um2'] > 0 and F2_um2 > 0:
        logic_tr_F2 = dram['logic_tr_area_um2'] / F2_um2
    std_logic_tr_F2 = dram.get('std_logic_tr_F2', 0.0)
    if std_logic_tr_F2 <= 0 and dram['std_logic_tr_area_um2'] > 0 and F2_um2 > 0:
        std_logic_tr_F2 = dram['std_logic_tr_area_um2'] / F2_um2
    return logic_tr_F2, std_logic_tr_F2


def derived_tr_area_um2(dram, F2_um2, sa_tr_area_factor, std_tr_area_factor):
    """Per-tier logic transistor area from CACTI transistor sizes:
    tier 1 = min logic transistor x sa_tr_area_factor,
    tier 2 = min std-cell transistor x std_tr_area_factor.
    Returns ({tier: area_um2}, {tier: report lines}); area is 0 where CACTI
    gives no transistor size."""
    logic_tr_F2, std_logic_tr_F2 = transistor_sizes_F2(dram, F2_um2)
    area_um2 = {1: 0.0, 2: 0.0}
    lines = {1: [], 2: []}
    if logic_tr_F2 > 0:
        area_um2[1] = logic_tr_F2 * F2_um2 * sa_tr_area_factor
        lines[1].append(f"  {'CACTI Min Logic Tr (INV/2):':<36}{logic_tr_F2:>8.2f} F^2"
                        f"  x {sa_tr_area_factor:.1f} (sa_tr_area_factor) for tier 1")
    if std_logic_tr_F2 > 0:
        area_um2[2] = std_logic_tr_F2 * F2_um2 * std_tr_area_factor
        lines[2].append(f"  {'CACTI Min Std-H Logic Tr:':<36}{std_logic_tr_F2:>8.2f} F^2"
                        f"  x {std_tr_area_factor:.1f} (std_tr_area_factor) for tier 2")
    return area_um2, lines
