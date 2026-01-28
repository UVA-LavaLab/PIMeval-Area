# Makefile for CACTI configuration files
# Run CACTI on specified config files
# deyuan. 01/28/2026

CACTI = ../cacti/cacti.sh

# List of config files to process
CONFIGS = \
	cacti_DDR4_8Gb_x16_3200.cfg \
	cacti_DDR4_4Gb_DRISA_1T1C.cfg \
	cacti_DDR4_1Gb_ReDRAM.cfg \
	cacti_DDR4_8Gb_Fulcrum.cfg \

# Output files
OUTPUTS = $(CONFIGS:.cfg=.cfg.out)

# Default target: run all configs
all: $(OUTPUTS)

# Pattern rule: .cfg -> .cfg.out
%.cfg.out: %.cfg
	$(CACTI) -infile $<

# Clean up output files
clean:
	rm -f $(OUTPUTS)

# Run a single config (usage: make run CONFIG=cacti_DDR4_8Gb_Fulcrum.cfg)
run:
	$(CACTI) -infile $(CONFIG)

.PHONY: all clean run
