// Fulcrum Register File
// Based on register infrastructure in GearBoxRTL/subArray.v
// For transistor analysis of PIM register overhead
// Reference: https://github.com/MarziehLenjani/GearBoxRTL
//
// Contains:
//   - 3 temp registers (regA, regB, regC) - 32 bits each
//   - 2 walker registers (walker2, walker3) - 32 bits each
//   - 6-input source mux for register transfer
//   - Destination decode logic
//   - Load enables for direct data bus loads

module fulcrum_regfile (
  input         clk,
  input         reset,
  
  // Data bus input (for direct load)
  input  [31:0] data_bus,
  
  // Direct load enables
  input         load_regA,
  input         load_regB,
  input         load_regC,
  
  // Register transfer control
  input  [2:0]  reg_transfer_src,   // 6 sources need 3 bits
  input  [2:0]  reg_transfer_dst,   // 5 destinations need 3 bits
  input         reg_transfer_en,
  
  // ALU result inputs (sources for register transfer)
  input  [31:0] alu_result1,        // operation1_output
  input  [31:0] alu_result2,        // operation2_output
  input  [31:0] walker1_out,
  input  [31:0] walker2_out,
  input  [31:0] op1_input1,
  input  [31:0] op1_input2,
  
  // Register outputs
  output reg [31:0] regA,
  output reg [31:0] regB,
  output reg [31:0] regC,
  output reg [31:0] walker2,
  output reg [31:0] walker3
);

  // Source select encoding
  localparam SRC_ALU_RESULT1 = 3'd0;
  localparam SRC_ALU_RESULT2 = 3'd1;
  localparam SRC_WALKER1_OUT = 3'd2;
  localparam SRC_WALKER2_OUT = 3'd3;
  localparam SRC_OP1_INPUT1  = 3'd4;
  localparam SRC_OP1_INPUT2  = 3'd5;

  // Destination select encoding
  localparam DST_REGA    = 3'd0;
  localparam DST_REGB    = 3'd1;
  localparam DST_REGC    = 3'd2;
  localparam DST_WALKER2 = 3'd3;
  localparam DST_WALKER3 = 3'd4;

  // Register transfer source mux
  reg [31:0] selected_src;
  
  always @(*) begin
    case (reg_transfer_src)
      SRC_ALU_RESULT1: selected_src = alu_result1;
      SRC_ALU_RESULT2: selected_src = alu_result2;
      SRC_WALKER1_OUT: selected_src = walker1_out;
      SRC_WALKER2_OUT: selected_src = walker2_out;
      SRC_OP1_INPUT1:  selected_src = op1_input1;
      SRC_OP1_INPUT2:  selected_src = op1_input2;
      default:         selected_src = 32'd0;
    endcase
  end

  // Destination decode
  wire dst_is_regA    = (reg_transfer_dst == DST_REGA);
  wire dst_is_regB    = (reg_transfer_dst == DST_REGB);
  wire dst_is_regC    = (reg_transfer_dst == DST_REGC);
  wire dst_is_walker2 = (reg_transfer_dst == DST_WALKER2);
  wire dst_is_walker3 = (reg_transfer_dst == DST_WALKER3);

  // Register A: load from data_bus OR register transfer
  always @(posedge clk or posedge reset) begin
    if (reset) begin
      regA <= 32'd0;
    end else begin
      if (load_regA) begin
        regA <= data_bus;
      end else if (reg_transfer_en && dst_is_regA) begin
        regA <= selected_src;
      end
    end
  end

  // Register B: load from data_bus only
  always @(posedge clk or posedge reset) begin
    if (reset) begin
      regB <= 32'd0;
    end else begin
      if (load_regB) begin
        regB <= data_bus;
      end else if (reg_transfer_en && dst_is_regB) begin
        regB <= selected_src;
      end
    end
  end

  // Register C: load from data_bus only
  always @(posedge clk or posedge reset) begin
    if (reset) begin
      regC <= 32'd0;
    end else begin
      if (load_regC) begin
        regC <= data_bus;
      end else if (reg_transfer_en && dst_is_regC) begin
        regC <= selected_src;
      end
    end
  end

  // Walker2 register: register transfer only
  always @(posedge clk or posedge reset) begin
    if (reset) begin
      walker2 <= 32'd0;
    end else begin
      if (reg_transfer_en && dst_is_walker2) begin
        walker2 <= selected_src;
      end
    end
  end

  // Walker3 register: register transfer only
  always @(posedge clk or posedge reset) begin
    if (reset) begin
      walker3 <= 32'd0;
    end else begin
      if (reg_transfer_en && dst_is_walker3) begin
        walker3 <= selected_src;
      end
    end
  end

endmodule
