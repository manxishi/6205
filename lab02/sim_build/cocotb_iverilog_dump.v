module cocotb_iverilog_dump();
initial begin
    $dumpfile("/Users/maggieshi/Desktop/6205/lab02/sim_build/seven_segment_controller.fst");
    $dumpvars(0, seven_segment_controller);
end
endmodule
