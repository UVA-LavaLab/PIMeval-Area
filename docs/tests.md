# Tests and Studies

All batch runs are organized as tests. Each test is a folder `tests/<name>/` with a script `run.sh` and a generated folder `outputs/`, which is git-ignored and recreated on every run. A test either checks expected values (`sram_model`) or collects data for a study (all others).

## Running

```bash
make test                     # All tests except cacti_reference
make test-<name>              # One test, for example make test-whatif_salp
make cacti                    # Optional CACTI flow, including test-cacti_reference
```

Every test depends on the Yosys transistor counts (`make analyze-yosys`), which make runs first. A test script can also be run directly with `tests/<name>/run.sh` once `results/analysis/yosys_analysis.log` exists. The environment variable `YOSYS_RESULTS` selects another Yosys results file. A test stops at the first failing run and prints its log.

## Shipped Tests

| Test | Content | Runs |
|------|---------|------|
| `paper_setups` | Each design on its own publication's DRAM config and SALP, with tr_ratio 20, 30, and 40. FlexiDRAM has no published organization and ReDRAM no published SALP, so both are omitted. | 27 |
| `unified_bank` | All designs on `dram_DDR4_4Gb_x8` at SALP 1, with tr_ratio 20, 30, and 40 | 36 |
| `whatif_drisa_rows` | The three DRISA variants on `dram_DRISA_4Gb` with 128 to 4096 rows per subarray, with tr_ratio 20, 30, and 40 | 81 |
| `whatif_salp` | Subarray-level designs with 1 to 32 PIM-enabled subarrays per bank on `dram_DDR4_4Gb_x8`, with tr_ratio 30. The open-bitline limit of 16 is included, and 32 is a full-bank reference. BankLevel and AiM run at SALP 1. | 56 |
| `whatif_tier2` | All designs with tier-1 tr_ratio 30 and tier-2 tr_ratio 30 to 120, at SALP 1 and 16 | 100 |
| `whatif_aim_tech` | AiM on the generic 22 nm DRAM baseline, with the transistor-area technology factor using an 18 nm DRAM reference and tier-2 logic swept from 18 to 50 nm, with tr_ratio 20, 30, and 40 | 15 |
| `sram_model` | SRAM component area, the `[sram]` override, and SRAM config errors, on a toy config | 2 |
| `cacti_reference` | Optional CACTI flow: each publication's CACTI config, the CACTI DDR4 8Gb x16 baseline, and a SALP sweep, with `calib_tier2_6x` and `calib_tech_AiM` | 39 |

The header comment of each `run.sh` describes its setup and its run names.

## Outputs

Each test writes the following files to `tests/<name>/outputs/`.

| File | Content |
|------|---------|
| `<run>.log` | Text report of one run |
| `<run>.json` | All inputs and results of one run (`pim_area.py --json`) |
| `results.log` | All reports in run order, with `# GROUP: <tag>` lines |
| `summary.txt` | Subarray, bank, and die overhead (%) of every run, one line per run |
| `report.txt` | One table per group (`pimarea/pim_report_generator.py`) |
| `runs.csv` | One row per run (`pimarea/pim_results_collector.py`) |
| `components.csv` | One row per run and PIM component |
| `runs.tsv` | Run names and groups, read by `collect` |

### `runs.csv` columns

| Group | Columns |
|-------|---------|
| Inputs | `run`, `group`, `pim_name`, `pim_spec`, `dram_spec`, `dram_source`, `calib`, `org_override`, `salp`, `salp_str` |
| DRAM | `tech_nm`, `capacity_Gb`, `num_banks`, `subarrays_per_bank`, `rows_per_subarray`, `bitlines_per_subarray`, `cell_area_F2`, `cell_area_um2` |
| Transistor model, per tier | `tr_ratio_t*`, `tr_source_t*`, `scale_t*`, `tech_factor_t*`, `effective_ratio_t*` (`R[tier]`), `sram_eq_tr_1rw`, `sram_eq_tr_2r1w` |
| Added transistors | `tr_per_bl_<category>` and `tr_per_bl_subarray_level` (subarray-level transistors per bitline), `tr_per_bl_bank_level` (bank-level transistors per bank divided by bitlines per subarray), `tr_per_bank_tier1`, `tr_per_bank_tier2`, `tr_per_bank_total` (at the run's SALP), `tier2_share` |
| Area | `<scope>_baseline_um2`, `<scope>_pim_um2`, `<scope>_pct` for `subarray`, `bank`, and `die` |

For bank-level PIM, the `subarray_*` area columns report the one-subarray-equivalent cost: the complete bank-level unit is attributed to one active subarray under the SALP-1 comparison convention. The `bank_*` and `die_*` columns count that unit once per bank against the physical bank and die baselines.

### `components.csv` columns

Each row repeats `run`, `group`, `pim_name`, `dram_spec`, `salp`, `effective_ratio_t1`, and `effective_ratio_t2`, followed by the component fields.

| Column | Meaning |
|--------|---------|
| `name`, `type`, `tier`, `category` | As in the PIM config |
| `level` | `subarray` or `bank` |
| `source` | `rtl`, `count`, `sram`, or `dcc` |
| `rtl_module`, `seq_transistors` | Yosys module and its sequential transistors |
| `sram_bits`, `sram_ports` | SRAM declaration |
| `transistors_per_instance` | `N_T` |
| `instances` | Instances per subarray, or per bank for bank-level components (per die for `num_features_per_rank`) |
| `instances_per_subarray` | Instances attributed to one subarray. For bank-level components, this is the complete per-bank count under the one-subarray-equivalent convention. |
| `transistors_per_subarray`, `transistors_per_bitline`, `transistors_per_bank` | Added transistors at each scope. Bank-level components attribute their complete per-bank hardware to one active subarray and count it once per bank. |
| `area_um2_per_subarray`, `pct_of_subarray` | One-subarray component area and percentage. For bank-level components, these are one-subarray-equivalent values. |
| `note` | Source annotation from the report |

Floating-point values are rounded to 10 significant digits. The definitions of the overheads are in [model.md](model.md).

## Writing a Test

A test script sources `tests/common.sh`, which sets `REPO_ROOT`, `CONFIGS`, `CACTI_RESULTS`, `TEST_DIR`, and `OUT_DIR`, and recreates `outputs/`. It provides the following helpers.

| Helper | Effect |
|--------|--------|
| `group <tag>` | Tags the following runs. Each tag becomes one table in `report.txt` and one value of the `group` column. |
| `run <name> <args...>` | Runs `pim_area.py` with the given arguments, plus the Yosys results and `--json`. Run names must be unique within a test. |
| `run_fails <name> <regex> <args...>` | Requires the run to fail with output that matches the extended regular expression |
| `expect <name> <regex>` | Requires a line of `<name>.log` to match the extended regular expression |
| `summarize` | Writes `summary.txt` |
| `report` | Writes `report.txt` |
| `collect` | Writes `runs.csv` and `components.csv` |

A minimal study:

```bash
#!/usr/bin/env bash
# tests/my_study/run.sh - Fulcrum INT at three SALP values
source "$(dirname "$0")/../common.sh"

DRAM="-dram_spec $CONFIGS/dram/dram_DDR4_4Gb_x8.cfg"
group salp
for k in 1 4 16; do
    run Fulcrum_int_k$k $DRAM -pim_spec "$CONFIGS/pim/pim_Fulcrum_int.cfg" -salp $k --tr_ratio 30
done

summarize
report
collect
```

A new folder with a `run.sh` is picked up by `make test` and gets a `make test-<name>` target automatically. Generated inputs, such as calibration configs for a sweep, belong in `$OUT_DIR` (see `tests/whatif_aim_tech/run.sh`).
