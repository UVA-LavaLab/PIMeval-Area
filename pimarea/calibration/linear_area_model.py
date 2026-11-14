#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Linear area model - DC/ICC2-calibrated area for synthesized PIM logic.

Copyright (c) 2025-2026 University of Virginia
This file is licensed under the MIT License.
See the LICENSE file in the root of this repository for more details.

Optional feature, used by pim_area_model.py when the model config
(--model_config) has a [linear_model] section. The slopes come from the
regressions in this folder (fit_area_model.py):
    area = pnr_multiplier * (gate_area + inter_area) * tech_scale
    gate_area  = gate_slope  x Yosys transistor count
    inter_area = inter_slope x Sum(min(fanout, 16)^2)
    tech_scale = (target_tech_nm / synthesis_tech_nm)^2

It applies to subarray-level and higher-level components that have Yosys
netlist features. With sram_based_reg_file, sequential transistors use the
near-SA logic transistor area instead (linear+sram).

Author: Deyuan Guo
Date: 02/15/2026
"""


class LinearAreaModel:
    """Calibrated linear-regression area model parameters."""

    def __init__(self, config):
        self.synthesis_tech_nm = config.getint('linear_model', 'synthesis_tech_nm', fallback=14)
        self.gate_slope = config.getfloat('linear_model', 'gate_slope', fallback=0.0)
        self.inter_slope = config.getfloat('linear_model', 'inter_slope', fallback=0.0)
        self.pnr_multiplier = config.getfloat('linear_model', 'pnr_multiplier', fallback=1.0)

    def applies_to(self, comp):
        """True if the component is modeled by the linear model."""
        return (comp['type'] not in ('row_specific', 'column_specific')
                and 'fo2_capped' in comp)

    def uses_sram_regfile(self, comp):
        """True if the component's sequential logic is modeled as SRAM-like."""
        return bool(comp.get('sram_based_reg_file')
                    and comp.get('seq_transistors', 0) > 0)

    def component_area_um2(self, comp, num_features, target_tech_nm, tr):
        """Area of num_features instances of comp, in um^2.
        tr is the TransistorModel for the near-SA logic transistor area.
        Returns (area_um2, model_name)."""
        num_tr = comp['num_transistors']
        tech_scale = (target_tech_nm / self.synthesis_tech_nm) ** 2
        if self.uses_sram_regfile(comp):
            # Model sequential logic (flip-flops) at tier-1 density.
            # One flip-flop (12T) at tier-1 ≈ 12 × ~47 F² ≈ 564 F²/bit,
            # which aligns with CACTI 1Mb SRAM 2R1W area (~548 F²/bit).
            # Please see cacti/cacti_sram_analyzer.py for more details.
            seq_tr = comp['seq_transistors']
            comb_tr = num_tr - seq_tr
            assert comb_tr >= 0, (
                f"Component '{comp['name']}': seq_transistors ({seq_tr})"
                f" exceeds total transistors ({num_tr})")
            seq_area = seq_tr * tr.logic_tr_F2 * tr.F2_um2 * tr.sa_tr_area_factor
            gate_area = self.gate_slope * comb_tr * tech_scale
            inter_area = self.inter_slope * comp['fo2_capped'] * tech_scale
            comb_area = self.pnr_multiplier * (gate_area + inter_area)
            return num_features * (seq_area + comb_area), 'linear+sram'
        gate_area = self.gate_slope * num_tr * tech_scale
        inter_area = self.inter_slope * comp['fo2_capped'] * tech_scale
        return num_features * self.pnr_multiplier * (gate_area + inter_area), 'linear'

    def format_params(self):
        """One-line parameter summary for the report."""
        return (f"Linear: gate={self.gate_slope:.6f} inter={self.inter_slope:.6f} "
                f"pnr={self.pnr_multiplier:.1f}x synth={self.synthesis_tech_nm}nm")
