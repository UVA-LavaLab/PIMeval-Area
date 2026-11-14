#!/usr/bin/env python3
"""Analyze linear area model across multiple target frequencies.

Runs the gate/interconnect regression at each frequency point and produces:
  1. Summary table of slopes and R^2 values
  2. Frequency scaling plot (slopes and R^2 vs frequency)

All data is read from within the calibration folder:
  - dc_area/result_area_*.txt      DC synthesis area (14nm)
  - yosys_features/yosys_analysis.log   Yosys transistor counts + netlist features

Author: Deyuan Guo
Date: 04/2026
"""

import argparse
import glob
import os
import re
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams['pdf.fonttype'] = 42
plt.rcParams['ps.fonttype'] = 42

DC_TECH_NM = 14
TARGET_TECH_NM = 22
AREA_SCALE = (TARGET_TECH_NM / DC_TECH_NM) ** 2
B = 16


def parse_dc(fp):
    r = {}
    with open(fp) as f:
        for l in f:
            l = l.strip()
            if not l or l.startswith('filename') or l.startswith('design'):
                continue
            p = l.split()
            if len(p) < 5:
                continue
            n = p[0].replace('log_noadd_', '')
            r[n] = (float(p[1]), float(p[2]), float(p[3]), float(p[4]))
    return r


def parse_yosys_analysis(fp):
    """Parse yosys_analysis.log for transistor counts, capped fo^2, and buffer tree tr."""
    tr_data = {}
    fo2_data = {}
    bt_data = {}
    cur = None
    with open(fp) as f:
        for line in f:
            line = line.strip()
            if line.startswith('===') and line.endswith('==='):
                cur = line.strip('= ')
            elif cur:
                if 'TOTAL' in line and 'transistors' in line:
                    m = re.search(r'(\d+)\s+transistors', line)
                    if m:
                        tr_data[cur] = int(m.group(1))
                elif line.startswith('Sum FO^2 Capped'):
                    val = line.split(':')[-1].strip()
                    fo2_data[cur] = int(val)
                elif line.startswith('Buf Tree Tr'):
                    val = line.split(':')[-1].strip()
                    bt_data[cur] = int(val)
    return tr_data, fo2_data, bt_data


def no_intercept_fit(x, y):
    denom = sum(xi ** 2 for xi in x)
    if denom == 0:
        return 0, 0, [0] * len(y)
    c1 = sum(x[i] * y[i] for i in range(len(y))) / denom
    yp = [c1 * x[i] for i in range(len(y))]
    ym = sum(y) / len(y)
    ssr = sum((y[i] - yp[i]) ** 2 for i in range(len(y)))
    sst = sum((y[i] - ym) ** 2 for i in range(len(y)))
    r2 = 1 - ssr / sst if sst > 0 else 0
    return c1, r2, yp


def extract_freq_ghz(filename):
    base = os.path.splitext(os.path.basename(filename))[0]
    base = base.replace('result_area_', '').replace('dc_results_', '')
    base = base.replace('GHz', '').replace('MHz', '')
    base = base.replace('p', '.')
    try:
        return float(base)
    except ValueError:
        return None


def run_regression(dc_path, tr_data, fo2_data):
    dc = parse_dc(dc_path)
    mods = sorted(set(dc) & set(tr_data) & set(fo2_data))

    if len(mods) < 3:
        return None

    gate_a, inter_a, raw_tr_list, fo2_capped = [], [], [], []
    for m in mods:
        c, nc, ic, tot = dc[m]
        gate_a.append((c + nc) * AREA_SCALE)
        inter_a.append(ic * AREA_SCALE)
        raw_tr_list.append(tr_data[m])
        fo2_capped.append(fo2_data[m])

    c1_g, r2_g, pg = no_intercept_fit(raw_tr_list, gate_a)
    c1_i, r2_i, pi = no_intercept_fit(fo2_capped, inter_a)

    n = len(mods)
    total_a = [gate_a[i] + inter_a[i] for i in range(n)]
    pt = [pg[i] + pi[i] for i in range(n)]
    ym = sum(total_a) / n
    r2_t = 1 - sum((total_a[i] - pt[i]) ** 2 for i in range(n)) / \
               sum((total_a[i] - ym) ** 2 for i in range(n))

    F2 = (TARGET_TECH_NM / 1000.0) ** 2
    return {
        'modules': mods,
        'n': n,
        'gate_slope': c1_g,
        'inter_slope': c1_i,
        'r2_gate': r2_g,
        'r2_inter': r2_i,
        'r2_total': r2_t,
        'gate_slope_F2': c1_g / F2,
        'inter_slope_F2': c1_i / F2,
    }


def main():
    parser = argparse.ArgumentParser(
        description='Frequency sweep analysis of linear area model')
    parser.add_argument('--ref-freq', type=float, default=1.0,
                        help='Reference frequency in GHz (default: 1.0)')
    parser.add_argument('--max-freq', type=float, default=None,
                        help='Maximum frequency in GHz to include (default: all)')
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))

    yosys_log = os.path.join(script_dir, 'yosys_features', 'yosys_analysis.log')
    tr_data, fo2_data, _ = parse_yosys_analysis(yosys_log)

    dc_dir = os.path.join(script_dir, 'dc_area')
    dc_files = sorted(glob.glob(os.path.join(dc_dir, 'result_area_*.txt')))
    if not dc_files:
        dc_files = sorted(glob.glob(os.path.join(dc_dir, 'dc_results_*.txt')))

    if not dc_files:
        print("ERROR: No DC results files found in dc_area/")
        sys.exit(1)

    results = []
    for f in dc_files:
        freq = extract_freq_ghz(f)
        if freq is None:
            print(f"  Skipping {f} (cannot parse frequency)")
            continue
        r = run_regression(f, tr_data, fo2_data)
        if r is None:
            print(f"  Skipping {f} (too few matching modules)")
            continue
        r['freq'] = freq
        r['file'] = f
        results.append(r)

    results.sort(key=lambda x: x['freq'])

    if args.max_freq is not None:
        results = [r for r in results if r['freq'] <= args.max_freq + 0.001]

    if not results:
        print("ERROR: No valid regression results.")
        sys.exit(1)

    # --- Summary table ---
    print(f"\n{'='*90}")
    print(f"Frequency Sweep: Linear Area Model Regression Summary")
    print(f"{'='*90}")
    print(f"  DC tech = {DC_TECH_NM} nm, Target tech = {TARGET_TECH_NM} nm, "
          f"Scale = {AREA_SCALE:.3f}")
    print(f"  Modules matched: {results[0]['n']}")
    print()

    header = (f"  {'Freq':>8s}  {'GateSlope':>12s}  {'InterSlope':>12s}  "
              f"{'GateF2/tr':>10s}  {'InterF2/fo2':>11s}  "
              f"{'R2_gate':>8s}  {'R2_inter':>8s}  {'R2_total':>8s}")
    print(header)
    print(f"  {'-'*(len(header)-2)}")

    for r in results:
        print(f"  {r['freq']:7.2f}G  {r['gate_slope']:12.6f}  {r['inter_slope']:12.6f}  "
              f"{r['gate_slope_F2']:10.1f}  {r['inter_slope_F2']:11.1f}  "
              f"{r['r2_gate']:8.4f}  {r['r2_inter']:8.4f}  {r['r2_total']:8.4f}")

    # --- Normalization to reference frequency ---
    ref = None
    for r in results:
        if abs(r['freq'] - args.ref_freq) < 0.01:
            ref = r
            break
    if ref is None:
        ref = results[len(results) // 2]
        print(f"\n  Warning: Reference freq {args.ref_freq} GHz not found, "
              f"using {ref['freq']} GHz")

    print(f"\n  Reference: {ref['freq']:.2f} GHz")
    print(f"    gate_slope  = {ref['gate_slope']:.6f} um^2/tr "
          f"({ref['gate_slope_F2']:.1f} F^2/tr)")
    print(f"    inter_slope = {ref['inter_slope']:.6f} um^2/fo^2 "
          f"({ref['inter_slope_F2']:.1f} F^2/fo^2)")

    print(f"\n  {'Freq':>8s}  {'Gate norm':>10s}  {'Inter norm':>10s}  {'Total norm':>10s}")
    print(f"  {'-'*44}")
    for r in results:
        gn = r['gate_slope'] / ref['gate_slope'] if ref['gate_slope'] > 0 else 0
        in_ = r['inter_slope'] / ref['inter_slope'] if ref['inter_slope'] > 0 else 0
        tn = (r['gate_slope'] + r['inter_slope']) / \
             (ref['gate_slope'] + ref['inter_slope']) \
             if (ref['gate_slope'] + ref['inter_slope']) > 0 else 0
        print(f"  {r['freq']:7.2f}G  {gn:10.4f}  {in_:10.4f}  {tn:10.4f}")

    # --- Plots ---
    fig_dir = os.path.normpath(os.path.join(script_dir, '..', '..', 'results', 'calibration'))
    os.makedirs(fig_dir, exist_ok=True)

    freqs = [r['freq'] for r in results]
    gate_slopes = [r['gate_slope'] for r in results]
    inter_slopes = [r['inter_slope'] for r in results]
    r2_gates = [r['r2_gate'] for r in results]
    r2_inters = [r['r2_inter'] for r in results]
    r2_totals = [r['r2_total'] for r in results]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))

    ax1.plot(freqs, gate_slopes, 'o-', color='#5B9BD5', linewidth=1.5,
             markersize=6, label='Gate ($\\mu m^2$ / tr)')
    ax1.plot(freqs, inter_slopes, 's-', color='#F4B183', linewidth=1.5,
             markersize=6, label='Interconnect ($\\mu m^2$ / $\\Sigma fo^2$)')
    ax1.set_xlabel('Target Frequency (GHz)', fontsize=10)
    ax1.set_ylabel('Regression Slope', fontsize=10)
    ax1.set_title('(a) Model Slopes vs Frequency', fontsize=11)
    ax1.legend(fontsize=8, loc='upper left')
    ax1.set_xticks(freqs)
    ax1.grid(True, alpha=0.3)
    ax1.tick_params(labelsize=9)

    ax2.plot(freqs, r2_gates, 'o-', color='#5B9BD5', linewidth=1.5,
             markersize=6, label='Gate $R^2$')
    ax2.plot(freqs, r2_inters, 's-', color='#F4B183', linewidth=1.5,
             markersize=6, label='Interconnect $R^2$')
    ax2.plot(freqs, r2_totals, 'D-', color='#7BC47F', linewidth=1.5,
             markersize=6, label='Combined $R^2$')
    ax2.set_xlabel('Target Frequency (GHz)', fontsize=10)
    ax2.set_ylabel('$R^2$', fontsize=10)
    ax2.set_title('(b) Model Fit Quality vs Frequency', fontsize=11)
    ax2.set_ylim(0.85, 1.01)
    ax2.legend(fontsize=8, loc='lower left')
    ax2.set_xticks(freqs)
    ax2.grid(True, alpha=0.3)
    ax2.tick_params(labelsize=9)

    fig.tight_layout()
    out_path = os.path.join(fig_dir, 'freq_sweep_analysis.pdf')
    fig.savefig(out_path, dpi=300, bbox_inches='tight')
    print(f"\n  Saved {out_path}")
    plt.close(fig)


if __name__ == '__main__':
    main()
