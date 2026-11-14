// 8-bit integer multiplier, truncated (lower 8 bits only)
// deyuan, 04/2026

module mul_int8_truncated(input [7:0] a, input [7:0] b, output [7:0] result);
    assign result = a * b;
endmodule
