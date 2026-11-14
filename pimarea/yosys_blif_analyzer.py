#!/usr/bin/env python3
"""
Analyze Yosys synthesis results: transistor counts from logs + netlist features from BLIFs.

For each module directory under results/yosys/, parses:
  - yosys.log  -> transistor count breakdown (cell types and counts)
  - yosys.blif -> netlist complexity features (fanout, depth, etc.)

Produces a single combined result file with both transistor and complexity data.

Usage:
    yosys_blif_analyzer.py <result_dir> [result_dir2 ...]
    yosys_blif_analyzer.py results/yosys/common/add_int32
    yosys_blif_analyzer.py results/yosys/common/* results/yosys/aim/*
    yosys_blif_analyzer.py results/yosys/*/* -o results/analysis/yosys_analysis.log

Author: Deyuan Guo
Date: 04/2026
"""

import sys
import os
import re
import math
import argparse
from collections import defaultdict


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
    # Basic Combinational Gates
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

    # Complex Combinational Gates (placeholders)
    '$_ANDNOT_': None,
    '$_ORNOT_': None,
    '$_AOI3_': None,
    '$_OAI3_': None,
    '$_AOI4_': None,
    '$_OAI4_': None,
    '$_TBUF_': None,

    # Sequential Elements - Latches
    '$_DLATCH_P_': 8,
    '$_DLATCH_N_': 8,
    '$_DLATCH_PP0_': 12,
    '$_DLATCH_PP1_': 12,
    '$_DLATCH_PN0_': 12,
    '$_DLATCH_PN1_': 12,
    '$_DLATCH_NP0_': 12,
    '$_DLATCH_NP1_': 12,
    '$_DLATCH_NN0_': 12,
    '$_DLATCH_NN1_': 12,

    # Sequential Elements - D Flip-Flops
    '$_DFF_P_': 12,
    '$_DFF_N_': 12,
    '$_DFF_PP0_': 18,
    '$_DFF_PP1_': 18,
    '$_DFF_PN0_': 18,
    '$_DFF_PN1_': 18,
    '$_DFF_NP0_': 18,
    '$_DFF_NP1_': 18,
    '$_DFF_NN0_': 18,
    '$_DFF_NN1_': 18,

    # Sequential Elements - DFF with Enable
    '$_DFFE_PP_': 18,
    '$_DFFE_PN_': 18,
    '$_DFFE_NP_': 18,
    '$_DFFE_NN_': 18,
    '$_DFFE_PP0P_': 24,
    '$_DFFE_PP0N_': 24,
    '$_DFFE_PP1P_': 24,
    '$_DFFE_PP1N_': 24,

    # Sequential Elements - DFF with Sync Reset
    '$_SDFF_PP0_': 18,
    '$_SDFF_PP1_': 18,
    '$_SDFF_PN0_': 18,
    '$_SDFF_PN1_': 18,
    '$_SDFF_NP0_': 18,
    '$_SDFF_NP1_': 18,
    '$_SDFF_NN0_': 18,
    '$_SDFF_NN1_': 18,

    # SR Latches/Flip-Flops (placeholders)
    '$_SR_PP_': None,
    '$_SR_PN_': None,
    '$_SR_NP_': None,
    '$_SR_NN_': None,
    '$_DFFSR_PPP_': None,
    '$_DFFSR_PPN_': None,
    '$_DFFSR_PNP_': None,
    '$_DFFSR_PNN_': None,
    '$_DFFSR_NPP_': None,
    '$_DFFSR_NPN_': None,
    '$_DFFSR_NNP_': None,
    '$_DFFSR_NNN_': None,
}

IGNORE_CELLS = {'$scopeinfo'}

CONSTANT_NETS = {'$false', '$true', '$undef'}
SUBCKT_OUTPUT_PORTS = {'Q', 'Y'}

FANOUT_CAP = 16


# =============================================================================
# Yosys log parsing (transistor counts)
# =============================================================================

def parse_yosys_log(filepath):
    """Parse Yosys log file to extract final cell statistics.
    Returns (module_name, cell_counts_dict)."""
    counts = {}
    module_name = None

    if not os.path.exists(filepath):
        return None, counts

    with open(filepath, 'r') as f:
        lines = f.readlines()

    last_stats_start = -1
    for i, line in enumerate(lines):
        if 'Printing statistics.' in line:
            last_stats_start = i

    if last_stats_start < 0:
        return None, counts

    for line in lines[last_stats_start:]:
        line = line.strip()
        if line.startswith('===') and line.endswith('==='):
            module_name = line.strip('= ')
        match = re.match(r'^\s*(\d+)\s+(\$_?\w+_?)\s*$', line)
        if match:
            count = int(match.group(1))
            cell_type = match.group(2)
            if cell_type not in IGNORE_CELLS:
                counts[cell_type] = count

    return module_name, counts


def calculate_transistors(cell_counts):
    """Calculate total transistor count from cell counts.
    Returns (total, details_dict, unknown_cells, unassigned_cells)."""
    details = {}
    total = 0
    unknown_cells = []
    unassigned_cells = []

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


# =============================================================================
# BLIF parsing (netlist features)
# =============================================================================

def resolve_net(net, alias_map):
    """Follow alias chain to find the canonical net name."""
    visited = set()
    while net in alias_map and net not in visited:
        visited.add(net)
        net = alias_map[net]
    return net


def parse_blif(filepath):
    """Parse a BLIF file and return circuit connectivity info."""
    module_name = os.path.basename(os.path.dirname(filepath))

    with open(filepath, 'r') as f:
        content = f.read()

    lines = content.split('\n')
    primary_inputs = set()
    primary_outputs = set()
    alias_map = {}
    gates = []
    gate_id = 0

    i = 0
    while i < len(lines):
        line = lines[i].strip()

        if line.startswith('.model '):
            module_name = line.split(None, 1)[1].strip()

        elif line.startswith('.inputs '):
            tokens = line.split()[1:]
            while i + 1 < len(lines) and lines[i + 1].startswith('\\'):
                i += 1
                tokens.extend(lines[i].strip().lstrip('\\').split())
            primary_inputs.update(tokens)

        elif line.startswith('.outputs '):
            tokens = line.split()[1:]
            while i + 1 < len(lines) and lines[i + 1].startswith('\\'):
                i += 1
                tokens.extend(lines[i].strip().lstrip('\\').split())
            primary_outputs.update(tokens)

        elif line.startswith('.names '):
            signals = line.split()[1:]
            tt_lines = []
            j = i + 1
            while j < len(lines) and lines[j].strip() and not lines[j].strip().startswith('.'):
                tt_lines.append(lines[j].strip())
                j += 1
            if len(signals) == 1:
                pass
            elif len(signals) == 2 and len(tt_lines) == 1 and tt_lines[0] == '1 1':
                alias_map[signals[1]] = signals[0]
            else:
                gates.append((gate_id, signals[:-1], signals[-1]))
                gate_id += 1
            i = j - 1

        elif line.startswith('.latch '):
            tokens = line.split()
            inp_net = tokens[1]
            out_net = tokens[2]
            ctrl_net = tokens[4] if len(tokens) > 4 else None
            inp_nets = [inp_net]
            if ctrl_net:
                inp_nets.append(ctrl_net)
            gates.append((gate_id, inp_nets, out_net))
            gate_id += 1

        elif line.startswith('.gate ') or line.startswith('.subckt '):
            tokens = line.split()
            port_assignments = {}
            for tok in tokens[2:]:
                if '=' in tok:
                    port, net = tok.split('=', 1)
                    port_assignments[port] = net
            inp_nets = []
            out_net = None
            for port, net in port_assignments.items():
                if port in SUBCKT_OUTPUT_PORTS:
                    out_net = net
                else:
                    inp_nets.append(net)
            if out_net:
                gates.append((gate_id, inp_nets, out_net))
                gate_id += 1

        i += 1

    resolved_gates = []
    for gid, inp_nets, out_net in gates:
        resolved_inp = [resolve_net(n, alias_map) for n in inp_nets]
        resolved_out = resolve_net(out_net, alias_map)
        resolved_gates.append((gid, resolved_inp, resolved_out))

    resolved_pi = {resolve_net(n, alias_map) for n in primary_inputs}
    resolved_po = {resolve_net(n, alias_map) for n in primary_outputs}

    net_drivers = {}
    net_loads = defaultdict(set)

    for n in resolved_pi:
        net_drivers[n] = 'PI'
    for gid, inp_nets, out_net in resolved_gates:
        net_drivers[out_net] = gid
        for n in inp_nets:
            if n not in CONSTANT_NETS:
                net_loads[n].add(gid)
    for n in resolved_po:
        net_loads[n].add('PO')

    return {
        'module_name': module_name,
        'gates': resolved_gates,
        'primary_inputs': resolved_pi,
        'primary_outputs': resolved_po,
        'net_drivers': net_drivers,
        'net_loads': net_loads,
    }


def compute_metrics(info):
    """Compute circuit complexity metrics from parsed BLIF info."""
    gates = info['gates']
    net_drivers = info['net_drivers']
    net_loads = info['net_loads']

    num_gates = len(gates)
    if num_gates == 0:
        return {
            'num_gates': 0, 'num_nets': 0,
            'avg_fanout': 0, 'max_fanout': 0,
            'sum_fanout_sq': 0, 'sum_fanout_sq_capped': 0,
            'avg_fanin': 0, 'max_fanin': 0,
            'avg_net_degree': 0, 'avg_gate_degree': 0,
            'net_to_gate_ratio': 0,
            'max_logic_depth': 0, 'avg_logic_depth': 0,
            'buf_tree_inverters': 0, 'buf_tree_transistors': 0,
        }

    active_nets = set()
    for net in net_drivers:
        if net not in CONSTANT_NETS and net in net_loads and len(net_loads[net]) > 0:
            active_nets.add(net)
    for net in net_loads:
        if net not in CONSTANT_NETS and net in net_drivers:
            active_nets.add(net)

    num_nets = len(active_nets)

    fanouts = []
    for net in active_nets:
        fo = len(net_loads.get(net, set()))
        fanouts.append(fo)

    avg_fanout = sum(fanouts) / len(fanouts) if fanouts else 0
    max_fanout = max(fanouts) if fanouts else 0
    sum_fanout_sq = sum(fo * fo for fo in fanouts)
    sum_fanout_sq_capped = sum(min(fo, FANOUT_CAP) ** 2 for fo in fanouts)

    fanins = []
    for gid, inp_nets, out_net in gates:
        fi = sum(1 for n in inp_nets if n not in CONSTANT_NETS)
        fanins.append(fi)
    avg_fanin = sum(fanins) / len(fanins) if fanins else 0
    max_fanin = max(fanins) if fanins else 0

    total_pins = sum(1 + len(net_loads.get(net, set())) for net in active_nets)
    avg_net_degree = total_pins / num_nets if num_nets > 0 else 0

    gate_degrees = []
    for gid, inp_nets, out_net in gates:
        fi = sum(1 for n in inp_nets if n not in CONSTANT_NETS)
        fo = len(net_loads.get(out_net, set()))
        gate_degrees.append(fi + fo)
    avg_gate_degree = sum(gate_degrees) / len(gate_degrees) if gate_degrees else 0

    net_to_gate_ratio = num_nets / num_gates if num_gates > 0 else 0

    gate_output_map = {}
    gate_input_map = {}
    for gid, inp_nets, out_net in gates:
        gate_output_map[out_net] = gid
        gate_input_map[gid] = [n for n in inp_nets if n not in CONSTANT_NETS]

    depth_cache = {}

    def gate_depth(gid):
        if gid in depth_cache:
            return depth_cache[gid]
        depth_cache[gid] = 0
        max_input_depth = 0
        for net in gate_input_map.get(gid, []):
            driver = net_drivers.get(net)
            if driver is not None and driver != 'PI' and driver != gid:
                d = gate_depth(driver)
                max_input_depth = max(max_input_depth, d)
        depth_cache[gid] = max_input_depth + 1
        return depth_cache[gid]

    all_depths = [gate_depth(gid) for gid, _, _ in gates]
    max_logic_depth = max(all_depths) if all_depths else 0
    avg_logic_depth = sum(all_depths) / len(all_depths) if all_depths else 0

    B = FANOUT_CAP
    buf_tree_inverters = 0
    for fo in fanouts:
        if fo > B:
            remaining = fo
            while remaining > 1:
                remaining = math.ceil(remaining / B)
                buf_tree_inverters += remaining
    buf_tree_transistors = buf_tree_inverters * 2

    return {
        'num_gates': num_gates,
        'num_nets': num_nets,
        'avg_fanout': avg_fanout,
        'max_fanout': max_fanout,
        'sum_fanout_sq': sum_fanout_sq,
        'sum_fanout_sq_capped': sum_fanout_sq_capped,
        'avg_fanin': avg_fanin,
        'max_fanin': max_fanin,
        'avg_net_degree': avg_net_degree,
        'avg_gate_degree': avg_gate_degree,
        'net_to_gate_ratio': net_to_gate_ratio,
        'max_logic_depth': max_logic_depth,
        'avg_logic_depth': avg_logic_depth,
        'buf_tree_inverters': buf_tree_inverters,
        'buf_tree_transistors': buf_tree_transistors,
    }


# =============================================================================
# Combined analysis and formatting
# =============================================================================

def analyze_module(build_dir):
    """Analyze a module directory: parse yosys.log for transistors and yosys.blif for features.
    Returns (display_name, total_transistors, metrics_or_None, formatted_string)."""
    module_name = os.path.basename(build_dir)
    lines = []

    yosys_log = os.path.join(build_dir, 'yosys.log')
    parsed_name, cell_counts = parse_yosys_log(yosys_log)
    display_name = parsed_name if parsed_name else module_name

    lines.append(f"=== {display_name} ===")

    if not cell_counts:
        lines.append(f"  [No yosys.log found or no statistics available]")
        lines.append(f"  {'-' * 38}")
        lines.append("")
        return display_name, 0, None, '\n'.join(lines)

    total, details, unknown, unassigned = calculate_transistors(cell_counts)

    seq_cells = [c for c in details if 'DFF' in c or 'LATCH' in c or 'SR' in c]
    mux_cells = [c for c in details if 'MUX' in c]
    comb_cells = [c for c in details if c not in seq_cells and c not in mux_cells]

    for cell in sorted(seq_cells):
        count, t_per, t_total = details[cell]
        lines.append(f"  {cell:16s}: {count:5d} x {t_per:2d}T = {t_total:6d}")
    for cell in sorted(mux_cells):
        count, t_per, t_total = details[cell]
        lines.append(f"  {cell:16s}: {count:5d} x {t_per:2d}T = {t_total:6d}")
    for cell in sorted(comb_cells):
        count, t_per, t_total = details[cell]
        lines.append(f"  {cell:16s}: {count:5d} x {t_per:2d}T = {t_total:6d}")

    if unassigned:
        lines.append(f"  --- Unassigned ---")
        for cell, count in sorted(unassigned):
            lines.append(f"  {cell:16s}: {count:5d} x  ?T = ?")
    if unknown:
        lines.append(f"  --- Unknown ---")
        for cell, count in sorted(unknown):
            lines.append(f"  {cell:16s}: {count:5d} x  ?T = ?")

    seq_tr = sum(details[c][2] for c in seq_cells)

    lines.append(f"  {'-' * 38}")
    lines.append(f"  {'TOTAL':16s}: {total:14d} transistors")
    lines.append(f"  {'Seq Transistors':16s}: {seq_tr:14d}")

    if unassigned or unknown:
        lines.append(f"  {'':16s}  (incomplete - see above)")

    metrics = None
    blif_path = os.path.join(build_dir, 'yosys.blif')
    if os.path.isfile(blif_path):
        info = parse_blif(blif_path)
        metrics = compute_metrics(info)
        lines.append(f"  {'Gates':16s}: {metrics['num_gates']:7d}")
        lines.append(f"  {'Nets':16s}: {metrics['num_nets']:7d}")
        lines.append(f"  {'Avg Fanout':16s}: {metrics['avg_fanout']:7.2f}")
        lines.append(f"  {'Max Fanout':16s}: {metrics['max_fanout']:7d}")
        lines.append(f"  {'Sum Fanout^2':16s}: {metrics['sum_fanout_sq']:7d}")
        lines.append(f"  {'Sum FO^2 Capped':16s}: {metrics['sum_fanout_sq_capped']:7d}")
        lines.append(f"  {'Avg Fanin':16s}: {metrics['avg_fanin']:7.2f}")
        lines.append(f"  {'Max Fanin':16s}: {metrics['max_fanin']:7d}")
        lines.append(f"  {'Avg Net Degree':16s}: {metrics['avg_net_degree']:7.2f}")
        lines.append(f"  {'Avg Gate Degree':16s}: {metrics['avg_gate_degree']:7.2f}")
        lines.append(f"  {'Net/Gate Ratio':16s}: {metrics['net_to_gate_ratio']:7.2f}")
        lines.append(f"  {'Max Logic Depth':16s}: {metrics['max_logic_depth']:7d}")
        lines.append(f"  {'Avg Logic Depth':16s}: {metrics['avg_logic_depth']:7.2f}")
        lines.append(f"  {'Buf Tree Inv':16s}: {metrics['buf_tree_inverters']:7d}")
        lines.append(f"  {'Buf Tree Tr':16s}: {metrics['buf_tree_transistors']:7d}")
    else:
        lines.append(f"  [No yosys.blif found]")

    lines.append("")
    return display_name, total, metrics, '\n'.join(lines)


def format_report(results):
    """Generate a concise summary report for human reading."""
    lines = []
    lines.append(f"Yosys Analysis Report")
    lines.append(f"Number of modules: {len(results)}")
    lines.append(f"Route Complexity: Sum(min(fo,{FANOUT_CAP})^2)")
    lines.append(f"{'='*72}")
    lines.append(f"  {'Module':<28s} {'Transistors':>12s}   {'Route Complexity':>17s}")
    lines.append(f"  {'-'*68}")
    for name, tr, metrics, _ in results:
        fo2 = metrics['sum_fanout_sq_capped'] if metrics else 0
        lines.append(f"  {name:<28s} {tr:>12d}   {fo2:>17d}")
    lines.append(f"  {'-'*68}")
    lines.append("")
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(
        description='Analyze Yosys results: transistor counts + netlist features.')
    parser.add_argument('result_dirs', nargs='+',
                        help='Yosys result directories (each containing yosys.log and yosys.blif)')
    parser.add_argument('-o', '--output',
                        help='Output file path (e.g., results/analysis/yosys_analysis.log)')
    args = parser.parse_args()

    results = []
    for result_dir in args.result_dirs:
        if os.path.isdir(result_dir):
            results.append(analyze_module(result_dir))

    combined = '\n'.join(r[3] for r in results)

    if args.output:
        os.makedirs(os.path.dirname(args.output), exist_ok=True)
        with open(args.output, 'w') as f:
            f.write(combined)
        print(f"Written: {args.output}")

        report_path = args.output.replace('.log', '_report.log')
        with open(report_path, 'w') as f:
            f.write(format_report(results))
        print(f"Written: {report_path}")
    else:
        print(combined)
        print(format_report(results))


if __name__ == '__main__':
    main()
