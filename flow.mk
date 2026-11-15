# PIM Area Model - Analysis flow rules
# Author: Deyuan Guo
# Date: 02/15/2026
#
# Included by the top-level Makefile, which defines REPO_ROOT and the tool
# paths (CACTI, YOSYS). See 'make help' for targets.

# Directories
CONFIGS_DIR      := $(REPO_ROOT)/configs
RTL_DIR          := $(REPO_ROOT)/rtl
PIMAREA_DIR      := $(REPO_ROOT)/pimarea
PIM_AREA         := $(REPO_ROOT)/pim_area.py
CACTI_CFG_DIR    := $(CONFIGS_DIR)/cacti
DRAM_CFG_DIR     := $(CONFIGS_DIR)/dram
PIM_CFG_DIR      := $(CONFIGS_DIR)/pim
CALIB_CFG_DIR    := $(CONFIGS_DIR)/calibration
RESULTS_DIR      := $(REPO_ROOT)/results
CACTI_OUT_DIR    := $(RESULTS_DIR)/cacti
YOSYS_OUT_DIR    := $(RESULTS_DIR)/yosys
ANALYSIS_OUT_DIR := $(RESULTS_DIR)/analysis
TESTS_DIR        := $(REPO_ROOT)/tests

# =============================================================================
# CACTI Configuration
# =============================================================================
CACTI_CONFIGS := $(wildcard $(CACTI_CFG_DIR)/*.cfg)
CACTI_LOGS    := $(patsubst $(CACTI_CFG_DIR)/%.cfg,$(CACTI_OUT_DIR)/%.log,$(CACTI_CONFIGS))

# =============================================================================
# Include configuration lists (RTL modules, PIM analyses)
# =============================================================================
include $(REPO_ROOT)/Makefile.inc

YOSYS_LOGS  := $(foreach m,$(RTL_MODULES),$(YOSYS_OUT_DIR)/$(m)/yosys.log)
YOSYS_BLIFS := $(foreach m,$(RTL_MODULES),$(YOSYS_OUT_DIR)/$(m)/yosys.blif)

.PHONY: run-cacti run-yosys analyze analyze-cacti analyze-yosys analyze-sram \
        analyze-pim analyze-pim-single cacti test

# =============================================================================
# CACTI Rules
# =============================================================================
run-cacti: $(CACTI_LOGS)

# CACTI writes <infile>.out next to its input, so run it on a copy in
# results/cacti to keep configs/cacti free of outputs.
$(CACTI_OUT_DIR)/%.log: $(CACTI_CFG_DIR)/%.cfg | $(CACTI_BIN)
	@echo "==> CACTI: $*"
	@mkdir -p $(CACTI_OUT_DIR)
	@cp -f $< $(CACTI_OUT_DIR)/$*.cfg
	@cd $(CACTI_OUT_DIR) && $(CACTI) -infile $*.cfg -print_tech_params -print_decoder_breakdown > $(CACTI_OUT_DIR)/$*.log 2>&1

# =============================================================================
# Yosys Rules
# =============================================================================
run-yosys: $(YOSYS_BLIFS)

# Pattern rule for Yosys synthesis
$(YOSYS_OUT_DIR)/%/yosys.blif: $(RTL_DIR)/%/*.v $(RTL_DIR)/%/synth.ys | $(YOSYS_BIN)
	@echo "==> Yosys: $*"
	@mkdir -p $(YOSYS_OUT_DIR)/$*
	@cd $(RTL_DIR)/$* && $(YOSYS) -s synth.ys > $(YOSYS_OUT_DIR)/$*/yosys.log 2>&1

# Convenience targets for individual modules, e.g. run-yosys-aim/aim_bf16_mul.
# A static pattern rule, because make strips directories from targets matched
# against a plain run-yosys-% pattern.
RUN_YOSYS_MODULES := $(addprefix run-yosys-,$(RTL_MODULES))
.PHONY: $(RUN_YOSYS_MODULES)
$(RUN_YOSYS_MODULES): run-yosys-%: $(YOSYS_OUT_DIR)/%/yosys.blif

# =============================================================================
# Analysis Rules
# =============================================================================
analyze: analyze-yosys

ANALYZE_CACTI_LOG := $(CACTI_OUT_DIR)/analyze_cacti.log

analyze-cacti: $(CACTI_LOGS)
	@echo "=== CACTI Analysis ==="
	@rm -f $(ANALYZE_CACTI_LOG)
	@for log in $(CACTI_LOGS); do \
		name=$$(basename $$log .log); \
		echo "  -> $$name"; \
		python3 $(PIMAREA_DIR)/cacti/cacti_result_analyzer.py $$log -o $(CACTI_OUT_DIR)/$$name >> $(ANALYZE_CACTI_LOG) 2>&1 || echo "[$$name: No results]" >> $(ANALYZE_CACTI_LOG); \
	done
	@echo "  Log: $(ANALYZE_CACTI_LOG)"

YOSYS_ANALYSIS_LOG := $(ANALYSIS_OUT_DIR)/yosys_analysis.log

analyze-yosys: $(YOSYS_BLIFS)
	@echo "=== Yosys Analysis (transistors + netlist features) ==="
	@mkdir -p $(ANALYSIS_OUT_DIR)
	@python3 $(PIMAREA_DIR)/yosys_blif_analyzer.py $(foreach m,$(RTL_MODULES),$(YOSYS_OUT_DIR)/$(m)) -o $(YOSYS_ANALYSIS_LOG)
	@echo "  Results: $(YOSYS_ANALYSIS_LOG)"

# SRAM area analysis (compare port configurations)
SRAM_CONFIGS := cacti_SRAM_1Mb_1RW cacti_SRAM_1Mb_2R1W
SRAM_LOGS    := $(foreach c,$(SRAM_CONFIGS),$(CACTI_OUT_DIR)/$(c).log)
SRAM_REPORT  := $(ANALYSIS_OUT_DIR)/sram_area_report.log

analyze-sram: $(SRAM_LOGS)
	@echo "=== SRAM Area Analysis ==="
	@mkdir -p $(ANALYSIS_OUT_DIR)
	@python3 $(PIMAREA_DIR)/cacti/cacti_sram_analyzer.py $(SRAM_LOGS) -o $(SRAM_REPORT)
	@echo "  Report: $(SRAM_REPORT)"

# PIM area analysis (requires Yosys results; CACTI only for DRAM=cacti_*)
# Usage:
#   make analyze-pim                    - Run all predefined PIM configs
#   make analyze-pim-single PIM=<x> DRAM=<y> SALP=<n> [TR_RATIO=<r>] [CALIB="<a> <b>"]
#                                       - Run single config
#
# PIM analysis configurations are defined in Makefile.inc
PIM_AREA_RESULTS := $(ANALYSIS_OUT_DIR)/pim_area_results.log
PIM_AREA_REPORT  := $(ANALYSIS_OUT_DIR)/pim_area_report.log

# A DRAM name resolves to a generic DRAM config, configs/dram/<name>.cfg, if
# one exists, and otherwise to the CACTI result, results/cacti/<name>.json.
dram_spec = $(if $(wildcard $(DRAM_CFG_DIR)/$(1).cfg),$(DRAM_CFG_DIR)/$(1).cfg,$(CACTI_OUT_DIR)/$(1).json)

# Optional tr_ratio overrides (see Makefile.inc)
TR_RATIO_ARGS := $(if $(TR_RATIO),--tr_ratio $(TR_RATIO)) \
                 $(if $(TR_RATIO_T1),--tr_ratio_t1 $(TR_RATIO_T1)) \
                 $(if $(TR_RATIO_T2),--tr_ratio_t2 $(TR_RATIO_T2))

# Optional organization override for analyze-pim-single (see Makefile.inc)
ORG_ARGS := $(if $(ROWS),--rows $(ROWS)) $(if $(BITLINES),--bitlines $(BITLINES)) \
            $(if $(KEEP),--keep $(KEEP))

# Optional calibration configs (see Makefile.inc)
CALIB_ARGS := $(foreach c,$(CALIB),--calib $(CALIB_CFG_DIR)/$(c).cfg)

# Helper macro: run a group of PIM analyses on generic DRAM configs
# $(1) = list of DRAM,PIM,SALP[,CALIB+CALIB...] entries, $(2) = group tag
define run_pim_group
	@echo "# GROUP: $(2)" >> $(PIM_AREA_RESULTS)
	@for cfg in $(1); do \
		dram=$$(echo $$cfg | cut -d',' -f1); \
		pim=$$(echo $$cfg | cut -d',' -f2); \
		salp=$$(echo $$cfg | cut -d',' -f3); \
		calib_args=""; \
		for c in $$(echo $$cfg | cut -s -d',' -f4 | tr '+' ' '); do \
			calib_args="$$calib_args --calib $(CALIB_CFG_DIR)/$$c.cfg"; \
		done; \
		echo "  -> $$pim ($$dram, SALP=$$salp) [$(2)]"; \
		python3 $(PIM_AREA) \
			-dram_spec $(DRAM_CFG_DIR)/$$dram.cfg \
			-pim_spec $(PIM_CFG_DIR)/$$pim.cfg \
			-yosys_results $(YOSYS_ANALYSIS_LOG) \
			-salp $$salp \
			$(CALIB_ARGS) $$calib_args \
			--mem_cell_ff $(MEM_CELL_FF) $(TR_RATIO_ARGS) >> $(PIM_AREA_RESULTS) 2>&1; \
		echo "" >> $(PIM_AREA_RESULTS); \
	done
endef

analyze-pim: analyze-yosys
	@echo "=== PIM Area Analysis ==="
	@mkdir -p $(ANALYSIS_OUT_DIR)
	@rm -f $(PIM_AREA_RESULTS)
	$(call run_pim_group,$(PIM_ANALYSES_ORIGINAL),original)
	$(call run_pim_group,$(PIM_ANALYSES_UNIFIED),unified)
	$(call run_pim_group,$(PIM_ANALYSES_SALP_SWEEP),salp_sweep)
	@python3 $(PIMAREA_DIR)/pim_report_generator.py $(PIM_AREA_RESULTS) -o $(PIM_AREA_REPORT)
	@echo "  Results: $(PIM_AREA_RESULTS)"
	@echo "  Report:  $(PIM_AREA_REPORT)"

# Single PIM analysis with custom parameters
PIM  ?= pim_DRISA_1T1C_nor
DRAM ?= dram_DDR4_4Gb_x8
SALP ?= $(PIM_SALP)

PIM_AREA_SINGLE := $(ANALYSIS_OUT_DIR)/pim_area_single.log

analyze-pim-single: analyze-yosys $(if $(wildcard $(DRAM_CFG_DIR)/$(DRAM).cfg),,analyze-cacti)
	@echo "=== PIM Area Analysis (single) ==="
	@echo "  -> $(PIM) ($(DRAM), SALP=$(SALP))"
	@mkdir -p $(ANALYSIS_OUT_DIR)
	@python3 $(PIM_AREA) \
		-dram_spec $(call dram_spec,$(DRAM)) \
		-pim_spec $(PIM_CFG_DIR)/$(PIM).cfg \
		-yosys_results $(YOSYS_ANALYSIS_LOG) \
		-salp $(SALP) \
		$(CALIB_ARGS) $(ORG_ARGS) \
		--mem_cell_ff $(MEM_CELL_FF) $(TR_RATIO_ARGS) > $(PIM_AREA_SINGLE) 2>&1
	@echo "  Results: $(PIM_AREA_SINGLE)"

# =============================================================================
# Tests (tests/<name>/run.sh; outputs in tests/<name>/outputs/)
# =============================================================================
# Usage:
#   make test                           - Run every test
#   make test-<name>                    - Run one test, e.g. test-cacti_reference
TESTS        := $(notdir $(patsubst %/run.sh,%,$(wildcard $(TESTS_DIR)/*/run.sh)))
TEST_TARGETS := $(addprefix test-,$(TESTS))
.PHONY: $(TEST_TARGETS)

test: $(TEST_TARGETS)

$(TEST_TARGETS): test-%: analyze-yosys
	@echo "=== Test: $* ==="
	@bash $(TESTS_DIR)/$*/run.sh

test-cacti_reference: analyze-cacti

# =============================================================================
# Optional CACTI flow: CACTI DRAM and SRAM results and the CACTI reference runs
# =============================================================================
cacti: analyze-cacti analyze-sram test-cacti_reference
