# Floor fan, speed test: result (28 November 2026)

**Verdict by the pre-registered rule: DETECTED.** With the carton over the bottom third of the rear intake, the fan turned faster in all four rounds. The mean was **+1.12 %**, against a pass mark of +0.4 %.

**What this is:**
- **Data.** Measured (`data_origin: adxl355`, uncalibrated) from the household 12" floor fan (AC-30S, 120 V), mount `fan-box-top`, knob 3.
- **Rule.** Fixed before the data, in `docs/PHASE1_FLOOR_FAN_SPEED_PREREG.md` (PR #14, merged at 05:54 Toronto, before the first capture at 05:58).
- **Scope.** It shows that a partly blocked intake makes this fan run about 1 % faster, and that this sensor can measure that change. It is a load effect on a household fan. It is **not** evidence of fault detection or predictive maintenance on machines.

## Session

- **Run.** Rami ran it on 28 Nov, 05:58–07:33 Toronto. The captures were taken from Claude through Remote Control on Rami's Mac.
- **Protocol.** Every block from 2 to 10 was its own restart: knob 0, unplug, carton on or off (or hands on the guard), plug in, knob 3, wait 3 minutes, then 3 × 30 s captures.
- **Data path.** All 30 captures are clean: 0 missing sets, 0 CRC errors, 0 gaps, 0 restarts, 0 FIFO overruns. None was bumped (800–1500 Hz z kurtosis 2.89–3.07), and nothing was re-taken.
- **End check.** Block 11 matches block 0 on noise (12.5/12.0/16.1 against 12.3/11.9/16.0 µg/√Hz), on the 800–1500 Hz band and on kurtosis. No rotor line was present, so the fan was off.
- **Delay.** One "ready" was withdrawn before block 2 (no capture written), so block 2 started about 14 minutes after the warm-up ended, not straight after it.

## The script's output

```
Block median fine speed, in order (Hz): 22.5445  22.7412  22.5922  22.8260  22.5018  22.9277  22.7548  23.0295  22.7709
Carton rounds d (%):        +0.766  +1.238  +1.323  +1.171   mean +1.124
No-carton controls e (%):   +0.307  -0.758  +0.523
Pass mark: mean d >= +0.4 %, every d > 0, mean d above every |e|.

VERDICT: DETECTED
```

- **Mean d.** +1.12 % is about 2.8 times the pass mark.
- **Every round.** Every d_i is positive; the smallest is +0.77 %.
- **Controls.** The largest no-carton control, |e| 0.76 %, is below the mean d.
- **Same verdict elsewhere.** I re-ran the script in the cloud on the committed files, and it gives the same output. The full suite passes (126 tests).

## Per block (fine speed, Hz)

| Block | Captures | Median |
| --- | --- | --- |
| N0, no carton | 22.4906, 22.5724, 22.5445 | 22.5445 |
| C1, carton | 22.7412, 22.7672, 22.7261 | 22.7412 |
| N1, no carton | 22.6952, 22.5555, 22.5922 | 22.5922 |
| C2, carton | 22.8270, 22.7545, 22.8260 | 22.8260 |
| N2, no carton | 22.5889, 22.5018, 22.4531 | 22.5018 |
| C3, carton | 22.9277, 22.8992, 22.9559 | 22.9277 |
| N3, no carton | 22.7548, 22.7478, 22.7868 | 22.7548 |
| C4, carton | 23.0991, 23.0187, 23.0295 | 23.0295 |
| N4, no carton | 22.7606, 22.8832, 22.7709 | 22.7709 |

- **Drift.** The no-carton speed drifted up by about 1 % over the session (22.54 to 22.77 Hz).
- **Drift handling.** Each carton block is compared with the mean of the no-carton blocks on either side, as the rule says, so a steady drift cancels.
- **The difference is coarse too.** Even on the old 0.12 Hz grid, every carton capture reads faster than the no-carton blocks on either side of it.

## Checks after the data (descriptive, not part of the rule)

- **Harmonics used.** The 6× line passed its SNR check in 11 of the 12 carton captures, but in only 3 of the 15 no-carton ones. The k² weighting gives 6× the most weight, so I re-ran the rule with only the 1×, 2× and 3× lines, and with the 1× line alone.
  - 1×–3×: d +0.80 / +1.21 / +1.29 / +1.11 %, mean +1.10 %; e at most 0.76 %. Same verdict.
  - 1× only: d +0.83 / +1.12 / +1.24 / +1.18 %, mean +1.09 %; e at most 0.63 %. Same verdict.
  - So the result does not come from the 6× line. Why 6× is stronger with the carton is a separate lead.
- **Sensor tilt.** The x gravity reading moved by about 0.08 g (about 4.8°) between the warm-up and block 2. After that it moved by up to 0.029 g (about 1.7°) at some restarts.
  - Block medians of x (g): N0 +0.019, C1 +0.014, N1 +0.016, C2 −0.013, N2 −0.000, C3 +0.005, N3 +0.007, C4 +0.011, N4 +0.012. The tilt does not follow the carton.
  - Rotor speed is set by the motor, not by how the sensor sits. Block 11, not block 0, is the reference for the mount used in blocks 2–10.
- **Against session 2.** Re-read after the data with the same fine estimate, session 2's rounds gave +0.08 % and +0.83 %. Today's four rounds are larger and agree with each other. Session 2 was not used to set this verdict.

## What it means

- **On this fan, the sensor sees a partly blocked intake as a speed change, not as a vibration-level change.** Session 2 found no level change at the 1.25× mark. Today, the speed rose by about 1 % with the carton, in all four rounds.
- **This is a known mechanism, not a fault signature.** An induction motor that moves less air has less load and less slip, so it turns a little faster.
- **What carries over to machines.** A sub-0.1 % speed estimate from a 30 s capture works on real data, and restarts must be bracketed: here they moved the speed by up to 0.76 %.
- **Next step: Rami's choice.**
  - Stop the fan series here, and use the speed estimate on a real machine.
  - Or pre-register the 6× lead.

## Files

30 captures in `data/measured/adxl355/raw/20261128-*`. The warm-up is stored gzipped.

```bash
cd autonomous-factory
python python/scripts/fan_speed_test.py data/measured/adxl355/raw/20261128-*_fan-box-top_*
cd python && python -m pytest -q tests/test_fine_speed.py
```
