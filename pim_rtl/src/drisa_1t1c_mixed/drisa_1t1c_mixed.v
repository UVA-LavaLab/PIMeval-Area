// DRISA 1T1C mixed - Processing-In-Memory unit
// One latch + nand/nor/xnor/inv gates connected to DRAM sense amplifier
// Two-bit opcode for 4 logical operations
// deyuan, 01/28/2026

module drisa_1t1c_mixed (
    input  wire       sa_in,      // Sense amplifier input
    input  wire       en_latch,   // Latch enable
    input  wire [1:0] opcode,     // Operation select: 00=NAND, 01=NOR, 10=XNOR, 11=INV
    output wire       sa_out      // Operation output
);

    // 1-bit level-sensitive latch
    reg latch_1;

    always @(*) begin
        if (en_latch)
            latch_1 = sa_in;
    end

    // Combinational logic based on opcode
    // 00=NAND, 01=NOR, 10=XNOR, 11=INV
    assign sa_out = (opcode == 2'b00) ? ~(latch_1 & sa_in) :
                    (opcode == 2'b01) ? ~(latch_1 | sa_in) :
                    (opcode == 2'b10) ? ~(latch_1 ^ sa_in) :
                                        ~sa_in;

endmodule
