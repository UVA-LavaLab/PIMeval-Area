// A single D flip-flop
// deyuan, 01/28/2026

module single_dff (
    input  wire in,       // input
    input  wire clk,      // dff clk signal
    output wire out       // output
);

    // 1-bit dff
    reg dff_1;

    // dff behavior
    always @(posedge clk) begin
        dff_1 <= in;
    end

    assign out = dff_1;

endmodule
