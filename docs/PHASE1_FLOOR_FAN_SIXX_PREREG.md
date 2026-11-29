# Floor fan, 6× test: does carton on the intake change the vibration, beyond speed? (pre-registered)

**Status:** the rule was fixed on 29 November 2026, before any data for this test exists. Rami can change anything here until the first capture. After that, nothing changes.

**Where the lead comes from:** it was found **after** the data of session 2 and of the 28 Nov speed test (`docs/PHASE1_FLOOR_FAN_SPEED_RESULT_2026-11-28.md`). Only new captures can confirm it.

**Test object:** the same household 12" floor fan (AC-30S, 120 V), mount `fan-box-top`, knob 3. A result says what this sensor sees on this fan. It is **not** evidence of fault detection or predictive maintenance on machines.

**Time needed:** about 1 h 15 min, plus 10 minutes beforehand to cut the frame.

## The question

The fan has 3 blades, so 3× is the blade-pass line and 6× is its second harmonic. A carton over part of the intake loads each blade once per turn as it passes the blocked sector. That can add vibration at blade-pass multiples.

This test asks three things:

1. **Does the carton raise the 6× line?** It is measured on x, the axis where the 6× line is largest on this mount.
2. **Is the rise more than the speed change explains?** The carton also makes the fan about 1 % faster (28 Nov result), and 6× rises steeply with speed on this fan.
3. **Does it come from the blocked air, or from the carton touching the guard?**

## What was seen after the data (leads, not evidence)

Each carton block's 6× x level was compared with the mean of the no-carton blocks on either side.

| | Carton rounds | No-carton blocks | Carton vs no-carton at the same speed |
| --- | --- | --- | --- |
| 28 Nov | 2.40×, 1.89×, 2.11×, 2.30× | moved by up to 1.41× | median 1.75× (11 captures) |
| Session 2 | 1.90×, 2.49× | moved by up to 1.18× | median 1.70× (6 captures) |

**Speed alone.** The cold-start warm-ups show what 6× does with speed and no carton.
- As the speed falls from 23.1 to 22.6 Hz, the 6× x level halves (28 Nov: 42,000 to 21,000 µg).
- A 1 % speed-up alone can therefore raise 6× by about 1.3 to 1.4×.
- At the same speed, the carton captures were still about 1.7× above the no-carton reference.

## What is new

**The 6× measure**, in `python/af_signal/six_x.py`:
- The x-axis RMS of the Welch spectrum over 6 f0 ± 1.0 Hz, with f0 the capture's fine speed (`fine_speed.py`). The spectrum uses the same settings as before.
- The ±1 Hz band holds the line while the speed wanders by about 0.1 Hz.
- y, z and the 3× level are printed, but not used.

**The speed reference.**
- **Warm-up pieces.** The 10-minute cold start is cut into 30 s pieces from 60 s on. A piece with lost data is left out.
- **Why the warm-up.** As the motor warms, its speed falls from about 23.8 Hz to about 22.4 Hz with no carton on. That covers the carton's speeds (22.7 to 23.1 Hz on 28 Nov).
- **Reference points.** The warm-up pieces and the no-carton captures together form the reference.

**The frame**, a new control:
- **What it is.** The same outline as the carton, cut from the same carton, with the middle cut out. It leaves a border strip about 3 cm wide.
- **How it goes on.** It is taped on the same corner marks in the same way.
- **What it tests.** It touches the guard like the carton does, but blocks almost no air.
- **Illustration.** `docs/img/floor_fan_sixx_frame.jpg` shows the carton, the frame and the order of blocks.

## Safety and setup (same as the speed test)

- **Never open anything.** Don't open the motor, the switch box or the wiring. Both guards stay on.
- **Unplug before touching the guard.** Unplug the fan before putting the carton or the frame on, or taking it off.
- **Placement.** The carton and the frame go only on the **outside** of the rear guard, on the corner marks.
  - Their top edge stays below the motor cover.
  - The frame is taped on all four outer edges, so no strip can flap or be pulled in.
  - Nothing goes on the blades.
- **Same setup.** Same place, same sensor outline, and the ESP32 on the stool, not touching the fan. TV, washer and dishwasher off. Nobody near the fan during captures.
- **Cold start.** The fan should not run for 30 minutes before the session. Here the warm-up is the speed reference, so it must start from cold, **with nothing on the guard**.

## Captures

All are 30 s, with `--port /dev/cu.usbserial-0001 --mount fan-box-top`.

Every block from 2 to 10 starts the same way:
1. Knob to 0, and unplug.
2. Put the carton or frame on or take it off (or, if nothing changes, hands on the guard for 30 s).
3. Plug in, and knob to 3.
4. Wait 3 minutes, then take 3 captures.

| # | Block | `--condition` | Repeats |
| --- | --- | --- | --- |
| 0 | Mount check, fan unplugged | `fan-off` | r1 |
| 1 | Cold start, 10 min, nothing on the guard | `warmup` | r1, `--seconds 600` |
| 2 | N0, nothing on | `no-carton` | r1–r3 |
| 3 | C1, carton | `carton` | r1–r3 |
| 4 | N1, nothing on | `no-carton` | r4–r6 |
| 5 | F1, frame | `frame` | r1–r3 |
| 6 | N2, nothing on | `no-carton` | r7–r9 |
| 7 | C2, carton | `carton` | r4–r6 |
| 8 | N3, nothing on | `no-carton` | r10–r12 |
| 9 | F2, frame | `frame` | r4–r6 |
| 10 | N4, nothing on | `no-carton` | r13–r15 |
| 11 | End check, fan unplugged | `fan-off` | r2 |

- **Failed captures.** A capture that fails the data path is re-taken with the next repeat number, and both files are kept. The script leaves out bad-data and bumped captures by itself.
- **Failed warm-up.** If the warm-up stops early, its complete pieces are still used. Don't re-run it warm.

## The rule (fixed now)

Code: `python/af_signal/six_x.py` (`six_x_verdict`) and `python/scripts/fan_six_x_test.py`.

**Values:**
- **Block value:** the median 6× x level of the block's clean captures. A block needs at least 2 clean captures.
- **Carton and frame rounds:** each block divided by the mean of the no-carton blocks just before and after it.
- **No-carton controls:** N1, N2 and N3, each divided by the mean of the no-carton blocks on either side of it.
- **Speed-matched ratio:** each clean carton capture divided by the median of the reference points within ±0.3 % of its speed. A capture with no reference point that close has no ratio.

**Verdict, checked in this order:**

1. **INCONCLUSIVE** if any block has fewer than 2 clean captures.
2. **INCONCLUSIVE** if any no-carton control is outside 1/1.6 to 1.6×. That would mean restarts move 6× as much as the pass mark.
3. **NOT DETECTED** if the carton rounds average (geometric mean) below **1.6×**.
4. **INCONCLUSIVE** if either carton round is below 1.25×, because the rounds disagree.
5. **SPEED NOT RULED OUT** in either of two cases:
   - fewer than 4 of the 6 carton captures have a speed-matched ratio;
   - the median speed-matched ratio is below **1.35×**.
6. If the carton passed all the checks above, the frame decides where the change comes from:
   - **DETECTED, FROM THE BLOCKED AIR** if the frame rounds average below 1.25×;
   - **DETECTED, FROM THE CARTON ON THE GUARD** if they average 1.6× or more;
   - **DETECTED, CAUSE UNCLEAR** in between.

**Why these marks:**
- **1.6×.** Between the no-carton blocks of session 2 and 28 Nov, 6× moved by up to 1.41×. 1.6× is above that.
- **1.35×.** In the warm-ups, speed alone changes 6× by up to about 1.4× for a 1 % speed-up. 1.35× is checked only on speed-matched captures, where speed is held equal.

**What a simulation of the rule gives** (3,000 runs each, block-to-block scatter as on 28 Nov):

| If the truth is… | The rule says… |
| --- | --- |
| The carton effect is as seen (1.7× beyond speed) | FROM THE BLOCKED AIR about 6 times in 10; INCONCLUSIVE about 2 in 10 |
| Only the speed change, nothing else | Wrongly says FROM THE BLOCKED AIR about 2 times in 100; usually NOT DETECTED or SPEED NOT RULED OUT |
| No effect at all | Wrongly says DETECTED under 1 time in 200 |

The INCONCLUSIVE rate (about 2 in 10) comes mostly from the no-carton controls. Restarts and speed scatter move 6× more than they move the speed.

## Amendment for the rerun (29 Nov, before any rerun data)

The first session (29 Nov, 10:09–11:38) found the sensor partly detached afterwards (`docs/PHASE1_FLOOR_FAN_SIXX_RESULT_2026-11-29.md`). Rami chose to rerun the same session. The rule above is **unchanged**. Two things are added:

- **Mount check (session validity).** From the first capture of block 2 to the end check, no axis of the captures' mean g may move by more than **0.05 g** (about 3°).
  - If it does, the script prints MOUNT MOVED and the session is not valid, whatever the verdict.
  - For scale, 28 Nov moved 0.032 g over the same span, and the first 29 Nov session moved 0.12 g.
  - Code: `mount_drift_g` and `mount_ok` in `six_x.py`, printed by `fan_six_x_test.py` under the verdict.
- **Remount before the rerun.** The sensor goes back on its outline on the switch box, fixed firmly:
  - thin tape, no foam;
  - its cable taped down a few cm away, so the cable cannot pull on the board.
  - Its mean g is reported after every block, so a creeping mount is seen during the session.

The rerun's files are named `20261129-12*` and later. Run the script on those files only:

```bash
python python/scripts/fan_six_x_test.py data/measured/adxl355/raw/20261129-1[2-9]*_fan-box-top_*
```

## Running it

```bash
cd autonomous-factory
python python/scripts/fan_six_x_test.py data/measured/adxl355/raw/<date>-*_fan-box-top_*
cd python && python -m pytest -q tests/test_six_x.py   # synthetic known-answer tests
```

## Acceptance

- **Synthetic tests pass** (12, all synthetic data):
  - the 6× level equals the line's RMS, and it scales with the line;
  - the warm-up pieces follow a speed sweep, and a piece with lost data is left out;
  - a 1.8× effect beyond speed gives FROM THE BLOCKED AIR;
  - no change gives NOT DETECTED;
  - speed alone (+1.5 % with a steep slope) gives SPEED NOT RULED OUT;
  - a frame equal to the carton gives FROM THE CARTON ON THE GUARD, and a frame in between gives CAUSE UNCLEAR;
  - a wild no-carton block, or too few captures, gives INCONCLUSIVE;
  - no speed match gives SPEED NOT RULED OUT.
- **The session is complete** when every block from 2 to 10 has at least 2 clean, unbumped captures and the warm-up has complete pieces. The result note gives the verdict exactly as the script prints it.
