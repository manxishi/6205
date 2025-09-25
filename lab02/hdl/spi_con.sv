`timescale 1ns / 1ps
`default_nettype none

module spi_con
     #(parameter DATA_WIDTH = 8,
       parameter DATA_CLK_PERIOD = 100
      )
      (input wire   clk,
       input wire   rst,
       input wire   [DATA_WIDTH-1:0] data_in,
       input wire   trigger,
       output logic [DATA_WIDTH-1:0] data_out,
       output logic data_valid, //high when output data is present.

       output logic copi,
       input wire   cipo,
       output logic dclk,
       output logic cs
      );

    localparam int EFFECTIVE_PERIOD = (DATA_CLK_PERIOD % 2 == 1) ? (DATA_CLK_PERIOD - 1) : DATA_CLK_PERIOD;
    localparam int HALF_PERIOD = EFFECTIVE_PERIOD / 2;
    localparam int W_CNT = (DATA_WIDTH > 1) ? $clog2(DATA_WIDTH + 1) : 1;
    localparam int W_DIV = $clog2(HALF_PERIOD + 1);

    logic               busy;
    logic [W_CNT-1:0]   bit_cnt;
    logic [DATA_WIDTH-1:0] tx_shift;
    logic [DATA_WIDTH-1:0] rx_shift;
    logic [W_DIV-1:0]   div_cnt;

    always_ff @(posedge clk) begin
      if (rst) begin
        busy <= 0;
        bit_cnt <= 0;
        tx_shift <= 0;
        rx_shift <= 0;
        div_cnt <= 0;
        copi <= 0;
        dclk <= 0;
        cs <= 1;
        data_out <= 0;
        data_valid <= 0;
      end else if (trigger && !busy) begin
        busy <= 1;
        bit_cnt <= 0;
        tx_shift <= data_in;
        rx_shift <= 0;
        div_cnt <= 0;
        copi <= data_in[DATA_WIDTH-1];
        dclk <= 0;
        cs <= 0;
      end else if (busy) begin
        data_valid <= 0;
        if (div_cnt == HALF_PERIOD - 1) begin
          div_cnt <= 0;
          if (dclk == 0) begin // Rising edge of dclk
            dclk <= 1;
            rx_shift <= {rx_shift[DATA_WIDTH-2:0], cipo};
            bit_cnt <= bit_cnt + 1;
          end else begin // Falling edge of dclk
            dclk <= 0;
            if (bit_cnt == DATA_WIDTH) begin
              cs <= 1;
              busy <= 0;
              data_valid <= 1;
              copi <= 0;
              data_out <= rx_shift;
            end else begin
              copi <= tx_shift[DATA_WIDTH-2];
              tx_shift <= {tx_shift[DATA_WIDTH-2:0], 1'b0};
            end
          end
        end else begin
          div_cnt <= div_cnt + 1;
        end
      end else begin
        data_valid <= 0;
      end
    end

endmodule

`default_nettype wire
