import cocotb
import os
import random
import sys
import logging
from pathlib import Path
from cocotb.triggers import Timer
from cocotb.utils import get_sim_time as gst
from cocotb.runner import get_runner
 
#cheap way to get the name of current file for runner:
test_file = os.path.basename(__file__).replace(".py","")

async def generate_clock(clock_wire):
    while True: # repeat forever
        clock_wire.value = 0
        await Timer(5,units="ns")
        clock_wire.value = 1
        await Timer(5,units="ns")
 
# @cocotb.test()
async def first_test(dut):
    """First cocotb test?"""
    await cocotb.start( generate_clock( dut.clk ) ) #launches clock
    dut.rst.value = 1
    dut.period.value = 3
    await Timer(5, "ns")
    await Timer(5, "ns")
    dut.rst.value = 0 #rst is off...let it run
    count = dut.count.value
    dut._log.info(f"Checking count @ {gst('ns')} ns: count: {count}")
    await Timer(5, "ns")
    await Timer(5, "ns")
    count = dut.count.value
    dut._log.info(f"Checking count @ {gst('ns')} ns: count: {count}")
    await Timer(5, "ns")
    await Timer(5, "ns")
    count = dut.count.value
    dut._log.info(f"Checking count @ {gst('ns')} ns: count: {count}")
    await Timer(100, "ns")
    dut.period.value = 15
    await Timer(1000, "ns")
    count = dut.count.value
    dut._log.info(f"Checking count @ {gst('ns')} ns: count: {count}")
	


import cocotb
from cocotb.triggers import RisingEdge, Timer
from cocotb.utils import get_sim_time


# Background clock generator
async def generate_clock(clk_signal, period_ns=10):
    """Drive clock with given period (default = 10 ns)."""
    half_period = period_ns // 2
    while True:
        clk_signal.value = 0
        await Timer(half_period, units="ns")
        clk_signal.value = 1
        await Timer(half_period, units="ns")

@cocotb.test()
async def improved_counter_tb(dut):
    """Testbench for improved counter."""
    # Start free-running clock
    cocotb.start_soon(generate_clock(dut.clk))

    # Reset
    dut.rst.value = 1
    dut.period.value = 5  # small value
    await RisingEdge(dut.clk)  # hold reset at least 1 cycle
    await RisingEdge(dut.clk)
    dut.rst.value = 0  # release reset

    # After reset, count should be 0
    assert dut.count.value == 0, f"Count not zero after reset @ {get_sim_time('ns')} ns"

    # Let the counter run for a few cycles and check count values
    for _ in range(15):
        await RisingEdge(dut.clk)
        dut._log.info(f"[{get_sim_time('ns')} ns] count={dut.count.value}")

    # Change period to a larger value and observe
    dut.period.value = 8
    dut._log.info("Changed period to 8")
    for _ in range(20):
        await RisingEdge(dut.clk)
        dut._log.info(f"[{get_sim_time('ns')} ns] count={dut.count.value}")

    # Mid-count reset
    dut._log.info("Asserting reset mid-count")
    dut.rst.value = 1
    await RisingEdge(dut.clk)  # hold reset for 1 cycle
    await RisingEdge(dut.clk)
    # During reset, count should stay 0
    assert dut.count.value == 0, f"Count not held at 0 during reset @ {get_sim_time('ns')} ns"

    # Release reset
    dut.rst.value = 0
    dut._log.info("Released reset")
    await RisingEdge(dut.clk)
    assert dut.count.value == 0, f"Counter did not restart at 0 after reset @ {get_sim_time('ns')} ns"

    # Let it run a few more cycles
    for _ in range(10):
        await RisingEdge(dut.clk)
        dut._log.info(f"[{get_sim_time('ns')} ns] count={dut.count.value}")

# @cocotb.test()
# async def first_test(dut):
#     """ First cocotb test?"""
#     # write your test here!
# 	  # throughout your test, use "assert" statements to test for correct behavior
# 	  # replace the assertion below with useful statements
#     await cocotb.start( generate_clock( dut.clk ) )
 
"""the code below should largely remain unchanged in structure, though the specific files and things
specified should get updated for different simulations.
"""
def counter_runner():
    """Simulate the counter using the Python runner."""
    hdl_toplevel_lang = os.getenv("HDL_TOPLEVEL_LANG", "verilog")
    sim = os.getenv("SIM", "icarus")
    proj_path = Path(__file__).resolve().parent.parent
    sys.path.append(str(proj_path / "sim" / "model"))
    sources = [proj_path / "hdl" / "counter.sv"] #grow/modify this as needed.
    hdl_toplevel = "counter"
    build_test_args = ["-Wall"]#,"COCOTB_RESOLVE_X=ZEROS"]
    parameters = {}
    sys.path.append(str(proj_path / "sim"))
    runner = get_runner(sim)
    runner.build(
        sources=sources,
        hdl_toplevel=hdl_toplevel,
        always=True,
        build_args=build_test_args,
        parameters=parameters,
        timescale = ('1ns','1ps'),
        waves=True
    )
    run_test_args = []
    runner.test(
        hdl_toplevel=hdl_toplevel,
        test_module=test_file,
        test_args=run_test_args,
        waves=True
    )
 
if __name__ == "__main__":
    counter_runner()