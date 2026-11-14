#!/bin/bash
# Run all calibration scripts in the correct order.
# All paths are relative to this script's directory.

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "============================================"
echo " PIM Area Model Calibration"
echo "============================================"
echo ""

# 1. Fit area model at each frequency (sorted by frequency)
echo "[1/3] Fitting per-frequency area models..."
for f in $(ls dc_area/result_area_*.txt | python3 -c "
import sys, re
files = [l.strip() for l in sys.stdin]
def freq(f):
    m = re.search(r'(\d+p?\d*)GHz', f)
    return float(m.group(1).replace('p','.')) if m else 0
for f in sorted(files, key=freq):
    print(f)
"); do
    echo "  -> $f"
    python3 fit_area_model.py --dc "$f"
done
echo ""

# 2. Frequency sweep analysis
echo "[2/3] Running frequency sweep analysis..."
python3 fit_freq_scaling.py --max-freq 1.5
echo ""

# 3. ICC2 area plot
echo "[3/3] Plotting ICC2 minimum routable area..."
python3 plot_icc2_area.py
echo ""

echo "============================================"
echo " Done. Figures saved in results/calibration/"
echo "============================================"
ls -la ../../results/calibration/*.pdf 2>/dev/null || echo "  (no PDFs generated)"
