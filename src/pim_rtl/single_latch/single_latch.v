// A single latch
// deyuan, 01/28/2026

module single_latch (
    input  wire in,       // input
    input  wire en_latch, // latch enable
    output wire out       // output
);

    // 1-bit level-sensitive latch
    reg latch_1;

    // Latch behavior
    always @(*) begin
        if (en_latch)
            latch_1 = in;
        // else: hold previous value (latch)
    end

    assign out = latch_1;

endmodule
