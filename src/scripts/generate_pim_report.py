#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate a summary report from PIM area analysis results.

Parses pim_area_results.log and produces a compact table showing
area overhead at subarray, bank, and die levels for each analysis.

Usage:
    generate_pim_report.py <results_log> [-o <report_file>]

Author: Deyuan Guo
Date: 04/2026
"""

import argparse
import re
import sys


def parse_results(path):
    """Parse pim_area_results.log and extract summary data per analysis."""
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()

    entries = []
    blocks = re.split(r'={50,}', content)

    cur = None
    for block in blocks:
        title_m = re.search(r'PIM Area Analysis:\s*(.+)', block)
        if title_m:
            cur = {'name': title_m.group(1).strip()}
            continue

        if cur is None:
            continue

        dram_m = re.search(r'DRAM Spec:\s+(\S+)', block)
        if dram_m:
            cur['dram'] = dram_m.group(1).replace('.json', '')

        pim_m = re.search(r'PIM Spec:\s+(\S+)', block)
        if pim_m:
            cur['pim'] = pim_m.group(1).replace('.cfg', '')

        salp_m = re.search(r'SALP:\s+(.+)', block)
        if salp_m:
            cur['salp'] = salp_m.group(1).strip()

        model_m = re.search(r'Area Model:\s+(\S+)', block)
        if model_m:
            cur['model'] = model_m.group(1).replace('.cfg', '')

        tech_m = re.search(r'Technology Node:\s+(\d+)\s+nm', block)
        if tech_m:
            cur.setdefault('tech_nm', tech_m.group(1))

        for level in ('Subarray', 'Bank', 'Die'):
            pat = rf'{level}\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)'
            m = re.search(pat, block)
            if m:
                cur[f'{level.lower()}_pct'] = float(m.group(4))

        if 'die_pct' in cur:
            entries.append(cur)
            cur = None

    return entries


def format_report(entries):
    """Format entries into a summary report table."""
    models = sorted(set(e.get('model', '?') for e in entries))
    lines = []
    lines.append("PIM Area Analysis Summary Report")
    lines.append(f"Area Model: {', '.join(models)}")
    lines.append("=" * 120)
    lines.append("")

    hdr = (f"  {'PIM Architecture':<28s}"
           f" {'DRAM Config':<32s}"
           f" {'SALP':>8s}"
           f"   {'SA (%)':>8s}"
           f"  {'Bank (%)':>8s}"
           f"   {'Die (%)':>8s}")
    lines.append(hdr)
    lines.append("  " + "-" * 116)

    for e in entries:
        name = e.get('name', '?')
        dram = e.get('dram', '?')
        salp = e.get('salp', '?')
        sa_pct = e.get('subarray_pct', 0)
        bank_pct = e.get('bank_pct', 0)
        die_pct = e.get('die_pct', 0)

        lines.append(f"  {name:<28s}"
                     f" {dram:<32s}"
                     f" {salp:>8s}"
                     f"   {sa_pct:>8.4f}"
                     f"  {bank_pct:>8.4f}"
                     f"   {die_pct:>8.4f}")

    lines.append("  " + "-" * 116)
    lines.append("")
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(
        description='Generate PIM area analysis summary report.')
    parser.add_argument('results_log', type=str,
                        help='Path to pim_area_results.log')
    parser.add_argument('-o', '--output', type=str, default='',
                        help='Output report file (default: stdout)')
    args = parser.parse_args()

    entries = parse_results(args.results_log)
    report = format_report(entries)

    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(report)
        print(f"Written: {args.output}")
    else:
        print(report)


if __name__ == '__main__':
    main()
