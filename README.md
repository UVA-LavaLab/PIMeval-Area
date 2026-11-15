# DRAM PIM Area Model

![License](https://img.shields.io/badge/license-MIT-green.svg)

## Overview

This repository provides a lightweight yet effective DRAM Processing-in-Memory (PIM) area model for comparative PIM study:
- Enabling fair comparisons across different PIM architectures on a common DRAM baseline
- Helping identify mismatches and inconsistencies in prior published results

The methodology reduces PIM digital logic (specified in Verilog RTL) to transistor counts and netlist complexity features via Yosys synthesis. Each logic transistor costs `tr_ratio` times the 1T1C cell area, with separate ratios for near-SA (tier 1) and standard-cell (tier 2) logic. Area overhead is then calculated using DRAM dimensions from a generic DRAM config or from CACTI. SRAM macros are given by bit count and port type, at a fixed number of equivalent transistors per bit. The model supports configurable subarray-level parallelism (SALP) and optional calibration configs (tier scaling, per-tier tech nodes, SRAM equivalent transistors, and an experimental route complexity term calibrated against Synopsys DC synthesis).

## Analysis Flow

```
  DRAM Specification                      PIM RTL Modules
  configs/dram/*.cfg                      (Verilog)
  (optional: CACTI JSON)                       |
        |                                      v
        |                                   [Yosys]
        |                                      |
        |                                      v
        |                               results/yosys/*/*/yosys.log
        |                                      |
        |                                      v
        |                            [yosys_blif_analyzer.py]
        |                                      |
        |                                      v
        |                         results/analysis/yosys_analysis.log
        |                                      |
        +----------------+   +-----------------+
                         |   |
                         v   v
              +---------------------------+
              |   pim_area.py              |
              |   + PIM arch config        |
              |   + tr_ratio, SALP         |
              |   + Calib configs (opt.)   |
              +---------------------------+
                         |
                         v
              report (text) + --json (all inputs and results)
                         |
                         v
              tests/<name>/run.sh (batch runs and studies)
              tests/<name>/outputs/runs.csv, components.csv
```

The default flow needs only Yosys. CACTI is an optional feature (`make cacti`): it runs CACTI, converts its results to JSON (`results/cacti/*.json`), and runs the CACTI reference test.

## Supported PIM Architectures

| Architecture | Type | Components | Reference |
|--------------|------|------------|-----------|
| SIMDRAM      | Analog | Row decoder + DCC rows (zero transistors; lower bound) | [ASPLOS'21](https://doi.org/10.1145/3445814.3446749) |
| ReDRAM       | Analog | VTC-SA | [ICCAD'19](https://doi.org/10.1109/ICCAD45719.2019.8942101) |
| FlexiDRAM    | Analog | VTC-SA | [ISLPED'22](https://doi.org/10.1145/3531437.3539721) |
| DRISA 1T1C   | Digital/Analog | NOR/Mixed/Adder LU + shifter + latch | [MICRO'17](https://doi.org/10.1145/3123939.3123977) |
| DRAM-AP      | Digital | 4-register bit-serial logic unit | [IISWC'24](https://doi.org/10.1109/IISWC63097.2024.00030) |
| Fulcrum      | Digital | Walkers, INT/FP ALU | [HPCA'20](https://doi.org/10.1109/HPCA47549.2020.00052) |
| BankLevel    | Digital | Three 1RW SRAM operand buffers of one row each, 64-bit SIMD INT ALU (bank-level, tier 2) | [IISWC'24](https://doi.org/10.1109/IISWC63097.2024.00030) |
| AiM          | Digital | BF16 MAC pipeline, 64 B 1RW SRAM global buffer | [ISSCC'22](https://doi.org/10.1109/ISSCC42614.2022.9731711) |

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
make              # Run Yosys, its analysis, and all tests and studies (no CACTI)
make help         # Show all targets and parameters
```

Rerun `make submodules` and `make tools` after pulling a commit that updates a submodule; the CACTI flow uses CACTI options that older CACTI builds do not support.

### Individual Targets

```bash
make build-yosys            # Build Yosys only
make run-yosys              # Synthesize all RTL modules in rtl/
make run-yosys-aim/aim_bf16_mul   # Synthesize one RTL module
make analyze-yosys          # Transistor counts and netlist features from Yosys
make test                   # Run the tests and studies in tests/, except cacti_reference
make test-paper_setups      # Run one test or study (make test-<name>)
make clean                  # Remove generated results (results/, tests/*/outputs/)
make clean-tools            # Remove tool builds (build/)
```

Optional CACTI flow:

```bash
make cacti                  # Run CACTI, analyze DRAM and SRAM results, run test-cacti_reference
make build-cacti            # Build CACTI only
make run-cacti              # Run CACTI on all configs/cacti/*.cfg
make analyze-cacti          # Convert CACTI logs to JSON
make analyze-sram           # Compare SRAM area across port configurations
```

### Single PIM Analysis

```bash
make analyze-pim-single DRAM=dram_DDR4_4Gb_x8 PIM=pim_Fulcrum_int SALP=16
make analyze-pim-single DRAM=dram_DDR4_4Gb_x8 PIM=pim_Fulcrum_int SALP=16 TR_RATIO=20
make analyze-pim-single DRAM=dram_DDR4_4Gb_x8 PIM=pim_Fulcrum_int SALP=16 TR_RATIO_T1=30 TR_RATIO_T2=60
make analyze-pim-single DRAM=cacti_DDR4_8Gb_x16_3200 PIM=pim_Fulcrum_int SALP=16   # CACTI spec (runs CACTI)
```

The report goes to `results/analysis/pim_area_single.log` and all inputs and results, as JSON, to `results/analysis/pim_area_single.json` (`pim_area.py --json FILE`).

### DRAM Specification

`DRAM=<name>` uses the generic config `configs/dram/<name>.cfg` if it exists, and otherwise the CACTI result `results/cacti/<name>.json`.

- **Generic DRAM physical model** (`configs/dram/dram_*.cfg`, the default). The config gives the organization (banks, subarrays per bank, rows, bitlines, and optionally a capacity check) and the physical parameters (technology node, 1T1C cell area in F^2, the cell-to-subarray area ratio, and the core-to-die area ratio). Subarray, bank, and die areas follow from these values; CACTI is not needed. `MEM_CELL_FF` does not apply.
- **CACTI** (optional; `configs/cacti/cacti_*.cfg`, run by `make cacti`). Areas and transistor sizes are extracted from the CACTI output.

A bitline is one single-bit column of a subarray; "column" is reserved for the multi-bit DRAM column (the access granularity), so configs, options, and reports count bitlines.

Generic DRAM configs (banks x subarrays per bank x rows x bitlines):

| Config | Organization | Used for |
|--------|--------------|----------|
| `dram_DDR4_4Gb_x8.cfg` | 16 x 32 x 1024 x 8192 (4 Gb) | Unified baseline and SALP sweep; SIMDRAM, DRAM-AP, BankLevel, and AiM setups (PIMeval per-chip organization; AiM 4 Gb) |
| `dram_DDR4_8Gb_x16.cfg` | 8 x 64 x 1024 x 16384 (8 Gb) | DDR4 8Gb x16 part |
| `dram_ReDRAM_1Gb.cfg` | 256 x 16 x 1024 x 256 (1 Gb) | ReDRAM setup |
| `dram_DRISA_4Gb.cfg` | 512 x 16 x 256 x 2048 (4 Gb) | DRISA setup |
| `dram_Fulcrum_8Gb.cfg` | 64 x 32 x 512 x 8192 (8 Gb) | Fulcrum setup (one HBM layer) |

Bank count never changes an overhead percentage, and at SALP `half` or `full` neither does the subarray count; at a fixed SALP and for bank-level designs, bank and die overhead scale with 1 / subarrays per bank.

For what-if analysis on top of a DRAM config, `--rows N` and `--bitlines N` (`ROWS`, `BITLINES` in make) override the subarray shape. `--keep subarrays` (default) keeps the subarrays per bank, so capacity changes; `--keep capacity` (`KEEP=capacity`) keeps the bank capacity and recomputes the subarray count, which must divide evenly. Subarray-level overhead does not depend on this choice; bank and die overhead at a fixed SALP do. The overrides are rejected for CACTI specs, whose areas belong to CACTI's own organization.

```bash
make analyze-pim-single DRAM=dram_DRISA_4Gb PIM=pim_DRISA_1T1C_nor SALP=full TR_RATIO=20 ROWS=1024
```

### Tests

Each test is a folder `tests/<name>/` with a `run.sh` (`pim_area.py` runs, using the helpers in `tests/common.sh`) and an `outputs/` folder (git-ignored). The batch runs and what-if studies are tests too; `make test` runs all of them except `cacti_reference` (`make cacti`). Per test, `outputs/` has:

- `<run>.log`: the report of one run; `<run>.json`: all its inputs and results
- `results.log`, `summary.txt`, `report.txt`: all reports, every Area Summary, and one table per group
- `runs.csv`: one row per run (from `pimarea/pim_results_collector.py`)
- `components.csv`: one row per run and PIM component

| Test | Content | Runs |
|------|---------|------|
| `paper_setups` | Each design on its own paper's DRAM config and SALP (FlexiDRAM has none), tr_ratio 20, 30, 40 | 30 |
| `unified_bank` | All designs on `dram_DDR4_4Gb_x8` at SALP 1, tr_ratio 20, 30, 40 | 36 |
| `whatif_drisa_rows` | DRISA NOR, Mixed, Adder on `dram_DRISA_4Gb` with 128 to 4096 rows, tr_ratio 20, 30, 40 | 81 |
| `whatif_salp` | Subarray-level designs at SALP 1 to 32 on `dram_DDR4_4Gb_x8`, tr_ratio 30; BankLevel and AiM at SALP 1 | 56 |
| `whatif_tier2` | All designs with tier-1 ratio 30 and tier-2 ratio 30 to 120; SALP 1 and 16 | 100 |
| `whatif_aim_tech` | AiM with tier-2 logic at 18 to 50 nm over 18 nm cells (`[tech_node]`), tr_ratio 20, 30, 40 | 15 |
| `sram_model` | SRAM component area, the `[sram]` calibration override, and SRAM config errors, on a toy config | 2 |
| `cacti_reference` | Optional CACTI flow: each paper's CACTI config, the CACTI DDR4 8Gb x16 baseline, and a SALP sweep, with `calib_tier2_6x` and the AiM tech-node calibration | 39 |

When both tiers share one tr_ratio, every overhead is proportional to it, so the studies at a single tr_ratio scale linearly to other values.

`runs.csv` columns:

- Inputs: `run`, `group`, `pim_name`, `pim_spec`, `dram_spec`, `dram_source`, `calib`, `org_override`, `salp`, `salp_str`
- DRAM: `tech_nm`, `capacity_Gb`, `num_banks`, `subarrays_per_bank`, `rows_per_subarray`, `bitlines_per_subarray`, `cell_area_F2`, `cell_area_um2`
- Transistor model per tier: `tr_ratio_t*`, `tr_source_t*`, `scale_t*`, `tech_factor_t*`, `effective_ratio_t*` (`R[tier]`), `sram_eq_tr_1rw`, `sram_eq_tr_2r1w`
- Added transistors: `tr_per_bl_<category>` and `tr_per_bl_subarray_level` (subarray-level components per bitline), `tr_per_bl_bank_level` (bank-level units averaged over one subarray's bitlines), `tr_per_bank_tier1`, `tr_per_bank_tier2`, `tr_per_bank_total` (at the run's SALP), `tier2_share`
- Area: `<level>_baseline_um2`, `<level>_pim_um2`, `<level>_pct` for `subarray`, `bank`, `die`

`components.csv` columns: `run`, `group`, `pim_name`, `dram_spec`, `salp`, `effective_ratio_t1`, `effective_ratio_t2`, then per component `name`, `type`, `level` (`subarray` or `bank`), `tier`, `category`, `source` (`rtl`, `count`, `sram`, `dcc`), `rtl_module`, `seq_transistors`, `sram_bits`, `sram_ports`, `transistors_per_instance`, `instances` (as in the report), `instances_per_subarray` (bank-level units divided by subarrays per bank), `transistors_per_subarray`, `transistors_per_bitline`, `transistors_per_bank`, `area_um2_per_subarray`, `pct_of_subarray`, `note`.

### Transistor Area Ratio (tr_ratio)

Each PIM component's logic area is `N_T x tr_ratio x A_1T1C`: `tr_ratio` is the area of one logic transistor in multiples of the 1T1C cell area. Components are tier 1 (near-SA logic; default for row and bitline components) or tier 2 (standard-cell logic; default for subarray and bank components); `tier = 1|2` in a PIM component section overrides the default. Bank-level (`higher_level`) components are one unit per bank, independent of SALP. An optional `category` (`register`, `shift`, `logic`, `in_sa_logic`, `row_activation`) labels each component's function; the report's "Added Transistors per Bitline" section sums subarray-level components by category, and shows each bank-level unit as one total averaged over the subarray bitlines. RTL components show their Yosys sequential transistor count, for example `(dram_ap_4reg, seq 72T)`. See `configs/pim/pim_arch_baseline.cfg` for the component types (`bitline_specific`, `row_specific`, `subarray_specific`, `higher_level`, `dual_contact_cell`) and their fields; an unknown key in a PIM or DRAM config is an error.

A component's transistor count `N_T` comes from one of three sources:

| Source | `N_T` per feature |
|--------|-------------------|
| `rtl_module = <name>` | Yosys count, synthesized as is: registers are flip-flops (for example 18T per `$_DFFE_PP_` bit) |
| `num_transistors_per_feature = N` | `N` |
| `sram_bits = N`, `sram_ports = 1RW\|2R1W` | `N x` equivalent transistors per bit: 4 (1RW) or 12 (2R1W) |

RTL is never treated as SRAM; an SRAM macro is declared with `sram_bits` and `sram_ports`. Its equivalent transistors are priced at the component's tier like any logic, so a tier-2 what-if scales tier-2 SRAM too. The values 4 and 12 round the CACTI 1Mb SRAM area per bit at 22 nm (165.5 and 547.7 F^2) divided by the CACTI logic transistor (47.25 F^2), which is 3.5 and 11.6; `make analyze-sram` reports both. For example, the AiM global buffer is `sram_bits = 512`, `sram_ports = 1RW` (2,048 equivalent transistors; its flip-flop RTL, `aim_global_buffer`, has 16,470).

Each tier's `tr_ratio` comes from the first available source:

1. `TR_RATIO` (both tiers), `TR_RATIO_T1`, `TR_RATIO_T2` (CLI: `--tr_ratio`, `--tr_ratio_t1`, `--tr_ratio_t2`)
2. `[tr_ratio]` with `tier1` and optional `tier2` in a calibration config
3. CACTI transistor sizes, for CACTI DRAM specs only (tier 1: min logic transistor; tier 2: min standard-cell transistor)
4. Default `30`

### Calibration Configs (optional)

`--calib FILE` (repeatable; `CALIB="<name> ..."` in make) loads optional configs from `configs/calibration/`. Each file switches on one feature, and a section may appear in only one loaded file. Every term is explicit in the component area:

```
A = count x A_1T1C x R[tier] x (N_T + route_tr)
R[tier]  = tr_ratio[tier] x scale[tier] x (tier_tech / dram_tech)^2
```

`[sram]` with `eq_tr_per_bit_1rw` and `eq_tr_per_bit_2r1w` overrides the equivalent transistors per SRAM bit (no shipped config; see `tests/sram_model/calib_sram_eq_tr6.cfg`).

| Config | Section | Effect |
|--------|---------|--------|
| `calib_tier2_6x.cfg` | `[tr_ratio_scale] tier2 = 6.0` | Multiplies the tier-2 ratio from any source; with CACTI specs, 175x (used by `tests/cacti_reference`) |
| `calib_tech_AiM.cfg` | `[tech_node] dram_tech_nm = 18`, `peripheral_tech_nm = 50` | Experimental: per-tier logic node relative to the memory-cell node; tier 1 uses `near_sa_tech_nm` |
| `calib_route_0p5GHz.cfg`, `calib_route_1GHz.cfg` | `[route_complexity] route_weight = 1.057 / 0.956` | Experimental: adds `route_weight x Sum min(fanout,16)^2` transistor-equivalents (`route_tr`) for components with Yosys results |

The route complexity term comes from the DC regression in `pimarea/calibration/` (interconnect slope / gate slope). It adds routing on top of `tr_ratio`, so with it `tr_ratio` is the transistor-only cost, and a smaller `tr_ratio` than usual applies: a median block gets about 2x. It is not used for paper results.

### Key Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `PIM`, `DRAM` | PIM and DRAM config names for `analyze-pim-single` | `pim_DRISA_1T1C_nor`, `dram_DDR4_4Gb_x8` |
| `SALP` | Subarray-level parallelism (`half`, `full`, or integer N) | `1` |
| `TR_RATIO`, `TR_RATIO_T1`, `TR_RATIO_T2` | Logic transistor area / 1T1C cell area | `30` |
| `ROWS`, `BITLINES`, `KEEP` | What-if subarray shape for `analyze-pim-single` | DRAM config |
| `CALIB` | Optional calibration config names in `configs/calibration/` | none |
| `MEM_CELL_FF` | CACTI 1T1C memory cell area in F^2 (4 = CACTI default, 6 = commodity DRAM) | `6` |

These parameters apply to `analyze-pim-single`; the tests set their own. Example with custom parameters:
```bash
make analyze-pim-single DRAM=dram_DRISA_4Gb PIM=pim_DRISA_1T1C_mixed SALP=full TR_RATIO=20
make analyze-pim-single DRAM=cacti_DDR4_4Gb_AiM PIM=pim_AiM SALP=1 CALIB="calib_tier2_6x calib_tech_AiM"
```

## Source Code Organization

```
Makefile                # Top-level: tool builds, targets, includes flow.mk
flow.mk                 # Analysis flow rules (synthesis, area analysis, tests, optional CACTI)
Makefile.inc            # RTL module list and analyze-pim-single parameters
tests/                  # Tests and studies: common.sh, <name>/run.sh, <name>/outputs/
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
  pim_results_collector.py  # Merge per-run JSON results into runs.csv, components.csv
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
