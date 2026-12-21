# PIMeval-Area: Compositional Area Modeling for DRAM-Based Processing-in-Memory

![License](https://img.shields.io/badge/license-MIT-green.svg)

## Overview

PIMeval-Area is a first-order cost-modeling framework that enables architectural design space exploration of DRAM processing-in-memory (PIM) architectures. It compares reconstructed PIM designs under shared DRAM organizations and area assumptions. The framework intentionally omits many physical-design details and is intended for early architectural comparison rather than layout-accurate absolute area prediction. PIMeval-Area is designed for use with the [PIMeval](https://github.com/UVA-LavaLab/PIMeval-PIMbench) simulator but does not depend on it.

PIMeval-Area synthesizes Verilog RTL with Yosys and reduces each component to a transistor count. In the default model, `tr_ratio` is the effective occupied area assigned to one logic transistor, expressed in multiples of a 1T1C DRAM cell area. It includes the associated routing overhead, spacing, and layout whitespace rather than only the transistor device footprint. Separate ratios may be assigned to near-sense-amplifier logic (tier 1) and standard-cell logic (tier 2). The experimental route-complexity mode instead uses `tr_ratio` for the base transistor and placement area and adds a netlist-dependent routing term. SRAM components are specified by capacity and port type. PIMeval-Area composes these components according to their replication scope and reports added area relative to the subarray, bank, and die. SALP (subarray-level parallelism) controls how many PIM-enabled subarrays per bank carry subarray-level hardware. CACTI DRAM results and calibration configs are optional.

```
  DRAM config                               PIM RTL modules (Verilog)
  configs/dram/*.cfg                                  |
  (optional: CACTI JSON)                           [Yosys]
        |                                             |
        |                                 [yosys_blif_analyzer.py]
        |                                             |
        |                            results/analysis/yosys_analysis.log
        |                                             |
        +--------------------+   +--------------------+
                             |   |
                             v   v
                  pim_area.py + PIM config
                  (tr_ratio, SALP, optional calibration configs)
                             |
                             v
           text report and JSON (one run)
           tests/<name>/run.sh: batch runs, runs.csv, components.csv
```

## Supported PIM Architectures

| Architecture | Type | Modeled components | Reference |
|--------------|------|--------------------|-----------|
| SIMDRAM      | Analog | Row decoder and dual-contact-cell rows (no added transistors, a lower bound) | [ASPLOS'21](https://doi.org/10.1145/3445814.3446749) |
| ReDRAM       | Analog | VTC sense amplifier | [ICCAD'19](https://doi.org/10.1109/ICCAD45719.2019.8942101) |
| FlexiDRAM    | Analog | VTC sense amplifier | [ISLPED'22](https://doi.org/10.1145/3531437.3539721) |
| DRISA 1T1C   | Digital/Analog | NOR, mixed, or adder logic unit, shifter, latch | [MICRO'17](https://doi.org/10.1145/3123939.3123977) |
| DRAM-AP      | Digital | Four-register bit-serial logic unit | [IISWC'24](https://doi.org/10.1109/IISWC63097.2024.00030) |
| Fulcrum      | Digital | INT: walkers and a 32-bit ALU supporting bitwise and integer operations; INT+FP: walkers, the same 32-bit ALU, and an FP32 ALU | [HPCA'20](https://doi.org/10.1109/HPCA47549.2020.00052) |
| BankLevel    | Digital | Row-wide operand buffers, modeled as 1RW SRAM bits, and a 64-bit SIMD integer ALU per bank | [IISWC'24](https://doi.org/10.1109/IISWC63097.2024.00030) |
| AiM          | Digital | BF16 MAC pipeline, 64 B SRAM global buffer (per bank) | [ISSCC'22](https://doi.org/10.1109/ISSCC42614.2022.9731711) |

The integer datapaths support multiple element widths. Fulcrum's 32-bit SIMD datapath can operate as four INT8 lanes, two INT16 lanes, or one INT32 lane. BankLevel's 64-bit SIMD datapath can operate as eight INT8 lanes, four INT16 lanes, or two INT32 lanes. For area estimation, the current BankLevel configuration represents the 64-bit SIMD adder and multiplier using two instances of the synthesized 32-bit modules. This is an area-modeling choice rather than an ISA restriction. The model assumes that partitioning the same datapath width into narrower SIMD lanes does not materially change its total hardware cost.

In an open-bitline architecture, adjacent subarrays share a sense-amplifier stripe and cannot be activated simultaneously. For PIM designs that depend on the shared sense amplifiers, concurrent SALP can therefore be limited to one half of the subarrays in a bank. This concurrency constraint does not amortize one PIM subarray's hardware over its neighbor: each enabled PIM subarray carries the full modeled cost of its local components.

For subarray-scope comparison, PIMeval-Area treats a bank-level design as a special SALP-1 design. Its complete bank-level hardware is attributed to one active PIM subarray. This is an accounting convention; the hardware remains physically at bank scope and is counted once against the complete bank baseline in the bank and die results.

These configurations reconstruct selected PIM components; they are not complete chip implementations. See [docs/model.md](docs/model.md) for the model assumptions and limitations.

## Requirements

- **Python 3**, tested with 3.10.6. The area model and the tests use the standard library only. The calibration scripts need the packages in `requirements.txt` (`pip install -r requirements.txt`).
- **Yosys** (submodule `third_party/yosys`, tested at 0.61+44). Building it needs a C++17 compiler, GNU Make, GNU Flex, and GNU Bison, as listed in its README.
- **CACTI** (submodule `third_party/cacti`), only for the optional CACTI flow. Building it needs `g++`.
- Bash, for the test scripts.

## Quick Start

```bash
git clone --recurse-submodules https://github.com/UVA-LavaLab/PIMeval-Area.git
cd PIMeval-Area
make              # Build Yosys if needed, synthesize RTL, and run default tests
make help         # List all targets and parameters

# Optional CACTI flow
make cacti
```

After pulling a commit that updates a submodule, run `make submodules`, then rebuild the affected tool with `make build-yosys` or `make build-cacti`.

A single design is analyzed on a single DRAM config as follows.

```bash
make analyze-pim-single PIM=pim_Fulcrum_int DRAM=dram_DDR4_4Gb_x8 SALP=16
make analyze-pim-single PIM=pim_Fulcrum_int DRAM=dram_DDR4_4Gb_x8 SALP=16 TR_RATIO_T1=30 TR_RATIO_T2=60
```

The text report is written to `results/analysis/pim_area_single.log`, and all inputs and results to `results/analysis/pim_area_single.json`. The equivalent direct call is

```bash
python3 pim_area.py -dram_spec configs/dram/dram_DDR4_4Gb_x8.cfg -pim_spec configs/pim/pim_Fulcrum_int.cfg \
    -yosys_results results/analysis/yosys_analysis.log -salp 16
```

## Make Targets

| Target | Effect |
|--------|--------|
| `make` | `run-yosys`, `analyze-yosys`, and `test` |
| `make run-yosys`, `make run-yosys-<dir>/<module>` | Synthesize all RTL modules, or one (for example `run-yosys-aim/aim_bf16_mul`) |
| `make analyze-yosys` | Transistor counts and netlist features in `results/analysis/yosys_analysis.log` |
| `make analyze-pim-single` | One design on one DRAM config, with `PIM`, `DRAM`, `SALP`, `TR_RATIO`, `TR_RATIO_T1`, `TR_RATIO_T2`, `CALIB`, `ROWS`, `BITLINES`, `KEEP`, `MEM_CELL_FF` |
| `make test`, `make test-<name>` | All tests except `cacti_reference`, or one test |
| `make cacti` | Optional CACTI flow: CACTI DRAM and SRAM results and `test-cacti_reference` |
| `make build-yosys`, `make build-cacti` | Build one tool |
| `make clean`, `make clean-tools` | Remove `results/` and `tests/*/outputs/`, or `build/` |

## Documentation

| Document | Content |
|----------|---------|
| [docs/configs.md](docs/configs.md) | Syntax and keywords of the DRAM, PIM, and calibration configs, the RTL module list, and the command-line options |
| [docs/model.md](docs/model.md) | Area model, its assumptions, and its limitations |
| [docs/tests.md](docs/tests.md) | Tests and studies, their outputs and CSV columns, and how to add a test |
| [docs/experimental.md](docs/experimental.md) | CACTI DRAM specifications, calibration configs, the route complexity model, and the area regression |

## Source Code Organization

```
Makefile                # Tool builds and top-level targets, includes flow.mk
flow.mk                 # Flow rules (synthesis, analysis, tests, optional CACTI)
Makefile.inc            # RTL module list and analyze-pim-single parameters
requirements.txt        # Python packages for the calibration scripts
docs/                   # Documentation
pim_area.py             # Entry point: area analysis of one design on one DRAM spec
pimarea/
  pim_area_model.py         # Area model
  yosys_blif_analyzer.py    # Transistor counts and netlist features from Yosys
  pim_report_generator.py   # Per-group report tables of a test
  pim_results_collector.py  # runs.csv and components.csv from per-run JSON
  cacti/                    # Optional: CACTI result parsing
  calibration/              # Optional: synthesis data, regression scripts, route complexity model
configs/
  dram/                 # Generic DRAM configs
  pim/                  # PIM architecture configs
  calibration/          # Optional calibration configs (--calib)
  cacti/                # CACTI configs for DRAM and SRAM
  dramsim3/             # DRAMSim3 config that cacti_DDR4_8Gb_x16_3200 follows
rtl/                    # Verilog RTL of the PIM components (common, aim, drisa, dram_ap, fulcrum)
tests/                  # Tests and studies: common.sh, <name>/run.sh, <name>/outputs/
third_party/            # CACTI and Yosys submodules
build/                  # Tool builds (generated)
results/                # Generated outputs (git-ignored): yosys/, analysis/, cacti/, calibration/
```

## Citation

If you use PIMeval-Area in your work, please cite our [arXiv paper](https://arxiv.org/abs/2612.29893):

```bibtex
@article{guo2026pimevalarea_arxiv,
  title   = {{PIMeval-Area}: Compositional Area Modeling for {DRAM}-Based Processing-in-Memory},
  author  = {Deyuan Guo and Ashish Venkat and Kevin Skadron},
  journal = {arXiv preprint arXiv:2612.29893},
  year    = {2026},
  url     = {https://arxiv.org/abs/2612.29893}
}
```

## Contact

* Deyuan Guo - dg7vp AT virginia DOT edu
* Ashish Venkat - venkat AT virginia DOT edu
* Kevin Skadron - skadron AT virginia DOT edu
