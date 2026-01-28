#!/usr/bin/env python3
"""
analyze_transistors.py
Analyze transistor count from Yosys and ABC BLIF files.

Usage: analyze_transistors.py <build_dir>
  e.g. analyze_transistors.py build/single_dff

deyuan, 01/28/2026
"""

import sys
import os
import re

# Transistor counts for each cell type
TRANSISTOR_COUNTS = {
    'inv1': 2,      # 1 PMOS + 1 NMOS
    'nand2': 4,     # 2 PMOS + 2 NMOS
    'nor2': 4,      # 2 PMOS + 2 NMOS
    'dff': 12,      # Typical transmission-gate DFF
    'latch': 8,     # Typical transmission-gate latch
}


def parse_yosys_blif(filepath):
    """
    Parse Yosys BLIF to extract latch types.
    
    Yosys .latch format:
      .latch <input> <output> <type> <control> <init>
    
    Types:
      re = rising edge (DFF)
      fe = falling edge (DFF)
      ah = active high (latch)
      al = active low (latch)
    
    Returns dict: {'dff': count, 'latch': count}
    """
    counts = {'dff': 0, 'latch': 0}
    
    if not os.path.exists(filepath):
        return counts
    
    with open(filepath, 'r') as f:
        for line in f:
            line = line.strip()
            if line.startswith('.latch'):
                parts = line.split()
                if len(parts) >= 4:
                    latch_type = parts[3]
                    if latch_type in ('re', 'fe'):  # Rising/falling edge = DFF
                        counts['dff'] += 1
                    elif latch_type in ('ah', 'al'):  # Active high/low = latch
                        counts['latch'] += 1
                    else:
                        # Unknown type, assume latch
                        counts['latch'] += 1
    
    return counts


def parse_abc_blif(filepath):
    """
    Parse ABC BLIF to extract gate counts.
    
    ABC .gate format:
      .gate <gate_name> <pin_assignments>
    
    Returns dict: {'inv1': count, 'nand2': count, ...}
    """
    counts = {'inv1': 0, 'nand2': 0, 'nor2': 0}
    
    if not os.path.exists(filepath):
        return counts
    
    with open(filepath, 'r') as f:
        for line in f:
            line = line.strip()
            if line.startswith('.gate'):
                parts = line.split()
                if len(parts) >= 2:
                    gate_name = parts[1]
                    if gate_name in counts:
                        counts[gate_name] += 1
                    else:
                        counts[gate_name] = 1
    
    return counts


def analyze_module(build_dir):
    """
    Analyze a module's transistor count.
    
    Args:
        build_dir: Path to build directory (e.g., build/single_dff)
    """
    module_name = os.path.basename(build_dir)
    yosys_blif = os.path.join(build_dir, 'yosys.blif')
    abc_blif = os.path.join(build_dir, 'abc.blif')
    
    # Parse both files
    seq_counts = parse_yosys_blif(yosys_blif)
    gate_counts = parse_abc_blif(abc_blif)
    
    # Calculate transistors
    results = {}
    total = 0
    
    # Sequential elements (from yosys.blif)
    for cell, count in seq_counts.items():
        if count > 0:
            t_count = count * TRANSISTOR_COUNTS.get(cell, 0)
            results[cell] = (count, t_count)
            total += t_count
    
    # Combinational gates (from abc.blif)
    for cell, count in gate_counts.items():
        if count > 0:
            t_count = count * TRANSISTOR_COUNTS.get(cell, 0)
            results[cell] = (count, t_count)
            total += t_count
    
    # Print results
    print(f"=== {module_name} ===")
    for cell in ['dff', 'latch', 'inv1', 'nand2', 'nor2']:
        if cell in results:
            count, t_count = results[cell]
            t_per_cell = TRANSISTOR_COUNTS.get(cell, '?')
            print(f"  {cell:8s}: {count:4d} (x{t_per_cell}T = {t_count})")
    
    # Print any other gates found
    for cell, (count, t_count) in results.items():
        if cell not in ['dff', 'latch', 'inv1', 'nand2', 'nor2']:
            print(f"  {cell:8s}: {count:4d} (x?T = ?)")
    
    print(f"  {'Total':8s}: {total} transistors")
    print()
    
    return total


def main():
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <build_dir> [build_dir2 ...]")
        print(f"  e.g. {sys.argv[0]} build/single_dff")
        print(f"  e.g. {sys.argv[0]} build/*")
        sys.exit(1)
    
    for build_dir in sys.argv[1:]:
        if os.path.isdir(build_dir):
            analyze_module(build_dir)


if __name__ == '__main__':
    main()
