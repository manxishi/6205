`timescale 1ns / 1ps
`default_nettype none
 
module uart_receive
  #(
    parameter INPUT_CLOCK_FREQ = 100_000_000,
    parameter BAUD_RATE = 115200
    )
   (
    input wire 	       clk,
    input wire 	       rst,
    input wire 	       din,
    output logic       dout_valid,
    output logic [7:0] dout
    );
 
    typedef enum {
        IDLE = 0,
        START = 1,
        DATA = 2,
        STOP = 3,
        TRANSMIT = 4
    } uart_state;
 
    // note: for the online checker, don't rename this variable
    uart_state state;

    localparam int BAUD_BIT_PERIOD = INPUT_CLOCK_FREQ / BAUD_RATE;
    localparam int w_bit = $clog2(BAUD_BIT_PERIOD + 1);
    logic [7:0] rx_shift;
    logic [w_bit:0] count;
    logic [3:0] num;
 
    // TODO: module to read UART rx wire
    always_ff @(posedge clk) begin
        if (rst) begin
            state <= IDLE;
            dout_valid <= 0;
            num <= 0;
            count <= 0;
            rx_shift <= 0;
        end else begin
            if (state == IDLE) begin
                dout_valid <= 0;
                if (din == 0) begin
                    state <= START;
                    count <= 0;
                    num <= 0;
                end
            end else if (state == START) begin
                if (count == BAUD_BIT_PERIOD >> 1) begin
                    count <= 0;
                    if (din != 0) begin
                        state <= IDLE;
                    end else begin
                        state <= DATA;
                    end
                end else begin
                    count <= count + 1;
                end
            end else if (state == DATA) begin
                if (count == BAUD_BIT_PERIOD - 1) begin
                    count <= 0;
                    rx_shift <= {din, rx_shift[7:1]};
                    if (num == 7) begin
                        state <= STOP;
                    end else begin
                        // Receive data bits
                        num <= num + 1;
                    end
                end else begin
                    count <= count + 1;
                end
            end else if (state == STOP) begin
                if (count == BAUD_BIT_PERIOD - 1) begin
                    count <= 0;
                    if (din != 1) begin
                        state <= IDLE;
                    end else begin
                        state <= TRANSMIT;
                    end
                end else begin
                    count <= count + 1;
                end
            end else if (state == TRANSMIT) begin
                dout <= rx_shift;
                dout_valid <= 1;
                state <= IDLE;
            end
        end
    end

endmodule // uart_receive
 
`default_nettype wire