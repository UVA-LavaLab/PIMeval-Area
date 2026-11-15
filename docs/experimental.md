# Optional and Experimental Features

The default flow (`make`, `make test`) uses the generic DRAM configs in `configs/dram/`, the default `tr_ratio`, and no calibration config, except for the `[tech_node]` configs of `whatif_aim_tech` and the `[sram]` configs of `sram_model`. This document describes three optional parts of the tool. CACTI DRAM specifications are an alternative source of DRAM areas and transistor sizes. Calibration configs add optional terms to the area model. The area regression derives the routing term from synthesis results. The syntax of the calibration configs is in [configs.md](configs.md).

## CACTI DRAM Specifications

### Flow

CACTI is a git submodule in `third_party/cacti` and builds into `build/cacti` (`make build-cacti`, or `make tools` for CACTI and Yosys). The flow has three steps.

1. `make run-cacti` runs CACTI on every `configs/cacti/*.cfg` and writes `results/cacti/<name>.log`.
2. `make analyze-cacti` extracts the organization, the areas, and the transistor sizes from each log (`pimarea/cacti/cacti_result_analyzer.py`) into `results/cacti/<name>.json` and a readable `results/cacti/<name>.results.log`.
3. `pim_area.py -dram_spec results/cacti/<name>.json` analyzes a design on the CACTI result. `make analyze-pim-single DRAM=<name>` resolves to the JSON file when `configs/dram/<name>.cfg` does not exist.

`make cacti` runs the analysis, the SRAM comparison below, and `test-cacti_reference`.

### Shipped CACTI configs

All shipped configs use 22 nm. The organization below is as reported by CACTI.

| Config | Capacity | Banks | Rows per subarray | Bitlines per subarray |
|--------|----------|-------|-------------------|-----------------------|
| `cacti_DDR4_1Gb_ReDRAM` | 1 Gb | 256 | 1024 | 1024 |
| `cacti_DDR4_4Gb_AiM` | 4 Gb | 16 | 1024 | 8192 |
| `cacti_DDR4_4Gb_DRISA_1T1C` | 4 Gb | 8 | 256 | 8192 |
| `cacti_DDR4_8Gb_Fulcrum` | 8 Gb | 64 | 512 | 8192 |
| `cacti_DDR4_8Gb_PIMbench` | 8 Gb | 128 | 256 | 8192 |
| `cacti_DDR4_8Gb_x16_3200` | 8 Gb | 8 | 1024 | 16384 |
| `cacti_SRAM_1Mb_1RW`, `cacti_SRAM_1Mb_2R1W` | 1 Mb SRAM | | | |

`cacti_DDR4_8Gb_x16_3200` follows the DRAMSim3 config `configs/dramsim3/DDR4_8Gb_x16_3200.ini`.

The parser uses CACTI's page size in bits as the modeled subarray width. It does not reconstruct mat-level subarrays from CACTI's `Ndwl` or `Ndbl` parameters. The resulting organization is therefore an accounting abstraction and may differ from the physical subarray organization described by an architecture paper.

### Differences from the generic DRAM configs

A CACTI result fills the same DRAM parameters as a generic config, and the rest of the model is shared. The following parameters are derived differently (`pimarea/cacti/cacti_dram_parser.py`).

- **Organization.** The technology node, the number of banks, and the rows per modeled subarray are taken from CACTI. The bitlines per modeled subarray are CACTI's page size in bits; `Ndwl` and `Ndbl` are not used to recover mat-level geometry. The subarrays per bank are derived from the capacity as `capacity / (banks x rows x bitlines)`, rounded down. The shape override (`--rows`, `--bitlines`) is rejected for CACTI results.
- **Areas.** The core and die areas are taken from CACTI. A bank is the core area divided by the number of banks, and a subarray is the bank area divided by the subarrays per bank. The subarray cell area is CACTI's total cell area divided by the number of subarrays. If CACTI reports no core area or no die area, the model derives both from the nominal cell area with a core-to-die ratio of 0.75 and a cell-to-die ratio taken from CACTI's cell and die areas, or 0.45 if either is missing.
- **Cell area.** CACTI models a 4 F^2 cell. `--mem_cell_ff N` (make variable `MEM_CELL_FF`, default 6) scales the cell areas by `N / 4` and grows the core and die areas by the added cell area. `N = 4` keeps the CACTI areas. The report also prints the cell area implied by CACTI, which is the subarray cell area divided by the bits per subarray, rounded down to an even number of F^2. This value is informational and is not used.
- **Transistor area.** Unless a `tr_ratio` is given on the command line or in `[tr_ratio]`, the transistor area of tier 1 is CACTI's minimum logic transistor, and that of tier 2 is CACTI's minimum standard-cell transistor. Each is half the area of the corresponding CACTI inverter. In all shipped configs these are 47.25 F^2 and 175 F^2, which give `tr_ratio` 7.875 and 29.17 at 6 F^2 cells. `[tr_ratio_scale]` and `[tech_node]` apply on top, as for any other source.

The two paths are not interchangeable. A CACTI result and a generic config with the same organization give different baseline areas and different default transistor areas.

### Reference runs

`tests/cacti_reference` runs each design on its publication's CACTI config, on `cacti_DDR4_8Gb_x16_3200`, and in a SALP sweep. All runs use `--mem_cell_ff 6` and `calib_tier2_6x.cfg`, which raises the tier-2 `tr_ratio` from 29.17 to 175. The AiM runs on its own CACTI config add `calib_tech_AiM.cfg`.

### SRAM area per bit

`make analyze-sram` runs CACTI on a 1 Mb SRAM with one read-write port (1RW) and with two read ports and one write port (2R1W), and writes `results/analysis/sram_area_report.log` (`pimarea/cacti/cacti_sram_analyzer.py`). At 22 nm, the area per bit is 165.5 F^2 (1RW) and 547.7 F^2 (2R1W), which is 3.50 and 11.59 CACTI minimum logic transistors. These values are a cross-check for the default equivalent transistors per bit, 6 and 10 (see [model.md](model.md)), which `[sram]` can override.

## Calibration Configs

A calibration config (`--calib FILE`, make variable `CALIB`) switches on one or more optional terms. The terms and their intended use are as follows.

- **`[tr_ratio]`** fixes the per-tier `tr_ratio` in a file instead of on the command line.
- **`[tr_ratio_scale]`** multiplies the `tr_ratio` of a tier from any source. `calib_tier2_6x.cfg` sets the tier-2 factor to 6 and is used with CACTI results.
- **`[tech_node]`** models tiers whose logic is built in a node other than that of the memory cells. Each tier's transistor area scales by `(tier node / DRAM node)^2`. `calib_tech_AiM.cfg` places AiM's tier-2 logic at 50 nm with 18 nm cells, which multiplies the tier-2 transistor area by about 7.7. `tests/whatif_aim_tech` sweeps the tier-2 node from 18 to 50 nm.
- **`[sram]`** overrides the equivalent transistors per SRAM bit. `tests/sram_model` checks the override.
- **`[route_complexity]`** adds the experimental routing term described below.

## Route Complexity Model

The default model prices every transistor at `tr_ratio`, so the routing cost of a block is part of `tr_ratio` and is the same per transistor for all blocks. The route complexity model (`pimarea/calibration/route_complexity_model.py`) instead adds a routing term that depends on the netlist. Each component with an `rtl_module` receives additional transistor-equivalents

```
route_tr = route_weight x Sum over nets of min(fanout, 16)^2
```

which raises its effective `tr_ratio` to `tr_ratio x (1 + route_weight x fo2_per_tr)`, where `fo2_per_tr` is the fanout sum divided by the component's transistor count. Components with an explicit transistor count or SRAM bits have no netlist and are unchanged. With this term, `tr_ratio` represents the transistor area without routing and should be set lower than in the default model. The shipped configs `calib_route_0p5GHz.cfg` and `calib_route_1GHz.cfg` set `route_weight` from the regression below.

```bash
make analyze-pim-single PIM=pim_Fulcrum_int DRAM=dram_DDR4_4Gb_x8 CALIB="calib_route_1GHz" TR_RATIO=<value>
```

The model is experimental. It is not used by any test.

## Area Regression

`pimarea/calibration/` holds the synthesis data and the scripts that produce `route_weight`. Its [README](../pimarea/calibration/README.md) lists the files. The inputs are a frozen snapshot, and the scripts read nothing outside this folder. After an RTL change, the Yosys snapshot `yosys_features/yosys_analysis.log` must be replaced by hand with `results/analysis/yosys_analysis.log`.

### Data

- **Synopsys Design Compiler (DC)** area of each module at 14 nm, at six target frequencies from 0.25 to 1.5 GHz, split into combinational, noncombinational, and net interconnect area
- **Synopsys IC Compiler II (ICC2)** minimum routable area of `add_int32` and `bf16_mul` at 14 nm and 1 GHz, across metal stacks (M3 to M9) and aspect ratios (1:1, 2:1, 4:1)
- **Yosys** transistor counts and `Sum FO^2 Capped` (the sum of `min(fanout, 16)^2` over nets) of each module

The fit uses the 25 modules present in both the DC and the Yosys data. They comprise the DRISA, Fulcrum, and AiM blocks, integer adders and multipliers from 8 to 32 bits, and a single latch and flip-flop.

### Model

`fit_area_model.py` fits two linear regressions constrained through the origin.

- Gate area (combinational plus noncombinational) `= alpha x transistors`
- Interconnect area `= beta x Sum min(fanout, 16)^2`

The DC areas are scaled from 14 nm to 22 nm by `(22/14)^2`, about 2.469. The routing weight is `route_weight = beta / alpha`. The script also reports a gate-only `tr_ratio`, `alpha` divided by the area of a 6 F^2 cell at 22 nm.

| Target frequency | `alpha` (um^2 per transistor) | Centered R^2 | `beta` (um^2) | Centered R^2 | `route_weight` | Gate-only `tr_ratio` |
|------------------|-------------------------------|-----|---------------|-----|----------------|----------------------|
| 0.5 GHz | 0.1329 (274.6 F^2) | 0.995 | 0.1405 | 0.955 | 1.057 | 45.8 |
| 1 GHz | 0.1583 (327.0 F^2) | 0.978 | 0.1512 | 0.937 | 0.956 | 54.5 |

The table reports centered R^2, computed relative to variation around the mean. This statistic should not be confused with the uncentered R^2 sometimes reported for regressions without an intercept.

`fit_freq_scaling.py` repeats the fit at all six frequencies and compares the slopes. `plot_icc2_area.py` plots the ICC2 sweep. The ICC2 data does not enter the fit.

### Running

The scripts need numpy, matplotlib, and scipy (`requirements.txt`).

```bash
cd pimarea/calibration
./run_all.sh
```

The figures are written to `results/calibration/`.

### Limitations

- The fit uses one standard-cell logic process at 14 nm. The scaling to 22 nm by the square of the feature size does not reflect a DRAM process or nonideal area scaling.
- The data set has 25 modules, and the interconnect fit is weaker than the gate fit (centered R^2 of 0.94 to 0.95).
- `route_weight` depends on the synthesis target. It differs by about 10% between 0.5 and 1 GHz.
