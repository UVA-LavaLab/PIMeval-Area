// Fulcrum 32-bit Integer Adder
// Based on GearBoxRTL/adder.v
// Cleaned up for synthesis
// Reference: https://github.com/MarziehLenjani/GearBoxRTL

module fulcrum_int_add32 (
  input  [31:0] input1,
  input  [31:0] input2,
  output [31:0] output1,
  output        equalFlag,
  output        lessFlag
);

assign output1 = input1 + input2;
assign equalFlag = (output1 == 0);
assign lessFlag = (output1[31] == 1);  // Sign bit for signed comparison

endmodule
