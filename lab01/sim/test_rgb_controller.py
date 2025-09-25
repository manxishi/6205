import cocotb
import os
import random
import sys
import logging
from pathlib import Path
from cocotb.triggers import Timer, RisingEdge
from cocotb.utils import get_sim_time as gst
from cocotb.runner import get_runner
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
    dut.r_in.value = 100
    dut.g_in.value = 10
    dut.b_in.value = 220
    await Timer(20, "ns")
    dut.rst.value = 0; #rst is off...let it run
    await Timer(100000, "ns")# run for many cycles
 

# @cocotb.test()
async def pwm_duty_test(dut):
    """Check that duty cycles roughly match expectations"""
    await cocotb.start(generate_clock(dut.clk))

    # Apply reset
    dut.rst.value = 1
    await Timer(20, "ns")
    dut.rst.value = 0

    # Set some duty cycles
    dut.r_in.value = 100
    dut.g_in.value = 10
    dut.b_in.value = 220

    # Let PWM run for many cycles to measure outputs
    cycles_to_measure = 3000
    red_high = 0
    green_high = 0
    blue_high = 0

    for _ in range(cycles_to_measure):
        await RisingEdge(dut.clk)
        if dut.r_out.value:
            red_high += 1
        if dut.g_out.value:
            green_high += 1
        if dut.b_out.value:
            blue_high += 1

    # Compute duty cycles
    red_duty   = red_high   / cycles_to_measure
    green_duty = green_high / cycles_to_measure
    blue_duty  = blue_high  / cycles_to_measure

    dut._log.info(f"Measured duty cycles: R={red_duty:.2f}, G={green_duty:.2f}, B={blue_duty:.2f}")

    # Check that the measured duty cycles are within tolerance
    # Since r/g/b inputs are 8-bit, expected duty = value / 255
    assert abs(red_duty - (100 / 255)) < 0.05, "Red duty mismatch"
    assert abs(green_duty - (10 / 255)) < 0.05, "Green duty mismatch"
    assert abs(blue_duty - (220 / 255)) < 0.05, "Blue duty mismatch"

@cocotb.test()
async def pwm_duty_test_visual(dut):
    """Check that duty cycles roughly match expectations"""
    await cocotb.start(generate_clock(dut.clk))
    # Apply reset
    dut.rst.value = 1
    await Timer(20, "ns")
    dut.rst.value = 0

    # Set some duty cycles
    dut.r_in.value = 50
    dut.g_in.value = 10
    dut.b_in.value = 20

    # Let PWM run for many cycles to measure outputs
    cycles_to_measure = 300
    red_high = 0
    green_high = 0
    blue_high = 0

    for _ in range(cycles_to_measure):
        await RisingEdge(dut.clk)
        if dut.r_out.value:
            red_high += 1
        if dut.g_out.value:
            green_high += 1
        if dut.b_out.value:
            blue_high += 1

    dut.r_in.value = 20
    dut.g_in.value = 30
    dut.b_in.value = 10

    for _ in range(2*cycles_to_measure):
        await RisingEdge(dut.clk)
        if dut.r_out.value:
            red_high += 1
        if dut.g_out.value:
            green_high += 1
        if dut.b_out.value:
            blue_high += 1


"""the code below here should largely remain unchanged in structure, though the specific files and things
specified will get updated for different simulations.
"""
def rgb_runner():
    """Simulate the counter using the Python runner."""
    hdl_toplevel_lang = os.getenv("HDL_TOPLEVEL_LANG", "verilog")
    sim = os.getenv("SIM", "icarus")
    proj_path = Path(__file__).resolve().parent.parent
    sys.path.append(str(proj_path / "sim" / "model"))
    sources = [proj_path / "hdl" / "rgb_controller.sv"] #grow/modify this as needed.
    sources += [proj_path / "hdl" / "counter.sv"] #grow/modify this as needed.
    sources += [proj_path / "hdl" / "pwm.sv"] #grow/modify this as needed.
    hdl_toplevel="rgb_controller"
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
    rgb_runner()
