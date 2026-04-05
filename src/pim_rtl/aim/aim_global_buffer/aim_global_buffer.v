// 64-byte byte-addressable buffer. Sync read/write. Per bank; 2KB per die.
module aim_global_buffer (
  input  wire       clk,
  input  wire       we,
  input  wire       re,
  input  wire [5:0] addr,
  input  wire [7:0] wdata,
  output reg  [7:0] rdata
);

  reg [7:0] mem [0:63];
  integer i;

  initial
    for (i = 0; i < 64; i = i + 1)
      mem[i] = 8'h00;

  always @(posedge clk) begin
    if (we) begin
      mem[addr] <= wdata;
    end
    if (re) begin
      rdata <= mem[addr];
    end
  end

endmodule
