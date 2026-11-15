#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PIM Results Collector - Merge per-run JSON results into CSV tables.

Copyright (c) 2025-2026 University of Virginia
This file is licensed under the MIT License.
See the LICENSE file in the root of this repository for more details.

Reads <outputs_dir>/runs.tsv (run name and group per line, written by
tests/common.sh) and <outputs_dir>/<run>.json (pim_area.py --json), and
writes two long-format tables:
    runs.csv        one row per run: inputs, DRAM organization, tier ratios,
                    added transistors (per bitline by category, per bank by
                    tier), and area overhead at subarray, bank, and die level
    components.csv  one row per run and PIM component

Usage:
    pim_results_collector.py <outputs_dir>

Author: Deyuan Guo
Date: 11/14/2026
"""

import argparse
import csv
import json
import os
import sys

from pim_area_model import COMPONENT_CATEGORIES

RUN_FIELDS = (
    'run', 'group', 'pim_name', 'pim_spec', 'dram_spec', 'dram_source', 'calib',
    'org_override', 'salp', 'salp_str',
    'tech_nm', 'capacity_Gb', 'num_banks', 'subarrays_per_bank',
    'rows_per_subarray', 'bitlines_per_subarray', 'cell_area_F2', 'cell_area_um2',
    'tr_ratio_t1', 'tr_ratio_t2', 'tr_source_t1', 'tr_source_t2',
    'scale_t1', 'scale_t2', 'tech_factor_t1', 'tech_factor_t2',
    'effective_ratio_t1', 'effective_ratio_t2',
    'sram_eq_tr_1rw', 'sram_eq_tr_2r1w',
) + tuple(f'tr_per_bl_{c}' for c in COMPONENT_CATEGORIES + ('uncategorized',)) + (
    'tr_per_bl_subarray_level', 'tr_per_bl_bank_level',
    'tr_per_bank_tier1', 'tr_per_bank_tier2', 'tr_per_bank_total', 'tier2_share',
    'subarray_baseline_um2', 'subarray_pim_um2', 'subarray_pct',
    'bank_baseline_um2', 'bank_pim_um2', 'bank_pct',
    'die_baseline_um2', 'die_pim_um2', 'die_pct',
)

COMPONENT_RUN_FIELDS = ('run', 'group', 'pim_name', 'dram_spec', 'salp',
                        'effective_ratio_t1', 'effective_ratio_t2')
COMPONENT_FIELDS = (
    'name', 'type', 'level', 'tier', 'category', 'source', 'rtl_module',
    'seq_transistors', 'sram_bits', 'sram_ports', 'transistors_per_instance',
    'instances', 'instances_per_subarray', 'transistors_per_subarray',
    'transistors_per_bitline', 'transistors_per_bank', 'area_um2_per_subarray',
    'pct_of_subarray', 'note',
)


def tidy(row):
    """Round floats to 10 significant digits (drops binary rounding noise)."""
    return {k: float(f'{v:.10g}') if isinstance(v, float) else v for k, v in row.items()}


def run_row(name, group, data):
    """Flatten one run's JSON into a runs.csv row."""
    inputs, dram, tr = data['inputs'], data['dram'], data['tr_model']
    row = {'run': name, 'group': group}
    for key in ('pim_name', 'pim_spec', 'dram_spec', 'dram_source', 'org_override',
                'salp', 'salp_str'):
        row[key] = inputs[key]
    row['calib'] = '+'.join(inputs['calib'])
    row.update({key: value for key, value in dram.items() if key in RUN_FIELDS})
    for tier in (1, 2):
        t = tr[f'tier{tier}']
        row[f'tr_ratio_t{tier}'] = t['tr_ratio']
        row[f'tr_source_t{tier}'] = t['source']
        row[f'scale_t{tier}'] = t['scale']
        row[f'tech_factor_t{tier}'] = t['tech_factor']
        row[f'effective_ratio_t{tier}'] = t['effective_ratio']
    row['sram_eq_tr_1rw'] = data['sram_eq_tr_per_bit']['1RW']
    row['sram_eq_tr_2r1w'] = data['sram_eq_tr_per_bit']['2R1W']
    per_bl = data['transistors_per_bitline']
    for c in COMPONENT_CATEGORIES + ('uncategorized',):
        row[f'tr_per_bl_{c}'] = per_bl.get(c, 0.0)
    row['tr_per_bl_subarray_level'] = per_bl['subarray_level']
    row['tr_per_bl_bank_level'] = per_bl['bank_level']
    for key, value in data['transistors_per_bank'].items():
        row['tier2_share' if key == 'tier2_share' else f'tr_per_bank_{key}'] = value
    for level, values in data['area'].items():
        row[f'{level}_baseline_um2'] = values['baseline_um2']
        row[f'{level}_pim_um2'] = values['pim_um2']
        row[f'{level}_pct'] = values['pct']
    return row


def collect(outputs_dir):
    """Write runs.csv and components.csv in outputs_dir; return the run count."""
    runs_tsv = os.path.join(outputs_dir, 'runs.tsv')
    with open(runs_tsv, encoding='utf-8') as f:
        runs = [line.rstrip('\n').split('\t') for line in f if line.strip()]

    run_rows, component_rows = [], []
    for name, group in runs:
        with open(os.path.join(outputs_dir, f'{name}.json'), encoding='utf-8') as f:
            data = json.load(f)
        row = run_row(name, group, data)
        run_rows.append(row)
        for comp in data['components']:
            component_rows.append({**{k: row[k] for k in COMPONENT_RUN_FIELDS},
                                   **{k: comp[k] for k in COMPONENT_FIELDS}})

    for filename, fields, rows in (('runs.csv', RUN_FIELDS, run_rows),
                                   ('components.csv', COMPONENT_RUN_FIELDS + COMPONENT_FIELDS,
                                    component_rows)):
        with open(os.path.join(outputs_dir, filename), 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(tidy(row) for row in rows)
    return len(run_rows)


def main():
    parser = argparse.ArgumentParser(
        description='Merge per-run JSON results (pim_area.py --json) into CSV tables.')
    parser.add_argument('outputs_dir', help='Directory with runs.tsv and <run>.json files')
    args = parser.parse_args()
    if not os.path.isdir(args.outputs_dir):
        sys.exit(f"Not a directory: {args.outputs_dir}")
    count = collect(args.outputs_dir)
    print(f"Collected {count} runs: {os.path.join(args.outputs_dir, 'runs.csv')},"
          f" components.csv")


if __name__ == '__main__':
    main()
