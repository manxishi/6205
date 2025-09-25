# test_uart_receive.py
import os
import random
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, FallingEdge, ClockCycles, ReadOnly
from cocotb.runner import get_runner


# -------------------------
# Helpers
# -------------------------

def _int_param_or(dut, name, default):
    """Read a Verilog parameter (or attribute) if present; fallback to default."""
    try:
        return int(getattr(dut, name))
    except Exception:
        return int(default)

async def reset(dut, cycles=3):
    dut.rst.value = 1
    dut.din.value = 1  # idle high on UART line
    await ClockCycles(dut.clk, cycles)
    dut.rst.value = 0
    await ClockCycles(dut.clk, 1)

async def uart_drive_byte(dut, byte, clocks_per_bit, gap_bits=0):
    """
    Drive one UART frame onto 'din':
      start(0), 8 data bits LSB-first, stop(1).
    Optional 'gap_bits' extra idle bit-times after the stop.
    """
    # Start bit (0)
    dut.din.value = 0
    await ClockCycles(dut.clk, clocks_per_bit)

    # 8 data bits, LSB first
    for i in range(8):
        dut.din.value = (byte >> i) & 1
        await ClockCycles(dut.clk, clocks_per_bit)

    # Stop bit (1)
    dut.din.value = 1
    await ClockCycles(dut.clk, clocks_per_bit)

    # Optional gap (idle high)
    if gap_bits:
        await ClockCycles(dut.clk, gap_bits * clocks_per_bit)

async def uart_glitch_start(dut, short_cycles):
    """
    Drive a spurious short low pulse on 'din' shorter than half a bit-time.
    Should be ignored by a proper receiver (no dout_valid).
    """
    dut.din.value = 0
    await ClockCycles(dut.clk, short_cycles)
    dut.din.value = 1
    await ClockCycles(dut.clk, 2)  # small settle


# -------------------------
# Tests
# -------------------------

@cocotb.test()
async def rx_basic_smoke(dut):
    """
    Send one known byte. Expect:
      - dout_valid pulses exactly once
      - dout equals sent byte (LSB-first assembly)
      - line is idle-high when not receiving
    """
    # Clock
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())

    # Parameters
    clk_hz = _int_param_or(dut, "INPUT_CLOCK_FREQ", 1_000_000)
    baud   = _int_param_or(dut, "BAUD_RATE", 100_000)
    clocks_per_bit = max(1, round(clk_hz / baud))
    dut._log.info(f"CPB={clocks_per_bit} (clk={clk_hz} Hz, baud={baud} bps)")

    await reset(dut)

    test_byte = 0xA5  # 0b1010_0101

    # Watch for dout_valid
    valid_count = 0
    observed = []

    async def monitor():
        nonlocal valid_count
        while True:
            await RisingEdge(dut.clk)
            await ReadOnly()
            if int(dut.dout_valid.value) == 1:
                valid_count += 1
                observed.append(int(dut.dout.value))

    cocotb.start_soon(monitor())

    await uart_drive_byte(dut, test_byte, clocks_per_bit, gap_bits=1)

    # Give time to settle
    await ClockCycles(dut.clk, clocks_per_bit)

    assert valid_count == 1, f"dout_valid should pulse once, saw {valid_count}"
    assert observed[0] == test_byte, f"Received 0x{observed[0]:02X}, expected 0x{test_byte:02X}"
    assert int(dut.din.value) == 1, "UART line should idle high when not receiving"


@cocotb.test()
async def rx_back_to_back_bytes(dut):
    """
    Send several bytes back-to-back (stop bit only, no extra gap).
    Expect a dout_valid pulse per byte with correct order/content.
    """
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())
    clk_hz = _int_param_or(dut, "INPUT_CLOCK_FREQ", 1_000_000)
    baud   = _int_param_or(dut, "BAUD_RATE", 100_000)
    cpb    = max(1, round(clk_hz / baud))

    await reset(dut)

    stream = [0x00, 0xFF, 0x12, 0x34, 0x7E]
    vals = []

    async def collect():
        while len(vals) < len(stream):
            await RisingEdge(dut.clk)
            await ReadOnly()
            if int(dut.dout_valid.value):
                vals.append(int(dut.dout.value))

    cocotb.start_soon(collect())

    for b in stream:
        await uart_drive_byte(dut, b, cpb, gap_bits=0)  # tight framing
    # Give a little time for last valid to appear
    await ClockCycles(dut.clk, cpb)

    assert vals == stream, f"Back-to-back mismatch: got {vals}, expected {stream}"


@cocotb.test()
async def rx_ignores_short_start_glitch(dut):
    """
    Create a spurious short low pulse (< half bit) on din.
    Expect no dout_valid.
    """
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())
    clk_hz = _int_param_or(dut, "INPUT_CLOCK_FREQ", 1_000_000)
    baud   = _int_param_or(dut, "BAUD_RATE", 100_000)
    cpb    = max(1, round(clk_hz / baud))

    await reset(dut)

    # Monitor for any dout_valid
    got_valid = False

    async def watch():
        nonlocal got_valid
        for _ in range(10 * cpb):
            await RisingEdge(dut.clk)
            await ReadOnly()
            if int(dut.dout_valid.value):
                got_valid = True
                break

    cocotb.start_soon(watch())

    # Glitch shorter than half a bit-time
    await uart_glitch_start(dut, short_cycles=max(1, (cpb // 2) - 1))
    await ClockCycles(dut.clk, cpb)

    assert not got_valid, "Receiver should ignore too-short start glitches (no dout_valid expected)"


@cocotb.test()
async def rx_rejects_bad_stop_bit(dut):
    """
    Drive a frame with a bad stop bit (hold low instead of high).
    Expect no dout_valid for that frame.
    Then send a good frame and verify it is received.
    """
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())
    clk_hz = _int_param_or(dut, "INPUT_CLOCK_FREQ", 1_000_000)
    baud   = _int_param_or(dut, "BAUD_RATE", 100_000)
    cpb    = max(1, round(clk_hz / baud))

    await reset(dut)

    bad = 0x55
    good = 0xC3
    got = []

    async def collect():
        while len(got) < 1:  # we only expect the good one
            await RisingEdge(dut.clk)
            await ReadOnly()
            if int(dut.dout_valid.value):
                got.append(int(dut.dout.value))

    cocotb.start_soon(collect())

    # --- Bad frame: proper start+data, but stop held low ---
    # Start
    dut.din.value = 0
    await ClockCycles(dut.clk, cpb)
    # Data bits
    for i in range(8):
        dut.din.value = (bad >> i) & 1
        await ClockCycles(dut.clk, cpb)
    # Bad stop (0 instead of 1)
    dut.din.value = 0
    await ClockCycles(dut.clk, cpb)

    # Idle high briefly
    dut.din.value = 1
    await ClockCycles(dut.clk, cpb)

    # --- Good frame ---
    await uart_drive_byte(dut, good, cpb, gap_bits=1)
    await ClockCycles(dut.clk, cpb)

    assert got == [good], f"Bad stop should be discarded; expected only [{good:#04x}], got {got}"


# -------------------------
# Optional: Python runner
# -------------------------

def uart_rx_runner():
    """
    Build & run with:  python test_uart_receive.py
    Adjust 'sources' and 'hdl_toplevel' to match your tree.
    """
    sim = os.getenv("SIM", "icarus")
    proj = Path(__file__).resolve().parent.parent  # assume tests live in sim/
    sources = [proj / "hdl" / "uart_receive.sv"]    # <-- change if needed

    parameters = {
        # Use divisible values for fast sim; override via env if desired
        "INPUT_CLOCK_FREQ": 1_000_000,  # 1 MHz
        "BAUD_RATE": 100_000,           # 100 kbps (10 clocks/bit)
    }

    runner = get_runner(sim)
    runner.build(
        sources=[str(s) for s in sources],
        hdl_toplevel="uart_receive",    # <-- change if your module name differs
        parameters=parameters,
        timescale=('1ns', '1ps'),
        always=True,
        waves=True,
        build_args=["-Wall"],
    )
    test_module = os.path.basename(__file__).replace(".py", "")
    runner.test(
        hdl_toplevel="uart_receive",
        test_module=test_module,
        waves=True,
    )

if __name__ == "__main__":
    uart_rx_runner()
