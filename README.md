# DRAM PIM Area Model

![License](https://img.shields.io/badge/license-MIT-green.svg)

## Overview

This repository provides a lightweight yet effective DRAM Processing-in-Memory (PIM) area model for comparative PIM study:
- Enabling fair comparisons across different PIM architectures on a common DRAM baseline
- Helping identify mismatches and inconsistencies in prior published results

The methodology reduces PIM digital logic (specified in Verilog RTL) to transistor counts and netlist complexity features via Yosys synthesis. Each logic transistor costs `tr_ratio` times the 1T1C cell area, with separate ratios for near-SA (tier 1) and standard-cell (tier 2) logic. Area overhead is then calculated using DRAM dimensions from a generic DRAM config or from CACTI. The model supports configurable subarray-level parallelism (SALP) and optional calibration configs (tier scaling, per-tier tech nodes, SRAM register files, and an experimental route complexity term calibrated against Synopsys DC synthesis).

## Analysis Flow

```
  DRAM Specification                      PIM RTL Modules
  (CACTI configs)                         (Verilog)
        |                                      |
        v                                      v
     [CACTI]                                [Yosys]
        |                                      |
        v                                      v
  results/cacti/*.log                   results/yosys/*/*/yosys.log
        |                                      |
        v                                      v
  [cacti_result_analyzer.py]         [yosys_blif_analyzer.py]
        |                                      |
        v                                      v
  results/cacti/*.json                results/analysis/yosys_analysis.log
        |                                      |
        +----------------+   +-----------------+
                         |   |
                         v   v
              +---------------------------+
              |   pim_area.py              |
              |   + PIM arch config        |
              |   + Calib configs (opt.)   |
              |   + SALP parameter         |
              +---------------------------+
                         |
                         v
              results/analysis/pim_area_results.log
              results/analysis/pim_area_report.log
```

## Supported PIM Architectures

| Architecture | Type | Components | Reference |
|--------------|------|------------|-----------|
| SIMDRAM      | Analog | Row decoder + DCC rows (zero transistors; lower bound) | [ASPLOS'21](https://doi.org/10.1145/3445814.3446749) |
| ReDRAM       | Analog | VTC-SA | [ICCAD'19](https://doi.org/10.1109/ICCAD45719.2019.8942101) |
| FlexiDRAM    | Analog | VTC-SA | [ISLPED'22](https://doi.org/10.1145/3531437.3539721) |
| DRISA 1T1C   | Digital/Analog | NOR/Mixed/Adder LU + shifter + latch | [MICRO'17](https://doi.org/10.1145/3123939.3123977) |
| DRAM-AP      | Digital | 4-register bit-serial logic unit | [IISWC'24](https://doi.org/10.1109/IISWC63097.2024.00030) |
| Fulcrum      | Digital | Walkers, INT/FP ALU | [HPCA'20](https://doi.org/10.1109/HPCA47549.2020.00052) |
| BankLevel    | Digital | Walkers per bank column, 64-bit SIMD INT ALU (bank-level, tier 2) | [IISWC'24](https://doi.org/10.1109/IISWC63097.2024.00030) |
| AiM          | Digital | BF16 MAC pipeline, global buffer | [ISSCC'22](https://doi.org/10.1109/ISSCC42614.2022.9731711) |

## How to Use

### Prerequisites

- Python 3
- C++ compiler and libraries (for building CACTI and Yosys)

### Quick Start

Clone the repository with submodules:
```bash
git clone --recurse-submodules https://github.com/UVA-LavaLab/PIMarea.git
cd PIMarea
```

CACTI and Yosys are git submodules under `third_party/`. From the repository root:
```bash
make submodules   # Initialize and sync third_party/cacti and third_party/yosys
make tools        # Build CACTI and Yosys into build/ (incremental; JOBS=<n> to override)
make              # Run all: CACTI, Yosys, analysis, SRAM, and PIM area (builds missing tools)
make help         # Show all targets and parameters
```

Rerun `make submodules` and `make tools` after pulling a commit that updates a submodule; the flow uses CACTI options that older CACTI builds do not support.

### Individual Targets

```bash
make build-cacti            # Build CACTI only
make build-yosys            # Build Yosys only
make run-cacti              # Run CACTI on all configs/cacti/*.cfg
make run-yosys              # Synthesize all RTL modules in rtl/
make run-yosys-aim/aim_bf16_mul   # Synthesize one RTL module
make analyze                # Analyze CACTI and Yosys results
make analyze-sram           # Compare SRAM area across port configurations
make analyze-pim            # Run all predefined PIM area analyses
make clean                  # Remove generated results (results/)
make clean-tools            # Remove tool builds (build/)
```

### Single PIM Analysis

```bash
make analyze-pim-single DRAM=cacti_DDR4_8Gb_x16_3200 PIM=pim_Fulcrum_int SALP=16
make analyze-pim-single DRAM=dram_DDR4_8Gb_x16_3200 PIM=pim_Fulcrum_int SALP=16 TR_RATIO=20
make analyze-pim-single DRAM=dram_DDR4_8Gb_x16_3200 PIM=pim_Fulcrum_int SALP=16 TR_RATIO_T1=30 TR_RATIO_T2=60
```

### DRAM Specification

The DRAM baseline comes from one of two sources. `DRAM=<name>` uses `configs/dram/<name>.cfg` if it exists and otherwise the CACTI result `results/cacti/<name>.json`.

- **Generic DRAM physical model** (`configs/dram/dram_*.cfg`). The config gives the organization (banks, subarrays per bank, rows, columns, and optionally a capacity check) and the physical parameters (technology node, 1T1C cell area in F^2, the cell-to-subarray area ratio, and the core-to-die area ratio). Subarray, bank, and die areas follow from these values; CACTI is not needed. `MEM_CELL_FF` does not apply.
- **CACTI** (`configs/cacti/cacti_*.cfg`, run by `make run-cacti`). Areas and transistor sizes are extracted from the CACTI output.

For generic DRAM configs, `--rows N` and `--columns N` (`ROWS`, `COLUMNS` in make) override the subarray shape. `--keep subarrays` (default) keeps the subarrays per bank, so capacity changes; `--keep capacity` (`KEEP=capacity`) keeps the bank capacity and recomputes the subarray count, which must divide evenly. Subarray-level overhead does not depend on this choice; bank and die overhead, and SALP `half`/`full`, do. The overrides are rejected for CACTI specs, whose areas belong to CACTI's own organization.

```bash
make analyze-pim-single DRAM=dram_DDR4_8Gb_x16_3200 PIM=pim_DRISA_1T1C_nor SALP=1 TR_RATIO=20 ROWS=256 COLUMNS=2048
```

### Transistor Area Ratio (tr_ratio)

Each PIM component's logic area is `N_T x tr_ratio x A_1T1C`: `tr_ratio` is the area of one logic transistor in multiples of the 1T1C cell area. Components are tier 1 (near-SA logic; default for row and column components) or tier 2 (standard-cell logic; default for subarray and bank components); `tier = 1|2` in a PIM component section overrides the default. Bank-level (`higher_level`) components are one unit per bank, independent of SALP. An optional `category` (`register`, `shift`, `logic`, `in_sa_logic`, `row_activation`) labels each component's function; the report's "Added Transistors per Bitline" section sums subarray-level components by category, and shows each bank-level unit as one total averaged over the bank-column bitlines. RTL components show their Yosys sequential transistor count, for example `(dram_ap_4reg, seq 72T)`. See `configs/pim/pim_arch_baseline.cfg` for all component fields. Each tier's `tr_ratio` comes from the first available source:

1. `TR_RATIO` (both tiers), `TR_RATIO_T1`, `TR_RATIO_T2` (CLI: `--tr_ratio`, `--tr_ratio_t1`, `--tr_ratio_t2`)
2. `[tr_ratio]` with `tier1` and optional `tier2` in a calibration config
3. CACTI transistor sizes, for CACTI DRAM specs only (tier 1: min logic transistor; tier 2: min standard-cell transistor)
4. Default `30`

### Calibration Configs (optional)

`--calib FILE` (repeatable; `CALIB="<name> ..."` in make) loads optional configs from `configs/calibration/`. Each file switches on one feature, and a section may appear in only one loaded file. Every term is explicit in the component area:

```
A = count x A_1T1C x ( R[tier] x (N_T - N_sram + route_tr) + R[1] x N_sram )
R[tier]  = tr_ratio[tier] x scale[tier] x (tier_tech / dram_tech)^2
```

| Config | Section | Effect |
|--------|---------|--------|
| `calib_tier2_6x.cfg` | `[tr_ratio_scale] tier2 = 6.0` | Multiplies the tier-2 ratio from any source; with CACTI specs, 175x (the make default) |
| `calib_sram_AiM.cfg` | `[sram] rtl_modules = aim_global_buffer` | Sequential transistors of listed modules use the tier-1 area (`N_sram`). CACTI DRAM specs only: it approximates SRAM only with the CACTI-derived tier-1 transistor |
| `calib_tech_AiM.cfg` | `[tech_node] dram_tech_nm = 18`, `peripheral_tech_nm = 50` | Experimental: per-tier logic node relative to the memory-cell node; tier 1 uses `near_sa_tech_nm` |
| `calib_route_0p5GHz.cfg`, `calib_route_1GHz.cfg` | `[route_complexity] route_weight = 1.057 / 0.956` | Experimental: adds `route_weight x Sum min(fanout,16)^2` transistor-equivalents (`route_tr`) for components with Yosys results |

The route complexity term comes from the DC regression in `pimarea/calibration/` (interconnect slope / gate slope). It adds routing on top of `tr_ratio`, so with it `tr_ratio` is the transistor-only cost, and a smaller `tr_ratio` than usual applies: a median block gets about 2x. It is not used for paper results.

### Key Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `PIM_SALP` | Subarray-level parallelism (`half`, `full`, or integer N) | `half` |
| `TR_RATIO`, `TR_RATIO_T1`, `TR_RATIO_T2` | Logic transistor area / 1T1C cell area | CACTI-derived or `30` |
| `CALIB` | Optional calibration config names in `configs/calibration/` | `calib_tier2_6x` |
| `MEM_CELL_FF` | CACTI 1T1C memory cell area in F^2 (4 = CACTI default, 6 = commodity DRAM) | `6` |

Example with custom parameters:
```bash
make analyze-pim PIM_SALP=full
make analyze-pim-single DRAM=dram_DDR4_8Gb_x16_3200 PIM=pim_AiM SALP=1 CALIB="calib_sram_AiM calib_tech_AiM"
```

## Source Code Organization

```
Makefile                # Top-level: tool builds, targets, includes flow.mk
flow.mk                 # Analysis flow rules (CACTI runs, synthesis, area analysis)
Makefile.inc            # Configuration lists (RTL modules, PIM analyses)
third_party/
  cacti/                # CACTI submodule (DRAM area and timing)
  yosys/                # Yosys submodule (synthesis, includes ABC)
build/                  # CACTI and Yosys builds (generated)
configs/
  cacti/                # CACTI configuration files for DRAM and SRAM
  dram/                 # Generic DRAM physical model configs
  dramsim3/             # DRAMsim3 timing config
  calibration/          # Optional calibration configs (--calib)
  pim/                  # PIM architecture configuration files
rtl/                    # Verilog RTL modules for PIM components
  common/               #   Shared modules (add/mul int8/16/32, DFF, latch)
  aim/                  #   AiM-specific modules
  drisa/                #   DRISA-specific modules
  dram_ap/              #   DRAM-AP logic unit
  fulcrum/              #   Fulcrum-specific modules
pim_area.py             # Main entry: PIM area analysis for one setup
pimarea/                # Python source
  pim_area_model.py         # PIM area model (core)
  yosys_blif_analyzer.py    # Extract transistor counts and netlist features
  pim_report_generator.py   # Generate summary report table
  cacti/                    # Optional: CACTI-based DRAM parameter extraction
    cacti_result_analyzer.py  # Parse CACTI output to JSON
    cacti_sram_analyzer.py    # Compare SRAM area across port configs
  calibration/              # Optional: DC/ICC2 calibration data and scripts
    route_complexity_model.py # Experimental route complexity term ([route_complexity])
    dc_area/                  # DC synthesis area results (0.25-1.5 GHz sweeps)
    icc2_area/                # ICC2 place-and-route area results
    fit_area_model.py         # Linear regression fitting script
    fit_freq_scaling.py       # Frequency scaling analysis script
    plot_icc2_area.py         # ICC2 area visualization script
results/                # Generated outputs (git-ignored)
  cacti/                #   CACTI runs: logs, .cfg.out, parsed JSON and summaries
  yosys/                #   Yosys synthesis logs and BLIF files
  analysis/             #   Analysis results (Yosys features, SRAM, PIM area)
  calibration/          #   Calibration figures
```

## Contact

* Deyuan Guo - dg7vp AT virginia DOT edu
* Kevin Skadron - skadron AT virginia DOT edu
