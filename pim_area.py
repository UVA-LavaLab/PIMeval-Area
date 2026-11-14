#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PIM Area Model - main entry point. Runs the area analysis for one setup.

Copyright (c) 2025-2026 University of Virginia
This file is licensed under the MIT License.
See the LICENSE file in the root of this repository for more details.

Usage:
    pim_area.py -dram_spec <dram.cfg|cacti.json> -pim_spec <pim.cfg> [-salp N|half|full]

Run 'pim_area.py -h' for all options. The model is implemented in
pimarea/pim_area_model.py.

Author: Deyuan Guo
Date: 11/14/2026
"""

from pimarea.pim_area_model import main

if __name__ == '__main__':
    main()
