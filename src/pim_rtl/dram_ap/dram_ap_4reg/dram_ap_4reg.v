// Description: DRAM-AP LU, 4-REG
// Author: Deyuan Guo
// Date: 01/30/2026

module dram_ap_4reg(
  input clk,
  input [3:0] rs1,        // Source register 1 select (one-hot: r1, r2, r3, r4)
  input [3:0] rs2,        // Source register 2 select (one-hot: r1, r2, r3, r4)
  input [3:0] rd,         // Destination register select (one-hot: r1, r2, r3, r4)
  input [4:0] op,         // Opcode (one-hot: mov, set, and, xnor, sel)
  input set_val,          // Value for set operation
  input sa_in,            // Sense amplifier input
  input wr_sa_to_r1,      // Write sa_in to r1
  output sa_out           // Output (value of r1)
);

// Opcode encoding (one-hot)
// op[0] = mov:  rd = rs1
// op[1] = set:  rd = set_val
// op[2] = and:  rd = rs1 & rs2
// op[3] = xnor: rd = ~(rs1 ^ rs2)
// op[4] = sel:  rd = r3 ? rs1 : rs2 (r3 is predicate register)

// 4 registers
reg r1, r2, r3, r4;

// Output is always r1
assign sa_out = r1;

// Read source registers based on one-hot select
wire src1 = (rs1[0] & r1) | (rs1[1] & r2) | (rs1[2] & r3) | (rs1[3] & r4);
wire src2 = (rs2[0] & r1) | (rs2[1] & r2) | (rs2[2] & r3) | (rs2[3] & r4);

// Compute results for each operation
wire mov_result  = src1;
wire set_result  = set_val;
wire and_result  = src1 & src2;
wire xnor_result = ~(src1 ^ src2);
wire sel_result  = (r3 & src1) | (~r3 & src2);  // r3 is predicate

// Select operation result based on opcode
wire result = (op[0] & mov_result) |
              (op[1] & set_result) |
              (op[2] & and_result) |
              (op[3] & xnor_result) |
              (op[4] & sel_result);

always @(posedge clk) begin
  // Write sa_in to r1 (highest priority)
  if (wr_sa_to_r1) begin
    r1 <= sa_in;
  end
  // Otherwise, perform operation if any opcode is set
  else if (|op) begin
    if (rd[0]) r1 <= result;
    if (rd[1]) r2 <= result;
    if (rd[2]) r3 <= result;
    if (rd[3]) r4 <= result;
  end
end

endmodule

