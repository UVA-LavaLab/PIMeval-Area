#!/usr/bin/env python3
"""Check how well the Yosys transistor count ranks Design Compiler area.

For every module with both a DC area result and a Yosys transistor count,
reports at each clock target:
  - Spearman rank correlation between transistor count and DC total area
  - Leave-one-out error of an area predictor proportional to transistor count
    (no-intercept least-squares slope fitted on the other modules)
  - Spread of area per transistor (max / min)

DC total area includes the pre-placement interconnect estimate. Uses the
Python standard library only.

All data is read from within the calibration folder by default:
  - dc_area/result_area_<freq>.txt      DC synthesis area (14nm)
  - yosys_features/yosys_analysis.log   Yosys transistor counts

Usage:
  python3 transistor_proxy_check.py                 # 0.5 and 1 GHz
  python3 transistor_proxy_check.py --freq 0p25 1p5
  python3 transistor_proxy_check.py --verbose       # per-module table

Author: Deyuan Guo
Date: 12/12/2026
"""

import argparse
import os
import re
import statistics

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def parse_dc_total_area(fp):
    area = {}
    with open(fp) as f:
        for line in f:
            p = line.split()
            if len(p) < 5 or p[0] in ('design', 'filename'):
                continue
            area[p[0].replace('log_noadd_', '')] = float(p[4])
    return area


def parse_yosys_transistors(fp):
    tr = {}
    cur = None
    with open(fp) as f:
        for line in f:
            line = line.strip()
            if line.startswith('===') and line.endswith('==='):
                cur = line.strip('= ')
            elif cur and 'TOTAL' in line and 'transistors' in line:
                m = re.search(r'(\d+)\s+transistors', line)
                if m:
                    tr[cur] = int(m.group(1))
    return tr


def ranks(values):
    """1-based ranks; ties get the average rank."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    r = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(x, y):
    return statistics.correlation(ranks(x), ranks(y))


def loo_errors(x, y):
    """Relative error of each point predicted by a no-intercept fit on the rest."""
    errs = []
    for i in range(len(x)):
        sxy = sum(x[j] * y[j] for j in range(len(x)) if j != i)
        sxx = sum(x[j] ** 2 for j in range(len(x)) if j != i)
        errs.append(abs(sxy / sxx * x[i] - y[i]) / y[i])
    return errs


def main():
    parser = argparse.ArgumentParser(
        description='Transistor count vs DC area: rank correlation and '
                    'leave-one-out error')
    parser.add_argument('--freq', nargs='+', default=['0p5', '1'],
                        help='DC clock targets, as in dc_area/result_area_<freq>GHz.txt '
                             '(default: 0p5 1)')
    parser.add_argument('--dc-dir', default=os.path.join(SCRIPT_DIR, 'dc_area'))
    parser.add_argument('--yosys', default=os.path.join(
        SCRIPT_DIR, 'yosys_features', 'yosys_analysis.log'))
    parser.add_argument('--verbose', action='store_true',
                        help='Print transistors, area, and LOO error per module')
    args = parser.parse_args()

    tr = parse_yosys_transistors(args.yosys)
    print(f'Yosys counts: {args.yosys}')
    print(f"{'Target':>8} {'N':>3} {'Spearman':>9} {'LOO median':>11} "
          f"{'LOO max':>8} {'Area/T spread':>14}")
    for freq in args.freq:
        dc = parse_dc_total_area(os.path.join(args.dc_dir, f'result_area_{freq}GHz.txt'))
        mods = sorted(m for m in dc if m in tr)
        x = [tr[m] for m in mods]
        y = [dc[m] for m in mods]
        errs = loo_errors(x, y)
        per_tr = [a / t for a, t in zip(y, x)]
        label = freq.replace('p', '.') + ' GHz'
        print(f'{label:>8} {len(mods):>3} {spearman(x, y):>9.3f} '
              f'{statistics.median(errs) * 100:>10.1f}% {max(errs) * 100:>7.1f}% '
              f'{max(per_tr) / min(per_tr):>13.2f}x')
        if args.verbose:
            for m, t, a, e in sorted(zip(mods, x, y, errs), key=lambda r: r[1]):
                print(f'    {m:22s} {t:>8d} T {a:>12.3f} um^2 {e * 100:>6.1f}%')


if __name__ == '__main__':
    main()
