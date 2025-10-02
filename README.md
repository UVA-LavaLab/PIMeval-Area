# DRAM PIM Area Model

![License](https://img.shields.io/badge/license-MIT-green.svg)

## PIMAreaModel

This repository contains a lightweight yet effective DRAM Processing-in-Memory (PIM) area model for comparative PIM study:
- Allowing fair comparisons across different PIM architectures on a common baseline
- Helping discover mismatches and inconsistencies in prior published results

The key idea is to normalize diverse PIM hardware components into the smallest units on a DRAM chip, such as logic gates, transistors, 1T1C cells, and FF.
Then this model calculates area overhead at subarray and chip level, based on consistent DRAM configuration, subarray-level parallelism (SALP), and technology node.

## How to use

```
./dram_pim_area_model.py -d <dram_config> -p <pim_config> -s <SALP>
```
Where `dram_config` provides DRAM configuration parameters such as dimensions.
`pim_config` provides the area cost modeling of PIM hardware components.
`SALP` is subarray-level parallelism, indicating how many PIM-enabled subarraies in a bank.

## Supported PIM Architectures

- ComputeDRAM
- SIMDRAM
- ReDRAM
- FlexiDRAM
- DRISA 1T1C-nor
- DRISA 1T1C-mixed
- DRISA 1T1C-adder
- DRAM-AP
- Fulcrum-INT
- Fulcrum-INT/FP

## Area model verification and accuracy

### [DRISA](https://doi.org/10.1145/3123939.3123977) 1T1C variants (256-row x 2048-column subarray)

```
./dram_pim_area_model.py -d config_dram/dram_config_DRISA_baseline.cfg
```
DRISA 1T1C baseline: 8Gb, reported chip area **60.44 mm^2**. This model gives **59.39 mm^2**.

```
./dram_pim_area_model.py -d config_dram/dram_config_DRISA_1T1C.cfg -p config_pim/pim_DRISA_1T1C_nor.cfg -s 16
```
DRISA 1T1C-nor: 4Gb, reported chip area **54.90 mm^2**. This model gives **53.85 mm^2**.

```
./dram_pim_area_model.py -d config_dram/dram_config_DRISA_1T1C.cfg -p config_pim/pim_DRISA_1T1C_mixed.cfg -s 16
```
DRISA 1T1C-mixed: 4Gb, reported chip area **65.22 mm^2**. This model gives **65.92 mm^2**.

```
./dram_pim_area_model.py -d config_dram/dram_config_DRISA_1T1C.cfg -p config_pim/pim_DRISA_1T1C_adder.cfg -s 16
```
DRISA 1T1C-adder: 4Gb, reported chip area **90.91 mm^2**. This model gives **90.33 mm^2**.

### [Fulcrum](https://doi.org/10.1109/HPCA47549.2020.00052) variants (512-row x 8192-column subarray)

```
./dram_pim_area_model.py -d config_dram/dram_config_Fulcrum.cfg 
```
Fulcrum baseline: 8Gb HBM layer, reported area **34.95 mm^2**. This model gives **35.04 mm^2**.

```
./dram_pim_area_model.py -d config_dram/dram_config_Fulcrum.cfg -p config_pim/pim_Fulcrum_INT.cfg -s 16
```
Fulcrum w/ integer ALPU: reported area **51.74 ~ 54 mm^2**. This model gives **52.25 mm^2**.

```
./dram_pim_area_model.py -d config_dram/dram_config_Fulcrum.cfg -p config_pim/pim_Fulcrum_INT_FP.cfg -s 16
```
Fulcrum w/ integer/FP ALPU: reported area **55.25 ~ 63.3 mm^2**. This model gives **58.77 mm^2**.

### [ReDRAM](https://doi.org/10.1109/ICCAD45719.2019.8942101) (1024-row x 256-column subarray)

```
./dram_pim_area_model.py -d config_dram/dram_config_ReDRAM.cfg -p config_pim/pim_ReDRAM.cfg -s 16
```
ReDRAM: Reported chip-level area overlead **1.14x**. This model gives **1.17x**. 

