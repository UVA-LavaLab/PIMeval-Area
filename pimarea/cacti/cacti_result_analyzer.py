#!/usr/bin/env python3
"""
Analyze CACTI log files and extract key parameters for analytical modeling.
Outputs both human-readable (.results.log) and machine-readable (.json) formats.
Author: Deyuan Guo
Date: 02/15/2026
"""

import argparse
import json
import os
import re


def extract_value(lines, pattern, value_type=float):
    """Extract a value from lines matching a pattern."""
    for line in lines:
        match = re.search(pattern, line)
        if match:
            try:
                return value_type(match.group(1))
            except (ValueError, IndexError):
                pass
    return None


def parse_cacti_log(filepath):
    """Parse CACTI log file and extract key parameters."""
    with open(filepath, 'r') as f:
        lines = f.readlines()

    results = {}

    # ==========================================================================
    # Memory Parameters
    # ==========================================================================
    results['total_memory_size_Gb'] = extract_value(lines, r'Total memory size \(Gb\):\s*([\d.]+)')
    results['num_banks'] = extract_value(lines, r'Number of banks:\s*(\d+)', int)
    results['tech_size_nm'] = extract_value(lines, r'Technology size \(nm\):\s*(\d+)', int)
    results['rows_in_subarray'] = extract_value(lines, r'# rows in subarray:\s*(\d+)', int)
    # Use "Page size (bits)" for columns in subarray
    results['page_size_bits'] = extract_value(lines, r'Page size \(bits\):\s*(\d+)', int)

    # ==========================================================================
    # Area Components
    # ==========================================================================
    results['dram_core_area_mm2'] = extract_value(lines, r'DRAM core area:\s*([\d.]+)\s*mm2')
    results['dram_area_per_die_mm2'] = extract_value(lines, r'DRAM area per die:\s*([\d.]+)\s*mm2')
    results['area_efficiency_pct'] = extract_value(lines, r'Area efficiency:\s*([\d.]+)%')
    results['dram_cell_area_mm2'] = extract_value(lines, r'DRAM cell area \(mm2\):\s*([\d.]+)')

    # ==========================================================================
    # Technology Parameters (from "tech g_tp.*" lines)
    # Use exact CACTI parameter names as keys
    # ==========================================================================
    results['g_tp.dram.cell_a_w'] = extract_value(lines, r'tech g_tp\.dram\.cell_a_w\s+([\d.e+-]+)')
    results['g_tp.dram.b_w'] = extract_value(lines, r'tech g_tp\.dram\.b_w\s+([\d.e+-]+)')
    results['g_tp.dram.b_h'] = extract_value(lines, r'tech g_tp\.dram\.b_h\s+([\d.e+-]+)')
    results['g_tp.min_w_nmos_'] = extract_value(lines, r'tech g_tp\.min_w_nmos_\s+([\d.e+-]+)')
    results['g_tp.HPOWERRAIL'] = extract_value(lines, r'tech g_tp\.HPOWERRAIL\s+([\d.e+-]+)')
    results['g_tp.MIN_GAP_BET_P_AND_N_DIFFS'] = extract_value(lines, r'tech g_tp\.MIN_GAP_BET_P_AND_N_DIFFS\s+([\d.e+-]+)')
    results['g_tp.w_poly_contact'] = extract_value(lines, r'tech g_tp\.w_poly_contact\s+([\d.e+-]+)')
    results['g_tp.spacing_poly_to_contact'] = extract_value(lines, r'tech g_tp\.spacing_poly_to_contact\s+([\d.e+-]+)')
    results['g_tp.spacing_poly_to_poly'] = extract_value(lines, r'tech g_tp\.spacing_poly_to_poly\s+([\d.e+-]+)')
    results['g_tp.peri_global.n_to_p_eff_curr_drv_ratio'] = extract_value(lines, r'tech g_tp\.peri_global\.n_to_p_eff_curr_drv_ratio\s+([\d.e+-]+)')
    results['g_tp.cell_h_def'] = extract_value(lines, r'tech g_tp\.cell_h_def\s+([\d.e+-]+)')

    # ==========================================================================
    # Row Decoder Breakdown (from -print_decoder_breakdown)
    # ==========================================================================
    results['dec_tx_per_signal'] = extract_value(lines, r'add_dec_tx_per_signal:\s*(\d+)', int)
    results['dec_area_per_signal_um2'] = extract_value(lines, r'add_dec_area_per_signal_um2:\s*([\d.e+-]+)')
    results['lwl_drv_tx_per_driver'] = extract_value(lines, r'lwl_drv_tx_per_driver:\s*(\d+)', int)
    results['lwl_drv_area_per_unit_um2'] = extract_value(lines, r'lwl_drv_area_per_unit_um2:\s*([\d.e+-]+)')

    return results


def calculate_derived_params(params):
    """Calculate derived parameters."""
    derived = {}

    tech_um = params['tech_size_nm'] / 1000.0 if params['tech_size_nm'] else None
    derived['F_sz_um'] = tech_um

    # DRAM cell dimensions in F units
    if tech_um and params['g_tp.dram.b_w']:
        derived['dram_cell_width_F'] = params['g_tp.dram.b_w'] / tech_um
        derived['dram_cell_width_um'] = params['g_tp.dram.b_w']

    if tech_um and params['g_tp.dram.b_h']:
        derived['dram_cell_height_F'] = params['g_tp.dram.b_h'] / tech_um
        derived['dram_cell_height_um'] = params['g_tp.dram.b_h']

    if params['g_tp.dram.b_w'] and params['g_tp.dram.b_h']:
        derived['dram_cell_area_um2'] = params['g_tp.dram.b_w'] * params['g_tp.dram.b_h']
        if tech_um:
            derived['dram_cell_area_F2'] = derived['dram_cell_area_um2'] / (tech_um ** 2)

    # Technology parameters in F units
    if tech_um:
        if params['g_tp.min_w_nmos_']:
            derived['g_tp.min_w_nmos__F'] = params['g_tp.min_w_nmos_'] / tech_um
        if params['g_tp.HPOWERRAIL']:
            derived['g_tp.HPOWERRAIL_F'] = params['g_tp.HPOWERRAIL'] / tech_um
        if params['g_tp.MIN_GAP_BET_P_AND_N_DIFFS']:
            derived['g_tp.MIN_GAP_BET_P_AND_N_DIFFS_F'] = params['g_tp.MIN_GAP_BET_P_AND_N_DIFFS'] / tech_um
        if params['g_tp.w_poly_contact']:
            derived['g_tp.w_poly_contact_F'] = params['g_tp.w_poly_contact'] / tech_um
        if params['g_tp.spacing_poly_to_contact']:
            derived['g_tp.spacing_poly_to_contact_F'] = params['g_tp.spacing_poly_to_contact'] / tech_um
        if params.get('g_tp.cell_h_def'):
            derived['g_tp.cell_h_def_F'] = params['g_tp.cell_h_def'] / tech_um

    # ==========================================================================
    # Minimum Inverter Size Calculation (from cacti/component.cc)
    # ==========================================================================
    # gate.h = g_tp.min_w_nmos_ + w_pmos + g_tp.MIN_GAP_BET_P_AND_N_DIFFS + 2 * g_tp.HPOWERRAIL
    # w_poly = F_sz_um (technology node)
    # spacing_poly_to_poly = g_tp.w_poly_contact + 2 * g_tp.spacing_poly_to_contact
    # total_diff_w = 2 * spacing_poly_to_poly + num_stacked_in * w_poly + (num_stacked_in - 1) * g_tp.spacing_poly_to_poly
    #              = 2 * spacing_poly_to_poly + 1 * w_poly + 0 (for inverter, num_stacked_in = 1)
    #              = 2 * spacing_poly_to_poly + w_poly

    required_params = ['g_tp.min_w_nmos_', 'g_tp.peri_global.n_to_p_eff_curr_drv_ratio',
                       'g_tp.MIN_GAP_BET_P_AND_N_DIFFS', 'g_tp.HPOWERRAIL',
                       'g_tp.w_poly_contact', 'g_tp.spacing_poly_to_contact', 'g_tp.spacing_poly_to_poly']

    if all(params.get(k) for k in required_params):
        # Store intermediate values with exact names
        derived['w_nmos'] = params['g_tp.min_w_nmos_']
        derived['w_pmos'] = params['g_tp.min_w_nmos_'] * params['g_tp.peri_global.n_to_p_eff_curr_drv_ratio']
        derived['w_poly'] = tech_um  # F_sz_um

        # Inverter height
        inv_h = (derived['w_nmos'] + derived['w_pmos'] +
                 params['g_tp.MIN_GAP_BET_P_AND_N_DIFFS'] + 2 * params['g_tp.HPOWERRAIL'])
        derived['inverter_h_um'] = inv_h

        # Inverter width
        # spacing_poly_to_poly (calculated) = g_tp.w_poly_contact + 2 * g_tp.spacing_poly_to_contact
        derived['spacing_poly_to_poly_calc'] = params['g_tp.w_poly_contact'] + 2 * params['g_tp.spacing_poly_to_contact']
        # For inverter (num_stacked_in = 1):
        total_diff_w = 2 * derived['spacing_poly_to_poly_calc'] + derived['w_poly']
        derived['inverter_w_um'] = total_diff_w

        # Inverter area
        derived['inverter_area_um2'] = inv_h * total_diff_w

        # Logic transistor area (~ inverter area / 2, since inverter has 2 transistors)
        derived['logic_tr_area_um2'] = derived['inverter_area_um2'] / 2
        if tech_um:
            F2_um2 = tech_um ** 2
            derived['logic_tr_F2'] = derived['logic_tr_area_um2'] / F2_um2

    # ==========================================================================
    # Standard Digital Logic Row Height Calculation
    # ==========================================================================
    if params.get('g_tp.cell_h_def') and 'inverter_w_um' in derived:
        derived['std_row_h_um'] = params['g_tp.cell_h_def']
        derived['std_inverter_area_um2'] = params['g_tp.cell_h_def'] * derived['inverter_w_um']
        derived['std_logic_tr_area_um2'] = derived['std_inverter_area_um2'] / 2
        if tech_um:
            F2_um2 = tech_um ** 2
            derived['std_logic_tr_F2'] = derived['std_logic_tr_area_um2'] / F2_um2

    # ==========================================================================
    # Row Decoder / LWL Driver Area per Transistor (from -print_decoder_breakdown)
    # ==========================================================================
    if tech_um:
        F2_um2 = tech_um ** 2
        if params.get('dec_tx_per_signal') and params.get('dec_area_per_signal_um2'):
            derived['dec_tr_F2'] = (params['dec_area_per_signal_um2'] / params['dec_tx_per_signal']) / F2_um2
        if params.get('lwl_drv_tx_per_driver') and params.get('lwl_drv_area_per_unit_um2'):
            derived['lwl_drv_tr_F2'] = (params['lwl_drv_area_per_unit_um2'] / params['lwl_drv_tx_per_driver']) / F2_um2

    return derived


def format_results(params, derived, filepath):
    """Format results as a string for human-readable output."""
    lines = []
    lines.append("=" * 70)
    lines.append(f"CACTI Results Extraction: {os.path.basename(filepath)}")
    lines.append("=" * 70)

    # Memory Parameters
    lines.append("\n--- Memory Parameters ---")
    lines.append(f"  Total memory size (Gb):    {params.get('total_memory_size_Gb', 'N/A')}")
    lines.append(f"  Number of banks:           {params.get('num_banks', 'N/A')}")
    lines.append(f"  Technology size (nm):      {params.get('tech_size_nm', 'N/A')}")
    lines.append(f"  # rows in subarray:        {params.get('rows_in_subarray', 'N/A')}")
    lines.append(f"  Page size (bits):          {params.get('page_size_bits', 'N/A')}")

    # Area Components
    lines.append("\n--- Area Components ---")
    lines.append(f"  DRAM core area:            {params.get('dram_core_area_mm2', 'N/A')} mm^2")
    lines.append(f"  DRAM area per die:         {params.get('dram_area_per_die_mm2', 'N/A')} mm^2")
    lines.append(f"  Area efficiency:           {params.get('area_efficiency_pct', 'N/A')}%")
    lines.append(f"  DRAM cell area:            {params.get('dram_cell_area_mm2', 'N/A')} mm^2")

    # Technology Parameters (with F units)
    lines.append("\n--- Technology Parameters ---")
    tech_um = derived.get('F_sz_um', None)
    lines.append(f"  F_sz_um (technology node):       {tech_um} um")
    lines.append(f"  g_tp.dram.cell_a_w:              {params.get('g_tp.dram.cell_a_w', 'N/A')} um (DRAM access transistor width)")
    lines.append(f"  g_tp.dram.b_w:                   {params.get('g_tp.dram.b_w', 'N/A')} um (DRAM cell width)")
    lines.append(f"  g_tp.dram.b_h:                   {params.get('g_tp.dram.b_h', 'N/A')} um (DRAM cell height)")
    if 'g_tp.min_w_nmos__F' in derived:
        lines.append(f"  g_tp.min_w_nmos_:                {params.get('g_tp.min_w_nmos_', 'N/A')} um = {derived['g_tp.min_w_nmos__F']:.1f}F (Minimum NMOS width)")
    else:
        lines.append(f"  g_tp.min_w_nmos_:                {params.get('g_tp.min_w_nmos_', 'N/A')} um (Minimum NMOS width)")
    if 'g_tp.HPOWERRAIL_F' in derived:
        lines.append(f"  g_tp.HPOWERRAIL:                 {params.get('g_tp.HPOWERRAIL', 'N/A')} um = {derived['g_tp.HPOWERRAIL_F']:.1f}F (Power rail height)")
    else:
        lines.append(f"  g_tp.HPOWERRAIL:                 {params.get('g_tp.HPOWERRAIL', 'N/A')} um (Power rail height)")
    if 'g_tp.MIN_GAP_BET_P_AND_N_DIFFS_F' in derived:
        lines.append(f"  g_tp.MIN_GAP_BET_P_AND_N_DIFFS:  {params.get('g_tp.MIN_GAP_BET_P_AND_N_DIFFS', 'N/A')} um = {derived['g_tp.MIN_GAP_BET_P_AND_N_DIFFS_F']:.1f}F (N/P spacing)")
    else:
        lines.append(f"  g_tp.MIN_GAP_BET_P_AND_N_DIFFS:  {params.get('g_tp.MIN_GAP_BET_P_AND_N_DIFFS', 'N/A')} um (N/P spacing)")
    if 'g_tp.w_poly_contact_F' in derived:
        lines.append(f"  g_tp.w_poly_contact:             {params.get('g_tp.w_poly_contact', 'N/A')} um = {derived['g_tp.w_poly_contact_F']:.1f}F (Poly contact width)")
    else:
        lines.append(f"  g_tp.w_poly_contact:             {params.get('g_tp.w_poly_contact', 'N/A')} um (Poly contact width)")
    if 'g_tp.spacing_poly_to_contact_F' in derived:
        lines.append(f"  g_tp.spacing_poly_to_contact:    {params.get('g_tp.spacing_poly_to_contact', 'N/A')} um = {derived['g_tp.spacing_poly_to_contact_F']:.1f}F")
    else:
        lines.append(f"  g_tp.spacing_poly_to_contact:    {params.get('g_tp.spacing_poly_to_contact', 'N/A')} um")
    lines.append(f"  g_tp.spacing_poly_to_poly:       {params.get('g_tp.spacing_poly_to_poly', 'N/A')} um")
    lines.append(f"  g_tp.peri_global.n_to_p_eff_curr_drv_ratio: {params.get('g_tp.peri_global.n_to_p_eff_curr_drv_ratio', 'N/A')}")
    if 'g_tp.cell_h_def_F' in derived:
        lines.append(f"  g_tp.cell_h_def:                 {params.get('g_tp.cell_h_def', 'N/A')} um = {derived['g_tp.cell_h_def_F']:.1f}F (Default logic cell height)")
    else:
        lines.append(f"  g_tp.cell_h_def:                 {params.get('g_tp.cell_h_def', 'N/A')} um (Default logic cell height)")

    # DRAM Cell Dimensions
    lines.append("\n--- DRAM 1T1C Cell Size ---")
    if 'dram_cell_width_F' in derived:
        lines.append(f"  DRAM cell width:   {derived['dram_cell_width_um']} um = {derived['dram_cell_width_F']:.1f}F")
    if 'dram_cell_height_F' in derived:
        lines.append(f"  DRAM cell height:  {derived['dram_cell_height_um']} um = {derived['dram_cell_height_F']:.1f}F")
    if 'dram_cell_area_F2' in derived:
        lines.append(f"  DRAM cell area:    {derived['dram_cell_area_um2']:.6f} um^2 = {derived['dram_cell_area_F2']:.1f}F^2")

    # Minimum Inverter Size
    lines.append("\n--- Minimum Inverter and Logic Transistor Size ---")
    lines.append("  // From compute_gate_area() in cacti/component.cc:")
    lines.append("  // gate.h = w_nmos + w_pmos + g_tp.MIN_GAP_BET_P_AND_N_DIFFS + 2 * g_tp.HPOWERRAIL;")
    lines.append("  //")
    lines.append("  // From compute_diffusion_width() in cacti/component.cc:")
    lines.append("  // double w_poly = g_ip->F_sz_um;")
    lines.append("  // double spacing_poly_to_poly = g_tp.w_poly_contact + 2 * g_tp.spacing_poly_to_contact;")
    lines.append("  // double total_diff_w = 2 * spacing_poly_to_poly +")
    lines.append("  //                       num_stacked_in * w_poly +")
    lines.append("  //                       (num_stacked_in - 1) * g_tp.spacing_poly_to_poly;")
    lines.append("")
    if 'inverter_h_um' in derived:
        lines.append(f"  gate.h (inverter height): {derived['inverter_h_um']:.4f} um")
        lines.append(f"    = w_nmos + w_pmos + g_tp.MIN_GAP_BET_P_AND_N_DIFFS + 2 * g_tp.HPOWERRAIL")
        lines.append(f"    = {derived['w_nmos']} + {derived['w_pmos']:.4f} + {params['g_tp.MIN_GAP_BET_P_AND_N_DIFFS']} + 2 * {params['g_tp.HPOWERRAIL']}")
        lines.append(f"    where:")
        lines.append(f"      w_nmos = g_tp.min_w_nmos_ = {params['g_tp.min_w_nmos_']} um")
        lines.append(f"      w_pmos = w_nmos * g_tp.peri_global.n_to_p_eff_curr_drv_ratio")
        lines.append(f"            = {params['g_tp.min_w_nmos_']} * {params['g_tp.peri_global.n_to_p_eff_curr_drv_ratio']} = {derived['w_pmos']:.4f} um")
    if 'inverter_w_um' in derived:
        lines.append(f"  gate.w (inverter width): {derived['inverter_w_um']:.4f} um")
        lines.append(f"    = total_diff_w (for INV, num_stacked_in = 1, num_folded_tr = 1)")
        lines.append(f"    = 2 * spacing_poly_to_poly + num_stacked_in * w_poly + (num_stacked_in - 1) * g_tp.spacing_poly_to_poly")
        lines.append(f"    = 2 * spacing_poly_to_poly + 1 * w_poly + 0")
        lines.append(f"    = 2 * {derived['spacing_poly_to_poly_calc']:.4f} + {derived['w_poly']}")
        lines.append(f"    where:")
        lines.append(f"      w_poly = g_ip->F_sz_um = {derived['w_poly']} um")
        lines.append(f"      spacing_poly_to_poly = g_tp.w_poly_contact + 2 * g_tp.spacing_poly_to_contact")
        lines.append(f"                           = {params['g_tp.w_poly_contact']} + 2 * {params['g_tp.spacing_poly_to_contact']} = {derived['spacing_poly_to_poly_calc']:.4f} um")
    if 'inverter_area_um2' in derived:
        lines.append(f"  Inverter area: gate.h * gate.w = {derived['inverter_area_um2']:.6f} um^2")
    if 'logic_tr_area_um2' in derived:
        lines.append(f"  Logic transistor area: {derived['logic_tr_area_um2']:.6f} um^2 (~ inverter_area / 2)")
        if 'logic_tr_F2' in derived:
            lines.append(f"  Logic transistor area: {derived['logic_tr_F2']:.2f} F^2")
        lines.append(f"  Logic transistor to 1T1C cell area ratio: {derived['logic_tr_area_um2'] / derived['dram_cell_area_um2']:.6f}")

    # Standard Digital Logic Row Height Section
    if 'std_inverter_area_um2' in derived:
        lines.append("\n--- Inverter and Logic Transistor Size with Standard Row Height ---")
        lines.append(f"  g_tp.cell_h_def (standard row height): {derived['std_row_h_um']} um")
        lines.append(f"  gate.w (inverter width): {derived['inverter_w_um']:.4f} um (same as above)")
        lines.append(f"  Inverter area: g_tp.cell_h_def * gate.w = {derived['std_row_h_um']} * {derived['inverter_w_um']:.4f} = {derived['std_inverter_area_um2']:.6f} um^2")
        lines.append(f"  Logic transistor area: {derived['std_logic_tr_area_um2']:.6f} um^2 (~ inverter_area / 2)")
        if 'std_logic_tr_F2' in derived:
            lines.append(f"  Logic transistor area: {derived['std_logic_tr_F2']:.2f} F^2")
        lines.append(f"  Logic transistor to 1T1C cell area ratio: {derived['std_logic_tr_area_um2'] / derived['dram_cell_area_um2']:.6f}")

    # Row Decoder / LWL Driver Breakdown
    if 'dec_tr_F2' in derived or 'lwl_drv_tr_F2' in derived:
        lines.append("\n--- Row Decoder / LWL Driver Area per Transistor ---")
        if params.get('dec_tx_per_signal') and 'dec_tr_F2' in derived:
            lines.append(f"  Row decoder: {params['dec_tx_per_signal']} tx/signal,"
                         f" {params['dec_area_per_signal_um2']:.6f} um^2/signal,"
                         f" {derived['dec_tr_F2']:.1f} F^2/tx")
        if params.get('lwl_drv_tx_per_driver') and 'lwl_drv_tr_F2' in derived:
            lines.append(f"  LWL driver:  {params['lwl_drv_tx_per_driver']} tx/driver,"
                         f" {params['lwl_drv_area_per_unit_um2']:.6f} um^2/driver,"
                         f" {derived['lwl_drv_tr_F2']:.1f} F^2/tx")
        if 'logic_tr_F2' in derived:
            if 'dec_tr_F2' in derived:
                lines.append(f"  Row decoder / min logic ratio: {derived['dec_tr_F2'] / derived['logic_tr_F2']:.1f}x")
            if 'lwl_drv_tr_F2' in derived:
                lines.append(f"  LWL driver  / min logic ratio: {derived['lwl_drv_tr_F2'] / derived['logic_tr_F2']:.1f}x")

    lines.append("\n" + "=" * 70)
    return '\n'.join(lines)


def print_results(params, derived, filepath):
    """Print extracted and calculated results."""
    print(format_results(params, derived, filepath))


def main():
    parser = argparse.ArgumentParser(description='Analyze CACTI log files and extract key parameters.')
    parser.add_argument('logfile', help='Path to CACTI log file')
    parser.add_argument('-o', '--output', help='Output base path (generates .results.log and .json files)')
    parser.add_argument('--stdout', action='store_true', help='Also print to stdout')
    args = parser.parse_args()

    params = parse_cacti_log(args.logfile)
    derived = calculate_derived_params(params)

    # Format the log output
    log_output = format_results(params, derived, args.logfile)

    # Format the JSON output
    json_output = json.dumps({'params': params, 'derived': derived}, indent=2)

    if args.output:
        # Write .results.log file
        log_path = args.output + '.results.log'
        with open(log_path, 'w') as f:
            f.write(log_output + '\n')
        print(f"Written: {log_path}")

        # Write .json file
        json_path = args.output + '.json'
        with open(json_path, 'w') as f:
            f.write(json_output + '\n')
        print(f"Written: {json_path}")

        if args.stdout:
            print()
            print(log_output)
    else:
        # Default: print to stdout
        print(log_output)


if __name__ == '__main__':
    main()
