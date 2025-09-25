module cocotb_iverilog_dump();
initial begin
    $dumpfile("/Users/maggieshi/Desktop/6205/lab01/sim/sim_build/rgb_controller.fst");
    $dumpvars(0, rgb_controller);
end
endmodule
