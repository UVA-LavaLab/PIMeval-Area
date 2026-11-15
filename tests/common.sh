#!/usr/bin/env bash
# tests/common.sh - Shared helpers for tests/<name>/run.sh
# Author: Deyuan Guo
# Date: 11/14/2026
#
# Source this from a test's run.sh. It provides:
#   group <tag>             Tag the following runs (one report section per tag)
#   run <name> <args...>    One pim_area.py run: outputs/<name>.log (report)
#                           and outputs/<name>.json (all inputs and results)
#   run_fails <name> <regex> <args...>
#                           A pim_area.py run that must fail with a matching error
#   expect <name> <regex>   Fail unless outputs/<name>.log has a matching line
#   summarize               Area Summary of every run -> outputs/summary.txt
#   report                  pim_report_generator.py table -> outputs/report.txt
#   collect                 All runs -> outputs/runs.csv (one row per run) and
#                           outputs/components.csv (one row per run and component)
# and the paths REPO_ROOT, CONFIGS, CACTI_RESULTS. Every run gets
# -yosys_results $YOSYS_RESULTS (default: results/analysis/yosys_analysis.log).
# outputs/ is recreated on each run.

set -euo pipefail

TEST_DIR=$(cd "$(dirname "${BASH_SOURCE[1]}")" && pwd)
REPO_ROOT=$(cd "$TEST_DIR/../.." && pwd)
CONFIGS=$REPO_ROOT/configs
CACTI_RESULTS=$REPO_ROOT/results/cacti
YOSYS_RESULTS=${YOSYS_RESULTS:-$REPO_ROOT/results/analysis/yosys_analysis.log}
OUT_DIR=$TEST_DIR/outputs
RESULTS_LOG=$OUT_DIR/results.log    # all runs in order, with group tags

if [ ! -f "$YOSYS_RESULTS" ]; then
    echo "Missing $YOSYS_RESULTS (run 'make analyze-yosys')" >&2
    exit 1
fi
rm -rf "$OUT_DIR"
mkdir -p "$OUT_DIR"
: > "$RESULTS_LOG"
: > "$OUT_DIR/runs.tsv"
RUN_NAMES=()
CURRENT_GROUP=""

group() {
    CURRENT_GROUP=$1
    echo "# GROUP: $1" >> "$RESULTS_LOG"
}

run() {
    local name=$1
    shift
    local log=$OUT_DIR/$name.log
    if [ -e "$log" ]; then
        echo "Duplicate run name: $name" >&2
        exit 1
    fi
    echo "  -> $name"
    if ! python3 "$REPO_ROOT/pim_area.py" -yosys_results "$YOSYS_RESULTS" \
            --json "$OUT_DIR/$name.json" "$@" > "$log" 2>&1; then
        cat "$log" >&2
        exit 1
    fi
    cat "$log" >> "$RESULTS_LOG"
    echo "" >> "$RESULTS_LOG"
    printf '%s\t%s\n' "$name" "$CURRENT_GROUP" >> "$OUT_DIR/runs.tsv"
    RUN_NAMES+=("$name")
}

run_fails() {
    local name=$1 pattern=$2
    shift 2
    local log=$OUT_DIR/$name.log
    if [ -e "$log" ]; then
        echo "Duplicate run name: $name" >&2
        exit 1
    fi
    echo "  -> $name (expects an error)"
    if python3 "$REPO_ROOT/pim_area.py" -yosys_results "$YOSYS_RESULTS" "$@" > "$log" 2>&1; then
        echo "FAIL $name: the run succeeded" >&2
        exit 1
    fi
    if ! grep -Eq -- "$pattern" "$log"; then
        cat "$log" >&2
        echo "FAIL $name: no error matching '$pattern'" >&2
        exit 1
    fi
}

expect() {
    if ! grep -Eq -- "$2" "$OUT_DIR/$1.log"; then
        echo "FAIL $1: no line matching '$2'" >&2
        exit 1
    fi
}

summarize() {
    local out=$OUT_DIR/summary.txt
    printf "%-40s %10s %10s %10s\n" "Run" "SA (%)" "Bank (%)" "Die (%)" > "$out"
    local name
    for name in "${RUN_NAMES[@]}"; do
        awk -v name="$name" '
            $1 ~ /^(Subarray|Bank|Die)$/ && NF == 5 { pct[$1] = $5 }
            END { printf "%-40s %10s %10s %10s\n", name, pct["Subarray"], pct["Bank"], pct["Die"] }
        ' "$OUT_DIR/$name.log" >> "$out"
    done
    echo "  Summary: $out"
}

report() {
    python3 "$REPO_ROOT/pimarea/pim_report_generator.py" "$RESULTS_LOG" -o "$OUT_DIR/report.txt" > /dev/null
    echo "  Report:  $OUT_DIR/report.txt"
}

collect() {
    python3 "$REPO_ROOT/pimarea/pim_results_collector.py" "$OUT_DIR" > /dev/null
    echo "  Data:    $OUT_DIR/runs.csv, components.csv"
}
