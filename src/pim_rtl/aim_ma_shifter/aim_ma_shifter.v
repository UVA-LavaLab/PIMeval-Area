// Align mantissa to max_ex: right-shift ma by (max_ex - ex), output 24b signed.
// ma: normalized 16b product (leading 1 at bit 14). ex, max_ex: signed unbiased.
module aim_ma_shifter #(
  parameter integer EW = 9,
  parameter integer MW_IN = 16,
  parameter integer MW_OUT = 24,
  parameter integer LEAD_BIT_IN = 14,   // expected leading-1 position in ma when normalized
  parameter integer LEAD_BIT_OUT = 23   // where we place that leading-1 before alignment shift
)(
  input  wire [MW_IN-1:0]        ma,
  input  wire                    sign,
  input  wire signed [EW-1:0]    ex,
  input  wire signed [EW-1:0]    max_ex,
  output wire signed [MW_OUT-1:0] y
);

  wire signed [EW-1:0] shift_s = max_ex - ex;
  wire [5:0] shift_amt = (shift_s <= 0) ? 6'd0 :
                         (shift_s >= MW_OUT) ? MW_OUT[5:0] :
                         shift_s[5:0];

  localparam integer PRE_SHIFT = LEAD_BIT_OUT - LEAD_BIT_IN;
  wire [MW_OUT-1:0] mag_pre = (PRE_SHIFT >= 0) ?
                              ({{(MW_OUT-MW_IN){1'b0}}, ma} << PRE_SHIFT) :
                              ({{(MW_OUT-MW_IN){1'b0}}, ma} >> (-PRE_SHIFT));

  wire [MW_OUT-1:0] mag_aligned = mag_pre >> shift_amt;
  assign y = sign ? -$signed({1'b0, mag_aligned[MW_OUT-2:0]})
                  :  $signed({1'b0, mag_aligned[MW_OUT-2:0]});

endmodule
