// Pack FP32 from max_ex + signed mantissa sum. Normalize, RNE round. Flush subnormals to 0, saturate overflow.
module aim_accumulator #(
  parameter integer EW = 9,
  parameter integer SUM_W = 28
) (
  input  wire signed [EW-1:0]     max_ex,
  input  wire signed [SUM_W-1:0]  sum_in,
  output reg  [31:0]             fp32
);

  localparam integer FP32_BIAS = 127;
  localparam integer TARGET_MSB = 23;

  wire sign = sum_in[SUM_W-1];

  wire [SUM_W-1:0] mag = sign ? (~sum_in + {{(SUM_W-1){1'b0}},1'b1}) : sum_in;
  wire is_zero = (mag == {SUM_W{1'b0}});

  integer i;
  reg [$clog2(SUM_W)-1:0] lead_pos;
  reg found;

  always @(*) begin
    lead_pos = {($clog2(SUM_W)){1'b0}};
    found = 1'b0;
    for (i = SUM_W-1; i >= 0; i = i - 1) begin
      if (!found && mag[i]) begin
        lead_pos = i[4:0];
        found = 1'b1;
      end
    end
  end

  wire signed [EW:0] lead_pos_s = $signed({1'b0, lead_pos});
  wire signed [EW:0] shift_s = lead_pos_s - TARGET_MSB[EW:0];
  localparam integer WORK_W = SUM_W + 8;
  wire [WORK_W-1:0] mag_w = {{(WORK_W-SUM_W){1'b0}}, mag};
  wire [7:0] rsh = (shift_s > 0) ? shift_s[7:0] : 8'd0;
  wire signed [EW:0] neg_shift_s = -shift_s;
  wire [7:0] lsh = (shift_s < 0) ? neg_shift_s[7:0] : 8'd0;

  wire [WORK_W-1:0] norm_pre =
      (shift_s > 0) ? (mag_w >> rsh) :
      (shift_s < 0) ? (mag_w << lsh) :
                      mag_w;

  wire signed [EW:0] exp_unb_w = $signed({max_ex[EW-1], max_ex}) + shift_s;
  wire [23:0] mant24 = norm_pre[23:0];

  reg guard, roundb, sticky;
  integer j;
  always @(*) begin
    guard  = 1'b0;
    roundb = 1'b0;
    sticky = 1'b0;

    if (shift_s > 0) begin
      if (rsh >= 1) guard  = mag_w[rsh-1];
      if (rsh >= 2) roundb = mag_w[rsh-2];

      if (rsh >= 3) begin
        sticky = 1'b0;
        for (j = 0; j < WORK_W; j = j + 1) begin
          if (j <= rsh - 3) sticky = sticky | mag_w[j];
        end
      end else begin
        sticky = 1'b0;
      end
    end
  end

  wire lsb = mant24[0];
  wire round_up = guard && (roundb || sticky || lsb);
  wire [24:0] mant25_rounded = {1'b0, mant24} + (round_up ? 25'd1 : 25'd0);
  wire round_carry = mant25_rounded[24];
  wire [23:0] mant24_post =
      round_carry ? mant25_rounded[24:1] : mant25_rounded[23:0];

  wire signed [EW:0] exp_unb_post =
      round_carry ? (exp_unb_w + 1'sd1) : exp_unb_w;

  wire signed [EW+1:0] exp_bias_w = exp_unb_post + $signed(FP32_BIAS[EW+1:0]);
  wire exp_over = (exp_bias_w >= 10'sd255);
  wire exp_under = (exp_bias_w <= 10'sd0);

  wire [7:0] exp_biased =
      exp_over  ? 8'hFF :
      exp_under ? 8'h00 :
                  exp_bias_w[7:0];

  wire [22:0] frac = mant24_post[22:0];

  always @(*) begin
    if (is_zero) begin
      fp32 = 32'h0000_0000;
    end else if (exp_over) begin
      fp32 = {sign, 8'hFF, 23'h000000};
    end else if (exp_under) begin
      fp32 = {sign, 8'h00, 23'h000000};
    end else begin
      fp32 = {sign, exp_biased, frac};
    end
  end

endmodule
