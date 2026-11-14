# PIM Area Model Calibration

Optional feature: calibration data and the standalone regression scripts that
produced the values in `configs/calibration/`. The inputs are a frozen snapshot —
the scripts read no code or data outside of this folder. Generated figures go to
`results/calibration/`.

At runtime, only the experimental route complexity model
(`route_complexity_model.py`, `[route_complexity]` in a `--calib` file) uses these
results: `route_weight` is the interconnect slope divided by the gate slope.
With it, `tr_ratio` is the transistor-only cost without routing.

## Directory Structure

```
pimarea/calibration/
├── dc_area/                  DC synthesis area results (14nm, 6 frequencies)
│   ├── result_area_0p25GHz.txt
│   ├── result_area_0p5GHz.txt
│   ├── result_area_0p75GHz.txt
│   ├── result_area_1GHz.txt
│   ├── result_area_1p25GHz.txt
│   └── result_area_1p5GHz.txt
├── icc2_area/                ICC2 minimum routable area sweep results
│   ├── sweep_results_add_int32.csv
│   └── sweep_results_bf16_mul.csv
├── yosys_features/           Yosys-derived features (transistor counts, fanout)
│   ├── yosys_analysis.log
│   └── yosys_analysis_report.log
├── route_complexity_model.py Runtime route complexity term ([route_complexity])
├── fit_area_model.py         Fit gate + interconnect regression at one frequency
├── fit_freq_scaling.py       Sweep all frequencies, compare slopes and R^2
├── plot_icc2_area.py         Plot ICC2 min routable area vs metal layers
├── run_all.sh                Run full calibration pipeline
└── README.md
```

## Data Provenance

- **DC area results**: Synopsys Design Compiler at 14nm, target frequencies
  0.25–1.5 GHz (6 points). Each file contains per-module area breakdown
  (Combinational, Noncombinational, Net_Interconnect, Total).
  Higher frequencies (1.75, 2.0 GHz) are excluded due to timing violations.

- **ICC2 area results**: Synopsys ICC2 place-and-route at 14nm, 1 GHz. Each CSV
  contains minimum routable area sweeps across metal layers (M3–M9) and aspect
  ratios (1:1, 2:1, 4:1) for `add_int32` and `bf16_mul`.

- **Yosys features**: Snapshot of `yosys_analysis.log` from the main build flow
  (`make analyze-yosys`). Contains per-module transistor counts and netlist
  complexity metrics including `Sum FO^2 Capped` (Σ min(fanout, 16)²) used as
  the interconnect regression feature.

## Model

The area model uses two no-intercept linear regressions:

- **Gate area** = α · Yosys transistor count
- **Interconnect area** = β · Σ min(fanout, 16)²

DC results at 14nm are scaled to 22nm via (22/14)² ≈ 2.469.

## Usage

```bash
cd pimarea/calibration
./run_all.sh
```

Or run individual scripts:

```bash
# Fit at 1 GHz (default)
python3 fit_area_model.py

# Fit at a specific frequency
python3 fit_area_model.py --dc dc_area/result_area_0p75GHz.txt

# Frequency sweep with max freq filter
python3 fit_freq_scaling.py --max-freq 1.5

# ICC2 area plot
python3 plot_icc2_area.py
```

Output figures are saved to `results/calibration/` at the repo root.
