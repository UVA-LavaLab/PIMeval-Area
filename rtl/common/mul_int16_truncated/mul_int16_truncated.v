// 16-bit integer multiplier, truncated (lower 16 bits only)
// deyuan, 04/2026

module mul_int16_truncated(input [15:0] a, input [15:0] b, output [15:0] result);
    assign result = a * b;
endmodule
