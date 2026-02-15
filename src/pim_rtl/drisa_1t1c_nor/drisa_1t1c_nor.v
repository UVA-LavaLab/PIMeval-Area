// DRISA 1T1C NOR - Processing-In-Memory unit
// One latch + NOR gate connected to DRAM sense amplifier
// deyuan, 01/25/2026

module drisa_1t1c_nor (
    input  wire sa_in,     // Sense amplifier input
    input  wire en_latch,   // Latch enable
    output wire sa_out      // NOR output
);

    // 1-bit level-sensitive latch
    reg latch_1;

    // Latch behavior
    always @(*) begin
        if (en_latch)
            latch_1 = sa_in;
        // else: hold previous value (latch)
    end

    // Combinational NOR
    assign sa_out = ~(latch_1 | sa_in);

endmodule
