# PIM RTL Makefile
# deyuan. 01/28/2026

# Absolute path to git repo root
REPO_ROOT := $(shell git rev-parse --show-toplevel 2>/dev/null)

ifndef REPO_ROOT
$(error "Not inside a git repository")
endif

# Project structure
PIM_RTL    := $(REPO_ROOT)/pim_rtl
YOSYS      := $(REPO_ROOT)/yosys/yosys
ABC        := $(REPO_ROOT)/yosys/abc/abc
SRC_DIR    := $(PIM_RTL)/src
BUILD_DIR  := $(PIM_RTL)/build
SCRIPT_DIR := $(PIM_RTL)/scripts
LIB_DIR    := $(PIM_RTL)/lib

# List of modules to build (directory names under src/)
MODULES := \
    single_latch \
    single_dff \
    drisa_1t1c_nor \
    drisa_1t1c_mixed \
    full_adder_32bit

# Generate target file paths
YOSYS_BLIFS := $(foreach m,$(MODULES),$(BUILD_DIR)/$(m)/yosys.blif)
ABC_BLIFS   := $(foreach m,$(MODULES),$(BUILD_DIR)/$(m)/abc.blif)

.PHONY: all clean force

# Prevent make from deleting intermediate files (yosys.blif)
.PRECIOUS: $(BUILD_DIR)/%/yosys.blif

# Default target: build all modules
all: $(ABC_BLIFS)

# Enable second expansion for $$* in prerequisites
.SECONDEXPANSION:

# Yosys synthesis: .v -> yosys.blif
# Depends on all .v files and synth.ys in the module directory
$(BUILD_DIR)/%/yosys.blif: $$(wildcard $(SRC_DIR)/$$*/*.v) $(SRC_DIR)/%/synth.ys
	@echo "==> Yosys: $*"
	@mkdir -p $(BUILD_DIR)/$*
	cd $(SRC_DIR)/$* && $(YOSYS) -s synth.ys | tee $(BUILD_DIR)/$*/yosys.log

# ABC tech mapping: yosys.blif -> abc.blif
# Depends on yosys.blif, tech_map.abc, and genlib
$(BUILD_DIR)/%/abc.blif: $(BUILD_DIR)/%/yosys.blif $(SRC_DIR)/%/tech_map.abc $(LIB_DIR)/inv_nand_nor.genlib
	@echo "==> ABC: $*"
	cd $(SRC_DIR)/$* && $(ABC) -f tech_map.abc | tee $(BUILD_DIR)/$*/abc.log

# Convenience targets for individual modules
$(MODULES): %: $(BUILD_DIR)/%/abc.blif

# Force rebuild a module
force:
	@echo "Usage: make <module> -B"
	@echo "  e.g. make single_dff -B"

# Analyze transistor count for all modules
# Creates a summary file that depends on all abc.blif files
$(BUILD_DIR)/analysis.txt: $(ABC_BLIFS) $(SCRIPT_DIR)/analyze_transistors.py
	@python3 $(SCRIPT_DIR)/analyze_transistors.py $(foreach m,$(MODULES),$(BUILD_DIR)/$(m)) > $@

analyze: $(BUILD_DIR)/analysis.txt
	@cat $<

# Clean build outputs
clean:
	rm -rf $(BUILD_DIR)
