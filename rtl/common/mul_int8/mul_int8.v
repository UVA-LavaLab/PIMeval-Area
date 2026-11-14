// 8-bit integer multiplier (full 16-bit product)
// deyuan, 04/2026

module mul_int8(input [7:0] a, input [7:0] b, output [15:0] result);
    assign result = a * b;
endmodule
