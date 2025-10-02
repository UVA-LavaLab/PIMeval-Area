#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
DRAM-PIM Area Model
Copyright (c) 2025 University of Virginia
This file is licensed under the MIT License.
See the LICENSE file in the root of this repository for more details.

Author: Deyuan Guo
Date: 08/02/2025
"""

import argparse
import configparser
import sys
import os
from pathlib import Path

class DramPimAreaModel:
    """
    DRAM-PIM Area Model.
    """

    class DramConfig:
        """ DRAM configuration parameters """
        def __init__(self):
            self.num_ranks = 0
            self.num_banks_per_rank = 0
            self.num_subarrays_per_bank = 0
            self.num_rows_per_subarray = 0
            self.num_columns_per_subarray = 0
            self.tech_scaling_factor = 1.0

        def get_bits_per_subarray(self):
            return self.num_rows_per_subarray * self.num_columns_per_subarray

        def get_bits_per_bank(self):
            return self.get_bits_per_subarray() * self.num_subarrays_per_bank

        def get_bits_per_rank(self):
            return self.get_bits_per_bank() * self.num_banks_per_rank
        
        def get_bits_all(self):
            return self.get_bits_per_rank() * self.num_ranks

        def print(self):
            print(f"DRAM Dimensions:")
            print(f"  Number of Ranks:                {self.num_ranks:>15d}")
            print(f"  Number of Banks per Rank:       {self.num_banks_per_rank:>15d}")
            print(f"  Number of Subarrays per Bank:   {self.num_subarrays_per_bank:>15d}")
            print(f"  Number of Rows per Subarray:    {self.num_rows_per_subarray:>15d}")
            print(f"  Number of Columns per Subarray: {self.num_columns_per_subarray:>15d}")
            print(f"DRAM Technology:")
            print(f"  Tech Scaling Factor:            {self.tech_scaling_factor:>15.3f}")
            print(f"DRAM Capacity:")
            print(f"  Capacity in Total:              {self.get_bits_all():>15d} bits")
            print(f"  Capacity of Rank:               {self.get_bits_per_rank():>15d} bits")
            print(f"  Capacity of Bank:               {self.get_bits_per_bank():>15d} bits")
            print(f"  Capacity of Subarray:           {self.get_bits_per_subarray():>15d} bits")


    class AreaModelConfig:
        """ Area model configuration parameters """
        def __init__(self):
            self.model_name = ''
            self.tech_node_in_nm = 0
            self.memory_cell_in_FF = 0
            self.ratio_tr_to_6ff_cell = 0.0
            self.ratio_logic_gate_to_tr = 0.0
            self.ratio_seq_gate_factor = 0.0
            self.ratio_mem_cell_to_subarray = 0.0
            self.ratio_subarray_to_chip = 0.0
            self.tech_scaling_factor = 1.0
        
        def get_FF_area_in_mm2(self):
            # nm^2 to mm^2
            return self.tech_node_in_nm * self.tech_node_in_nm * 1e-12 * self.tech_scaling_factor

        def get_area_transistor_in_FF(self):
            return self.ratio_tr_to_6ff_cell * 6.0

        def get_area_transistor_in_mm2(self):
            return self.get_area_transistor_in_FF() * self.get_FF_area_in_mm2()

        def get_area_logic_gate_in_FF(self):
            return self.ratio_logic_gate_to_tr * self.get_area_transistor_in_FF()

        def get_area_logic_gate_in_mm2(self):
            return self.get_area_logic_gate_in_FF() * self.get_FF_area_in_mm2()

        def get_area_seq_gate_in_FF(self):
            return self.get_area_logic_gate_in_FF() * self.ratio_seq_gate_factor

        def get_area_seq_gate_in_mm2(self):
            return self.get_area_seq_gate_in_FF() * self.get_FF_area_in_mm2()

        def get_area_efficiency(self):
            return self.ratio_mem_cell_to_subarray * self.ratio_subarray_to_chip

        def print(self):
            print(f"DRAM-PIM Area Model Parameters:")
            print(f"  Model Name:                     {self.model_name:>15}")
            print(f"  Technology Node:                {self.tech_node_in_nm:>15} nm")
            print(f"  1T1C Memory Cell Area:          {self.memory_cell_in_FF:>15} F^2")
            print(f"  Transistor Area Ratio (6F^2):   {self.ratio_tr_to_6ff_cell:>15.3f}")
            print(f"  Transistor Area:                {self.get_area_transistor_in_FF():>15.3f} F^2")
            print(f"  Logic Gate Area Ratio (Tr):     {self.ratio_logic_gate_to_tr:>15.3f}")
            print(f"  Logic Gate Area:                {self.get_area_logic_gate_in_FF():>15.3f} F^2")
            print(f"  Sequential Gate Factor:         {self.ratio_seq_gate_factor:>15.3f}")
            print(f"  Sequential Gate Area:           {self.get_area_seq_gate_in_FF():>15.3f} F^2")
            print(f"  Memory Cell to Subarray Ratio:  {self.ratio_mem_cell_to_subarray:>15.3f}")
            print(f"  Subarray to Chip Ratio:         {self.ratio_subarray_to_chip:>15.3f}")
            print(f"  Default Area Efficiency:        {self.get_area_efficiency() * 100:>15.3f} %")


    class PimComponent:
        """ PIM component parameters from config file """
        def __init__(self, name, type):
            self.name = name
            self.type = type
            self.params = {}

        def __str__(self):
            return f"PIM Component: {self.name}, Type: {self.type}, Params: {self.params}"


    class PimConfig:
        """ PIM architecture configuration parameters """
        def __init__(self):
            self.name = ''
            self.memory_cell_in_FF = -1
            self.components = []

        def print(self):
            print(f"PIM Architecture: {self.name}")
            print(f"  Memory Cell Area: {self.memory_cell_in_FF} F^2")
            print(f"  Number of Components: {len(self.components)}")
            for component in self.components:
                print(f"    {component}")


    def __init__(self):
        """ Init """
        # from command line
        self.dram_cfg = ''
        self.model_cfg = ''
        self.pim_cfg = ''
        self.salp = 0
        # from DRAM config
        self.dram_config = self.DramConfig()
        # from area model config
        self.model_config = self.AreaModelConfig()
        # from PIM architecture config
        self.pim_config = self.PimConfig()


    def analyze_pim_components(self):
        """ Analyze PIM components in the DRAM model """
        num_pim_subarrays_per_bank = self.salp  # subarray-level parallelism

        # Analyze DRAM baseline area
        area_cell = self.pim_config.memory_cell_in_FF * self.model_config.get_FF_area_in_mm2()
        area_of_subarray = area_cell * self.dram_config.get_bits_per_subarray() / self.model_config.ratio_mem_cell_to_subarray
        area_of_bank = area_of_subarray * self.dram_config.num_subarrays_per_bank
        area_of_rank = area_of_bank * self.dram_config.num_banks_per_rank / self.model_config.ratio_subarray_to_chip

        print(f"DRAM Baseline Area:")
        print(f"  Area of Mem Cell:               {area_cell:>15.12f} mm^2")
        print(f"  Area of Subarray:               {area_of_subarray:>15.12f} mm^2")
        print(f"  Area of Bank:                   {area_of_bank:>15.12f} mm^2")
        print(f"  Area of Rank:                   {area_of_rank:>15.12f} mm^2")

        # Analyze the area of PIM components
        print(f"PIM Subarray Area Analysis:")
        subarray_area_increase = 0.0
        for component in self.pim_config.components:
            if component.type == 'dual_contact_cell':
                # Each DCC row replaces two 1T1C rows, and double the width of entire mat
                if component.params.get('dcc_doubles_mem_cell_area', False):
                    area_increase = area_cell * self.dram_config.get_bits_per_subarray()
                    print(f"  {component.name + ' -- ' + component.type:<39} {area_increase / area_of_subarray * 100:>7.3f} %")
                    subarray_area_increase += area_increase
                else:
                    area_increase = 0.0
                    print(f"  {component.name + ' -- ' + component.type:<39} {area_increase / area_of_subarray * 100:>7.3f} %")
                    pass
            elif component.type == 'row_specific':
                # Row components
                num_features = component.params.get('num_features_in_subarray', 0)
                if num_features == -1:
                    num_features = self.dram_config.num_rows_per_subarray / component.params.get('num_rows_per_feature', 1.0)
                num_transistors = component.params.get('num_transistors', 0)
                num_gates = component.params.get('num_gates', 0)
                num_seq_gates = component.params.get('num_seq_gates', 0)
                area_increase = num_features * (
                    num_transistors * self.model_config.get_area_transistor_in_mm2() +
                    num_gates * self.model_config.get_area_logic_gate_in_mm2() +
                    num_seq_gates * self.model_config.get_area_seq_gate_in_mm2()
                )
                print(f"  {component.name + ' -- ' + component.type:<39} {area_increase / area_of_subarray * 100:>7.3f} %")
                subarray_area_increase += area_increase
            elif component.type == 'column_specific':
                # Column components
                num_features = component.params.get('num_features_in_subarray', 0)
                if num_features == -1:
                    num_features = self.dram_config.num_columns_per_subarray / component.params.get('num_columns_per_feature', 1.0)
                num_transistors = component.params.get('num_transistors_per_feature', 0)
                num_gates = component.params.get('num_gates_per_feature', 0)
                num_seq_gates = component.params.get('num_sequential_gates_per_feature', 0)
                area_increase = num_features * (
                    num_transistors * self.model_config.get_area_transistor_in_mm2() +
                    num_gates * self.model_config.get_area_logic_gate_in_mm2() +
                    num_seq_gates * self.model_config.get_area_seq_gate_in_mm2()
                )
                print(f"  {component.name + ' -- ' + component.type:<39} {area_increase / area_of_subarray * 100:>7.3f} %")
                subarray_area_increase += area_increase
            elif component.type == 'subarray_specific':
                # Subarray components
                num_features = component.params.get('num_features_per_subarray', 0)
                if num_features < 0:
                    raise ValueError("num_features_per_subarray must be non-negative for subarray_specific components")
                num_transistors = component.params.get('num_transistors_per_feature', 0)
                num_gates = component.params.get('num_gates_per_feature', 0)
                num_seq_gates = component.params.get('num_sequential_gates_per_feature', 0)
                area_increase = num_features * (
                    num_transistors * self.model_config.get_area_transistor_in_mm2() +
                    num_gates * self.model_config.get_area_logic_gate_in_mm2() +
                    num_seq_gates * self.model_config.get_area_seq_gate_in_mm2()
                )
                print(f"  {component.name + ' -- ' + component.type:<39} {area_increase / area_of_subarray * 100:>7.3f} %")
                subarray_area_increase += area_increase
            elif component.type == 'higher_level':
                # Higher-level components (bank/rank level)
                num_features_per_bank = component.params.get('num_features_per_bank', 0)
                num_features_per_rank = component.params.get('num_features_per_rank', 0)
                if num_features_per_bank > 0 and num_features_per_rank > 0:
                    raise ValueError("Only one of num_features_per_bank or num_features_per_rank can be non-zero for higher_level components")
                if num_features_per_bank < 0 or num_features_per_rank < 0:
                    raise ValueError("num_features_per_bank and num_features_per_rank must be non-negative for higher_level components")
                num_transistors = component.params.get('num_transistors_per_feature', 0)
                num_gates = component.params.get('num_gates_per_feature', 0)
                num_seq_gates = component.params.get('num_sequential_gates_per_feature', 0)
                feature_area = (
                    num_transistors * self.model_config.get_area_transistor_in_mm2() +
                    num_gates * self.model_config.get_area_logic_gate_in_mm2() +
                    num_seq_gates * self.model_config.get_area_seq_gate_in_mm2()
                )
                # Distribute the area increase to subarrays
                if num_features_per_bank > 0:
                    area_increase = feature_area * num_features / self.dram_config.num_pim_subarrays_per_bank
                elif num_features_per_rank > 0:
                    area_increase = feature_area * num_features / (self.dram_config.num_pim_subarrays_per_bank * self.dram_config.num_banks_per_rank)
                else:
                    area_increase = 0.0
                print(f"  {component.name + ' -- ' + component.type:<39} {area_increase / area_of_subarray * 100:>7.3f} %")
                subarray_area_increase += area_increase
            else:
                print(f"  {component.name + ' -- ' + component.type:<39} UNKNOWN")


        # Calculate the area of PIM components
        area_of_pim_subarray = area_of_subarray + subarray_area_increase
        area_of_pim_bank = area_of_bank + subarray_area_increase * num_pim_subarrays_per_bank
        area_of_pim_rank = area_of_rank + subarray_area_increase * num_pim_subarrays_per_bank * self.dram_config.num_banks_per_rank

        print(f"PIM Area Summary:")
        print(f"  Num PIM Subarrays per Bank:     {num_pim_subarrays_per_bank:>15d}")
        print(f"  Area of Subarray:               {area_of_pim_subarray:>15.12f} mm^2")
        print(f"  Area of Bank:                   {area_of_pim_bank:>15.12f} mm^2")
        print(f"  Area of Rank:                   {area_of_pim_rank:>15.12f} mm^2")
        print(f"  Area Increase Ratio (Subarray): {area_of_pim_subarray / area_of_subarray:>15.3f} x")
        print(f"  Area Increase Ratio (Chip):     {area_of_pim_rank / area_of_rank:>15.3f} x")


    def read_pim_config(self):
        """ Read PIM architecture configuration from file """
        config = configparser.ConfigParser()
        config.read(self.pim_cfg)
        self.pim_config.memory_cell_in_FF = self.model_config.memory_cell_in_FF  # default

        for section in config.sections():
            if section.startswith('component:'):
                name = section.split(':', 1)[1]
                type = config.get(section, 'type')
                if type == 'memory_cell':
                    try:
                        mem_cell_in_FF = config.getint(section, 'memory_cell_in_FF')
                        if mem_cell_in_FF > 0:
                            self.pim_config.memory_cell_in_FF = mem_cell_in_FF
                    except (configparser.NoOptionError, ValueError):
                        pass
                elif type == 'dual_contact_cell':
                    component = self.PimComponent(name, type)
                    component.params['num_dcc_rows'] = config.getint(
                            section, 'num_dcc_rows', fallback=0)
                    component.params['dcc_doubles_mem_cell_area'] = config.getboolean(
                            section, 'dcc_doubles_mem_cell_area', fallback=False)
                    self.pim_config.components.append(component)
                elif type == 'row_specific':
                    component = self.PimComponent(name, type)
                    component.params['total_features_in_subarray'] = config.getint(
                            section, 'total_features_in_subarray', fallback=0)
                    component.params['num_rows_per_feature'] = config.getfloat(
                            section, 'num_rows_per_feature', fallback=0.0)
                    component.params['num_transistors'] = config.getint(
                            section, 'num_transistors', fallback=0)
                    component.params['num_gates'] = config.getint(
                            section, 'num_gates', fallback=0)
                    component.params['num_seq_gates'] = config.getint(
                            section, 'num_seq_gates', fallback=0)
                    self.pim_config.components.append(component)
                elif type == 'column_specific':
                    component = self.PimComponent(name, type)
                    component.params['num_features_in_subarray'] = config.getint(
                            section, 'num_features_in_subarray', fallback=0)
                    component.params['num_columns_per_feature'] = config.getfloat(
                            section, 'num_columns_per_feature', fallback=0.0)
                    component.params['num_transistors_per_feature'] = config.getint(
                            section, 'num_transistors_per_feature', fallback=0)
                    component.params['num_gates_per_feature'] = config.getint(
                            section, 'num_gates_per_feature', fallback=0)
                    component.params['num_sequential_gates_per_feature'] = config.getint(
                            section, 'num_sequential_gates_per_feature', fallback=0)
                    self.pim_config.components.append(component)
                elif type == 'subarray_specific':
                    component = self.PimComponent(name, type)
                    component.params['num_features_per_subarray'] = config.getint(
                            section, 'num_features_per_subarray', fallback=0)
                    component.params['num_transistors_per_feature'] = config.getint(
                            section, 'num_transistors_per_feature', fallback=0)
                    component.params['num_gates_per_feature'] = config.getint(
                            section, 'num_gates_per_feature', fallback=0)
                    component.params['num_sequential_gates_per_feature'] = config.getint(
                            section, 'num_sequential_gates_per_feature', fallback=0)
                    self.pim_config.components.append(component)
                elif type == 'higher_level':
                    component = self.PimComponent(name, type)
                    component.params['num_features_per_bank'] = config.getint(
                            section, 'num_features_per_bank', fallback=0)
                    component.params['num_features_per_rank'] = config.getint(
                            section, 'num_features_per_rank', fallback=0)
                    component.params['num_transistors_per_feature'] = config.getint(
                            section, 'num_transistors_per_feature', fallback=0)
                    component.params['num_gates_per_feature'] = config.getint(
                            section, 'num_gates_per_feature', fallback=0)
                    component.params['num_sequential_gates_per_feature'] = config.getint(
                            section, 'num_sequential_gates_per_feature', fallback=0)
                    self.pim_config.components.append(component)
                else:
                    print(f"Warning: Unknown PIM component type: {type}")
            elif section == 'PIM':
                self.pim_config.name = config.get(section, 'name', fallback='Unknown')
            else:
                print(f"Warning: Unknown section in PIM config: {section}")

        self.pim_config.print()

    def read_model_config(self):
        """ Read area model configuration from file """
        config = configparser.ConfigParser()
        config.read(self.model_cfg)

        self.model_config.model_name = config.get('MODEL', 'name')
        self.model_config.tech_node_in_nm = config.getint('MODEL', 'tech_node_in_nm')
        self.model_config.memory_cell_in_FF = config.getint('MODEL', 'memory_cell_in_FF')

        self.model_config.ratio_tr_to_6ff_cell = config.getfloat('MODEL', 'ratio_tr_to_6ff_cell')
        self.model_config.ratio_logic_gate_to_tr = config.getfloat('MODEL', 'ratio_logic_gate_to_tr')
        self.model_config.ratio_seq_gate_factor = config.getfloat('MODEL', 'ratio_seq_gate_factor')
        self.model_config.ratio_mem_cell_to_subarray = config.getfloat('MODEL', 'ratio_mem_cell_to_subarray')
        self.model_config.ratio_subarray_to_chip = config.getfloat('MODEL', 'ratio_subarray_to_chip')
        self.model_config.tech_scaling_factor = self.dram_config.tech_scaling_factor

        self.model_config.print()


    def read_dram_config(self):
        """ Read DRAM configuration from file """
        config = configparser.ConfigParser()
        config.read(self.dram_cfg)

        self.dram_config.num_ranks = config.getint('DRAM', 'num_ranks')
        self.dram_config.num_banks_per_rank = config.getint('DRAM', 'num_banks_per_rank')
        self.dram_config.num_subarrays_per_bank = config.getint('DRAM', 'num_subarrays_per_bank')
        self.dram_config.num_rows_per_subarray = config.getint('DRAM', 'num_rows_per_subarray')
        self.dram_config.num_columns_per_subarray = config.getint('DRAM', 'num_columns_per_subarray')
        self.dram_config.tech_scaling_factor = config.getfloat('DRAM', 'tech_scaling_factor', fallback=1.0)

        self.dram_config.print()

        if self.salp < 1 or self.salp > self.dram_config.num_subarrays_per_bank:
            raise ValueError(f"Subarray-level parallelism (SALP) must be between 1 and {self.dram_config.num_subarrays_per_bank}")
        if self.salp > self.dram_config.num_subarrays_per_bank // 2:
            print(f"Warning: High subarray-level parallelism (SALP={self.salp}) may not be feasible with current DRAM architecture")


    def parse_args(self, args):
        """ Parse command line arguments """
        parser = argparse.ArgumentParser(description="DRAM-PIM Area Model")
        parser.add_argument('-d', '--dram-cfg', type=str, default='config_dram/dram_config_baseline.cfg',
                            help='DRAM config file (default: config_dram/dram_config_baseline.cfg)')
        parser.add_argument('-m', '--model-cfg', type=str, default='config_model/dram_pim_area_model_reds.cfg',
                            help='Area model config file (default: config_model/dram_pim_area_model_reds.cfg)')
        parser.add_argument('-p', '--pim-cfg', type=str, default='config_pim/pim_arch_baseline.cfg',
                            help='PIM architecture config file (default: config_pim/pim_arch_baseline.cfg)')
        parser.add_argument('-s', '--salp', type=int, default=1,
                            help='Subarray-level parallelism (number of PIM subarrays per bank)')
        args = parser.parse_args(args)

        dram_cfg_path = args.dram_cfg
        if not os.path.isfile(dram_cfg_path):
            script_path = Path(__file__).resolve()
            script_dir = script_path.parent
            dram_cfg_path = script_dir / args.dram_cfg
            if not os.path.isfile(dram_cfg_path):
                raise FileNotFoundError(f"DRAM config file not found: {args.dram_cfg}")
        self.dram_cfg = dram_cfg_path
        model_cfg_path = args.model_cfg
        if not os.path.isfile(model_cfg_path):
            script_path = Path(__file__).resolve()
            script_dir = script_path.parent
            model_cfg_path = script_dir / args.model_cfg
            if not os.path.isfile(model_cfg_path):
                raise FileNotFoundError(f"Model config file not found: {args.model_cfg}")
        self.model_cfg = model_cfg_path
        pim_cfg_path = args.pim_cfg
        if not os.path.isfile(pim_cfg_path):
            script_path = Path(__file__).resolve()
            script_dir = script_path.parent
            pim_cfg_path = script_dir / args.pim_cfg
            if not os.path.isfile(pim_cfg_path):
                raise FileNotFoundError(f"PIM config file not found: {args.pim_cfg}")
        self.pim_cfg = pim_cfg_path
        self.salp = args.salp

        print(f"Command Line Arguments:")
        print(f"  DRAM configuration file:        {self.dram_cfg}")
        print(f"  Model configuration file:       {self.model_cfg}")
        print(f"  PIM configuration file:         {self.pim_cfg}")
        print(f"  Subarray-level parallelism:     {self.salp:>15d}")


    def run(self, args):
        """ Run the DRAM-PIM area model analysis """
        print("=====================")
        print(" DRAM-PIM Area Model")
        print("=====================")
        self.parse_args(args)
        self.read_dram_config()
        self.read_model_config()
        self.read_pim_config()
        self.analyze_pim_components()


if __name__ == "__main__":
    model = DramPimAreaModel()
    model.run(sys.argv[1:])
