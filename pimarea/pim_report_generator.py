#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate a summary report from PIM area analysis results.

Parses a results log (pim_area.py reports with '# GROUP: <tag>' lines, such as
tests/<name>/outputs/results.log) and produces a compact table showing area
overhead at subarray, bank, and die levels for each analysis.

Usage:
    pim_report_generator.py <results_log> [-o <report_file>]

Author: Deyuan Guo
Date: 04/2026
"""

import argparse
import re


def parse_results(path):
    """Parse a results log and extract summary data per analysis."""
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()

    entries = []
    cur = None
    current_group = ''

    for line in content.splitlines():
        gm = re.match(r'#\s*GROUP:\s*(\S+)', line)
        if gm:
            current_group = gm.group(1)
            continue

        title_m = re.search(r'PIM Area Analysis:\s*(.+)', line)
        if title_m:
            cur = {'name': title_m.group(1).strip(), 'group': current_group}
            continue

        if cur is None:
            continue

        dram_m = re.search(r'DRAM Spec:\s+(\S+)', line)
        if dram_m:
            cur['dram'] = dram_m.group(1).replace('.json', '').replace('.cfg', '')

        pim_m = re.search(r'PIM Spec:\s+(\S+)', line)
        if pim_m:
            cur['pim'] = pim_m.group(1).replace('.cfg', '')

        salp_m = re.search(r'SALP:\s+(.+)', line)
        if salp_m:
            cur['salp'] = salp_m.group(1).strip()

        calib_m = re.search(r'Calibration:\s+(.+)', line)
        if calib_m:
            cur['calib'] = [c.strip().replace('.cfg', '') for c in calib_m.group(1).split(',')]

        tech_m = re.search(r'Technology Node:\s+(\d+)\s+nm', line)
        if tech_m:
            cur.setdefault('tech_nm', tech_m.group(1))

        for level in ('Subarray', 'Bank', 'Die'):
            pat = rf'{level}\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)'
            m = re.search(pat, line)
            if m:
                cur[f'{level.lower()}_pct'] = float(m.group(4))

        if 'die_pct' in cur:
            entries.append(cur)
            cur = None

    return entries


GROUP_TITLES = {
    'original': 'Original Paper Reproduction',
    'unified': 'Unified Baseline',
    'salp_sweep': 'SALP Sensitivity Sweep',
}


def format_table(entries):
    """Format a list of entries as a table."""
    lines = []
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
    return lines


def format_report(entries):
    """Format entries into a summary report table, grouped by group tag."""
    calib_sets = [set(e.get('calib', [])) for e in entries]
    common = set.intersection(*calib_sets) if calib_sets else set()
    some = set.union(*calib_sets) - common if calib_sets else set()
    parts = []
    if common:
        parts.append(', '.join(sorted(common)) + (' (all runs)' if some else ''))
    if some:
        parts.append(', '.join(sorted(some)) + ' (some runs)')
    calib_desc = '; '.join(parts) or 'none'
    lines = []
    lines.append("PIM Area Analysis Summary Report")
    lines.append(f"Calibration: {calib_desc}")
    lines.append("=" * 120)

    groups = []
    seen = set()
    for e in entries:
        g = e.get('group', '')
        if g and g not in seen:
            groups.append(g)
            seen.add(g)

    if not groups:
        lines.append("")
        lines += format_table(entries)
        lines.append("")
        return '\n'.join(lines)

    for g in groups:
        group_entries = [e for e in entries if e.get('group') == g]
        title = GROUP_TITLES.get(g, g)
        lines.append("")
        lines.append(f"--- {title} ---")
        lines += format_table(group_entries)

    ungrouped = [e for e in entries if not e.get('group')]
    if ungrouped:
        lines.append("")
        lines.append("--- Other ---")
        lines += format_table(ungrouped)

    lines.append("")
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(
        description='Generate PIM area analysis summary report.')
    parser.add_argument('results_log', type=str,
                        help='Path to a results log, e.g. tests/<name>/outputs/results.log')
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
