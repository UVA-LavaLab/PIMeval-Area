"""
Optional feature: CACTI-based DRAM physical parameter extraction.

Active when pim_area.py gets a CACTI JSON file as -dram_spec, instead of a
generic DRAM config (configs/dram/*.cfg).

    cacti_result_analyzer.py  CACTI log -> JSON (run by 'make analyze-cacti')
    cacti_dram_parser.py      CACTI JSON -> DRAM parameters for the area model
    cacti_sram_analyzer.py    SRAM area comparison across port configurations
"""
