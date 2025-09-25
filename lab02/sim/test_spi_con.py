import cocotb
import os
import random
import sys
from math import log
import logging
from pathlib import Path
from cocotb.clock import Clock
from cocotb.triggers import Timer, ClockCycles, RisingEdge, FallingEdge, ReadOnly, with_timeout
from cocotb.utils import get_sim_time as gst
from cocotb.runner import get_runner
test_file = os.path.basename(__file__).replace(".py","")

# utility function to reverse bits:
def reverse_bits(n,size):
    reversed_n = 0
    for i in range(size):
        reversed_n = (reversed_n << 1) | (n & 1)
        n >>= 1
    return reversed_n

# test spi message:
SPI_RESP_MSG = 0x2345
#flip them:
SPI_RESP_MSG = reverse_bits(SPI_RESP_MSG,16)

# this module below is a simple "fake" spi module written in Python that we can...
# test our design against.
async def test_spi_device(dut):
  count = 0
  count_max = 16 #change for different sizes
  while True:
    await FallingEdge(dut.cs) #listen for falling CS
    dut.cipo.value = (SPI_RESP_MSG>>count)&0x1 #feed in lowest bit
    dut._log.info(f"SPI peripheral Device Sending: {dut.cipo.value}")
    count+=1
    count%=16
    while dut.cs.value.integer ==0:
      await RisingEdge(dut.dclk)
      bit = dut.copi.value.integer #grab value:
      dut._log.info(f"SPI peripheral Device Receiving: {bit}")
      await FallingEdge(dut.dclk)
      dut.cipo.value = (SPI_RESP_MSG>>count)&0x1 #feed in lowest bit
      dut._log.info(f"SPI peripheral Device Sending: {dut.cipo.value}")
      count+=1
      count%=16

@cocotb.test()
async def test_a(dut):
    """cocotb test for the SPI module"""
    dut._log.info("Starting...")
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())
    cocotb.start_soon(test_spi_device(dut))
    dut._log.info("Holding reset...")
    dut.rst.value = 1
    dut.trigger.value = 0
    dut.data_in.value = 0xBEEF&0xFFFF #set in 16 bit input value
    await ClockCycles(dut.clk, 3) #wait three clock cycles
    assert dut.cs.value.integer==1, "cs is not 1 on reset!"
    await  FallingEdge(dut.clk)
    dut.rst.value = 0 #un reset device
    await ClockCycles(dut.clk, 3) #wait a few clock cycles
    await  FallingEdge(dut.clk)
    dut._log.info("Setting Trigger")
    dut.trigger.value = 1
    await ClockCycles(dut.clk, 1,rising=False)
    dut.data_in.value = 0xAAAA # once trigger in is off, don't expect data_in to stay the same!!
    dut.trigger.value = 0
    await with_timeout(RisingEdge(dut.data_valid),5000,'ns')
    await ReadOnly()
    data_out = dut.data_out.value
    dut._log.info(f"Receiver Data: {data_out}")
    await ClockCycles(dut.clk, 300)
    


@cocotb.test()
async def test_basic_16bit_transfer(dut):
    """Basic: 16-bit transfer asserts data_valid and toggles CS correctly."""
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())
    cocotb.start_soon(test_spi_device(dut))

    # Reset
    dut.rst.value = 1
    dut.trigger.value = 0
    dut.data_in.value = 0x1234
    await ClockCycles(dut.clk, 3)
    assert dut.cs.value.integer == 1
    dut.rst.value = 0
    await ClockCycles(dut.clk, 2)

    # Start transaction
    dut.trigger.value = 1
    await ClockCycles(dut.clk, 1)
    dut.trigger.value = 0

    # CS should go low during transfer
    await FallingEdge(dut.cs)
    assert dut.cs.value.integer == 0

    # Wait for data_valid
    await with_timeout(RisingEdge(dut.data_valid), 10000, 'ns')
    await ReadOnly()

    # After completion CS should be high and data_valid=1
    assert dut.cs.value.integer == 1
    assert dut.data_valid.value.integer == 1


@cocotb.test()
async def test_trigger_ignored_while_busy(dut):
    """Trigger pulses during busy should be ignored (single completion)."""
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())
    cocotb.start_soon(test_spi_device(dut))

    # Reset
    dut.rst.value = 1
    dut.trigger.value = 0
    dut.data_in.value = 0xAAAA
    await ClockCycles(dut.clk, 3)
    dut.rst.value = 0
    await ClockCycles(dut.clk, 2)

    # Start first transaction
    dut.trigger.value = 1
    await ClockCycles(dut.clk, 1)
    dut.trigger.value = 0

    # While busy (CS low), try triggering with new data
    await FallingEdge(dut.cs)
    dut.data_in.value = 0xDEAD
    dut.trigger.value = 1
    await ClockCycles(dut.clk, 1)
    dut.trigger.value = 0

    # Check no early completion
    for _ in range(5):
        assert dut.data_valid.value.integer == 0
        await ClockCycles(dut.clk, 1)

    # Wait for completion of first transaction
    await with_timeout(RisingEdge(dut.data_valid), 10000, 'ns')
    await ReadOnly()
    assert dut.cs.value.integer == 1


@cocotb.test()
async def test_copi_msb_on_start(dut):
    """COPI should drive MSB of data_in at transaction start (Mode 0)."""
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())
    cocotb.start_soon(test_spi_device(dut))

    # Reset
    dut.rst.value = 1
    await ClockCycles(dut.clk, 2)
    dut.rst.value = 0
    await ClockCycles(dut.clk, 2)

    # Load data and trigger
    tx = 0xBEEF
    dut.data_in.value = tx
    dut.trigger.value = 1
    await ClockCycles(dut.clk, 1)
    dut.trigger.value = 0

    # When CS falls, COPI should present MSB immediately before first rising edge
    await FallingEdge(dut.cs)
    await ReadOnly()
    expected_msb = (tx >> 15) & 0x1
    assert dut.copi.value.integer == expected_msb, "COPI did not present MSB at start"

def spi_con_runner():
    """Simulate the counter using the Python runner."""
    hdl_toplevel_lang = os.getenv("HDL_TOPLEVEL_LANG", "verilog")
    sim = os.getenv("SIM", "icarus")
    proj_path = Path(__file__).resolve().parent.parent
    sys.path.append(str(proj_path / "sim" / "model"))
    sources = [proj_path / "hdl" / "spi_con.sv"]
    build_test_args = ["-Wall"]
    parameters = {'DATA_WIDTH': 16, 'DATA_CLK_PERIOD':10} #!!!change these to do different versions
    sys.path.append(str(proj_path / "sim"))
    hdl_toplevel = "spi_con"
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
    spi_con_runner()