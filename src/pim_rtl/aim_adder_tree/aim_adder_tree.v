// 16:1 signed adder tree. Width grows per level: 24 -> 25 -> 26 -> 27 -> 28.
// Sum of 16 signed 24b aligned mantissas.

module signed_add #(
  parameter integer W = 24,
  parameter integer GROW = 1  // 1 => output is W+1, 0 => output is W
)(
  input  wire signed [W-1:0] a,
  input  wire signed [W-1:0] b,
  output wire signed [(GROW ? W : (W-1)) : 0] y
);

  generate
    if (GROW) begin : g_grow
      wire signed [W:0] a_ext = {a[W-1], a};
      wire signed [W:0] b_ext = {b[W-1], b};
      assign y = a_ext + b_ext;
    end else begin : g_nogrow
      assign y = a + b;
    end
  endgenerate

endmodule

module aim_adder_tree #(
  parameter integer W_IN  = 24
) (
  input  wire signed [W_IN-1:0] in0,
  input  wire signed [W_IN-1:0] in1,
  input  wire signed [W_IN-1:0] in2,
  input  wire signed [W_IN-1:0] in3,
  input  wire signed [W_IN-1:0] in4,
  input  wire signed [W_IN-1:0] in5,
  input  wire signed [W_IN-1:0] in6,
  input  wire signed [W_IN-1:0] in7,
  input  wire signed [W_IN-1:0] in8,
  input  wire signed [W_IN-1:0] in9,
  input  wire signed [W_IN-1:0] in10,
  input  wire signed [W_IN-1:0] in11,
  input  wire signed [W_IN-1:0] in12,
  input  wire signed [W_IN-1:0] in13,
  input  wire signed [W_IN-1:0] in14,
  input  wire signed [W_IN-1:0] in15,
  output wire signed [W_IN+4-1:0] sum
);

  wire signed [W_IN:0] s0_0, s0_1, s0_2, s0_3, s0_4, s0_5, s0_6, s0_7;

  signed_add #(.W(W_IN), .GROW(1)) u0_0 (.a(in0 ), .b(in1 ), .y(s0_0));
  signed_add #(.W(W_IN), .GROW(1)) u0_1 (.a(in2 ), .b(in3 ), .y(s0_1));
  signed_add #(.W(W_IN), .GROW(1)) u0_2 (.a(in4 ), .b(in5 ), .y(s0_2));
  signed_add #(.W(W_IN), .GROW(1)) u0_3 (.a(in6 ), .b(in7 ), .y(s0_3));
  signed_add #(.W(W_IN), .GROW(1)) u0_4 (.a(in8 ), .b(in9 ), .y(s0_4));
  signed_add #(.W(W_IN), .GROW(1)) u0_5 (.a(in10), .b(in11), .y(s0_5));
  signed_add #(.W(W_IN), .GROW(1)) u0_6 (.a(in12), .b(in13), .y(s0_6));
  signed_add #(.W(W_IN), .GROW(1)) u0_7 (.a(in14), .b(in15), .y(s0_7));

  wire signed [W_IN+1:0] s1_0, s1_1, s1_2, s1_3;

  signed_add #(.W(W_IN+1), .GROW(1)) u1_0 (.a(s0_0), .b(s0_1), .y(s1_0));
  signed_add #(.W(W_IN+1), .GROW(1)) u1_1 (.a(s0_2), .b(s0_3), .y(s1_1));
  signed_add #(.W(W_IN+1), .GROW(1)) u1_2 (.a(s0_4), .b(s0_5), .y(s1_2));
  signed_add #(.W(W_IN+1), .GROW(1)) u1_3 (.a(s0_6), .b(s0_7), .y(s1_3));

  wire signed [W_IN+2:0] s2_0, s2_1;

  signed_add #(.W(W_IN+2), .GROW(1)) u2_0 (.a(s1_0), .b(s1_1), .y(s2_0));
  signed_add #(.W(W_IN+2), .GROW(1)) u2_1 (.a(s1_2), .b(s1_3), .y(s2_1));

  wire signed [W_IN+3:0] s3_0;

  signed_add #(.W(W_IN+3), .GROW(1)) u3_0 (.a(s2_0), .b(s2_1), .y(s3_0));

  assign sum = s3_0;

endmodule
