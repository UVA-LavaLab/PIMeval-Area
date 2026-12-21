# PIMeval-Area - Top-level Makefile
#
# Builds the third-party tools (CACTI, Yosys) out of tree into build/ and runs
# the PIM area flow (flow.mk) with outputs in results/.
#
# Usage: make help
#
# Variables on the command line are passed to the flow, e.g.
#   make analyze-pim-single PIM=pim_Fulcrum_int DRAM=dram_DDR4_4Gb_x8 SALP=16

REPO_ROOT   := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
THIRD_PARTY := $(REPO_ROOT)/third_party
CACTI_DIR   := $(THIRD_PARTY)/cacti
YOSYS_DIR   := $(THIRD_PARTY)/yosys

BUILD_DIR   := $(REPO_ROOT)/build
CACTI_BUILD := $(BUILD_DIR)/cacti
YOSYS_BUILD := $(BUILD_DIR)/yosys

CACTI_BIN   := $(CACTI_BUILD)/cacti
YOSYS_BIN   := $(YOSYS_BUILD)/yosys
CACTI       := $(CACTI_BUILD)/cacti.sh
YOSYS       := $(YOSYS_BIN)

# CACTI build flavor: dbg (-O0, upstream default) or opt (-O3)
CACTI_TAG ?= dbg

JOBS ?= $(shell getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)

.PHONY: all help submodules tools build-cacti build-yosys clean clean-tools

all: run-yosys analyze-yosys test

help:
	@echo "PIMeval-Area Makefile"
	@echo ""
	@echo "Setup:"
	@echo "  make submodules           - git submodule update --init --recursive"
	@echo "  make tools                - Build CACTI and Yosys into build/ (JOBS=$(JOBS))"
	@echo "  make build-cacti          - Build CACTI only (CACTI_TAG=dbg|opt)"
	@echo "  make build-yosys          - Build Yosys only (includes yosys-abc)"
	@echo ""
	@echo "Run (Python 3 environment required; missing tools are built first):"
	@echo "  make                      - Run Yosys, its analysis, and 'make test' (no CACTI)"
	@echo "  make run-yosys            - Synthesize all RTL modules in rtl/"
	@echo "  make run-yosys-<fam>/<m>  - Synthesize one module, e.g. run-yosys-aim/aim_bf16_mul"
	@echo "  make analyze-yosys        - Transistor counts and netlist features from Yosys"
	@echo "  make test                 - Run the tests and studies in tests/ except cacti_reference;"
	@echo "                              data in tests/<name>/outputs/ (runs.csv, components.csv)"
	@echo "  make test-<name>          - Run one, e.g. test-paper_setups, test-whatif_salp"
	@echo "  make analyze-pim-single PIM=<cfg> DRAM=<dram cfg or cacti_*> SALP=<n>"
	@echo ""
	@echo "Optional CACTI flow:"
	@echo "  make cacti                - Run CACTI, analyze its DRAM and SRAM results, run test-cacti_reference"
	@echo "  make run-cacti            - Run CACTI on all configs/cacti/*.cfg"
	@echo "  make analyze-cacti        - Convert CACTI logs to JSON"
	@echo "  make analyze-sram         - Compare SRAM area across port configurations"
	@echo ""
	@echo "analyze-pim-single parameters:"
	@echo "  SALP=<half|full|N>        - Subarray-level parallelism (default: $(SALP))"
	@echo "  TR_RATIO, TR_RATIO_T1/T2  - Logic transistor area / 1T1C cell area (default: 30)"
	@echo "  ROWS, BITLINES, KEEP      - What-if subarray shape; KEEP=subarrays|capacity"
	@echo "  Optional:"
	@echo "  CALIB=\"<name> ...\"        - Calibration configs in configs/calibration/ (default: none)"
	@echo "  MEM_CELL_FF=<4|6>         - CACTI 1T1C cell area in F^2; 4=CACTI default, 6=commodity DRAM (default: $(MEM_CELL_FF))"
	@echo ""
	@echo "Clean:"
	@echo "  make clean                - Remove results/ and tests/*/outputs/"
	@echo "  make clean-tools          - Remove build/"

submodules:
	git -C $(REPO_ROOT) submodule sync --recursive
	git -C $(REPO_ROOT) submodule update --init --recursive

tools: build-cacti build-yosys

# cacti.mk builds into obj_$(TAG)/ relative to the current directory, so run it
# from build/cacti with VPATH pointing at the sources. CACTI reads tech_params/
# and contention.dat from its working directory, and cacti.sh cds to its own
# directory, so build/cacti gets its own copy of cacti.sh plus data links.
build-cacti:
	@mkdir -p $(CACTI_BUILD)/obj_$(CACTI_TAG)
	$(MAKE) -C $(CACTI_BUILD) -f $(CACTI_DIR)/cacti.mk TAG=$(CACTI_TAG) VPATH=$(CACTI_DIR) -j$(JOBS)
	@ln -sfn $(CACTI_DIR)/tech_params $(CACTI_BUILD)/tech_params
	@ln -sf $(CACTI_DIR)/contention.dat $(CACTI_BUILD)/contention.dat
	@cp -f $(CACTI_DIR)/cacti.sh $(CACTI_BUILD)/cacti.sh

build-yosys:
	@mkdir -p $(YOSYS_BUILD)
	$(MAKE) -C $(YOSYS_BUILD) -f $(YOSYS_DIR)/Makefile -j$(JOBS)

# Flow rules depend on these order-only, so a run builds a missing tool but
# does not pay for Yosys's up-to-date scan. Rerun 'make tools' after updating
# a submodule.
$(CACTI_BIN):
	$(MAKE) build-cacti

$(YOSYS_BIN):
	$(MAKE) build-yosys

include $(REPO_ROOT)/flow.mk

clean:
	rm -rf $(RESULTS_DIR) $(TESTS_DIR)/*/outputs

clean-tools:
	rm -rf $(BUILD_DIR)
