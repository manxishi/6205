`default_nettype none

module xilinx_true_dual_port_read_first_2_clock_ram
#(
  parameter RAM_WIDTH = 8,
  parameter RAM_DEPTH = 40000,
  parameter INIT_FILE = ""
)
(
  input wire clka,
  input wire clkb,
  input wire ena,
  input wire enb,
  input wire wea,
  input wire web,
  input wire rsta,
  input wire rstb,
  input wire regcea,
  input wire regceb,
  input wire [$clog2(RAM_DEPTH-1)-1:0] addra,
  input wire [$clog2(RAM_DEPTH-1)-1:0] addrb,
  input wire [RAM_WIDTH-1:0] dina,
  input wire [RAM_WIDTH-1:0] dinb,
  output reg [RAM_WIDTH-1:0] douta,
  output reg [RAM_WIDTH-1:0] doutb
);

  // Declare the RAM variable
  reg [RAM_WIDTH-1:0] ram [RAM_DEPTH-1:0];

  // Port A
  always @(posedge clka) begin
    if (ena) begin
      if (wea) begin
        ram[addra] <= dina;
      end
      douta <= ram[addra];
    end
  end

  // Port B  
  always @(posedge clkb) begin
    if (enb) begin
      if (web) begin
        ram[addrb] <= dinb;
      end
      doutb <= ram[addrb];
    end
  end

endmodule

`default_nettype wire
