// BF16 multiply: sign, unbiased exponent, normalized 16b mantissa. BF16: [15]sign [14:7]exp [6:0]frac
module aim_bf16_mul #(
  parameter FLUSH_SUBNORMALS_TO_ZERO = 1'b1
) (
  input  wire [15:0] a,
  input  wire [15:0] b,
  output wire        sign,
  output wire signed [8:0] ex,
  output wire [15:0] ma
);

  localparam integer BIAS = 127;
  wire signed [8:0] bias_s9 = $signed({1'b0, 8'd127});

  wire sa = a[15];
  wire [7:0] ea = a[14:7];
  wire [6:0] fa = a[6:0];

  wire sb = b[15];
  wire [7:0] eb = b[14:7];
  wire [6:0] fb = b[6:0];

  assign sign = sa ^ sb;

  wire a_is_zero = (ea == 8'h00) && (fa == 7'h00);
  wire b_is_zero = (eb == 8'h00) && (fb == 7'h00);

  wire a_is_sub  = (ea == 8'h00) && (fa != 7'h00);
  wire b_is_sub  = (eb == 8'h00) && (fb != 7'h00);

  wire a_zeroish = a_is_zero | (FLUSH_SUBNORMALS_TO_ZERO & a_is_sub);
  wire b_zeroish = b_is_zero | (FLUSH_SUBNORMALS_TO_ZERO & b_is_sub);

  wire [7:0] siga = (ea == 8'h00) ? {1'b0, fa} : {1'b1, fa};
  wire [7:0] sigb = (eb == 8'h00) ? {1'b0, fb} : {1'b1, fb};

  wire [15:0] raw_prod = siga * sigb;

  wire norm_shift = raw_prod[15];
  wire [15:0] norm_prod = norm_shift ? (raw_prod >> 1) : raw_prod;

  wire signed [8:0] expa_unb =
      (ea == 8'h00) ? (9'sd1 - bias_s9)
                    : ($signed({1'b0, ea}) - bias_s9);

  wire signed [8:0] expb_unb =
      (eb == 8'h00) ? (9'sd1 - bias_s9)
                    : ($signed({1'b0, eb}) - bias_s9);

  // Add normalization correction
  wire signed [8:0] exp_eff =
      expa_unb + expb_unb + $signed({8'b0, norm_shift});

  assign ma = (a_zeroish || b_zeroish) ? 16'h0000 : norm_prod;
  assign ex = (a_zeroish || b_zeroish) ? 9'sd0     : exp_eff;

endmodule
