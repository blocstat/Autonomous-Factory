# Wall exhaust fan, session 1 (29 November 2026): baseline, description only

**What this is.** This is the first recording of a real machine: the Canarm wall exhaust fan from `docs/PHASE1_EXHAUST_FAN_PLAN.md`.
- It describes what this sensor sees on this fan, and how much each measure moves.
- It judges nothing. It is **not** evidence of fault detection or predictive maintenance.
- All numbers are real measurements: ADXL355, uncalibrated (±8 %).

**Where and when.**
- 29 Nov 2026, 18:18–19:23 Toronto, on site, with the building's permission.
- The fan was only recorded. Nobody switched it or touched the guard, motor, disconnect or conduit.
- The sensor was on the magnet mount (`exhaust-plate`), on the grey steel panel about 3 cm left of the eye bolt.
- Remote Control ran the captures on Rami's Mac.

**Captures.** 16 in all, every one with a clean data path. The repo holds them in `data/measured/adxl355/raw/20261129-*_exhaust-plate_*`.

| Block | Condition | Repeats | Start |
| --- | --- | --- | --- |
| 0 | `steady` | r1–r3 | 18:18 |
| 1 | `steady-long`, 600 s | r1 | 18:20 |
| 2 | `remount` | r1–r4 | 18:33–18:40 |
| 3 | `wall-ref` | r1–r2 | 18:52 |
| 4 | `steady` | r4–r6 | 18:59 |
| 5 | `steady` | r7–r9 | 19:21 |

- **Data path.** All 16 captures had zero missing sets, CRC errors, gaps, restarts and SPI errors. No retakes were needed.
- **Bumps.** Kurtosis z was 2.7–3.0 in every capture. No bumps.
- **Wall reference.** The magnet was on the bare block wall, about 10 cm left of the frame channel (Rami's figure). The ribbon still ran back past the plate.
- **Block 5 timing.** Block 5 started on a timer at 19:21:30, to keep the plan's 20 minutes untouched after block 4.

## How it was measured

```bash
python python/scripts/exhaust_baseline.py data/measured/adxl355/raw/20261129-*_exhaust-plate_*.csv*
python python/scripts/fan_characterise.py --fan exhaust data/measured/adxl355/raw/20261129-*_exhaust-plate_*.csv*
```

- **Speed.** The speed is the fine speed (`af_signal/fine_speed.py`), from the 1×, 3× and 6× lines.
- **Line level.** The RMS within ±0.5 Hz of the line, in mg (`af_signal/baseline.py`). A sine of amplitude A reads about A/√2.
- **Broadband.** The RMS from 10 to 1000 Hz.
- **Wall captures.** These are measured at the plate's median speed, so the same lines are compared.
- **Axes.** z points through the plate. x is roughly vertical: it reads about +1.02 g of gravity.
- **When the code was written.** The analysis code was written after the captures, before any analysis of them. These are descriptions, not a pre-registered test.

## Results

### 1. Speed: 28.64 Hz (1,718 rpm), steady to 0.1 %

- **Session spread.** Over the 9 steady captures the speed was 28.62–28.65 Hz, a spread of 0.10 %. Within any one block the spread was ≤ 0.05 %.
- **Long capture.** In the 10-minute capture, the twenty 30 s pieces ran 28.631–28.655 Hz.
- **Slight drift.** The speed was about 0.02 Hz (0.08 %) lower at 19:00–19:23 than at 18:18–18:40.
- **Against the published figures.**
  - The motor nameplate says 1,625 rpm, but the fan turns about 6 % faster than that.
  - Retailer listings for the Canarm P12-3 give its two speeds as 1,140 and 1,725 rpm. 1,718 rpm sits within 0.4 % of the higher figure.
  - So the fan is probably wired on HI. This is an inference from a listing, not confirmed on site.
- **Warm-up.** None was seen. The fan had been running for hours, and the speed and line levels were flat from the first piece.

### 2. Blade count: 3, so blade pass is 85.9 Hz

- **What the data show.** The whole-number multiples of the speed that stand out are the multiples of 3: 3×, 6×, 9×, 12× and 15×. The 2×, 4×, 5×, 7×, 8× and 10× lines are weak or absent. This pattern fits 3 blades.
- **What the listing says.** A retailer listing for the Canarm P12-3 (Zoro) also says 3 blades. That is a second, independent source.
- **A note on the plan's shortcut.** The plan said blade pass would be "the strongest whole-multiple line". On z alone the strongest is 6× (about 50 mg), not 3× (about 33 mg). The multiples-of-3 pattern and the listing outweigh that shortcut, so the plan's wording was too simple.

### 3. Main lines on the plate (median over the 9 steady captures, z axis)

| Line | Frequency | z (mg) | Notes |
| --- | --- | --- | --- |
| 240+1× | 268.6 Hz | 224 | strongest line on all three axes |
| 240 | 240.0 Hz | 115 | 4 × the mains frequency |
| 240−1× | 211.4 Hz | 65 | |
| 6× | 171.8 Hz | 48 | 2 × blade pass |
| 120+1× | 148.6 Hz | 46 | |
| 1× | 28.6 Hz | 32 | |
| 3× | 85.9 Hz | 32 | blade pass |
| 9× | 257.8 Hz | 27 | 3 × blade pass |
| 120 | 120.0 Hz | 17 | 2 × the mains frequency |
| broadband | 10–1000 Hz | 284 | |

- **The strongest lines are electrical.** They sit at the mains lines 120 and 240 Hz, plus or minus the fan speed. That is typical of a motor's magnetic forces turning with the rotor, though nothing here confirms the cause.
- **Mains harmonics.** 360, 480, 600, 720 and 840 Hz are also present, smaller, with 1× sidebands.
- **The fan's mechanical lines.** 1×, blade pass and its multiples are 30–50 mg each.

### 4. How much each measure moves (max / min, z axis)

| Measure (z) | Same seating, 3 captures | 10 min untouched (20 pieces) | 4 remounts | All 9 steady (2 seatings, 1 h) |
| --- | --- | --- | --- | --- |
| speed | ≤ 0.05 % | 0.08 % | 0.05 % | 0.10 % |
| 240+1× (268.6 Hz) | 1.01–1.02× | 1.03× | 1.17× | 1.12× |
| 240 Hz | 1.01–1.02× | | 1.03× | 1.12× |
| 3× (blade pass) | 1.02–1.05× | 1.10× | 1.30× | 1.20× |
| 6× | 1.02–1.03× | | 1.04× | 1.08× |
| 1× | 1.00–1.01× | | 1.02× | 1.03× |
| broadband 10–1000 Hz | 1.01× | 1.04× | 1.11× | 1.07× |

- **Time against seating.** Within one seating (up to about 25 minutes), the z measures in the table stayed within 1.10×, most within 1.05×. The 120+1× line was the exception, at up to 1.20×. Taking the magnet off and putting it back moved the lines more, up to 1.30× (blade pass).
- **The big jump.** It came from a reseating. The 240+1× line read 203–206 mg in blocks 0–1 and 221–228 mg in blocks 4–5, after the wall-reference reseat.
- **x and y move more.** In those directions the lines are smaller, and they depend more on the seating. For example, x 1× moved 2.3× across the remounts, and 4.5× across all steady captures. Comparisons on later visits should lean on z.

### 5. Wall reference: almost everything comes through the plate

| Measure | wall / plate, z | wall / plate, x | wall / plate, y |
| --- | --- | --- | --- |
| 240+1× | 0.001 | 0.018 | 0.020 |
| 1× | 0.004 | 0.097 | 0.014 |
| 3× (blade pass) | 0.067 | 0.25 | 0.27 |
| 120 Hz | 0.093 | 0.10 | 0.11 |
| broadband 10–1000 Hz | 0.015 | 0.062 | 0.035 |

- **The wall is quiet.** Its RMS was 4.2–4.6 mg per axis, against 69 / 129 / 284 mg on the plate.
- **Blade pass and 120 Hz reach the wall relatively more,** at about a tenth to a quarter of the plate level. Still, they are at most 2.5 mg there. Blade pass may travel through the air or the wall, and 120 Hz may come from the building.
- **The plate measures the fan itself.** It is not seeing vibration that arrives through the wall.

### 6. Mount check: passed

- Over the 9 steady captures, the largest change in any axis of the mean g was **0.0064 g** (y), against the 0.05 g limit.
- That change came from the reseat between blocks 0 and 4. Within each seating the mean g did not move (≤ 0.0002 g). The magnet did not creep.

## What this means for later visits (no rule yet)

- **Each visit includes a remount,** so a later visit should be compared against the remount spread, not the same-seating spread. Today a fresh seating moved z lines up to 1.17× (240+1×) and 1.30× (blade pass), and broadband up to 1.11×.
- **One visit is not enough.** These spreads come from one evening. A second visit with the same captures would show how much a week adds: temperature, building load and dust on the guard.
- **Next step.** Write the comparison rule before visit 2's data, using these spreads. Then check it on visit 2.

## Analysis changes made for this session

- `af_signal/rotor.py`: `RotorConfig` (blade count, speed range).
  - The floor-fan values stay the default.
  - `EXHAUST_FAN` finds the blade count over 20–30 Hz.
  - `fan_characterise.py --fan exhaust` uses it.
  - Limit: finding the blade count needs a visible 1× or 2× line. On the wall captures, where the 1× is tiny, it chased the mains lines and gave a wrong speed. That is why `exhaust_baseline.py` measures the wall at the plate's speed.
- `af_signal/baseline.py` and `scripts/exhaust_baseline.py`: line RMS, block splitting and spreads, the wall ratio, and the 30 s pieces of the long capture.
- Tests: synthetic known-answer tests in `tests/test_rotor.py` and `tests/test_baseline.py`.
