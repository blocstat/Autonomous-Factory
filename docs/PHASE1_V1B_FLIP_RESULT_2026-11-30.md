# V1b static flip test, 30 November 2026: within tolerance, needs calibration

**Verdict, using the rule fixed beforehand (`docs/PHASE1_V1B_FLIP_PREREG.md`, PR #20, limits approved 21:47 before the first capture):** FAIL on the strict ±2 % limits, and every gain lies within 0.92–1.08. By the pre-registered reading, that is **"within tolerance, needs calibration"**: the sensor is not faulty, and later vibration numbers should use the measured gain of each axis.

**Scope:** this checks the sensor and the data path against gravity. No machine was involved. It says nothing about fault detection.

## Setup

- 30 Nov 2026, 22:03–22:46 Toronto. The founder ran it on the Mac, using the PR #19 branch for analysis.
- Sensor: ADXL355 (EVAL-ADXL355-PMDZ), taped inside a small box. Mount tag `flip-box`. ESP32-S3 streaming over USB at 921,600 baud.
- One 30 s capture per position. Board temperature during the session was 22.2–23.8 °C (firmware status lines).

## Result (official run of `python/scripts/flip_test.py`)

Files used: the first capture of each position in the final set (22:20–22:45).

| Position | Vertical (g) | Cross axes (g) | Raw \|g\| | Corrected \|g\| | Steadiness (mg) | Data path |
| --- | --- | --- | --- | --- | --- | --- |
| +X up | +1.0205 | y +0.018, z +0.002 | 1.0207 | 1.0011 | ≤ 0.06 | PASS |
| X down | −0.9994 | y +0.003, z −0.068 | 1.0016 | 1.0003 | ≤ 0.05 | PASS |
| +Y up | +1.0207 | x +0.021, z −0.035 | 1.0215 | 1.0001 | ≤ 0.12 | PASS |
| Y down | −1.0235 | x +0.022, z −0.048 | 1.0249 | 1.0001 | ≤ 0.06 | PASS |
| +Z up | +0.9953 | x −0.030, y −0.016 | 0.9959 | 1.0009 | ≤ 0.40 | PASS |
| Z down | −1.0777 | x +0.041, y −0.022 | 1.0787 | 1.0007 | ≤ 0.09 | PASS |

| Axis | Gain | Offset | Measured LSB/g | ±2 % gain | Within 0.92–1.08 |
| --- | --- | --- | --- | --- | --- |
| x | 1.0099 | +10.6 mg | 258,547 | PASS | yes |
| y | 1.0221 | −1.4 mg | 261,659 | FAIL (by 0.002) | yes |
| z | 1.0365 | −41.2 mg | 265,343 | FAIL | yes |

Failed checks:
- Gain: y and z.
- Vertical reading outside 0.98–1.02 g: +X up, +Y up, Y down, Z down.
- Raw |g| outside 0.98–1.02: the same four positions.
- Cross axis above 0.05 g: X down (z −0.068).

Data path: 0 missing sets, 0 CRC errors, 0 sequence gaps, 0 restarts, 0 FIFO overruns, 0 dropped words and 0 SPI errors in every one of the 16 captures of the session. That includes the archived and repeated captures.

The script still prints "Limits are provisional and not yet pre-registered". Its defaults are exactly the limits that were pre-registered in PR #20, so that line is out of date.

## Why the numbers can be trusted

1. **Every position reads 1.000–1.001 g once corrected** with the three gains and offsets. Six positions are explained by six numbers, with a residual of about 1 mg or less.
2. **The z error repeats.** Z down read −1.0777 g at 22:06 (an archived file labelled xup) and −1.0777 g again at 22:45, in two separate placements of the box. Z up read +0.9961 at 22:03 and +0.9953 at 22:43. A mounting fluke would not repeat to 1 mg.
3. **The z offset shows up independently in the X and Y positions.** In the four X and Y captures, the z axis (horizontal there) reads +0.002, −0.068, −0.035 and −0.048 g. That averages −0.037 g, close to the −41 mg offset from the Z flip. Tilt of the box adds the spread.
4. **The board was still:** the 1-second means moved by 0.4 mg or less in every capture used.

## Departures from the plan (reported in full)

1. **The set was restarted.** The first 7 captures (22:03–22:19) were moved by the founder to `raw/archive-20261130-flip-box/` before the final set began at 22:20. They show:
   - 22:03 "xup" r1: really Z up (z +0.996). A labelling mistake.
   - 22:06 "xup" r2: really Z down (z −1.078). A labelling mistake.
   - 22:08 "xup" r3: X up, but y +0.093 (box tilted about 5°).
   - 22:10 "xup" r4: X up, x +1.0207.
   - 22:12 and 22:13 "xdown" r1 and r2: X down, x −0.998 and −0.999.
   - 22:19 "xup" r1: the box was moving during the capture (1-second means swing by 2 g on x). Not a sensor fault.
2. **X down was captured 4 times** in the final set (22:22, 22:29, 22:32, 22:35), with no `--note`. The rule allowed one redo with a stated reason. The first one (22:22) is used, as the rule implies.

Neither departure changes the verdict:

| X-down file used | x gain | x offset |
| --- | --- | --- |
| 22:22 r1 (official) | 1.0099 | +10.6 mg |
| 22:29 r2 | 1.0099 | +10.6 mg |
| 22:32 r3 | 1.0097 | +10.9 mg |
| 22:35 r4 | 1.0098 | +10.8 mg |
| Archived 22:10 X up + 22:12 X down | 1.0095 | +11.2 mg |

y and z come from single captures and are unaffected. Every combination gives the same overall verdict.

**Lesson for next time:** label each capture by reading the printed `mean g` line before moving on, and use `--note` for any redo.

## What this means

- **Calibration to apply** (g = (raw / 256,000 − offset) / gain):
  - x: gain 1.0099, offset +10.6 mg
  - y: gain 1.0221, offset −1.4 mg
  - z: gain 1.0365, offset −41.2 mg
- **Effect on earlier results:** vibration amplitudes reported so far used the nominal 256,000 LSB/g. On z, the axis used most, they read about 3.6 % high. That is far smaller than the remount spreads (17–30 %) and the ratios the earlier verdicts used, so no earlier verdict changes. Ratios between captures are unaffected by gain.
- **Not yet known:** whether these values hold over temperature (only 22–24 °C here) or over time. A repeat flip on another day would show that.
- **Applied in software:** the exact values are stored in `calibration/adxl355_2026-11-30.json` (locked on 3 Dec 2026 after the repeat flip test, `docs/PHASE1_V1B_REPEAT_RESULT_2026-12-03.md`) and used by `analyze_adxl355.py` and `exhaust_baseline.py` with `--calibrated`. See `calibration/README.md`. Raw captures and firmware are unchanged.

## Files

- Final set: `data/measured/adxl355/raw/20261130-22{20,22,29,32,35,37,41,43,45}_adxl355_flip-*_flip-box_r*.csv`
- Archived first attempts: `data/measured/adxl355/raw/archive-20261130-flip-box/` (7 files)

To reproduce, from the repository root on the PR #19 branch:

```bash
R=data/measured/adxl355/raw
python python/scripts/flip_test.py $R/20261130-2220_*xup* $R/20261130-2222_*xdown* \
    $R/20261130-2237_*yup* $R/20261130-2241_*ydown* $R/20261130-2243_*zup* $R/20261130-2245_*zdown*
```

Expected: exit code 2, and the two tables above.
