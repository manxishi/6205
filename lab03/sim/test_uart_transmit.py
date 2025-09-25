# test_uart_tx.py
import cocotb
import os
import sys
import random
from pathlib import Path
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge, FallingEdge, ReadOnly
from cocotb.runner import get_runner

# ---------- Helpers ----------

def _int_param_or(dut, name, default):
    """Read a Verilog parameter (or attribute) if present, else return default."""
    try:
        return int(getattr(dut, name))
    except Exception:
        return int(default)

async def reset_dut(dut, cycles=5):
    dut.rst.value = 1
    await ClockCycles(dut.clk, cycles)
    dut.rst.value = 0
    await ClockCycles(dut.clk, 1)

async def drive_tx(dut, byte):
    """Kick off a transmit if DUT isn't busy; leave trigger high for 1 clk."""
    # Wait until not busy
    while int(dut.busy.value) != 0:
        await RisingEdge(dut.clk)
    dut.din.value = byte
    dut.trigger.value = 1
    await RisingEdge(dut.clk)
    dut.trigger.value = 0

async def wait_for_start_bit(dut):
    """Wait for the falling edge on dout that marks the start bit."""
    # Ensure we're in idle-high first
    while int(dut.dout.value) != 1:
        await RisingEdge(dut.clk)
    # Now wait for a falling edge (start)
    while int(dut.dout.value) != 0:
        await RisingEdge(dut.clk)

async def sample_frame(dut, clocks_per_bit):
    """
    After start bit has just gone low, sample:
      - mid-start
      - each of the 8 data bits (LSB first)
      - stop bit
    Returns (data_byte, start_ok, stop_ok)
    """
    # Sample at the middle of each bit for robustness.
    half = max(1, clocks_per_bit // 2)

    # Mid-start check
    await ClockCycles(dut.clk, half)
    await ReadOnly()
    start_ok = (int(dut.dout.value) == 0)

    # Sample 8 data bits LSB-first
    bits = []
    for _ in range(8):
        # Advance to middle of next bit cell
        await ClockCycles(dut.clk, clocks_per_bit)
        await ReadOnly()
        bits.append(int(dut.dout.value))

    # Stop bit
    await ClockCycles(dut.clk, clocks_per_bit)
    await ReadOnly()
    stop_ok = (int(dut.dout.value) == 1)

    # Reconstruct byte (LSB-first)
    value = 0
    for i, b in enumerate(bits):
        value |= (b & 1) << i
    return value, start_ok, stop_ok

async def expect_busy_duration(dut, clocks_per_bit, total_bits, slack=1):
    """
    Check that busy stays high for approximately (total_bits * clocks_per_bit) cycles.
    'slack' allows for fencepost differences in certain designs.
    """
    # Wait for busy to assert
    while int(dut.busy.value) == 0:
        await RisingEdge(dut.clk)
    count = 0
    while int(dut.busy.value) == 1:
        await RisingEdge(dut.clk)
        count += 1

    expected = total_bits * clocks_per_bit
    dut._log.info(f"busy was high for {count} cycles; expected ~{expected}")
    assert (expected - slack) <= count <= (expected + slack), \
        f"busy high cycles {count} not within [{expected - slack}, {expected + slack}]"

# ---------- Core Tests ----------

@cocotb.test()
async def uart_tx_basic_smoke(dut):
    """
    Send one known byte and verify:
      - idle line is high
      - start bit = 0
      - data bits LSB-first
      - stop bit = 1
      - busy covers start+8 data+stop bits
    """
    # Bring up clock
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())

    # Pull parameters (fall back to convenient divisible defaults)
    input_clk_hz = _int_param_or(dut, "INPUT_CLOCK_FREQ", 1_000_000)
    baud = _int_param_or(dut, "BAUD_RATE", 100_000)
    clocks_per_bit = max(1, round(input_clk_hz / baud))
    dut._log.info(f"Sim params: INPUT_CLOCK_FREQ={input_clk_hz} Hz, BAUD_RATE={baud} bps, "
                  f"clocks_per_bit={clocks_per_bit}")

    # Reset
    await reset_dut(dut)
    await ReadOnly()
    assert int(dut.dout.value) == 1, "UART line should idle high"

    # Transmit a byte
    tx_byte = 0xA5  # 0b1010_0101 -> LSB-first pattern is 1,0,1,0,0,1,0,1
    await drive_tx(dut, tx_byte)

    # Busy should assert and remain for 10 bit-times (start + 8 + stop)
    cocotb.start_soon(expect_busy_duration(dut, clocks_per_bit, total_bits=10))

    # Watch wire and decode
    await wait_for_start_bit(dut)
    data, start_ok, stop_ok = await sample_frame(dut, clocks_per_bit)

    assert start_ok, "Start bit not held low for full bit-time"
    assert data == tx_byte, f"Data mismatch: got 0x{data:02X}, expected 0x{tx_byte:02X}"
    assert stop_ok, "Stop bit not high"

    # Back to idle-high
    # Give one extra bit-time to return idle
    await ClockCycles(dut.clk, clocks_per_bit)
    await ReadOnly()
    assert int(dut.dout.value) == 1, "UART line should return to idle high after frame"

@cocotb.test()
async def uart_tx_random_bytes(dut):
    """
    Send a bunch of random bytes back-to-back (only when not busy) and verify all decoded.
    """
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())

    input_clk_hz = _int_param_or(dut, "INPUT_CLOCK_FREQ", 1_000_000)
    baud = _int_param_or(dut, "BAUD_RATE", 100_000)
    clocks_per_bit = max(1, round(input_clk_hz / baud))

    await reset_dut(dut)

    N = 8
    sent = [random.randrange(0, 256) for _ in range(N)]
    received = []

    for byte in sent:
        await drive_tx(dut, byte)
        await wait_for_start_bit(dut)
        data, start_ok, stop_ok = await sample_frame(dut, clocks_per_bit)
        assert start_ok and stop_ok, "Bad start/stop during random run"
        received.append(data)
        # A little gap (not required if DUT is robust, but keeps waveforms clean)
        await ClockCycles(dut.clk, clocks_per_bit)

    assert received == sent, f"Stream mismatch:\n sent     {sent}\n received {received}"

@cocotb.test()
async def uart_tx_ignores_trigger_while_busy(dut):
    """
    Verify that triggers asserted while 'busy' is high do not interrupt or corrupt the frame.
    We attempt to re-trigger mid-frame with a *different* byte and check the first byte still goes out.
    """
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())

    input_clk_hz = _int_param_or(dut, "INPUT_CLOCK_FREQ", 1_000_000)
    baud = _int_param_or(dut, "BAUD_RATE", 100_000)
    clocks_per_bit = max(1, round(input_clk_hz / baud))

    await reset_dut(dut)

    first = 0x3C
    second = 0xE7

    # Start the first transmit
    await drive_tx(dut, first)

    # While busy, hammer trigger with a different byte for a few cycles
    # This should be ignored by a correct implementation.
    tries = clocks_per_bit * 3  # poke for ~3 bit-times
    for _ in range(tries):
        if int(dut.busy.value) == 1:
            dut.din.value = second
            dut.trigger.value = 1
        await RisingEdge(dut.clk)
        dut.trigger.value = 0

    # Decode what actually came out
    await wait_for_start_bit(dut)
    data, start_ok, stop_ok = await sample_frame(dut, clocks_per_bit)
    assert start_ok and stop_ok, "Bad start/stop around re-trigger test"
    assert data == first, f"DUT accepted trigger while busy (got 0x{data:02X}, expected 0x{first:02X})"

    # After line returns idle, send second for real and verify it now transmits
    await ClockCycles(dut.clk, clocks_per_bit * 2)
    await drive_tx(dut, second)
    await wait_for_start_bit(dut)
    data2, s_ok2, p_ok2 = await sample_frame(dut, clocks_per_bit)
    assert s_ok2 and p_ok2 and data2 == second, "Follow-up transmit failed after busy period"

# ---------- Optional: Python runner (invoke this file directly to build+run) ----------

def uart_runner():
    """
    Simulate the UART transmitter using the cocotb runner.

    Adjust `sources` and `hdl_toplevel` to match your project layout.
    """
    sim = os.getenv("SIM", "icarus")
    proj_path = Path(__file__).resolve().parent.parent  # assumes tests live in sim/ or similar
    # Point these to your actual HDL sources:
    sources = [
        proj_path / "hdl" / "uart_transmit.sv",   # <- change if your filename differs
    ]
    parameters = {
        # Choose divisible values for clean sampling during tests; override as needed
        "INPUT_CLOCK_FREQ": 1_000_000,  # 1 MHz
        "BAUD_RATE": 100_000,           # 100 kbps -> 10 clk/bit
    }

    runner = get_runner(sim)
    runner.build(
        sources=[str(s) for s in sources],
        hdl_toplevel="uart_transmit",          # <- change if your module name differs
        parameters=parameters,
        timescale=('1ns', '1ps'),
        always=True,
        waves=True,
        build_args=["-Wall"],
    )
    # test_module is this file without .py
    test_module = os.path.basename(__file__).replace(".py", "")
    runner.test(
        hdl_toplevel="uart_transmit",
        test_module=test_module,
        waves=True,
    )

if __name__ == "__main__":
    uart_runner()
