# PIM Area Model - Makefile
# deyuan, 02/15/2026
#
# Usage:
#   make           - Run all: CACTI, Yosys, and analysis
#   make cacti     - Run CACTI on all configs
#   make yosys     - Run Yosys synthesis on all RTL modules
#   make analyze   - Run analysis scripts on results
#   make clean     - Remove all generated files

# Absolute path to git repo root
REPO_ROOT := $(shell git rev-parse --show-toplevel 2>/dev/null)

ifndef REPO_ROOT
$(error "Not inside a git repository")
endif

# Tools
CACTI      := $(REPO_ROOT)/cacti/cacti.sh
YOSYS      := $(REPO_ROOT)/yosys/yosys

# Directories (relative to src/)
SRC_DIR          := $(REPO_ROOT)/src
PIM_RTL_DIR      := $(SRC_DIR)/pim_rtl
SCRIPTS_DIR      := $(SRC_DIR)/scripts
CACTI_CFG_DIR    := $(SRC_DIR)/configs_cacti
CACTI_OUT_DIR    := $(SRC_DIR)/results_cacti
YOSYS_OUT_DIR    := $(SRC_DIR)/results_yosys
ANALYSIS_OUT_DIR := $(SRC_DIR)/results_analysis

# =============================================================================
# CACTI Configuration
# =============================================================================
CACTI_CONFIGS := $(wildcard $(CACTI_CFG_DIR)/*.cfg)
CACTI_LOGS    := $(patsubst $(CACTI_CFG_DIR)/%.cfg,$(CACTI_OUT_DIR)/%.log,$(CACTI_CONFIGS))
CACTI_RESULTS := $(patsubst $(CACTI_CFG_DIR)/%.cfg,$(CACTI_OUT_DIR)/%.results.txt,$(CACTI_CONFIGS))

# =============================================================================
# Yosys RTL Modules (explicit list, in order for analysis output)
# =============================================================================
RTL_MODULES := \
    single_latch \
    single_dff \
    drisa_1t1c_nor \
    drisa_1t1c_mixed \
    full_adder_32bit \

YOSYS_LOGS  := $(foreach m,$(RTL_MODULES),$(YOSYS_OUT_DIR)/$(m)/yosys.log)
YOSYS_BLIFS := $(foreach m,$(RTL_MODULES),$(YOSYS_OUT_DIR)/$(m)/yosys.blif)

# =============================================================================
# Phony Targets
# =============================================================================
.PHONY: all cacti yosys analyze clean clean-cacti clean-yosys clean-analysis help

# Default: run everything
all: cacti yosys analyze

help:
	@echo "PIM Area Model Makefile"
	@echo ""
	@echo "Targets:"
	@echo "  make         - Run all: CACTI, Yosys, and analysis"
	@echo "  make cacti   - Run CACTI on all configs"
	@echo "  make yosys   - Run Yosys synthesis on all RTL modules"
	@echo "  make analyze - Run analysis scripts on results"
	@echo "  make clean   - Remove all generated files"
	@echo ""
	@echo "Individual modules:"
	@echo "  make yosys-<module>  - Synthesize a single module"
	@echo "  make cacti-<config>  - Run CACTI on a single config"

# =============================================================================
# CACTI Rules
# =============================================================================
cacti: $(CACTI_LOGS)

$(CACTI_OUT_DIR)/%.log: $(CACTI_CFG_DIR)/%.cfg
	@echo "==> CACTI: $*"
	@mkdir -p $(CACTI_OUT_DIR)
	cd $(CACTI_CFG_DIR) && $(CACTI) -infile $*.cfg -print_tech_params > $(CACTI_OUT_DIR)/$*.log 2>&1

# Analyze CACTI results (generates .log and .json files)
$(CACTI_OUT_DIR)/%.results.log $(CACTI_OUT_DIR)/%.results.json: $(CACTI_OUT_DIR)/%.log
	@python3 $(SCRIPTS_DIR)/analyze_cacti_results.py $< -o $(CACTI_OUT_DIR)/$*.results

# =============================================================================
# Yosys Rules
# =============================================================================
yosys: $(YOSYS_BLIFS)

# Pattern rule for Yosys synthesis
$(YOSYS_OUT_DIR)/%/yosys.blif: $(PIM_RTL_DIR)/%/*.v $(PIM_RTL_DIR)/%/synth.ys
	@echo "==> Yosys: $*"
	@mkdir -p $(YOSYS_OUT_DIR)/$*
	cd $(PIM_RTL_DIR)/$* && $(YOSYS) -s synth.ys 2>&1 | tee $(YOSYS_OUT_DIR)/$*/yosys.log

# Convenience target for individual modules
yosys-%:
	@$(MAKE) $(YOSYS_OUT_DIR)/$*/yosys.blif

# =============================================================================
# Analysis Rules
# =============================================================================
analyze: analyze-cacti analyze-yosys

analyze-cacti: $(CACTI_LOGS)
	@echo "=== CACTI Analysis ==="
	@for log in $(CACTI_LOGS); do \
		name=$$(basename $$log .log); \
		python3 $(SCRIPTS_DIR)/analyze_cacti_results.py $$log -o $(CACTI_OUT_DIR)/$$name.results 2>/dev/null || echo "[$$name: No results]"; \
	done

analyze-yosys: $(YOSYS_BLIFS)
	@echo "=== Yosys Transistor Analysis ==="
	@python3 $(SCRIPTS_DIR)/analyze_yosys_stats.py $(foreach m,$(RTL_MODULES),$(YOSYS_OUT_DIR)/$(m))

# =============================================================================
# Clean
# =============================================================================
clean:
	rm -rf $(CACTI_OUT_DIR)
	rm -rf $(YOSYS_OUT_DIR)
	rm -rf $(ANALYSIS_OUT_DIR)

clean-cacti:
	rm -rf $(CACTI_OUT_DIR)

clean-yosys:
	rm -rf $(YOSYS_OUT_DIR)

clean-analysis:
	rm -rf $(ANALYSIS_OUT_DIR)
