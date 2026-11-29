# Floor fan, 6× test: result (29 November 2026)

**Verdict by the pre-registered rule: NOT DETECTED.** With the carton on, the 6× line on x rose by only 1.23× and 1.09× against the no-carton blocks on either side. The pass mark was an average of 1.6×.

**What this is:**
- **Data.** Measured data (`data_origin: adxl355`, uncalibrated) from the household 12" floor fan (AC-30S, 120 V), mount `fan-box-top`, knob 3.
- **Rule.** Fixed before the data, in `docs/PHASE1_FLOOR_FAN_SIXX_PREREG.md` (PR #16, merged at 09:54 Toronto, before the first capture at 10:09).
- **Scope.** It is a household fan, not a machine. Nothing here is evidence about faults or prediction.

## Session

- **Run.** Rami ran it on 29 Nov, 10:09–11:38 Toronto. The captures were taken from Claude through Remote Control on Rami's Mac.
- **Order.** N0 C1 N1 F1 N2 C2 N3 F2 N4. N means nothing on the guard, C the carton, and F the frame (the carton outline with the middle cut out).
- **Data path.** All 30 captures are clean: 0 missing sets, 0 CRC errors, 0 gaps, 0 restarts, 0 flagged frames.
  - None was bumped (z kurtosis 2.69–3.01), and nothing was re-taken.
  - The cold start ran the full 600 s.
- **End check.** Block 11 matches block 0 on noise (12.5/12.0/16.3 against 12.3/12.0/16.3 µg/√Hz) and on kurtosis (3.01 against 3.00). No rotor line was present.
- **Carton placement.** Rami confirmed during the session that the carton covered the bottom third of the rear intake, on its marks.

## The script's output

```
Block median 6x level, x (ug), in order: 14803  18527  15357  17914  12742  15668  16044  16288  18644
Carton rounds (x):        1.23  1.09
Frame rounds (x):         1.28  0.94
No-carton controls (x):   1.12  0.81  1.02
Speed-matched carton (x): 6 captures, median 1.05  (1.21  1.10  1.19  0.96  0.87  1.00)
Pass marks: carton rounds average >= 1.6x, each >= 1.25x; speed-matched (+/-0.3 %) median >= 1.35x; controls within 1/1.6-1.6x.

VERDICT: NOT DETECTED
  - the carton rounds average 1.16x, below 1.6x
```

- **Same output twice.** Run on the Mac and re-run in the cloud on the committed files, it gives the same output.
- **Controls.** The no-carton controls stayed well inside their limits (0.81–1.12×), so restarts were not the problem.
- **Speed match.** At matched speed, the carton captures were 1.05× the no-carton reference.

## Data-quality note: the sensor tilted during the session

This is a check of the data, not part of the rule.

- **How much.** The static x reading crept from −0.089 g (block 0) to +0.035 g (block 11). That is about 0.12 g, or about 7°.
- **How it moved.** The creep was slow in the first half and faster in the last two blocks (x at −0.061 g in F2 and −0.029 g in N4).
- **Still moving.** It continued during the fan-off end check: +0.029 to +0.042 g within those 30 s.
- **Not a bump.** No capture shows one. It looks like the mount slowly giving way. A photo was requested before anything is touched.
- **What it may affect.** A tilt changes how much of each vibration direction reaches the x axis.
  - The 3× level on x in the no-carton blocks rose from about 11,000 µg (N0–N2) to 17,800 and 30,300 µg (N3, N4), as the creep sped up.
  - The 6× rule's no-carton controls stayed inside 0.81–1.12×, so the creep did not move the 6× level by as much as the pass mark.

## Different from 28 Nov (descriptive)

**The carton barely changed the speed today.** Each round is compared with the no-carton blocks on either side, as in the 28 Nov rule:

| Round | Speed change |
| --- | --- |
| C1 | +0.09 % |
| C2 | +0.43 % |
| F1 | −0.13 % |
| F2 | −0.13 % |

On 28 Nov, the four carton rounds gave +0.77 to +1.32 %.

**The fan also ran slower:**

| | 28 Nov | Today |
| --- | --- | --- |
| Steady speed | 22.5–22.8 Hz | 22.1–22.3 Hz |
| Cold start, first piece | 23.6–23.8 Hz | 22.8 Hz |

**Why is unknown.** Possible reasons are a fan not fully cold, the room temperature, mains voltage, or the mount. None was measured.

**The 6× level was lower overall:** block medians of 12,700–18,600 µg, against 19,000–60,000 µg on 28 Nov.

## Found after the data (leads, not evidence)

- **The frame raised 3× on x.** F1 gave 2.69× and F2 1.39× against the blocks on either side. The carton gave 1.12× and 1.37×. That could be the frame's loose inner edges buzzing at blade pass. But the no-carton 3× level was also climbing with the tilt, so this is weak.
- **The tilt reading is a mount-health signal.** The static gravity reading showed the mount creeping long before anything looked wrong, and while the fan was off. For a real machine, logging the mean g per capture would flag a loosening mount for free.

## What it means

- **The 6× lead is not confirmed.** Tested with fresh data and a rule fixed beforehand, the carton did not raise the 6× line by the pass mark. In that sense, the leads from session 2 and 28 Nov did not hold.
- **Even the 28 Nov speed effect was small today.** On this fan, a partly blocked intake is not a stable, repeatable signal from day to day with this mount.
- **Recommendation: stop the fan series here.** What carries over to a real machine:
  - the fine speed estimate;
  - bracketing every change between restarts;
  - pre-registering;
  - checking the mount through the static g reading.

## Files

30 captures in `data/measured/adxl355/raw/20261129-*`. The warm-up is stored gzipped.

```bash
cd autonomous-factory
python python/scripts/fan_six_x_test.py data/measured/adxl355/raw/20261129-*_fan-box-top_*
```
