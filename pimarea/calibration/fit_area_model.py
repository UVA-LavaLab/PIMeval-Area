#!/usr/bin/env python3
"""Fit the linear area regression model from DC synthesis and Yosys features.

Two-panel scatter plots:
  (a) Gate area vs adjusted transistor count (Yosys + buffer tree)
  (b) Interconnect area vs Sum(min(fanout, 16)^2)

Both use no-intercept linear regression forced through the origin.

All data is read from within the calibration folder:
  - dc_area/result_area_*.txt      DC synthesis area (14nm)
  - yosys_features/yosys_analysis.log   Yosys transistor counts + netlist features

Author: Deyuan Guo
Date: 04/2026
"""

import argparse
import os
import re
import math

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

ARCH_COLORS = {
    'drisa': '#5B9BD5',
    'single': '#5B9BD5',
    'int_': '#A9D18E',
    'fulcrum': '#F4B183',
    'aim': '#FF7C80',
}

DISPLAY_NAMES = {
    'single_latch':        'Latch',
    'single_dff':          'DFF',
    'drisa_1t1c_nor':      'DRISA NOR',
    'drisa_1t1c_mixed':    'DRISA Mixed',
    'add_int8':            'Add INT8',
    'add_int16':           'Add INT16',
    'add_int32':           'Add INT32',
    'mul_int8':            'Mul INT8',
    'mul_int8_truncated':  'Mul INT8 trunc.',
    'mul_int16':           'Mul INT16',
    'mul_int16_truncated': 'Mul INT16 trunc.',
    'mul_int32':           'Mul INT32',
    'mul_int32_truncated': 'Mul INT32 trunc.',
    'fulcrum_bitwise':     'Fulcrum Bitwise',
    'fulcrum_int_add32':   'Fulcrum Add32',
    'fulcrum_int_mul32':   'Fulcrum Mul32',
    'fulcrum_fp_add32':    'Fulcrum FP Add',
    'fulcrum_fp_mul32':    'Fulcrum FP Mul',
    'fulcrum_regfile':     'Fulcrum Regfile',
    'aim_bf16_mul':        'AiM BF16 Mul',
    'aim_ex_cmp':          'AiM Ex Cmp',
    'aim_ma_shifter':      'AiM Shifter',
    'aim_adder_tree':      'AiM Adder Tree',
    'aim_accumulator':     'AiM Accum.',
    'aim_global_buffer':   'AiM Glob. Buf.',
}


def color_for(mod):
    for key, c in ARCH_COLORS.items():
        if mod.startswith(key):
            return c
    return '#C0C0C0'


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


def main():
    parser = argparse.ArgumentParser(description='Fit area regression model')
    parser.add_argument('--dc', default=None,
                        help='DC results file (default: dc_area/result_area_1GHz.txt)')
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))

    dc_file = args.dc or os.path.join(script_dir, 'dc_area', 'result_area_1GHz.txt')
    dc = parse_dc(dc_file)

    dc_basename = os.path.splitext(os.path.basename(dc_file))[0]
    suffix = dc_basename.replace('dc_results', '').replace('result_area', '')
    if suffix and not suffix.startswith('_'):
        suffix = '_' + suffix

    yosys_log = os.path.join(script_dir, 'yosys_features', 'yosys_analysis.log')
    tr_data, fo2_data, bt_data = parse_yosys_analysis(yosys_log)

    mods = sorted(set(dc) & set(tr_data) & set(fo2_data))

    gate_a, inter_a, raw_tr_list, fo2_capped = [], [], [], []
    for m in mods:
        c, nc, ic, tot = dc[m]
        gate_a.append((c + nc) * AREA_SCALE)
        inter_a.append(ic * AREA_SCALE)
        raw_tr_list.append(tr_data[m])
        fo2_capped.append(fo2_data[m])

    n = len(mods)

    c1_g, r2_g, pg = no_intercept_fit(raw_tr_list, gate_a)
    c1_i, r2_i, pi = no_intercept_fit(fo2_capped, inter_a)
    tr_list = raw_tr_list

    colors = [color_for(m) for m in mods]
    labels = [DISPLAY_NAMES.get(m, m) for m in mods]

    x_g = np.array(tr_list)
    y_g = np.array(gate_a)
    x_i = np.array(fo2_capped)
    y_i = np.array(inter_a)

    err_g = [(pg[i] - gate_a[i]) / gate_a[i] * 100 if gate_a[i] > 0 else 0
             for i in range(n)]
    err_i = [(pi[i] - inter_a[i]) / inter_a[i] * 100 if inter_a[i] > 0 else 0
             for i in range(n)]

    xlabel_a = 'Yosys transistor count'
    xlabel_b = '$\\Sigma\\,\\min(\\mathrm{fanout},\\,16)^2$\n(capped net fanout squared)'

    # ---- Linear-scale plot ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.5))

    ax1.scatter(x_g, y_g, s=40, c=colors, edgecolors='black', linewidths=0.4, zorder=3)
    for i in range(n):
        ax1.annotate(labels[i], (x_g[i], y_g[i]), fontsize=5, alpha=0.75,
                     xytext=(4, 4), textcoords='offset points')
    x_fit = np.linspace(0, max(x_g) * 1.05, 100)
    ax1.plot(x_fit, c1_g * x_fit, 'k-', linewidth=1.2, alpha=0.7,
             label=f'y = {c1_g:.4f}x  ($R^2$={r2_g:.3f})')
    ax1.set_xlabel(xlabel_a, fontsize=9)
    ax1.set_ylabel('DC gate area @ 22nm (\u00b5m\u00b2)', fontsize=9)
    ax1.set_title('(a) Gate Area Regression', fontsize=10)
    ax1.set_xlim(0, max(x_g) * 1.1)
    ax1.set_ylim(0, max(y_g) * 1.1)
    ax1.legend(fontsize=8, loc='upper left')
    ax1.tick_params(labelsize=8)
    ax1.grid(True, alpha=0.3)

    ax2.scatter(x_i, y_i, s=40, c=colors, edgecolors='black', linewidths=0.4, zorder=3)
    for i in range(n):
        ax2.annotate(labels[i], (x_i[i], y_i[i]), fontsize=5, alpha=0.75,
                     xytext=(4, 4), textcoords='offset points')
    x_fit2 = np.linspace(0, max(x_i) * 1.05, 100)
    ax2.plot(x_fit2, c1_i * x_fit2, 'k-', linewidth=1.2, alpha=0.7,
             label=f'y = {c1_i:.4f}x  ($R^2$={r2_i:.3f})')
    ax2.set_xlabel(xlabel_b, fontsize=9)
    ax2.set_ylabel('DC interconnect area @ 22nm (\u00b5m\u00b2)', fontsize=9)
    ax2.set_title('(b) Interconnect Area Regression', fontsize=10)
    ax2.set_xlim(0, max(x_i) * 1.1)
    ax2.set_ylim(0, max(y_i) * 1.1)
    ax2.legend(fontsize=8, loc='upper left')
    ax2.tick_params(labelsize=8)
    ax2.grid(True, alpha=0.3)

    fig.tight_layout()
    fig_dir = os.path.normpath(os.path.join(script_dir, '..', '..', 'results', 'calibration'))
    os.makedirs(fig_dir, exist_ok=True)
    out_lin = os.path.join(fig_dir, f'area_regression{suffix}.pdf')
    fig.savefig(out_lin, dpi=300, bbox_inches='tight')
    print(f"\nSaved {out_lin}")
    plt.close(fig)

    # ---- Log-scale plot with error labels ----
    def plot_log_panel(ax, x, y, c1, r2, errs, panel_labels, panel_colors,
                       xlabel, ylabel, title):
        ax.scatter(x, y, s=50, c=panel_colors, edgecolors='black',
                   linewidths=0.5, zorder=3)
        xr = np.logspace(np.log10(min(x[x > 0]) * 0.5),
                         np.log10(max(x) * 2), 100)
        ax.plot(xr, c1 * xr, 'k-', linewidth=1.2, alpha=0.6)
        ax.set_xscale('log')
        ax.set_yscale('log')

        ax.set_xlabel(xlabel, fontsize=10)
        ax.set_ylabel(ylabel, fontsize=10)
        ax.set_title(title, fontsize=11)
        ax.tick_params(labelsize=9)
        ax.grid(True, alpha=0.25, which='major')
        ax.grid(True, alpha=0.1, which='minor')

        log_xmin = np.log10(min(x[x > 0]))
        log_xmax = np.log10(max(x))
        log_ymin = np.log10(min(y[y > 0]))
        log_ymax = np.log10(max(y))
        log_xspan = log_xmax - log_xmin
        log_yspan = log_ymax - log_ymin

        under_idx = [i for i in range(len(x)) if errs[i] < 0]
        over_idx = [i for i in range(len(x)) if errs[i] >= 0]
        under_idx.sort(key=lambda i: -y[i])
        over_idx.sort(key=lambda i: -y[i])

        label_step = 0.065 * log_yspan

        col_x_under = 10 ** (log_xmin - 0.15 * log_xspan)
        under_top = log_ymax + 0.1 * log_yspan
        under_bot = under_top - (len(under_idx) - 1) * label_step if len(under_idx) > 1 else under_top

        col_x_over = 10 ** (log_xmax + 0.08 * log_xspan)
        over_top = log_ymax + 0.03 * log_yspan
        over_bot = over_top - (len(over_idx) - 1) * label_step if len(over_idx) > 1 else over_top

        pad_top = max(under_top, over_top) + 0.06 * log_yspan - log_ymax
        pad_bot = log_ymin - min(under_bot, over_bot) + 0.06 * log_yspan
        pad_top = max(pad_top, 0.12 * log_yspan)
        pad_bot = max(pad_bot, 0.12 * log_yspan)

        ax.set_xlim(10 ** (log_xmin - 0.25 * log_xspan),
                    10 ** (log_xmax + 0.5 * log_xspan))
        ax.set_ylim(10 ** (log_ymin - pad_bot),
                    10 ** (log_ymax + pad_top))

        for rank, i in enumerate(under_idx):
            sign = '+' if errs[i] >= 0 else ''
            txt = f'{panel_labels[i]} ({sign}{errs[i]:.0f}%)'
            ypos = 10 ** (under_top - rank * label_step)
            ax.annotate(txt, xy=(x[i], y[i]),
                        xytext=(col_x_under, ypos),
                        fontsize=7, ha='left', va='center',
                        arrowprops=dict(arrowstyle='-',
                                        color=panel_colors[i], lw=0.7))

        for rank, i in enumerate(over_idx):
            sign = '+' if errs[i] >= 0 else ''
            txt = f'{panel_labels[i]} ({sign}{errs[i]:.0f}%)'
            ypos = 10 ** (over_top - rank * label_step)
            ax.annotate(txt, xy=(x[i], y[i]),
                        xytext=(col_x_over, ypos),
                        fontsize=7, ha='left', va='center',
                        arrowprops=dict(arrowstyle='-',
                                        color=panel_colors[i], lw=0.7))

        eq_text = f'y = {c1:.4f}x\n$R^2$ = {r2:.3f}'
        ax.text(0.98, 0.03, eq_text, transform=ax.transAxes,
                fontsize=8.5, ha='right', va='bottom',
                bbox=dict(boxstyle='round,pad=0.3', facecolor='white',
                          edgecolor='#cccccc', alpha=0.9))

    pt = [pg[i] + pi[i] for i in range(n)]
    total_a = [gate_a[i] + inter_a[i] for i in range(n)]
    ym = sum(total_a) / n
    r2_t = 1 - sum((total_a[i] - pt[i]) ** 2 for i in range(n)) / \
               sum((total_a[i] - ym) ** 2 for i in range(n))
    err_t = [(pt[i] - total_a[i]) / total_a[i] * 100 if total_a[i] > 0 else 0
             for i in range(n)]

    fig2, (ax3, ax4, ax5) = plt.subplots(3, 1, figsize=(7, 14))

    plot_log_panel(ax3, x_g, y_g, c1_g, r2_g, err_g, labels, colors,
                   xlabel_a,
                   'DC gate area @ 22nm (\u00b5m\u00b2)',
                   '(a) Gate Area Regression')
    plot_log_panel(ax4, x_i, y_i, c1_i, r2_i, err_i, labels, colors,
                   xlabel_b,
                   'DC interconnect area @ 22nm (\u00b5m\u00b2)',
                   '(b) Interconnect Area Regression')

    x_t = np.array(pt)
    y_t = np.array(total_a)
    ax5.scatter(x_t, y_t, s=50, c=colors, edgecolors='black',
                linewidths=0.5, zorder=3)
    diag_max = max(max(x_t), max(y_t)) * 1.5
    diag_min = min(min(x_t[x_t > 0]), min(y_t[y_t > 0])) * 0.5
    ax5.plot([diag_min, diag_max], [diag_min, diag_max], 'k--',
             linewidth=1.0, alpha=0.5)
    ax5.set_xscale('log')
    ax5.set_yscale('log')

    ax5.set_xlabel('Predicted total area (\u00b5m\u00b2)', fontsize=10)
    ax5.set_ylabel('DC total area @ 22nm (\u00b5m\u00b2)', fontsize=10)
    ax5.set_title('(c) Combined Area: Predicted vs Actual', fontsize=11)
    ax5.tick_params(labelsize=9)
    ax5.grid(True, alpha=0.25, which='major')
    ax5.grid(True, alpha=0.1, which='minor')

    log_xmin_t = np.log10(min(x_t[x_t > 0]))
    log_xmax_t = np.log10(max(x_t))
    log_ymin_t = np.log10(min(y_t[y_t > 0]))
    log_ymax_t = np.log10(max(y_t))
    log_span_t = max(log_xmax_t - log_xmin_t, log_ymax_t - log_ymin_t)

    under_t = [i for i in range(n) if err_t[i] < 0]
    over_t = [i for i in range(n) if err_t[i] >= 0]
    under_t.sort(key=lambda i: -x_t[i])
    over_t.sort(key=lambda i: -x_t[i])

    label_step_t = 0.065 * log_span_t
    col_x_under_t = 10 ** (log_xmin_t - 0.15 * log_span_t)
    under_top_t = log_ymax_t + 0.1 * log_span_t
    col_x_over_t = 10 ** (log_xmax_t + 0.08 * log_span_t)
    over_top_t = log_ymax_t + 0.03 * log_span_t

    under_bot_t = under_top_t - (len(under_t) - 1) * label_step_t if len(under_t) > 1 else under_top_t
    over_bot_t = over_top_t - (len(over_t) - 1) * label_step_t if len(over_t) > 1 else over_top_t

    pad_top_t = max(under_top_t, over_top_t) + 0.06 * log_span_t - max(log_ymax_t, log_xmax_t)
    pad_bot_t = min(log_ymin_t, log_xmin_t) - min(under_bot_t, over_bot_t) + 0.06 * log_span_t
    pad_top_t = max(pad_top_t, 0.12 * log_span_t)
    pad_bot_t = max(pad_bot_t, 0.12 * log_span_t)

    common_lo = min(log_xmin_t, log_ymin_t)
    common_hi = max(log_xmax_t, log_ymax_t)
    ax5.set_xlim(10 ** (common_lo - 0.25 * log_span_t),
                 10 ** (common_hi + 0.5 * log_span_t))
    ax5.set_ylim(10 ** (common_lo - pad_bot_t),
                 10 ** (common_hi + pad_top_t))

    for rank, i in enumerate(under_t):
        sign = '+' if err_t[i] >= 0 else ''
        txt = f'{labels[i]} ({sign}{err_t[i]:.0f}%)'
        ypos = 10 ** (under_top_t - rank * label_step_t)
        ax5.annotate(txt, xy=(x_t[i], y_t[i]),
                     xytext=(col_x_under_t, ypos),
                     fontsize=7, ha='left', va='center',
                     arrowprops=dict(arrowstyle='-',
                                     color=colors[i], lw=0.7))

    for rank, i in enumerate(over_t):
        sign = '+' if err_t[i] >= 0 else ''
        txt = f'{labels[i]} ({sign}{err_t[i]:.0f}%)'
        ypos = 10 ** (over_top_t - rank * label_step_t)
        ax5.annotate(txt, xy=(x_t[i], y_t[i]),
                     xytext=(col_x_over_t, ypos),
                     fontsize=7, ha='left', va='center',
                     arrowprops=dict(arrowstyle='-',
                                     color=colors[i], lw=0.7))

    eq_t = f'y = {c1_g:.4f}\u00b7#tr + {c1_i:.4f}\u00b7\u03A3fo\u00b2\n$R^2$ = {r2_t:.3f}'
    ax5.text(0.98, 0.03, eq_t, transform=ax5.transAxes,
             fontsize=8.5, ha='right', va='bottom',
             bbox=dict(boxstyle='round,pad=0.3', facecolor='white',
                       edgecolor='#cccccc', alpha=0.9))

    fig2.tight_layout()
    out_log = os.path.join(fig_dir, f'area_regression_log{suffix}.pdf')
    fig2.savefig(out_log, dpi=600, bbox_inches='tight')
    print(f"Saved {out_log}")
    plt.close(fig2)

    print(f"\n  Gate:  slope = {c1_g:.6f} um^2/tr = {c1_g/(0.022**2):.1f} F^2/tr,  R^2 = {r2_g:.4f}")
    print(f"  Inter: slope = {c1_i:.6f} um^2/fo^2 = {c1_i/(0.022**2):.2f} F^2/fo^2,  R^2 = {r2_i:.4f}")
    print(f"  Total: R^2 = {r2_t:.4f}")

    # Values for configs/calibration/: slopes above are at TARGET_TECH_NM.
    cell_1t1c_um2 = 6 * (TARGET_TECH_NM / 1000.0) ** 2
    print(f"\n  Calibration config values:")
    print(f"    route_weight = inter / gate slope = {c1_i / c1_g:.3f}  ([route_complexity])")
    print(f"    gate-only tr_ratio = gate slope / 6F^2 1T1C at {TARGET_TECH_NM}nm"
          f" = {c1_g / cell_1t1c_um2:.1f}")


if __name__ == '__main__':
    main()
