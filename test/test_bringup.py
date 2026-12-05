# Lab 14: host-driven bring-up through the TT harness pins only (ui/uo/uio/clk/rst_n/ena)
import os, cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, Timer

def s8(v): v = int(v); return v - 256 if v > 127 else v
def st(dut):
    u = int(dut.uio_out.value)
    return dict(valid=(u>>4)&1, sat=(u>>5)&1, skip=(u>>6)&1, wready=(u>>7)&1)

TAPS = int(os.environ.get("TAPS", 5)); NB = (TAPS + 3) // 4    # weight bytes per filter

W_A   = (0x31,) + (0x00,) * (NB - 1)                    # [+1, 0, -1, 0, ...]
W_ALL = tuple(sum(1 << (2*k) for k in range(4) if 4*b + k < TAPS) for b in range(NB))   # all +1

async def reset(dut):
    cocotb.start_soon(Clock(dut.clk, 40, "ns").start())
    dut.ena.value = 1; dut.ui_in.value = 0; dut.uio_in.value = 0; dut.rst_n.value = 0
    await ClockCycles(dut.clk, 3); dut.rst_n.value = 1; await ClockCycles(dut.clk, 1)

async def load_w(dut, *bytes_):
    assert len(bytes_) == NB, f"need {NB} weight bytes for TAPS={TAPS}"
    for byte in bytes_:
        await FallingEdge(dut.clk); dut.ui_in.value = byte; dut.uio_in.value = 0b0011
    await FallingEdge(dut.clk); dut.uio_in.value = 0

async def sample(dut, x, extra=0):
    await FallingEdge(dut.clk); dut.ui_in.value = x & 0xFF; dut.uio_in.value = 0b0010 | extra
    await FallingEdge(dut.clk); dut.uio_in.value = extra
    for lat in range(1, 5):
        if st(dut)["valid"]: return s8(dut.uo_out.value), lat, st(dut)
        await FallingEdge(dut.clk)
    raise AssertionError(f"no out_valid for x={x}")

@cocotb.test()
async def bringup_procedure(dut):
    await reset(dut)
    assert dut.uio_oe.value == 0xF0, "uio_oe must be F0"
    assert st(dut)["wready"] == 0, "1: w_ready must be 0 after reset"
    await load_w(dut, *W_A)                                   # 2: [+1, 0, -1]
    assert st(dut)["wready"] == 1, "2: w_ready after weight byte"
    ys = []
    for x in (10, 20, 30):                                   # 3
        y, lat, _ = await sample(dut, x); ys.append(y); dut._log.info(f"x={x} -> Y={y} (valid after {lat} falling edges)")
    assert ys == [10, 20, 20], f"3: got {ys}"
    for i in range(3):                                       # 4
        y, _, s = await sample(dut, 0)
    assert s["skip"] == 1 and y == 0, "4: all_skip on zero window"
    await load_w(dut, *W_ALL)                                   # 5: [+1,+1,+1]
    for i in range(TAPS): y, _, s = await sample(dut, 127)
    assert y == 127 and s["sat"] == 1, f"5: saturation, Y={y} sat={s['sat']}"
    dut.uio_in.value = 0b1000; await Timer(1, "ns")
    assert s8(dut.uo_out.value) == (127 * TAPS) >> 8, f"5: hi_sel view {s8(dut.uo_out.value)} (expect {127*TAPS}>>>8)"
    dut.uio_in.value = 0
    await load_w(dut, *W_A)                                   # 6: clear keeps weights
    await sample(dut, 50)
    await FallingEdge(dut.clk); dut.uio_in.value = 0b0100; await FallingEdge(dut.clk); dut.uio_in.value = 0
    assert st(dut)["wready"] == 1, "6: weights kept after clear"
    y, _, _ = await sample(dut, 5)
    assert y == 5, f"6: after clear expect 5 (empty window), got {y}"
    dut._log.info("bring-up procedure steps 1-6 PASS")

@cocotb.test()
async def illegal_transactions(dut):
    await reset(dut); await load_w(dut, *W_A)
    y0, _, _ = await sample(dut, 40)
    dut.ui_in.value = 99                                      # a) DATA changes, no strobe
    for _ in range(4):
        await FallingEdge(dut.clk)
        assert st(dut)["valid"] == 0 and s8(dut.uo_out.value) == y0, "a) DATA without strobe changed Y/valid"
    await FallingEdge(dut.clk); dut.ui_in.value = W_ALL[0]; dut.uio_in.value = 0b0001   # b) load_w without strobe
    await ClockCycles(dut.clk, 3); dut.uio_in.value = 0
    y, _, _ = await sample(dut, 7)
    assert y == 7 - 0, f"b) weights changed without strobe (y={y})"   # window [7,40,...]: +7, -x[n-2]=0
    y, _, _ = await sample(dut, 1, extra=0xF0)                # c) host also drives the output pins
    assert dut.uio_oe.value == 0xF0 and y == 1 - 40, f"c) uio_in[7:4] must be ignored (y={y})"
    dut._log.info("illegal/ignored transactions a-c PASS")
