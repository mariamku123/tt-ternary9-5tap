# cocotb tests for the ternary 1-D convolution (pins only -> works for RTL and gate level)
import random, collections
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, FallingEdge, ClockCycles, Timer

import os
TAPS = int(os.environ.get("TAPS", 5))           # must match project.v
LOAD, STB, CLR, HI = 1, 2, 4, 8               # uio_in bits
VALID, SAT, SKIP, WRDY = 4, 5, 6, 7           # uio_out bits
CODE = {0: 0, 1: 1, -1: 3}                    # weight -> 2-bit code
VAL = {0: 0, 1: 1, 3: -1, 2: 0}               # 2-bit code -> weight (10 = reserved = 0)
bit = lambda v, n: (int(v) >> n) & 1
s8 = lambda v: v - 256 if v & 0x80 else v
COV = collections.Counter()                   # functional coverage bins (all tests)

class Model:
    def __init__(s): s.codes = [0] * TAPS; s.hist = [0] * (TAPS - 1); s.y = 0
    def load(s, codes): s.codes = list(codes)
    def clear(s): s.hist = [0] * (TAPS - 1); s.y = 0
    def push(s, x):
        win = [x] + s.hist
        s.y = sum(VAL[c] * v for c, v in zip(s.codes, win))
        s.skip = all(VAL[c] == 0 or v == 0 for c, v in zip(s.codes, win))
        for j, c in enumerate(s.codes): COV[f'tap{j}_code{c}'] += 1
        COV['zero_window' if s.skip else 'active'] += 1
        COV['y_neg' if s.y < 0 else 'y_pos' if s.y > 0 else 'y_zero'] += 1
        if s.y > 127: COV['sat_pos'] += 1
        if s.y < -128: COV['sat_neg'] += 1
        s.hist = win[:-1]
        return s.y

async def monitor(dut):
    """Protocol assertions, checked every cycle in every test."""
    prev = False
    await FallingEdge(dut.clk)
    while True:
        await Timer(19, unit="ns")                       # just before the rising edge: inputs are stable
        ctrl = int(dut.uio_in.value); live = int(dut.rst_n.value) == 1
        stb = live and (ctrl & (STB | LOAD)) == STB and not (ctrl & CLR)
        clr = bool(ctrl & CLR)
        await FallingEdge(dut.clk)
        if int(dut.rst_n.value) == 1:
            assert int(dut.uio_oe.value) == 0xF0, "ASSERT: uio_oe must stay 0xF0"
            v = bit(dut.uio_out.value, VALID)
            assert v == int(prev and not clr), f"ASSERT: out_valid={v} but expected {int(prev and not clr)} (2-cycle latency rule)"
            if v: COV['out_valid'] += 1
            if prev and clr: COV['clear_cancels_pending'] += 1
            if prev and stb: COV['back_to_back'] += 1
        else:
            stb = False
        prev = stb

async def start(dut):
    cocotb.start_soon(Clock(dut.clk, 40, unit="ns").start())
    dut.ena.value = 1; dut.ui_in.value = 0; dut.uio_in.value = 0
    dut.rst_n.value = 0; await ClockCycles(dut.clk, 5); dut.rst_n.value = 1
    await FallingEdge(dut.clk)
    cocotb.start_soon(monitor(dut))
    return Model()

async def cyc(dut, data, ctrl):
    dut.ui_in.value = data & 0xFF; dut.uio_in.value = ctrl
    await RisingEdge(dut.clk); dut.uio_in.value = 0
    await FallingEdge(dut.clk)

async def load(dut, m, codes):
    codes = list(codes) + [0] * (TAPS - len(codes))    # short lists: remaining taps = 0
    for b in range((TAPS + 3) // 4):
        byte = sum(codes[4*b + k] << (2*k) for k in range(4) if 4*b + k < TAPS)
        await cyc(dut, byte, LOAD | STB)
    m.load(codes)
    assert bit(dut.uio_out.value, WRDY) == 1, "w_ready must be 1 after loading"

async def send(dut, m, x):
    await cyc(dut, x, STB)
    for _ in range(4):                                  # wait for the result (pipeline latency)
        if bit(dut.uio_out.value, VALID): break
        await RisingEdge(dut.clk); await FallingEdge(dut.clk)
    y = m.push(x)
    out = dut.uio_out.value
    exp8 = max(-128, min(127, y))
    assert bit(out, VALID) == 1, "out_valid must pulse"
    assert s8(int(dut.uo_out.value)) == exp8, f"x={x} y={y}: uo={s8(int(dut.uo_out.value))} exp {exp8}"
    assert bit(out, SAT) == int(y != exp8), f"sat flag wrong for y={y}"
    assert bit(out, SKIP) == int(m.skip), f"all_skip wrong for y={y}"
    dut.uio_in.value = HI; await Timer(1, unit="ns")          # read high part
    assert int(dut.uo_out.value) == (y >> 8) & 0xFF, f"hi part wrong for y={y}"
    dut.uio_in.value = 0; await Timer(1, unit="ns")
    return y

@cocotb.test()
async def test_reset(dut):
    m = await start(dut)
    assert int(dut.uio_oe.value) == 0xF0, "uio_oe must be 0xF0"
    assert bit(dut.uio_out.value, WRDY) == 0 and int(dut.uo_out.value) == 0

@cocotb.test()
async def test_all_codes(dut):
    """Every 2-bit code (incl. reserved 10) on every tap, with +/- and zero activations."""
    m = await start(dut)
    for c0 in range(4):
        for c1 in range(4):
            for c2 in range(4):
                await load(dut, m, [c0, c1, c2] + [(c0 + c1 + c2 + k) % 4 for k in range(TAPS - 3)])
                for x in (5, -7, 0, 100):
                    await send(dut, m, x)

@cocotb.test()
async def test_directed(dut):
    """Boundary (zero-padded start), negative result, zero window, saturation +/-."""
    m = await start(dut)
    await load(dut, m, [CODE[1], CODE[-1], CODE[1]])
    assert await send(dut, m, 10) == 10                 # boundary: older taps are 0
    assert await send(dut, m, 20) == 10                 # 20 - 10
    assert await send(dut, m, 0) == -10                 # negative: 0 - 20 + 10
    await cyc(dut, 0, CLR); m.clear()
    for _ in range(TAPS): await send(dut, m, 0)
    assert m.skip, "zero window must report all_skip"
    await load(dut, m, [CODE[1]] * TAPS)
    for _ in range(TAPS): y = await send(dut, m, 127)
    assert y == 127 * TAPS and bit(dut.uio_out.value, SAT)     # + saturation -> 0x7F
    await load(dut, m, [CODE[-1]] * TAPS)
    for _ in range(TAPS): y = await send(dut, m, 127)
    assert y == -127 * TAPS                                    # - saturation -> 0x80

@cocotb.test()
async def test_reload(dut):
    """Filter reload mid-stream: new weights apply to the existing window."""
    m = await start(dut)
    await load(dut, m, [CODE[1], 0, 0])
    for x in (1, 2, 3): await send(dut, m, x)
    await load(dut, m, [0, 0, CODE[-1]])
    assert await send(dut, m, 4) == -2

@cocotb.test()
async def test_random(dut):
    """500 random activations, weights reloaded every 50 samples."""
    m = await start(dut)
    rng = random.Random(9)
    for n in range(500):
        if n % 50 == 0:
            await load(dut, m, [rng.choice([0, 1, 3, 2]) for _ in range(TAPS)])
        await send(dut, m, rng.randint(-128, 127))

# ---------------- Lab 3: protocol + stress tests ----------------
def check(dut, y, skip, tag=""):
    out = dut.uio_out.value
    exp8 = max(-128, min(127, y))
    assert bit(out, VALID) == 1, f"{tag}: out_valid missing"
    assert s8(int(dut.uo_out.value)) == exp8, f"{tag}: uo={s8(int(dut.uo_out.value))} exp {exp8} (y={y})"
    assert bit(out, SAT) == int(y != exp8), f"{tag}: sat wrong for y={y}"
    assert bit(out, SKIP) == int(skip), f"{tag}: all_skip wrong for y={y}"
    assert int(dut.uio_oe.value) == 0xF0, f"{tag}: uio_oe changed"

@cocotb.test()
async def test_back_to_back(dut):
    """Strobe EVERY cycle (1 sample/cycle); each result must appear exactly 2 cycles after its strobe."""
    m = await start(dut); rng = random.Random(21)
    for codes in ([CODE[1], CODE[-1], CODE[1]], [rng.choice([0, 1, 2, 3]) for _ in range(TAPS)]):
        await load(dut, m, codes); exp = []
        for n in range(150):
            x = rng.randint(-128, 127)
            dut.ui_in.value = x & 0xFF; dut.uio_in.value = STB
            await RisingEdge(dut.clk); await FallingEdge(dut.clk)
            if n == 0: assert bit(dut.uio_out.value, VALID) == 0, "valid 1 cycle after strobe: latency must be 2"
            else: check(dut, *exp[n-1], tag=f"b2b n={n-1}")
            y = m.push(x); exp.append((y, m.skip))
        dut.uio_in.value = 0
        await RisingEdge(dut.clk); await FallingEdge(dut.clk)
        check(dut, *exp[-1], tag="b2b last")
        await RisingEdge(dut.clk); await FallingEdge(dut.clk)
        assert bit(dut.uio_out.value, VALID) == 0, "out_valid must be a 1-cycle pulse"

@cocotb.test()
async def test_walking(dut):
    """Walking-1 / walking-0 on all 8 ui_in bits, passed through to uo_out (weights +1,0,0 -> y = x)."""
    m = await start(dut); await load(dut, m, [CODE[1], 0, 0])
    for p in [1 << i for i in range(8)] + [0xFF ^ (1 << i) for i in range(8)]:
        assert await send(dut, m, s8(p)) == s8(p)

@cocotb.test()
async def test_clear_pending(dut):
    """Clear in the cycle right after a strobe cancels the pending result and empties the window."""
    m = await start(dut); await load(dut, m, [CODE[1]] * TAPS)
    for x in (10, 20): await send(dut, m, x)
    await cyc(dut, 30, STB)                                 # accepted, result pending
    await cyc(dut, 0, CLR); m.clear()                       # clear while pending
    assert bit(dut.uio_out.value, VALID) == 0, "clear must cancel the pending result"
    assert int(dut.uo_out.value) == 0, "y must be 0 after clear"
    assert await send(dut, m, 5) == 5                       # window really empty

@cocotb.test()
async def test_reset_under_load(dut):
    """Reset asserted while a sample is in flight: outputs and weights cleared, then normal operation."""
    m = await start(dut); await load(dut, m, [CODE[1], CODE[-1], CODE[1]])
    for x in (7, -9, 50): await send(dut, m, x)
    dut.ui_in.value = 99; dut.uio_in.value = STB
    await RisingEdge(dut.clk)
    dut.rst_n.value = 0; dut.uio_in.value = 0               # reset mid-pipeline
    await ClockCycles(dut.clk, 2)
    out = dut.uio_out.value
    assert int(dut.uo_out.value) == 0 and bit(out, VALID) == 0 and bit(out, WRDY) == 0, "reset must clear outputs and weights"
    dut.rst_n.value = 1; await FallingEdge(dut.clk)
    m = Model(); await load(dut, m, [CODE[-1], 0, 0])
    assert await send(dut, m, 12) == -12

@cocotb.test()
async def test_zz_coverage(dut):
    """Functional coverage report: every bin must be hit by the tests above."""
    need = [f"tap{j}_code{c}" for j in range(TAPS) for c in range(4)] + \
           ["zero_window", "active", "y_neg", "y_pos", "y_zero", "sat_pos", "sat_neg",
            "out_valid", "back_to_back", "clear_cancels_pending"]
    lines = [f"{k:24s} {COV[k]:6d}" for k in need]
    open("coverage.txt", "w").write("\n".join(lines) + "\n")
    dut._log.info("coverage:\n" + "\n".join(lines))
    missing = [k for k in need if COV[k] == 0]
    assert not missing, f"uncovered bins: {missing}"
