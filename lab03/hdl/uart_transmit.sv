`timescale 1ns / 1ps
`default_nettype none

module uart_transmit
  #(
    parameter INPUT_CLOCK_FREQ = 100_000_000,
    parameter BAUD_RATE = 115200
    )
   (
    input wire 	     clk,
    input wire 	     rst,
    input wire [7:0] din,
    input wire 	     trigger,
    output logic     busy,
    output logic     dout
    );

    localparam int BAUD_BIT_PERIOD = INPUT_CLOCK_FREQ / BAUD_RATE;
    localparam int w_bit = $clog2(BAUD_BIT_PERIOD + 1);
    logic [7:0] tx_shift;
    logic [w_bit:0] count;
    logic [3:0] num;

    always_ff @(posedge clk) begin
        if (rst) begin
            busy <= 0;
            tx_shift <= 0;
            count <= 0;
            dout <= 1;
            num <= 0;
        end else if (trigger & !busy) begin
            busy <= 1;
            tx_shift <= din;
            dout <= 0;              // Set start bit
            count <= 0;
            num <= 0;
        end else if (busy) begin
            if (count == BAUD_BIT_PERIOD - 1) begin
                count <= 0;
                if (num < 8) begin
                    // Send data bits
                    dout <= tx_shift[0];
                    tx_shift <= {1'b0, tx_shift[7:1]};
                    num <= num + 1;
                end else if (num == 8) begin
                    // Send stop bit
                    dout <= 1;
                    num <= num + 1;
                end else begin
                    // Transmission complete
                    busy <= 0;
                    dout <= 1;
                    num <= 0;
                end
            end else begin
                count <= count + 1;
            end
        end else begin
            dout <= 1;  // Back to high in idle
            num <= 0;
        end
    end
   // TODO: module to transmit on UART


endmodule // uart_transmit

`default_nettype wire
