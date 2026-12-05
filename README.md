# Ternary CNN 1-D Convolution Processor, 5-tap (Tiny Tapeout GF180)

5-tap version of Project 9 (CCEN 621/785, Khalifa University, Fall 2026). Same core and pins as the
3-tap design in [tt-ternary9](https://github.com/mariamku123/tt-ternary9); weights load as 2 bytes.

- **Datasheet / pinout:** [docs/info.md](docs/info.md)

## Results (local LibreLane 3.0.14, gf180mcuD)

| Check | 3-tap (tt-ternary9) | 5-tap (this repo) |
|---|---|---|
| Utilization | 29.1 % | 43.6 % |
| Setup / hold slack (all 9 corners) | +15.23 / +0.42 ns | +9.89 / +0.44 ns |
| DRC / LVS / antenna | 0 / match / 0 | 0 / match / 0 |
| RTL / GL tests | 10/10 + 2/2 | 10/10 + 2/2 |
| Power (nom tt) | 1.32 mW | 2.01 mW |
| Max slew warnings | 4 | 36 (slow ss corners only) |
