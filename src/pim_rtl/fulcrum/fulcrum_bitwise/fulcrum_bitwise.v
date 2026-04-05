// Fulcrum 32-bit Bitwise ALU
// Based on GearBoxRTL/ander.v, orer.v, xorer.v, norer.v, shifter.v
// Combined into one file for transistor analysis
// Reference: https://github.com/MarziehLenjani/GearBoxRTL
//
// Contains 5 submodules:
//   - and32: 32-bit bitwise AND
//   - or32:  32-bit bitwise OR
//   - xor32: 32-bit bitwise XOR
//   - nor32: 32-bit bitwise NOR
//   - shift32: 32-bit left shift by 1

// ============================================================================
// Top-level module: instantiates all 5 bitwise operations
// ============================================================================
module fulcrum_bitwise (
  // Inputs for binary ops (AND, OR, XOR, NOR)
  input  [31:0] input1,
  input  [31:0] input2,
  // Outputs
  output [31:0] and_out,
  output [31:0] or_out,
  output [31:0] xor_out,
  output [31:0] nor_out,
  output [31:0] shift_out
);

  // Instantiate all 5 bitwise operations
  and32 u_and32 (
    .input1(input1),
    .input2(input2),
    .output1(and_out)
  );

  or32 u_or32 (
    .input1(input1),
    .input2(input2),
    .output1(or_out)
  );

  xor32 u_xor32 (
    .input1(input1),
    .input2(input2),
    .output1(xor_out)
  );

  nor32 u_nor32 (
    .input1(input1),
    .input2(input2),
    .output1(nor_out)
  );

  shift32 u_shift32 (
    .input1(input1),
    .output1(shift_out)
  );

endmodule


// ============================================================================
// Submodule: 32-bit AND
// ============================================================================
module and32 (
  input  [31:0] input1,
  input  [31:0] input2,
  output [31:0] output1
);
  assign output1 = input1 & input2;
endmodule


// ============================================================================
// Submodule: 32-bit OR
// ============================================================================
module or32 (
  input  [31:0] input1,
  input  [31:0] input2,
  output [31:0] output1
);
  assign output1 = input1 | input2;
endmodule


// ============================================================================
// Submodule: 32-bit XOR
// ============================================================================
module xor32 (
  input  [31:0] input1,
  input  [31:0] input2,
  output [31:0] output1
);
  assign output1 = input1 ^ input2;
endmodule


// ============================================================================
// Submodule: 32-bit NOR
// ============================================================================
module nor32 (
  input  [31:0] input1,
  input  [31:0] input2,
  output [31:0] output1
);
  assign output1 = ~(input1 | input2);
endmodule


// ============================================================================
// Submodule: 32-bit Left Shift by 1
// ============================================================================
module shift32 (
  input  [31:0] input1,
  output [31:0] output1
);
  assign output1 = input1 << 1;
endmodule
