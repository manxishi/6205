module cocotb_iverilog_dump();
initial begin
    $dumpfile("/Users/maggieshi/Desktop/6205/lab02/sim/sim_build/spi_con.fst");
    $dumpvars(0, spi_con);
end
endmodule
