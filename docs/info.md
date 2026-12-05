## How it works

A streaming 1-D convolution with **ternary weights** (w in {-1, 0, +1}), TAPS = 5, 12-bit accumulator:
y[n] = w0*x[n] + w1*x[n-1] + w2*x[n-2] + w3*x[n-3] + w4*x[n-4]. Each tap is ADD, SUBTRACT or SKIP, so there is no multiplier.
A tap is skipped (no switching) when its weight is 0 or its activation is 0.

Two-stage pipeline: stage 1 registers the per-tap terms (+x, -x or 0), stage 2 adds them.
Throughput 1 sample per clock, **latency 2 clocks** from the strobe to out_valid.

Weights are loaded as 2 bytes (2 bits per tap, 4 taps per byte): byte 1 holds taps 0-3 (tap 0 in bits [1:0]), byte 2 holds tap 4 in bits [1:0]. `01` = +1, `11` = -1, `00`/`10` = 0. w_ready goes to 1 after the second byte.

## Pinout

| Pin | Dir | Name | Function |
|---|---|---|---|
| ui[7:0] | in | DATA | weight byte (load_w=1) or signed 8-bit activation x |
| uo[7:0] | out | Y | hi_sel=0: y saturated to signed 8 bit; hi_sel=1: y >>> 8 |
| uio[0] | in | load_w | 1 = DATA is a weight byte |
| uio[1] | in | strobe | accept DATA this clock |
| uio[2] | in | clear | clear window, result and status (weights kept) |
| uio[3] | in | hi_sel | output view select |
| uio[4] | out | out_valid | 1-clock pulse with each new Y |
| uio[5] | out | sat | Y was saturated |
| uio[6] | out | all_skip | every tap skipped for this sample |
| uio[7] | out | w_ready | all 5 weights loaded |

rst_n (active low) also clears the weights. ena is not used.

## How to test (bring-up procedure)

1. Set the clock to 25 MHz. Hold rst_n=0 for at least 2 clocks, then release. Check w_ready=0.
2. Load weights [+1, 0, -1, 0, 0]: with load_w=1, send ui=0x31 then ui=0x00, one strobe each. Check w_ready=1. Set load_w=0.
3. Send x = 10, 20, 30 with one strobe each. Two clocks after each strobe out_valid pulses and Y = 10, 20, 20
   (y[n] = x[n] - x[n-2]).
4. Send x = 0 three times: all_skip=1 on the third result (zero window).
5. Load weights [+1,+1,+1,+1,+1] (ui=0x55 then 0x01) and send x = 127 five times: Y = 127 with sat=1; set hi_sel=1 to read y>>>8 = 2 (y = 635).
6. Pulse clear: the next result restarts from an empty window and the weights are kept (w_ready stays 1).
7. Illegal or ignored input: strobe while load_w=1 with w_ready=1 reloads the weights. DATA without strobe must not change Y.

## External hardware

None. Drive ui/uio from the TT demo board's RP2040 (or DIP switches) and read uo/uio on LEDs or a logic analyser.
