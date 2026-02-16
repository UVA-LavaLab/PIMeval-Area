# DRAM PIM Area Model

![License](https://img.shields.io/badge/license-MIT-green.svg)

## Overview

This repository provides a lightweight yet effective DRAM Processing-in-Memory (PIM) area model for comparative PIM study:
- Enabling fair comparisons across different PIM architectures on a common DRAM baseline
- Helping identify mismatches and inconsistencies in prior published results

The methodology reduces PIM digital logic (specified in Verilog RTL) to transistor counts via Yosys synthesis and gate-level analysis. Area overhead is then calculated using the ratio between logic transistor area and 1T1C memory cell area, combined with DRAM dimensions from CACTI. The model supports configurable subarray-level parallelism (SALP) and technology-specific area scaling factors.

## Analysis Flow

```
  DRAM Specification                      PIM RTL Modules
  (CACTI configs)                         (Verilog)
        |                                      |
        v                                      v
     [CACTI]                                [Yosys]
        |                                      |
        v                                      v
  results_cacti/*.log                   results_yosys/*/yosys.log
        |                                      |
        v                                      v
  [analyze_cacti_results.py]         [analyze_yosys_stats.py]
        |                                      |
        v                                      v
  results_analysis/*.json             results_analysis/transistor_results.log
        |                                      |
        +----------------+   +-----------------+
                         |   |
                         v   v
              +---------------------------+
              |   analyze_pim_area.py     |
              |   + PIM arch config       |
              |   + SALP parameter        |
              +---------------------------+
                         |
                         v
              results_analysis/pim_area_results.log
```

## Supported PIM Architectures

| Architecture | Type | Components | Reference |
|--------------|------|------------|-----------|
| ReDRAM       | Analog | VTC-SA | [ICCAD'19](https://doi.org/10.1109/ICCAD45719.2019.8942101) |
| FlexiDRAM    | Analog | VTC-SA | [ASPLOS'23](https://doi.org/10.1145/3575693.3575748) |
| DRISA 1T1C   | Digital/Analog | NOR/Mixed/Adder LU + shifter | [MICRO'17](https://doi.org/10.1145/3123939.3123977) |
| Fulcrum      | Digital | Walkers, INT/FP ALU | [HPCA'20](https://doi.org/10.1109/HPCA47549.2020.00052) |

## How to Use

### Prerequisites

- Python 3
- C++ compiler and libraries (for building CACTI and Yosys)

### Quick Start

Clone the repository with submodules:
```bash
git clone --recurse-submodules https://github.com/UVA-LavaLab/PIMAreaModel.git
cd PIMAreaModel
```

Build CACTI:
```bash
cd cacti
make -j
cd ..
```

Build Yosys:
```bash
cd yosys
make -j
cd ..
```

Run the analysis:
```bash
cd src/
make              # Run all: CACTI, Yosys, and analysis
make help         # Show all available targets and parameters
```

### Individual Targets

```bash
make cacti        # Run CACTI on all configs
make yosys        # Run Yosys synthesis on all RTL modules
make analyze      # Run CACTI and Yosys analysis scripts
make analyze-pim  # Run all predefined PIM area analyses
make clean        # Remove all generated files
```

### Single PIM Analysis

```bash
make analyze-pim-single DRAM=cacti_DDR4_8Gb_x16_3200 PIM=pim_arch_baseline SALP=32
```

### Key Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `PIM_SALP` | Subarray-level parallelism (`half`, `full`, or integer N) | `half` |
| `PIM_SA_TR_AREA_FACTOR` | Area multiplier for row/column transistors | `1.0` |
| `PIM_STD_TR_AREA_FACTOR` | Area multiplier for standard cell transistors | `4.0` |

Example with custom parameters:
```bash
make analyze-pim PIM_SALP=full PIM_SA_TR_AREA_FACTOR=2.0
```

## Area Overhead Results

### DRISA 1T1C Variants (4Gb, 256-row x 8192-column subarray, SALP=128 half)

| Config | Subarray Overhead | Chip Overhead |
|--------|-------------------|---------------|
| DRISA 1T1C-nor | 25.48% | 10.17% |
| DRISA 1T1C-mixed | 76.44% | 30.52% |
| DRISA 1T1C-adder | 52.56% | 20.98% |

### Fulcrum Variants (8Gb HBM, 512-row x 8192-column subarray, SALP=16 half)

| Config | Subarray Overhead | Chip Overhead |
|--------|-------------------|---------------|
| Fulcrum INT | 90.23% | 34.01% |
| Fulcrum INT/FP | 157.83% | 59.50% |

### ReDRAM (1Gb, 1024-row x 1024-column subarray, SALP=2 half)

| Config | Subarray Overhead | Chip Overhead |
|--------|-------------------|---------------|
| ReDRAM | 8.01% | 3.43% |

### Cross-Architecture Comparison (DDR4 8Gb x16 3200, SALP=half)

Normalized comparison on a common 8Gb DDR4 baseline (1024-row x 16384-column subarray):

| PIM Architecture | Subarray Overhead | Chip Overhead |
|------------------|-------------------|---------------|
| Baseline (no PIM) | 0.00% | 0.00% |
| ReDRAM | 18.65% | 6.69% |
| FlexiDRAM | 9.95% | 3.57% |
| DRISA 1T1C-nor | 9.95% | 3.57% |
| DRISA 1T1C-mixed | 29.85% | 10.70% |
| DRISA 1T1C-adder | 20.52% | 7.36% |
| Fulcrum INT | 40.30% | 14.45% |
| Fulcrum INT/FP | 60.71% | 21.77% |

## Source Code Organization

```
src/
  Makefile              # Main build script
  Makefile.inc          # Configuration lists (RTL modules, PIM analyses)
  configs_cacti/        # CACTI configuration files
  configs_pim_arch/     # PIM architecture configuration files
  pim_rtl/              # Verilog RTL modules for PIM components
  scripts/              # Python analysis scripts
    analyze_cacti_results.py   # Parse CACTI output
    analyze_yosys_stats.py     # Count transistors from Yosys
    analyze_pim_area.py        # Calculate PIM area overhead
  results_cacti/        # Raw CACTI output logs
  results_yosys/        # Raw Yosys synthesis logs
  results_analysis/     # Analysis results (JSON, transistor counts, PIM area)
```

## Contact

* Deyuan Guo - dg7vp AT virginia DOT edu
* Kevin Skadron - skadron AT virginia DOT edu
