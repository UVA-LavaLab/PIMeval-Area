# Configuration Reference

PIMeval-Area reads three types of configuration files, all in INI syntax as parsed by Python `configparser`.

| Config type | Location | Selected by |
|------|----------|-------------|
| DRAM config | `configs/dram/dram_*.cfg` | `-dram_spec` (`DRAM=` in make) |
| PIM config | `configs/pim/pim_*.cfg` | `-pim_spec` (`PIM=` in make) |
| Calibration config (optional) | `configs/calibration/calib_*.cfg` | `--calib`, repeatable (`CALIB=` in make) |

A CACTI result (`results/cacti/*.json`) can replace the DRAM config. It is described in [experimental.md](experimental.md).

## General Rules

- Lines starting with `#` or `;` are comments. A trailing `# ...` or `; ...` after a value is also treated as a comment.
- Section names are case-sensitive. Keys are case-insensitive.
- An unknown section, an unknown key, or a removed key is an error. The message lists the expected keys. This rule exists because `configparser` would otherwise ignore a misspelled key, and the model would silently use its default.
- Numbers are parsed as integers or floats as listed below. Booleans accept `true`/`false`, `yes`/`no`, `on`/`off`, and `1`/`0`.

## DRAM Config

A DRAM config describes one die by its organization and four physical parameters. Subarray, bank, and die areas are derived from them, so CACTI is not required.

### `[organization]`

| Key | Type | Required | Meaning |
|-----|------|----------|---------|
| `num_banks` | int | yes | Banks per die |
| `subarrays_per_bank` | int | yes | Subarrays per bank |
| `rows_per_subarray` | int | yes | Rows (wordlines) per subarray |
| `bitlines_per_subarray` | int | yes | Bitlines per subarray, that is, the subarray row width in bits |
| `capacity_Gb` | float | no | Consistency check. The product of the four counts must equal this value, with 1 Gb = 2^30 bits. |

### `[physical]`

| Key | Type | Required | Meaning |
|-----|------|----------|---------|
| `tech_nm` | int | yes | Technology node in nm, used as the feature size F |
| `cell_area_F2` | float | yes | 1T1C cell footprint in F^2 |
| `cell_to_subarray_ratio` | float in (0, 1] | yes | Nominal cell area (rows x bitlines x cell area) divided by subarray area |
| `core_to_die_ratio` | float in (0, 1] | yes | Core area (all subarrays of all banks) divided by die area |

The derived areas are

```
subarray cell area = rows_per_subarray x bitlines_per_subarray x cell_area_F2 x F^2
subarray area      = subarray cell area / cell_to_subarray_ratio
bank area          = subarrays_per_bank x subarray area
die area           = num_banks x bank area / core_to_die_ratio
```

### Shipped DRAM configs

| Config | Banks x subarrays x rows x bitlines | Capacity |
|--------|-------------------------------------|----------|
| `dram_DDR4_4Gb_x8.cfg` | 16 x 32 x 1024 x 8192 | 4 Gb |
| `dram_DDR4_8Gb_x16.cfg` | 8 x 64 x 1024 x 16384 | 8 Gb |
| `dram_ReDRAM_1Gb.cfg` | 256 x 16 x 1024 x 256 | 1 Gb |
| `dram_DRISA_4Gb.cfg` | 512 x 16 x 256 x 2048 | 4 Gb |
| `dram_Fulcrum_8Gb.cfg` | 64 x 32 x 512 x 8192 | 8 Gb |

All shipped configs use `tech_nm = 22`, `cell_area_F2 = 6`, `cell_to_subarray_ratio = 0.80`, and `core_to_die_ratio = 0.80`.

### Subarray-shape override

`--rows N` and `--bitlines N` (`ROWS`, `BITLINES` in make) replace the subarray shape of a DRAM config. `--keep subarrays` (default) keeps the subarray count per bank, so the capacity changes. `--keep capacity` (`KEEP=capacity`) keeps the bank capacity and recomputes the subarray count, which must be a whole number. The overrides are rejected for CACTI results.

## PIM Config

A PIM config has one `[PIM]` section and one `[component:<name>]` section per hardware component. `configs/pim/pim_arch_baseline.cfg` is a commented template with no components.

### `[PIM]`

| Key | Meaning |
|-----|---------|
| `name` | Design name shown in reports and in `runs.csv` |

### `[component:<name>]`

Keys allowed in every component section:

| Key | Values | Meaning |
|-----|--------|---------|
| `type` | see below | Replication scope of the component (required) |
| `tier` | `1` or `2` | Transistor-area tier. Default 1 for `bitline_specific`, `row_specific`, and `dual_contact_cell`, and 2 otherwise. |
| `category` | `register`, `shift`, `logic`, `in_sa_logic`, `row_activation` | Function label for the per-bitline breakdown. It has no effect on area. |
| `rtl_module` | module name | Transistor count from the Yosys results |
| `num_transistors_per_feature` | int | Explicit transistor count per instance |
| `sram_bits` | int > 0 | SRAM bits per instance, used with `sram_ports` |
| `sram_ports` | `1RW` or `2R1W` | SRAM port configuration, used with `sram_bits` |

A component sets at most one transistor source: `rtl_module`, `num_transistors_per_feature`, or the pair `sram_bits` and `sram_ports`. A component with none of them has zero transistors, which is intended only for `dual_contact_cell` and for components recorded at zero cost.

- `rtl_module` is the top-module name reported by Yosys, which by convention equals the module directory name under `rtl/`. The module must appear in the Yosys results (`results/analysis/yosys_analysis.log`), otherwise the run stops with an error. The count is taken as synthesized, so registers are flip-flops or latches.
- `sram_bits` and `sram_ports` give `sram_bits x eq_tr` transistors per instance, with `eq_tr` = 6 for `1RW` and 10 for `2R1W` by default (see [model.md](model.md)). The `[sram]` calibration section overrides both values.

### Component types and count keys

The instance count is computed per subarray, or per bank for `higher_level`. `N_bl` is bitlines per subarray and `N_row` is rows per subarray.

| `type` | Count keys | Instances | Replication |
|--------|------------|-----------|-------------|
| `bitline_specific` | `num_bitlines_per_feature` (default 1) | `N_bl / num_bitlines_per_feature` per subarray | Each PIM-enabled subarray |
| `row_specific` | `num_features_per_subarray`, or `num_rows_per_feature` (default 1) | `num_features_per_subarray` if set, else `N_row / num_rows_per_feature`, per subarray | Each PIM-enabled subarray |
| `subarray_specific` | `num_bitlines_per_feature`, `num_rows_per_feature`, or `num_features_per_subarray` (default 1) | The first key present, in that order: `N_bl / x`, `N_row / x`, or the count, per subarray | Each PIM-enabled subarray |
| `higher_level` | `num_bitlines_per_feature`, `num_features_per_bank`, or `num_features_per_rank` | `N_bl / num_bitlines_per_feature` per bank if set, else `num_features_per_bank` per bank, else `num_features_per_rank` per die | Once per bank, independent of SALP |
| `dual_contact_cell` | `dcc_doubles_mem_cell_area` (default `false`) | None | If `true`, adds one subarray cell area to each PIM-enabled subarray |

Notes on the count keys:

- `num_bitlines_per_feature` may be fractional. For example, three walkers per bitline can be written as `num_bitlines_per_feature = 1.0` with three times the transistor count.
- For `higher_level`, `num_bitlines_per_feature` describes a row-wide structure at the bank, such as an operand buffer with one entry per bitline.
- `num_features_per_rank` is divided equally over the banks of the die. In this model a rank-level unit is therefore a die-level unit.

### Removed keys

These keys raise an error that names the replacement.

| Key | Replacement |
|-----|-------------|
| `peripheral_tech_nm` | `[tech_node]` in a calibration config |
| `memory_cell_F2` | `cell_area_F2` in a DRAM config, or `--mem_cell_ff` for CACTI results |
| `sram_based_reg_file` | `sram_bits` and `sram_ports` |

### Example

```ini
[PIM]
name = example

# One 2-input gate per bitline, next to the sense amplifier (tier 1 by default)
[component:bitline_gate]
type = bitline_specific
category = logic
num_bitlines_per_feature = 1.0
num_transistors_per_feature = 4

# One 8-bit adder per 8 bitlines, from the Yosys results
[component:adder]
type = bitline_specific
category = logic
num_bitlines_per_feature = 8.0
rtl_module = add_int8

# A 1 KB single-port buffer per bank (tier 2 by default)
[component:bank_buffer]
type = higher_level
category = register
num_features_per_bank = 1
sram_bits = 8192
sram_ports = 1RW
```

## RTL Modules

Each RTL module occupies `rtl/<family>/<module>/` with `<module>.v` and a Yosys script `synth.ys`, and is listed in `RTL_MODULES` in `Makefile.inc`. The script maps the design to the gate set `NAND, NOR, XOR, XNOR, MUX` plus inverters (`abc -g NAND,NOR,XOR,XNOR,MUX`) and writes `results/yosys/<family>/<module>/yosys.blif`. The scripts of existing modules serve as templates. `make analyze-yosys` then converts the mapped cells to transistor counts with the weights in `pimarea/yosys_blif_analyzer.py`.

## Calibration Config

A calibration config holds one or more of the sections below. Each section switches on one optional term, and a section may appear in only one of the loaded files. All values must be positive.

| Section | Keys (default) | Effect |
|---------|----------------|--------|
| `[tr_ratio]` | `tier1`, `tier2` (default: `tier1`) | Sets `tr_ratio` per tier. The command-line options take precedence. |
| `[tr_ratio_scale]` | `tier1` (1.0), `tier2` (1.0) | Multiplies the `tr_ratio` of a tier, from any source |
| `[tech_node]` | `dram_tech_nm` (required), `near_sa_tech_nm` (`dram_tech_nm`), `peripheral_tech_nm` (`dram_tech_nm`) | Multiplies the tier-1 and tier-2 transistor area by `(near_sa_tech_nm / dram_tech_nm)^2` and `(peripheral_tech_nm / dram_tech_nm)^2`. These values change the transistor-area factor; they do not change the baseline area derived from the DRAM config's `tech_nm`. |
| `[sram]` | `eq_tr_per_bit_1rw` (6), `eq_tr_per_bit_2r1w` (10) | Equivalent transistors per SRAM bit |
| `[route_complexity]` | `route_weight` (required) | Experimental routing term (see [experimental.md](experimental.md)) |

The sections `[linear_model]` and `[flat_model]` of earlier versions are rejected with a pointer to their replacements.

### Shipped calibration configs

| Config | Content |
|--------|---------|
| `calib_tier2_6x.cfg` | `[tr_ratio_scale] tier2 = 6.0` |
| `calib_tech_AiM.cfg` | `[tech_node] dram_tech_nm = 18`, `peripheral_tech_nm = 50` |
| `calib_route_0p5GHz.cfg` | `[route_complexity] route_weight = 1.057` |
| `calib_route_1GHz.cfg` | `[route_complexity] route_weight = 0.956` |

## Command-Line Options

`pim_area.py` analyzes one design on one DRAM specification.

| Option | Default | Meaning |
|--------|---------|---------|
| `-dram_spec FILE` | required | DRAM config (`.cfg`) or CACTI result (`.json`) |
| `-pim_spec FILE` | required | PIM config |
| `-yosys_results FILE` | `yosys_analysis.log` next to the DRAM spec, if present | Yosys transistor counts. Make and the tests pass `results/analysis/yosys_analysis.log`. |
| `-salp N\|half\|full` | `1` | Subarray-level parallelism: the number of PIM-enabled subarrays per bank whose local hardware is counted. Values above half the subarrays are accepted with an open-bitline warning. |
| `--tr_ratio X` | see [model.md](model.md) | In the default model, effective occupied area per transistor, including aggregate routing, spacing, and whitespace, in multiples of one 1T1C cell area; applies to both tiers. The experimental route-complexity model adds routing separately. |
| `--tr_ratio_t1 X`, `--tr_ratio_t2 X` | | `tr_ratio` for one tier, overriding `--tr_ratio` |
| `--calib FILE` | none | Calibration config, repeatable |
| `--rows N`, `--bitlines N` | DRAM config | Subarray-shape override (generic DRAM configs only) |
| `--keep subarrays\|capacity` | `subarrays` | Quantity kept fixed by the shape override |
| `--mem_cell_ff N` | `6` | Cell area in F^2 for CACTI results, scaled from CACTI's 4 F^2. Ignored for DRAM configs. |
| `-o FILE` | stdout | Text report |
| `--json FILE` | none | All inputs and results as JSON |

`make analyze-pim-single` wraps one call. Its variables are `PIM`, `DRAM`, `SALP`, `TR_RATIO`, `TR_RATIO_T1`, `TR_RATIO_T2`, `ROWS`, `BITLINES`, `KEEP`, `CALIB` (names in `configs/calibration/`), and `MEM_CELL_FF`, with defaults in `Makefile.inc`. `DRAM=<name>` selects `configs/dram/<name>.cfg` if it exists and `results/cacti/<name>.json` otherwise.
