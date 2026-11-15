#!/usr/bin/env python3
"""
Analyze CACTI SRAM logs and compute area per bit in F^2.

Parses CACTI output for "ram" type configs and reports total area,
area per bit, and F^2 per bit for comparison across port configurations.
"eq. T/bit" is the area per bit in CACTI logic transistors (inverter area / 2,
as in cacti_result_analyzer.py); SRAM_EQ_TR_PER_BIT in pim_area_model.py
rounds these values.

Usage:
    cacti_sram_analyzer.py <cacti_log1> [<cacti_log2> ...]

Author: Deyuan Guo
Date: 04/2026
"""

import argparse
import os
import re
import sys

from cacti_result_analyzer import calculate_derived_params, parse_cacti_log


def parse_sram_log(filepath):
    """Parse a CACTI log for SRAM area and config."""
    with open(filepath, 'r') as f:
        content = f.read()

    info = {'name': os.path.basename(filepath).replace('.log', '')}

    m = re.search(r'Technology size \(nm\):\s*(\d+)', content)
    if m:
        info['tech_nm'] = int(m.group(1))

    m = re.search(r'Total cache size \(bytes\):\s*(\d+)', content)
    if m:
        info['capacity_bytes'] = int(m.group(1))

    m = re.search(r'Read/write Ports:\s*(\d+)', content)
    if m:
        info['rw_ports'] = int(m.group(1))

    m = re.search(r'Read ports:\s*(\d+)', content)
    if m:
        info['r_ports'] = int(m.group(1))

    m = re.search(r'Write ports:\s*(\d+)', content)
    if m:
        info['w_ports'] = int(m.group(1))

    m = re.search(r'Data array: Area \(mm2\):\s*([\d.]+)', content)
    if m:
        info['area_mm2'] = float(m.group(1))

    m = re.search(r'Cache height x width \(mm\):\s*([\d.]+)\s*x\s*([\d.]+)', content)
    if m:
        info['height_mm'] = float(m.group(1))
        info['width_mm'] = float(m.group(2))

    derived = calculate_derived_params(parse_cacti_log(filepath))
    if 'logic_tr_area_um2' in derived:
        info['logic_tr_area_um2'] = derived['logic_tr_area_um2']

    return info


def format_report(entries):
    """Format SRAM area comparison report."""
    lines = []
    lines.append("SRAM Area Analysis")
    lines.append("=" * 101)
    lines.append("")

    hdr = (f"  {'Config':<32s}"
           f" {'Ports':>8s}"
           f" {'Area (mm²)':>12s}"
           f" {'Area (um²)':>12s}"
           f" {'FF/bit':>10s}"
           f" {'um²/bit':>10s}"
           f" {'eq. T/bit':>10s}")
    lines.append(hdr)
    lines.append("  " + "-" * 97)

    for e in entries:
        name = e.get('name', '?')
        tech_nm = e.get('tech_nm', 22)
        tech_um = tech_nm / 1000.0
        f_sq_um2 = tech_um ** 2
        capacity_bits = e.get('capacity_bytes', 0) * 8
        area_mm2 = e.get('area_mm2', 0)
        area_um2 = area_mm2 * 1e6

        rw = e.get('rw_ports', 0)
        r = e.get('r_ports', 0)
        w = e.get('w_ports', 0)
        if rw > 0 and r == 0 and w == 0:
            ports_str = f"{rw}RW"
        elif rw == 0:
            ports_str = f"{r}R{w}W"
        else:
            ports_str = f"{rw}RW+{r}R+{w}W"

        if capacity_bits > 0 and area_mm2 > 0:
            um2_per_bit = area_um2 / capacity_bits
            ff_per_bit = um2_per_bit / f_sq_um2
        else:
            um2_per_bit = 0
            ff_per_bit = 0
        tr_um2 = e.get('logic_tr_area_um2', 0)
        eq_tr_per_bit = um2_per_bit / tr_um2 if tr_um2 > 0 else 0

        lines.append(f"  {name:<32s}"
                     f" {ports_str:>8s}"
                     f" {area_mm2:>12.6f}"
                     f" {area_um2:>12.2f}"
                     f" {ff_per_bit:>10.1f}"
                     f" {um2_per_bit:>10.6f}"
                     f" {eq_tr_per_bit:>10.2f}")

    lines.append("  " + "-" * 97)
    lines.append("")
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(
        description='Analyze CACTI SRAM logs for area per bit.')
    parser.add_argument('logs', nargs='+', help='CACTI SRAM log files')
    parser.add_argument('-o', '--output', default='',
                        help='Output report file (default: stdout)')
    args = parser.parse_args()

    entries = []
    for log in args.logs:
        if not os.path.exists(log):
            print(f"Warning: {log} not found, skipping", file=sys.stderr)
            continue
        entries.append(parse_sram_log(log))

    report = format_report(entries)

    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(report)
        print(f"Written: {args.output}")
    else:
        print(report)


if __name__ == '__main__':
    main()
