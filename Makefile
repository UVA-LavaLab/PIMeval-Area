# PIMarea - Top-level Makefile
#
# Builds the third-party tools (CACTI, Yosys) and runs the PIM area flow in src/.
#
# Usage:
#   make                 - Build tools, then run the full PIMarea flow
#   make submodules      - Initialize and sync third_party submodules
#   make tools           - Build CACTI and Yosys (incremental)
#   make cacti           - Build CACTI
#   make yosys           - Build Yosys (includes yosys-abc)
#   make pimarea         - Run the full PIMarea flow (src/Makefile 'all')
#   make pimarea-<tgt>   - Run any src/Makefile target, e.g. pimarea-analyze-pim
#   make clean           - Remove PIMarea results
#   make clean-tools     - Clean CACTI and Yosys builds
#
# Variables on the command line are passed through to src/, e.g.
#   make pimarea-analyze-pim-single PIM=pim_Fulcrum_int DRAM=cacti_DDR4_8Gb_x16_3200 SALP=16

REPO_ROOT   := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
THIRD_PARTY := $(REPO_ROOT)/third_party
CACTI_DIR   := $(THIRD_PARTY)/cacti
YOSYS_DIR   := $(THIRD_PARTY)/yosys
SRC_DIR     := $(REPO_ROOT)/src

CACTI_BIN   := $(CACTI_DIR)/cacti
YOSYS_BIN   := $(YOSYS_DIR)/yosys
YOSYS_ABC   := $(YOSYS_DIR)/yosys-abc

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
	@echo "  make tools           - Build CACTI and Yosys (JOBS=$(JOBS))"
	@echo "  make cacti | yosys   - Build one tool"
	@echo ""
	@echo "Run (Python 3 environment required):"
	@echo "  make pimarea         - Full flow: CACTI, Yosys, analysis, SRAM, PIM area"
	@echo "  make pimarea-<tgt>   - Any src/ target, e.g. pimarea-analyze-pim, pimarea-help"
	@echo ""
	@echo "Clean:"
	@echo "  make clean           - Remove PIMarea results (src/results_*)"
	@echo "  make clean-tools     - Clean CACTI and Yosys builds"

submodules:
	git -C $(REPO_ROOT) submodule sync --recursive
	git -C $(REPO_ROOT) submodule update --init --recursive

tools: cacti yosys

cacti:
	$(MAKE) -C $(CACTI_DIR) -j$(JOBS)

yosys:
	$(MAKE) -C $(YOSYS_DIR) -j$(JOBS)

check-tools:
	@test -x $(CACTI_BIN) || { echo "Error: $(CACTI_BIN) not found. Run 'make cacti'."; exit 1; }
	@test -x $(YOSYS_BIN) || { echo "Error: $(YOSYS_BIN) not found. Run 'make yosys'."; exit 1; }
	@test -x $(YOSYS_ABC) || { echo "Error: $(YOSYS_ABC) not found. Run 'make yosys'."; exit 1; }

# 'all' builds tools first; pimarea alone only checks that they exist, so a run
# does not pay for Yosys's up-to-date scan. Rerun 'make tools' after updating
# a submodule.
pimarea: check-tools
	$(MAKE) -C $(SRC_DIR)

pimarea-%: check-tools
	$(MAKE) -C $(SRC_DIR) $*

clean:
	$(MAKE) -C $(SRC_DIR) clean

clean-tools: clean-cacti clean-yosys

clean-cacti:
	$(MAKE) -C $(CACTI_DIR) clean

clean-yosys:
	$(MAKE) -C $(YOSYS_DIR) clean
