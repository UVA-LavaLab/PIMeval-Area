// Max of 16 signed exponents. Input packed: ex[0]=ex[EW-1:0], ex[1]=ex[2*EW-1:EW], ...
module aim_ex_cmp #(
  parameter integer EW = 9
) (
  input  wire signed [EW*16-1:0] ex,
  output reg  signed [EW-1:0]    max_ex
);

  integer i;

  always @(*) begin
    max_ex = ex[EW-1:0];
    for (i = 1; i < 16; i = i + 1)
      if (ex[i*EW +: EW] > max_ex)
        max_ex = ex[i*EW +: EW];
  end

endmodule
