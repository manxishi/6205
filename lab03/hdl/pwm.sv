module pwm(   input wire clk,
              input wire rst,
              input wire [7:0] dc_in,
              output logic sig_out);
 
    logic [31:0] count;
    logic [7:0] dc_true;

    always_ff @(posedge clk) begin
        if (rst)          dc_true <= 8'd0;
        else if (count==0) dc_true <= dc_in;
    end

    counter mc (.clk(clk),
                .rst(rst),
                .period(255),
                .count(count));

    assign sig_out = count<dc_true; //very simple threshold check
endmodule