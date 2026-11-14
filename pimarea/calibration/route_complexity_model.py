#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Route complexity model - extra routing area from Yosys netlist fanout.

Copyright (c) 2025-2026 University of Virginia
This file is licensed under the MIT License.
See the LICENSE file in the root of this repository for more details.

Optional, experimental feature, used by pim_area_model.py when a calibration
config (--calib) has a [route_complexity] section. Not used for paper results.

Each component with Yosys results gets extra transistor-equivalents on top
of its transistor count N_T:
    route_tr = route_weight x Sum(min(fanout, 16)^2)
so its effective tr_ratio is tr_ratio x (1 + route_weight x fo2_per_tr),
where fo2_per_tr = Sum(min(fanout, 16)^2) / N_T.

route_weight is inter_slope / gate_slope of the DC regression in this folder
(fit_area_model.py). With this model on, tr_ratio is the transistor-only
cost without routing, so it should be set lower than usual.

Author: Deyuan Guo
Date: 02/15/2026
"""


class RouteComplexityModel:
    """Additive routing overhead in transistor-equivalents."""

    def __init__(self, config, config_path):
        self.config_path = config_path
        self.route_weight = config.getfloat('route_complexity', 'route_weight')
        if self.route_weight <= 0:
            raise ValueError(f"{config_path}: [route_complexity] route_weight must be positive")

    @staticmethod
    def applies_to(comp):
        """True if the component has Yosys fanout features."""
        return 'fo2_capped' in comp and comp['num_transistors'] > 0

    def route_transistors(self, comp):
        """Extra transistor-equivalents for routing, per instance."""
        return self.route_weight * comp['fo2_capped']

    def fo2_per_tr(self, comp):
        """Capped fanout-squared sum per transistor."""
        return comp['fo2_capped'] / comp['num_transistors']

    def format_params(self):
        """One-line parameter summary for the report."""
        return (f"Route complexity on (route_weight = {self.route_weight:g}):"
                f" tr_ratio is transistor-only")
