#!/usr/bin/env python3
"""Plot minimum routable area vs. max metal layers for each aspect ratio.

Two-panel figure showing ICC2 physical synthesis area sweep results
for add_int32 and bf16_mul, with DC synthesis area reference lines.

All data is read from within the calibration folder:
  - icc2_area/sweep_results_add_int32.csv
  - icc2_area/sweep_results_bf16_mul.csv
  - dc_area/result_area_1GHz.txt  (for DC area reference lines)

Author: Deyuan Guo
Date: 04/2026
"""

import csv
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from scipy.interpolate import PchipInterpolator

plt.rcParams['pdf.fonttype'] = 42
plt.rcParams['ps.fonttype'] = 42

LAYER_ORDER = ['M3', 'M4', 'M5', 'M6', 'M7', 'M8', 'M9']
LAYER_NUM = {f'M{i}': i for i in range(1, 10)}

AR_KEYS = ['1.0', '2.0', '4.0']
AR_STYLES = {
    '1.0': {'color': '#1f77b4', 'marker': 'o',  'label': 'Aspect Ratio = 1'},
    '2.0': {'color': '#ff7f0e', 'marker': '^',  'label': 'Aspect Ratio = 2'},
    '4.0': {'color': '#2ca02c', 'marker': 's',  'label': 'Aspect Ratio = 4'},
}

THRESHOLD = 5.0


def load_min_routable(csv_path, threshold=THRESHOLD):
    """Return dict: (layer, ar) -> (min_area, overflow_pct)."""
    results = {}
    with open(csv_path) as f:
        reader = csv.DictReader(f)
        for row in reader:
            layer = row['max_route_layer']
            ar = row['aspect_ratio']
            area = float(row['target_area'])
            pct = float(row['overflow_pct'])
            key = (layer, ar)
            if pct < threshold:
                if key not in results or area < results[key][0]:
                    results[key] = (area, pct)
    return results


def parse_dc_area(dc_path, module_name):
    """Extract total DC area for a module from result_area file."""
    with open(dc_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('filename') or line.startswith('design'):
                continue
            parts = line.split()
            if len(parts) >= 5 and parts[0] == module_name:
                return round(float(parts[4]))
    return None


def plot_panel(ax, csv_path, panel_label, module_name, dc_area=None):
    """Plot one panel of the combined figure."""
    results = load_min_routable(csv_path)

    for ar_str in AR_KEYS:
        style = AR_STYLES[ar_str]
        layers = []
        areas = []
        for layer in LAYER_ORDER:
            key = (layer, ar_str)
            if key in results:
                layers.append(LAYER_NUM[layer])
                areas.append(results[key][0])

        if len(layers) < 2:
            if layers:
                ax.scatter(layers, areas,
                           facecolors='none', edgecolors=style['color'],
                           marker=style['marker'], s=40, zorder=5,
                           linewidths=1.2, label=style['label'])
            continue

        x = np.array(layers, dtype=float)
        y = np.array(areas)

        ax.scatter(x, y,
                   facecolors='none', edgecolors=style['color'],
                   marker=style['marker'], s=40, zorder=5,
                   linewidths=1.2, label=style['label'])

        sort_idx = np.argsort(x)
        x_sorted = x[sort_idx]
        y_sorted = y[sort_idx].copy()

        for i in range(len(y_sorted) - 2, -1, -1):
            y_sorted[i] = max(y_sorted[i], y_sorted[i + 1])

        try:
            pchip = PchipInterpolator(x_sorted, y_sorted)
            x_smooth = np.linspace(x_sorted.min(), x_sorted.max(), 200)
            y_smooth = pchip(x_smooth)
            ax.plot(x_smooth, y_smooth,
                    color=style['color'], linewidth=0.8, alpha=0.6)
        except Exception:
            ax.plot(x_sorted, y_sorted,
                    color=style['color'], linewidth=0.8, alpha=0.6)

    if dc_area is not None:
        ax.axhline(y=dc_area, color='red', linestyle='--', linewidth=1.0,
                   alpha=0.8, label=f'DC Area = {dc_area} \u03bcm\u00b2')

    ax.set_ylabel('Min. Routable Area (\u03bcm\u00b2)', fontsize=9)
    ax.set_xticks(range(3, 10))
    ax.set_xticklabels([f'M{i}' for i in range(3, 10)])
    ax.set_ylim(bottom=0)
    ax.legend(fontsize=7, loc='upper right', framealpha=0.9, edgecolor='#cccccc')
    ax.grid(True, alpha=0.2, linewidth=0.5)
    ax.set_axisbelow(True)
    ax.tick_params(labelsize=8)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.text(0.28, 0.95, f'({panel_label}) {module_name}',
            transform=ax.transAxes, fontsize=10,
            va='top', ha='left')


if __name__ == '__main__':
    script_dir = os.path.dirname(os.path.abspath(__file__))

    dc_path = os.path.join(script_dir, 'dc_area', 'result_area_1GHz.txt')

    panels = [
        {
            'csv': os.path.join(script_dir, 'icc2_area', 'sweep_results_add_int32.csv'),
            'label': 'a',
            'module': 'add_int32',
            'dc_module': 'add_int32',
        },
        {
            'csv': os.path.join(script_dir, 'icc2_area', 'sweep_results_bf16_mul.csv'),
            'label': 'b',
            'module': 'bf16_mul',
            'dc_module': 'aim_bf16_mul',
        },
    ]

    fig, axes = plt.subplots(len(panels), 1, figsize=(4.5, 4.5), sharex=True)

    for ax, p in zip(axes, panels):
        if not os.path.exists(p['csv']):
            print(f"Skipping: {p['csv']} (not found)")
            continue

        dc_area = parse_dc_area(dc_path, p['dc_module'])
        plot_panel(ax, p['csv'], p['label'], p['module'], dc_area=dc_area)

    axes[-1].set_xlabel('Max Routing Metal Layer', fontsize=9)

    fig.tight_layout(h_pad=0.8)
    fig_dir = os.path.normpath(os.path.join(script_dir, '..', '..', 'results', 'calibration'))
    os.makedirs(fig_dir, exist_ok=True)
    out_path = os.path.join(fig_dir, 'icc2_area.pdf')
    fig.savefig(out_path, bbox_inches='tight')
    plt.close()
    print(f"Saved: {out_path}")

    # --- ICC2 / DC area ratio summary table ---
    print(f"\n  ICC2 / DC Area Ratio (aspect ratio = 1)")
    print(f"  {'Layer':>6s}", end='')
    for p in panels:
        print(f"  {p['module']:>14s}", end='')
    print(f"  {'Average':>10s}")
    print(f"  {'-' * (6 + 16 * len(panels) + 12)}")

    for layer in LAYER_ORDER:
        ratios = []
        print(f"  {layer:>6s}", end='')
        for p in panels:
            if not os.path.exists(p['csv']):
                print(f"  {'N/A':>14s}", end='')
                continue
            results = load_min_routable(p['csv'])
            dc_area = parse_dc_area(dc_path, p['dc_module'])
            key = (layer, '1.0')
            if key in results and dc_area:
                ratio = results[key][0] / dc_area
                ratios.append(ratio)
                print(f"  {ratio:>14.2f}", end='')
            else:
                print(f"  {'N/A':>14s}", end='')
        if ratios:
            avg = sum(ratios) / len(ratios)
            print(f"  {avg:>10.2f}")
        else:
            print(f"  {'N/A':>10s}")
    print()
