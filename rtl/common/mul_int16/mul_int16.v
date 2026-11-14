// 16-bit integer multiplier (full 32-bit product)
// deyuan, 04/2026

module mul_int16(input [15:0] a, input [15:0] b, output [31:0] result);
    assign result = a * b;
endmodule
