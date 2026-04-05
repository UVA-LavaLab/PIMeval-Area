// int32 mul - arithmetic
// deyuan, 02/15/2026

module int_mul32(input [31:0] a, input [31:0] b, output [63:0] result);
    assign result = a * b;
endmodule
