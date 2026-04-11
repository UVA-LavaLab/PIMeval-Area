// 32-bit integer multiplier (full 64-bit product)
// deyuan, 02/15/2026

module mul_int32(input [31:0] a, input [31:0] b, output [63:0] result);
    assign result = a * b;
endmodule
