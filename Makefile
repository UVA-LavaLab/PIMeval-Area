# PIMarea - Top-level Makefile
#
# Builds the third-party tools (CACTI, Yosys) out of tree into build/ and runs
# the PIM area flow in src/. The submodules under third_party/ stay clean.
#
# Usage:
#   make                 - Build tools, then run the full PIMarea flow
#   make submodules      - Initialize and sync third_party submodules
#   make tools           - Build CACTI and Yosys into build/ (incremental)
#   make cacti           - Build CACTI into build/cacti
#   make yosys           - Build Yosys (includes yosys-abc) into build/yosys
#   make pimarea         - Run the full PIMarea flow (src/Makefile 'all')
#   make pimarea-<tgt>   - Run any src/Makefile target, e.g. pimarea-analyze-pim
#   make clean           - Remove PIMarea results
#   make clean-tools     - Remove build/
#
# Variables on the command line are passed through to src/, e.g.
#   make pimarea-analyze-pim-single PIM=pim_Fulcrum_int DRAM=cacti_DDR4_8Gb_x16_3200 SALP=16

REPO_ROOT   := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
THIRD_PARTY := $(REPO_ROOT)/third_party
CACTI_DIR   := $(THIRD_PARTY)/cacti
YOSYS_DIR   := $(THIRD_PARTY)/yosys
SRC_DIR     := $(REPO_ROOT)/src

BUILD_DIR   := $(REPO_ROOT)/build
CACTI_BUILD := $(BUILD_DIR)/cacti
YOSYS_BUILD := $(BUILD_DIR)/yosys

CACTI_BIN   := $(CACTI_BUILD)/cacti
YOSYS_BIN   := $(YOSYS_BUILD)/yosys
YOSYS_ABC   := $(YOSYS_BUILD)/yosys-abc

# CACTI build flavor: dbg (-O0, upstream default) or opt (-O3)
CACTI_TAG ?= dbg

JOBS ?= $(shell getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)

.PHONY: all help submodules tools cacti yosys check-tools pimarea pimarea-% \
        clean clean-tools clean-cacti clean-yosys

all:
	$(MAKE) tools
	$(MAKE) pimarea

help:
	@echo "PIMarea top-level Makefile"
	@echo ""
	@echo "Setup:"
	@echo "  make submodules      - git submodule update --init --recursive"
	@echo "  make tools           - Build CACTI and Yosys into build/ (JOBS=$(JOBS))"
	@echo "  make cacti | yosys   - Build one tool (CACTI_TAG=dbg|opt for CACTI)"
	@echo ""
	@echo "Run (Python 3 environment required):"
	@echo "  make pimarea         - Full flow: CACTI, Yosys, analysis, SRAM, PIM area"
	@echo "  make pimarea-<tgt>   - Any src/ target, e.g. pimarea-analyze-pim, pimarea-help"
	@echo ""
	@echo "Clean:"
	@echo "  make clean           - Remove PIMarea results (src/results_*)"
	@echo "  make clean-tools     - Remove tool builds (build/)"

submodules:
	git -C $(REPO_ROOT) submodule sync --recursive
	git -C $(REPO_ROOT) submodule update --init --recursive

tools: cacti yosys

# cacti.mk builds into obj_$(TAG)/ relative to the current directory, so run it
# from build/cacti with VPATH pointing at the sources. CACTI reads tech_params/
# and contention.dat from its working directory, and cacti.sh cds to its own
# directory, so build/cacti gets its own copy of cacti.sh plus data links.
cacti:
	@mkdir -p $(CACTI_BUILD)/obj_$(CACTI_TAG)
	$(MAKE) -C $(CACTI_BUILD) -f $(CACTI_DIR)/cacti.mk TAG=$(CACTI_TAG) VPATH=$(CACTI_DIR) -j$(JOBS)
	@ln -sfn $(CACTI_DIR)/tech_params $(CACTI_BUILD)/tech_params
	@ln -sf $(CACTI_DIR)/contention.dat $(CACTI_BUILD)/contention.dat
	@cp -f $(CACTI_DIR)/cacti.sh $(CACTI_BUILD)/cacti.sh

yosys:
	@mkdir -p $(YOSYS_BUILD)
	$(MAKE) -C $(YOSYS_BUILD) -f $(YOSYS_DIR)/Makefile -j$(JOBS)

check-tools:
	@test -x $(CACTI_BIN) || { echo "Error: $(CACTI_BIN) not found. Run 'make cacti'."; exit 1; }
	@test -x $(YOSYS_BIN) || { echo "Error: $(YOSYS_BIN) not found. Run 'make yosys'."; exit 1; }
	@test -x $(YOSYS_ABC) || { echo "Error: $(YOSYS_ABC) not found. Run 'make yosys'."; exit 1; }

# 'all' builds tools first; pimarea alone only checks that they exist, so a run
# does not pay for Yosys's up-to-date scan. Rerun 'make tools' after updating
# a submodule.
pimarea: check-tools
	$(MAKE) -C $(SRC_DIR) BUILD_DIR=$(BUILD_DIR)

pimarea-%: check-tools
	$(MAKE) -C $(SRC_DIR) BUILD_DIR=$(BUILD_DIR) $*

clean:
	$(MAKE) -C $(SRC_DIR) clean

clean-tools:
	rm -rf $(BUILD_DIR)

clean-cacti:
	rm -rf $(CACTI_BUILD)

clean-yosys:
	rm -rf $(YOSYS_BUILD)
