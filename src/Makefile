# PIM Area Model - Makefile
# Author: Deyuan Guo
# Date: 02/15/2026
#
# Usage:
#   make              - Run all: CACTI, Yosys, analysis, SRAM, and PIM area
#   make cacti        - Run CACTI on all configs
#   make yosys        - Run Yosys synthesis on all RTL modules
#   make analyze      - Run CACTI and Yosys analysis scripts
#   make analyze-sram - Compare SRAM area across port configurations
#   make analyze-pim  - Run all predefined PIM area analyses
#   make clean        - Remove all generated files

# Absolute path to git repo root
REPO_ROOT := $(shell git rev-parse --show-toplevel 2>/dev/null)

ifndef REPO_ROOT
$(error "Not inside a git repository")
endif

# Tools (built by the top-level Makefile into build/)
BUILD_DIR  ?= $(REPO_ROOT)/build
CACTI      := $(BUILD_DIR)/cacti/cacti.sh
YOSYS      := $(BUILD_DIR)/yosys/yosys

# Directories (relative to src/)
SRC_DIR          := $(REPO_ROOT)/src
PIM_RTL_DIR      := $(SRC_DIR)/pim_rtl
SCRIPTS_DIR      := $(SRC_DIR)/scripts
CACTI_CFG_DIR    := $(SRC_DIR)/configs_cacti
PIM_CFG_DIR      := $(SRC_DIR)/configs_pim_arch
CACTI_OUT_DIR    := $(SRC_DIR)/results_cacti
YOSYS_OUT_DIR    := $(SRC_DIR)/results_yosys
ANALYSIS_OUT_DIR := $(SRC_DIR)/results_analysis

# =============================================================================
# CACTI Configuration
# =============================================================================
CACTI_CONFIGS := $(wildcard $(CACTI_CFG_DIR)/*.cfg)
CACTI_LOGS    := $(patsubst $(CACTI_CFG_DIR)/%.cfg,$(CACTI_OUT_DIR)/%.log,$(CACTI_CONFIGS))

# =============================================================================
# Include configuration lists (RTL modules, PIM analyses)
# =============================================================================
include $(SRC_DIR)/Makefile.inc

YOSYS_LOGS  := $(foreach m,$(RTL_MODULES),$(YOSYS_OUT_DIR)/$(m)/yosys.log)
YOSYS_BLIFS := $(foreach m,$(RTL_MODULES),$(YOSYS_OUT_DIR)/$(m)/yosys.blif)

# =============================================================================
# Phony Targets
# =============================================================================
.PHONY: all cacti yosys analyze analyze-cacti analyze-yosys analyze-sram analyze-pim analyze-pim-single clean clean-cacti clean-yosys clean-analysis help

# Default: run everything
all: cacti yosys analyze analyze-sram analyze-pim

help:
	@echo "PIM Area Model Makefile"
	@echo ""
	@echo "Targets:"
	@echo "  make              - Run all: CACTI, Yosys, and analysis"
	@echo "  make cacti        - Run CACTI on all configs"
	@echo "  make yosys        - Run Yosys synthesis on all RTL modules"
	@echo "  make analyze      - Run CACTI and Yosys analysis scripts"
	@echo "  make analyze-sram - Compare SRAM area across port configurations"
	@echo "  make analyze-pim  - Run all predefined PIM area analyses"
	@echo "  make clean        - Remove all generated files"
	@echo ""
	@echo "PIM Area Analysis:"
	@echo "  make analyze-pim        - Run all predefined configs (-> results_analysis/pim_area_results.log)"
	@echo "  make analyze-pim-single PIM=<cfg> DRAM=<cacti> SALP=<n>  - Run single config"
	@echo ""
	@echo "PIM Analysis Parameters (can override on command line):"
	@echo "  PIM_SALP=<half|full|N>      - Subarray-level parallelism (default: half)"
	@echo "  MODEL_CONFIG=<path>         - Area model config file (default: configs_model/area_model_optimistic.cfg)"
	@echo "  MEM_CELL_FF=<4|6>           - 1T1C cell area in F^2; 4=CACTI default, 6=commodity DRAM (default: 6)"
	@echo ""
	@echo "  Example: make analyze-pim PIM_SALP=full MODEL_CONFIG=configs_model/area_model_pessimistic.cfg"
	@echo ""
	@echo "Individual modules:"
	@echo "  make yosys-<family>/<module>  - Synthesize a single RTL block (e.g. yosys-aim/aim_bf16_mul)"

# =============================================================================
# CACTI Rules
# =============================================================================
cacti: $(CACTI_LOGS)

$(CACTI_OUT_DIR)/%.log: $(CACTI_CFG_DIR)/%.cfg
	@echo "==> CACTI: $*"
	@mkdir -p $(CACTI_OUT_DIR)
	@cd $(CACTI_CFG_DIR) && $(CACTI) -infile $*.cfg -print_tech_params -print_decoder_breakdown > $(CACTI_OUT_DIR)/$*.log 2>&1

# =============================================================================
# Yosys Rules
# =============================================================================
yosys: $(YOSYS_BLIFS)

# Pattern rule for Yosys synthesis
$(YOSYS_OUT_DIR)/%/yosys.blif: $(PIM_RTL_DIR)/%/*.v $(PIM_RTL_DIR)/%/synth.ys
	@echo "==> Yosys: $*"
	@mkdir -p $(YOSYS_OUT_DIR)/$*
	@cd $(PIM_RTL_DIR)/$* && $(YOSYS) -s synth.ys > $(YOSYS_OUT_DIR)/$*/yosys.log 2>&1

# Convenience target for individual modules
yosys-%:
	@$(MAKE) $(YOSYS_OUT_DIR)/$*/yosys.blif

# =============================================================================
# Analysis Rules
# =============================================================================
analyze: analyze-cacti analyze-yosys

ANALYZE_CACTI_LOG := $(ANALYSIS_OUT_DIR)/analyze_cacti.log

analyze-cacti: $(CACTI_LOGS)
	@echo "=== CACTI Analysis ==="
	@mkdir -p $(ANALYSIS_OUT_DIR)
	@rm -f $(ANALYZE_CACTI_LOG)
	@for log in $(CACTI_LOGS); do \
		name=$$(basename $$log .log); \
		echo "  -> $$name"; \
		python3 $(SCRIPTS_DIR)/analyze_cacti_results.py $$log -o $(ANALYSIS_OUT_DIR)/$$name >> $(ANALYZE_CACTI_LOG) 2>&1 || echo "[$$name: No results]" >> $(ANALYZE_CACTI_LOG); \
	done
	@echo "  Log: $(ANALYZE_CACTI_LOG)"

YOSYS_ANALYSIS_LOG := $(ANALYSIS_OUT_DIR)/yosys_analysis.log

analyze-yosys: $(YOSYS_BLIFS)
	@echo "=== Yosys Analysis (transistors + netlist features) ==="
	@mkdir -p $(ANALYSIS_OUT_DIR)
	@python3 $(SCRIPTS_DIR)/analyze_yosys_blif.py $(foreach m,$(RTL_MODULES),$(YOSYS_OUT_DIR)/$(m)) -o $(YOSYS_ANALYSIS_LOG)
	@echo "  Results: $(YOSYS_ANALYSIS_LOG)"

# SRAM area analysis (compare port configurations)
SRAM_CONFIGS := cacti_SRAM_1Mb_1RW cacti_SRAM_1Mb_2R1W
SRAM_LOGS    := $(foreach c,$(SRAM_CONFIGS),$(CACTI_OUT_DIR)/$(c).log)
SRAM_REPORT  := $(ANALYSIS_OUT_DIR)/sram_area_report.log

analyze-sram: $(SRAM_LOGS)
	@echo "=== SRAM Area Analysis ==="
	@mkdir -p $(ANALYSIS_OUT_DIR)
	@python3 $(SCRIPTS_DIR)/analyze_sram_area.py $(SRAM_LOGS) -o $(SRAM_REPORT)
	@echo "  Report: $(SRAM_REPORT)"

# PIM area analysis (requires CACTI and Yosys results)
# Usage:
#   make analyze-pim                    - Run all predefined PIM configs
#   make analyze-pim-single PIM=<x> DRAM=<y> SALP=<n>  - Run single config
#
# PIM analysis configurations are defined in Makefile.inc
PIM_AREA_RESULTS := $(ANALYSIS_OUT_DIR)/pim_area_results.log
PIM_AREA_REPORT  := $(ANALYSIS_OUT_DIR)/pim_area_report.log

# Helper macro: run a group of PIM analyses
# $(1) = list of DRAM,PIM,SALP entries, $(2) = group tag
define run_pim_group
	@echo "# GROUP: $(2)" >> $(PIM_AREA_RESULTS)
	@for cfg in $(1); do \
		dram=$$(echo $$cfg | cut -d',' -f1); \
		pim=$$(echo $$cfg | cut -d',' -f2); \
		salp=$$(echo $$cfg | cut -d',' -f3); \
		echo "  -> $$pim ($$dram, SALP=$$salp) [$(2)]"; \
		python3 $(SCRIPTS_DIR)/analyze_pim_area.py \
			-dram_spec $(ANALYSIS_OUT_DIR)/$$dram.json \
			-pim_spec $(PIM_CFG_DIR)/$$pim.cfg \
			-yosys_results $(YOSYS_ANALYSIS_LOG) \
			-salp $$salp \
			--model_config $(MODEL_CONFIG) \
			--mem_cell_ff $(MEM_CELL_FF) >> $(PIM_AREA_RESULTS) 2>&1; \
		echo "" >> $(PIM_AREA_RESULTS); \
	done
endef

analyze-pim: analyze-cacti analyze-yosys
	@echo "=== PIM Area Analysis ==="
	@mkdir -p $(ANALYSIS_OUT_DIR)
	@rm -f $(PIM_AREA_RESULTS)
	$(call run_pim_group,$(PIM_ANALYSES_ORIGINAL),original)
	$(call run_pim_group,$(PIM_ANALYSES_UNIFIED),unified)
	$(call run_pim_group,$(PIM_ANALYSES_SALP_SWEEP),salp_sweep)
	@python3 $(SCRIPTS_DIR)/generate_pim_report.py $(PIM_AREA_RESULTS) -o $(PIM_AREA_REPORT)
	@echo "  Results: $(PIM_AREA_RESULTS)"
	@echo "  Report:  $(PIM_AREA_REPORT)"

# Single PIM analysis with custom parameters
PIM  ?= pim_DRISA_1T1C_nor
DRAM ?= cacti_DDR4_4Gb_DRISA_1T1C
SALP ?= $(PIM_SALP)

PIM_AREA_SINGLE := $(ANALYSIS_OUT_DIR)/pim_area_single.log

analyze-pim-single: analyze-cacti analyze-yosys
	@echo "=== PIM Area Analysis (single) ==="
	@echo "  -> $(PIM) ($(DRAM), SALP=$(SALP))"
	@mkdir -p $(ANALYSIS_OUT_DIR)
	@python3 $(SCRIPTS_DIR)/analyze_pim_area.py \
		-dram_spec $(ANALYSIS_OUT_DIR)/$(DRAM).json \
		-pim_spec $(PIM_CFG_DIR)/$(PIM).cfg \
		-yosys_results $(YOSYS_ANALYSIS_LOG) \
		-salp $(SALP) \
		--model_config $(MODEL_CONFIG) \
		--mem_cell_ff $(MEM_CELL_FF) > $(PIM_AREA_SINGLE) 2>&1
	@echo "  Results: $(PIM_AREA_SINGLE)"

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
