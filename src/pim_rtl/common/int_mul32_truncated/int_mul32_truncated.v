// int32 mul truncated - arithmetic (lower 32 bits only)
// deyuan, 02/15/2026

module int_mul32_truncated(input [31:0] a, input [31:0] b, output [31:0] result);
    assign result = a * b;
endmodule
