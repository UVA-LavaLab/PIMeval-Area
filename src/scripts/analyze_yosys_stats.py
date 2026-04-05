#!/usr/bin/env python3
"""
Analyze transistor count from Yosys synthesis log files.

Usage:
    analyze_yosys_stats.py <result_dir> [result_dir2 ...]
    analyze_yosys_stats.py results_yosys/common/single_dff
    analyze_yosys_stats.py results_yosys/*

Author: Deyuan Guo
Date: 02/15/2026
"""

import sys
import os
import re
import argparse

# =============================================================================
# Transistor counts for Yosys primitive gates (after techmap)
#
# Gate names are defined in: yosys/techlibs/common/simcells.v
# Reference: https://yosyshq.readthedocs.io/projects/yosys/en/latest/cell_index.html
#
# Transistor count of each gate is estimated based on optimal stable design.
# Some gates are not used with None transistor count as placeholders.
# Add transistor counts as needed when they appear in designs.
# =============================================================================

TRANSISTOR_COUNTS = {
    # -------------------------------------------------------------------------
    # Basic Combinational Gates (assigned)
    # -------------------------------------------------------------------------
    '$_NOT_': 2,           # Inverter: 1 PMOS + 1 NMOS
    '$_NAND_': 4,          # NAND: 2 PMOS + 2 NMOS
    '$_NOR_': 4,           # NOR: 2 PMOS + 2 NMOS
    '$_AND_': 6,           # AND: NAND + INV
    '$_OR_': 6,            # OR: NOR + INV
    '$_XOR_': 8,           # XOR: 8T (transmission-gate based)
    '$_XNOR_': 8,          # XNOR: 8T (transmission-gate based)
    '$_MUX_': 6,           # MUX: 2 transmission gates + inverter
    '$_NMUX_': 6,          # Inverted MUX
    '$_BUF_': 4,           # Buffer: 2 inverters

    # -------------------------------------------------------------------------
    # Complex Combinational Gates
    # -------------------------------------------------------------------------
    '$_ANDNOT_': None,     # a AND (NOT b)
    '$_ORNOT_': None,      # a OR (NOT b)
    '$_AOI3_': None,       # AND-OR-INVERT (3 inputs)
    '$_OAI3_': None,       # OR-AND-INVERT (3 inputs)
    '$_AOI4_': None,       # AND-OR-INVERT (4 inputs)
    '$_OAI4_': None,       # OR-AND-INVERT (4 inputs)
    '$_TBUF_': None,       # Tri-state buffer

    # -------------------------------------------------------------------------
    # Sequential Elements - Latches
    # -------------------------------------------------------------------------
    '$_DLATCH_P_': 8,      # D-latch, positive level enable
    '$_DLATCH_N_': 8,      # D-latch, negative level enable
    '$_DLATCH_PP0_': 12,   # D-latch, pos edge, pos async reset to 0
    '$_DLATCH_PP1_': 12,   # D-latch, pos edge, pos async reset to 1
    '$_DLATCH_PN0_': 12,   # D-latch, pos edge, neg async reset to 0
    '$_DLATCH_PN1_': 12,   # D-latch, pos edge, neg async reset to 1
    '$_DLATCH_NP0_': 12,   # D-latch, neg edge, pos async reset to 0
    '$_DLATCH_NP1_': 12,   # D-latch, neg edge, neg async reset to 1
    '$_DLATCH_NN0_': 12,   # D-latch, neg edge, neg async reset to 0
    '$_DLATCH_NN1_': 12,   # D-latch, neg edge, neg async reset to 1

    # -------------------------------------------------------------------------
    # Sequential Elements - D Flip-Flops
    # -------------------------------------------------------------------------
    '$_DFF_P_': 12,        # DFF, positive edge clock
    '$_DFF_N_': 12,        # DFF, negative edge clock
    '$_DFF_PP0_': 18,      # DFF, pos edge, pos async reset to 0
    '$_DFF_PP1_': 18,      # DFF, pos edge, pos async reset to 1
    '$_DFF_PN0_': 18,      # DFF, pos edge, neg async reset to 0
    '$_DFF_PN1_': 18,      # DFF, pos edge, neg async reset to 1
    '$_DFF_NP0_': 18,      # DFF, neg edge, pos async reset to 0
    '$_DFF_NP1_': 18,      # DFF, neg edge, neg async reset to 1
    '$_DFF_NN0_': 18,      # DFF, neg edge, neg async reset to 0
    '$_DFF_NN1_': 18,      # DFF, neg edge, neg async reset to 1

    # -------------------------------------------------------------------------
    # Sequential Elements - DFF with Enable
    # -------------------------------------------------------------------------
    '$_DFFE_PP_': 18,      # DFF with enable, pos edge, pos enable
    '$_DFFE_PN_': 18,      # DFF with enable, pos edge, neg enable
    '$_DFFE_NP_': 18,      # DFF with enable, neg edge, pos enable
    '$_DFFE_NN_': 18,      # DFF with enable, neg edge, neg enable
    '$_DFFE_PP0P_': 24,    # DFF with enable and async reset
    '$_DFFE_PP0N_': 24,    # DFF with enable and async reset
    '$_DFFE_PP1P_': 24,    # DFF with enable and async reset
    '$_DFFE_PP1N_': 24,    # DFF with enable and async reset

    # -------------------------------------------------------------------------
    # Sequential Elements - DFF with Sync Reset
    # -------------------------------------------------------------------------
    '$_SDFF_PP0_': 18,     # DFF with sync reset to 0
    '$_SDFF_PP1_': 18,     # DFF with sync reset to 1
    '$_SDFF_PN0_': 18,
    '$_SDFF_PN1_': 18,
    '$_SDFF_NP0_': 18,
    '$_SDFF_NP1_': 18,
    '$_SDFF_NN0_': 18,
    '$_SDFF_NN1_': 18,

    # -------------------------------------------------------------------------
    # SR Latches/Flip-Flops
    # -------------------------------------------------------------------------
    '$_SR_PP_': None,      # SR latch
    '$_SR_PN_': None,
    '$_SR_NP_': None,
    '$_SR_NN_': None,
    '$_DFFSR_PPP_': None,  # DFF with set and reset
    '$_DFFSR_PPN_': None,
    '$_DFFSR_PNP_': None,
    '$_DFFSR_PNN_': None,
    '$_DFFSR_NPP_': None,
    '$_DFFSR_NPN_': None,
    '$_DFFSR_NNP_': None,
    '$_DFFSR_NNN_': None,
}

# Cells to ignore (not physical gates)
IGNORE_CELLS = {
    '$scopeinfo',
}


def parse_yosys_log(filepath):
    """
    Parse Yosys log file to extract final cell statistics.

    Looks for the final "Printing statistics" section and extracts cell counts.

    Returns dict: {'$_AND_': count, '$_NOT_': count, ...}
    """
    counts = {}
    module_name = None

    if not os.path.exists(filepath):
        return None, counts

    with open(filepath, 'r') as f:
        lines = f.readlines()

    # Find the LAST statistics section (after all optimizations)
    last_stats_start = -1
    for i, line in enumerate(lines):
        if 'Printing statistics.' in line:
            last_stats_start = i

    if last_stats_start < 0:
        return None, counts

    # Parse from the last stats section
    for line in lines[last_stats_start:]:
        line = line.strip()

        # Module name: "=== module_name ==="
        if line.startswith('===') and line.endswith('==='):
            module_name = line.strip('= ')

        # Cell count line: "  1874   $_AND_"
        match = re.match(r'^\s*(\d+)\s+(\$_?\w+_?)\s*$', line)
        if match:
            count = int(match.group(1))
            cell_type = match.group(2)
            if cell_type not in IGNORE_CELLS:
                counts[cell_type] = count

    return module_name, counts


def calculate_transistors(cell_counts):
    """
    Calculate total transistor count from cell counts.

    Returns: (total_transistors, details_dict, unknown_cells, unassigned_cells)
    """
    details = {}
    total = 0
    unknown_cells = []      # Cells not in TRANSISTOR_COUNTS at all
    unassigned_cells = []   # Cells with None (placeholder)

    for cell, count in cell_counts.items():
        if cell in TRANSISTOR_COUNTS:
            t_per_cell = TRANSISTOR_COUNTS[cell]
            if t_per_cell is not None:
                t_count = count * t_per_cell
                details[cell] = (count, t_per_cell, t_count)
                total += t_count
            else:
                unassigned_cells.append((cell, count))
        else:
            unknown_cells.append((cell, count))

    return total, details, unknown_cells, unassigned_cells


def analyze_module(build_dir):
    """
    Analyze a module's transistor count from Yosys log.
    Returns (total_transistors, output_string).
    """
    lines = []
    module_name = os.path.basename(build_dir)
    yosys_log = os.path.join(build_dir, 'yosys.log')

    parsed_name, cell_counts = parse_yosys_log(yosys_log)

    if not cell_counts:
        lines.append(f"=== {module_name} ===")
        lines.append(f"  [No yosys.log found or no statistics available]")
        lines.append("")
        return 0, '\n'.join(lines)

    total, details, unknown, unassigned = calculate_transistors(cell_counts)

    # Format results
    display_name = parsed_name if parsed_name else module_name
    lines.append(f"=== {display_name} ===")

    # Group by type: sequential, mux, combinational
    seq_cells = [c for c in details if 'DFF' in c or 'LATCH' in c or 'SR' in c]
    mux_cells = [c for c in details if 'MUX' in c]
    comb_cells = [c for c in details if c not in seq_cells and c not in mux_cells]

    # Sequential first
    for cell in sorted(seq_cells):
        count, t_per, t_total = details[cell]
        lines.append(f"  {cell:16s}: {count:5d} x {t_per:2d}T = {t_total:6d}")

    # MUX
    for cell in sorted(mux_cells):
        count, t_per, t_total = details[cell]
        lines.append(f"  {cell:16s}: {count:5d} x {t_per:2d}T = {t_total:6d}")

    # Combinational
    for cell in sorted(comb_cells):
        count, t_per, t_total = details[cell]
        lines.append(f"  {cell:16s}: {count:5d} x {t_per:2d}T = {t_total:6d}")

    # Unassigned cells (in TRANSISTOR_COUNTS but value is None)
    if unassigned:
        lines.append(f"  --- Unassigned ---")
        for cell, count in sorted(unassigned):
            lines.append(f"  {cell:16s}: {count:5d} x  ?T = ?")

    # Unknown cells (not in TRANSISTOR_COUNTS at all)
    if unknown:
        lines.append(f"  --- Unknown ---")
        for cell, count in sorted(unknown):
            lines.append(f"  {cell:16s}: {count:5d} x  ?T = ?")

    lines.append(f"  {'-'*38}")
    lines.append(f"  {'TOTAL':16s}: {total:14d} transistors")

    if unassigned or unknown:
        lines.append(f"  {'':16s}  (incomplete - see above)")

    lines.append("")

    return total, '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(
        description='Analyze transistor counts from Yosys synthesis log files.')
    parser.add_argument('result_dirs', nargs='+', help='Yosys result directories')
    parser.add_argument('-o', '--output', help='Output file path (e.g., results_analysis/transistor_results.log)')
    args = parser.parse_args()

    all_output = []

    for result_dir in args.result_dirs:
        if os.path.isdir(result_dir):
            _, output = analyze_module(result_dir)
            all_output.append(output)

    combined_output = '\n'.join(all_output)

    if args.output:
        with open(args.output, 'w') as f:
            f.write(combined_output)
        print(f"Written: {args.output}")
    else:
        print(combined_output)


if __name__ == '__main__':
    main()
