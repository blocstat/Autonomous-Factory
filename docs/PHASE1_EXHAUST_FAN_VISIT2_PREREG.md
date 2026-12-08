# Wall exhaust fan, visit 2: does it look the same as visit 1? (pre-registered)

**Status:** draft written on 3 December 2026, before any visit-2 capture. Revised on 4 December at Rami's request ("change something first", 3 Dec): plate temperature added as a reported measurement (section below); the vibration rule is unchanged. **Rami approved the rule as updated at 11:14 PM Toronto on 7 December 2026 ("LIMIT OK"), before any visit-2 capture.** Nothing here changes after the first visit-2 capture.

**Question.** A week after visit 1 (29 Nov), does the fan, seen through this sensor on its magnet mount, look the same within what taking the magnet off and putting it back explains?

**Why ask it.** Visit 1 gave the spreads, but from one evening. Visit 2 is the first test of whether those spreads are a usable yardstick from one week to the next. Repeated visits against fixed bands are how this machine gets used.

**What this is not.**
- It is **not** fault detection and **not** predictive maintenance. Nothing is wrong with the fan as far as anyone knows, and nothing is changed on purpose.
- A "changed" verdict says only that something differs by more than a remount explains. The cause could be the fan, the building, the weather or the mount.

**Time needed:** about 15 minutes of captures, plus setup. That is shorter than visit 1: no long capture and no wall reference, since visit 1 already answered those.

## What has changed since visit 1

- **Calibration** is now locked (PR #24). It does not matter here: the rule compares ratios between two visits of the same sensor, so the gain cancels. Everything stays **raw**, as in the visit-1 results.
- **Stuck or full-scale check** (PR #25, merged 4 Dec). The script also leaves out a capture whose values are stuck or at full scale, which the data-path counters miss.
- **Firmware.** Visit 2 may run the PT100 temperature firmware from PR #27 instead of the visit-1 firmware, but only if bench tests T0–T5 all pass first (or Rami decides otherwise in writing before the first capture). See "Plate temperature" below.

## Safety (same as visit 1, not optional)

All of the safety rules in `docs/PHASE1_EXHAUST_FAN_PLAN.md` apply. In short:
- Record only. Never switch the fan, and never touch the disconnect, conduit, motor or guard.
- Leave the dusty guard as it is.
- The magnet goes on the grey steel panel, on the visit-1 outline, away from the guard opening.
- Cables are taped flat, and nothing hangs near the blades.
- Use a stable stepladder with someone else present. If the plate can't be reached safely, stop.
- Take everything away at the end.

## Setup (lessons from visit 1)

- **Connector blocks.** Reseat them, then wrap each one in a turn of tape. On 29 Nov the sensor read zeros twice until its wires were reseated.
- **USB cable.** Put the Mac on a stable surface and tape the USB cable down. Don't touch it during captures: moving it lost 2.4 s of data in the cable test.
- **Ribbon.** Tape the ribbon to the panel a few cm from the magnet.
- **Stand still.** Nobody walks nearby during a capture, because footsteps show up in the data.
- **Outline.** Check whether the visit-1 outline is still on the plate.
  - If it is gone, place the magnet from the visit-1 photo (`exhaust-fan/sensor_on_magnet.jpg`), with the axis arrows the same way round, and redraw the outline.
  - The mean g check below shows whether the orientation matches.
- **Time of day.** Aim for about the same evening hour as visit 1 (18:15–19:30 Toronto). This is a suggestion that keeps building load more alike, not a requirement.

## Plate temperature (reported only, if T0–T5 pass)

**What.** A PT100 probe (MAX31865, PR #27) reads the steel plate's surface temperature once per second during every capture. It is **descriptive only**: there is no pass mark and no verdict, because visit 1 has no plate temperature to compare with. It gives context (is the plate warmer or colder than on later visits?) and is the first site run of the temperature chain. It is not motor temperature and says nothing about the fan's health.

**Gate: bench tests T0–T5 must all pass first.** Temperature rides along on visit 2 only if every bench test T0–T5 of `docs/PHASE1_TEMPERATURE_PLAN.md` (PR #27) has passed, with the same board and wiring that go to the site. T0–T4 show the temperature reading is right; T5 shows the vibration stream is untouched:
- T5 is a 10-minute capture with the temperature reading running;
- 0 lost sets, 0 corrupt frames, 0 FIFO overruns, 0 SPI errors;
- ODR 4,005–4,015 Hz;
- noise x/y/z within ±20 % of the 23 Nov values (12–13 µg/√Hz x/y, 16–17 z).

If any of T0–T5 has not passed by the visit, visit 2 runs **vibration only, with the current (visit-1) firmware**, and everything else here stays the same.

The only exception is a decision Rami writes down **before the first visit-2 capture**, recorded here with its date. For example, he could let the probe ride along with a known bias stated beside every reading, or have it retested first. Without such a note, the gate above holds.

**Status on 8 December 2026: gate met.** Bench tests T0–T5 finished on 7 December at 11:09 PM Toronto (results in PR #28). T0, T1, T4 and T5 passed, and T3 is descriptive. T2 passed on run r5 at +0.871 °C (limit ±1.0 °C). PR #28 states a deviation for T2: r4 had been agreed as the final run and failed at +1.038 °C, and r5 was an extra run, picked after its reading was seen, as the only bath that matched the plan. So the PT100 rides along on visit 2. Its probe offset of about −0.87 °C is noted but not applied, so plate temperatures are reported as read. Because T2 rests on a run chosen after the fact, treat absolute plate temperatures as about ±1 °C.

**Why T5 matters for the comparison with visit 1.** Visit 2 is judged against visit 1's levels. The new firmware adds a second SPI bus and a read once per second inside the vibration task. If that ever delayed the ADXL355 reads, lost sets or shifted the sample rate, the levels would move for a reason that has nothing to do with the fan, and the verdict would be wrong. T5 shows on the bench, before the visit, that the vibration stream is the same with the temperature running: the same data path, the same sample rate and the same noise floor. The analysis uses each file's own measured ODR, as on visit 1.

**Where the probe goes (safety).**
- Taped flat to the grey steel plate, a few cm beside the magnet outline, with its sheath against bare metal under a strip of tape.
- **Never** on the motor, the guard or the conduit, and never through or near the guard opening. The no-touch rules above still hold.
- Its cable is taped flat to the plate and the wall like the ribbon, away from the guard, and not touching the magnet, the sensor board or the ribbon.
- The MAX31865 board goes beside the ESP32 on the wall. All wiring is done and checked at home (T0–T5), with USB unplugged; nothing is rewired on site.
- The probe goes on before block 0 and stays put through all the remounts. Remounting the magnet must not move the probe; if it does, write it down.
- Let the probe settle for at least 5 minutes on the plate before block 0, and write down the time it went on.

**Reported:** per capture, the mean, min and max plate temperature and any faulted readings (`temp_c=nan` is a fault, never filled in). A capture whose temperature reading faulted still counts for the vibration rule if its vibration data path is clean.

## Captures

All are run from `autonomous-factory/` on the Mac, with `--port /dev/cu.usbserial-0001 --mount exhaust-plate`, 30 s each. Nobody touches the plate, the wall or the cables during a capture.

| # | Block | `--condition` | Repeats | Before it |
| --- | --- | --- | --- | --- |
| 0 | Steady | `steady` | r1–r3 | setup done, hands off, wait 1 min |
| 1 | Remount | `remount` | r1–r4 | pull the magnet off, put it back on the outline, wait 30 s, capture. Repeat 4 times. |
| 2 | Reseat and steady | `steady` | r4–r6 | pull the magnet off once more, put it back on the outline, wait 1 min |

**Total:** 10 captures in 6 seatings: block 0, the 4 remounts, and block 2. That is the same number of seatings as visit 1.

Example command, block 0, first capture:

```bash
python python/scripts/capture_adxl355.py --port /dev/cu.usbserial-0001 --mount exhaust-plate --condition steady --repeat 1
```

**After each capture, read the printed `mean g` line.** Visit 1 read about **x +1.020, y −0.009, z +0.015**.

**Redo, at most once per capture,** with the next unused repeat number of the same condition and a `--note` saying why. Only these reasons count:

| Reason | What to do | The first file |
| --- | --- | --- |
| A data-path check failed (missing sets, CRC errors, gaps, SPI errors) or `sensor values` FAIL | redo | kept; the script leaves it out by itself |
| Any axis of `mean g` more than 0.05 g from the visit-1 values above | reseat on the outline, then redo | kept; the script leaves it out by itself |
| Someone touched the plate, the cable or the ribbon, or walked by | redo | moved to `data/measured/adxl355/raw/discard/` |

A redo of a redo is not taken. The second file is used whatever it reads.

**Notes to write down on site** (reported, not judged):
- the start and end times;
- a rough outdoor temperature and the weather;
- whether the guard dust looks different;
- whether anything near the fan has changed;
- whether the outline was still there.

## Rule (fixed once Rami approves)

The code is `python/af_signal/visit_compare.py`. Its docstring holds the same rule.

**Which captures count.**
- Plate captures are `steady`, `steady-long` and `remount`. Others, such as `wall-ref`, are left out.
- A capture is also left out if:
  - its data path is not clean, or `sensor values` FAILs (PR #25);
  - no fan speed is found;
  - its mean g is more than 0.05 g from visit 1's median on any axis. That 0.05 g is the same limit as the mount check.

**Seatings.**
- A new seating starts at every `remount` capture, and whenever the condition changes. `steady-long` counts as `steady`.
- Visit 1 has 6 seatings: steady r1–r3 with steady-long, remount r1, r2, r3 and r4, and steady r4–r9 after the wall reference.

**Values.**
- Each seating's value is the median of its kept captures.
- A visit's value is the median of its seating values, so each seating counts once, however many captures it has.
- Speed is the fine speed (`af_signal/fine_speed.py`). Line levels are the RMS within ±0.5 Hz of the line (`af_signal/baseline.py`), as in the visit-1 results.

**Judged measures: speed, and four z levels.** z points through the plate. It is the axis that moved least between seatings on visit 1.

| Measure | Visit 1 value (median of 6 seatings) | Visit-1 spread over seatings (max / min) | Band: visit 2 / visit 1 must lie within |
| --- | --- | --- | --- |
| Speed | 28.649 Hz (1,719 rpm) | 0.14 % | ±1 % |
| 1× z | 33.1 mg | 1.04× | 0.80–1.25× |
| 3× z (blade pass) | 32.2 mg | 1.30× | 0.77–1.30× |
| 240+1× z (strongest line) | 206.6 mg | 1.18× | 0.80–1.25× |
| Broadband 10–1000 Hz z | 270.9 mg | 1.12× | 0.80–1.25× |

These visit-1 values are medians of seatings. They differ slightly from the published table, which took the median of the 9 steady captures (for example 224 mg for 240+1×), because 6 of those 9 came from one seating.

**Where the bands come from.**
- **Levels.** Each band is the visit-1 spread over its 6 seatings, rounded up to 0.05, and never below 1.25×.
  - The floor is there because one evening cannot show what a week adds: temperature, supply voltage, building load and dust.
  - 1.25× is also the mark used for the floor fan (session 2).
  - Only blade pass reaches past the floor, at 1.30×.
- **Speed.** Visit 1 moved 0.10–0.14 %.
  - The motor runs about 4.5 % below its 1,800 rpm synchronous speed. That slip grows with load and falls with supply voltage, so a few-percent change in mains voltage or air load moves the speed by a few tenths of a percent.
  - ±1 % allows for that, as in the floor-fan session 2 rule.

**Verdict, decided in this order:**

| Result | Verdict | What it means | What happens next |
| --- | --- | --- | --- |
| Fewer than 4 kept seatings in either visit | **NO VERDICT** | Not enough good seatings. | Fix what failed; visit again. |
| Speed more than ±5 % from visit 1, or no fan speed found | **NO VERDICT** | Another operating point: the fan may be on LO (about −34 %), off, or changed. The levels are not compared. | Report what was seen. Don't touch anything. |
| Speed beyond ±1 %, or any of the four z levels outside its band | **CHANGED BEYOND REMOUNT SPREAD** | Something differs from visit 1 by more than a remount explains. The cause is unknown. | Report which measure moved. Visit 3, with the same rule, shows whether the change stays. It is not a fault diagnosis. |
| Otherwise | **WITHIN REMOUNT SPREAD** | After a week, the fan reads the same as visit 1 within the remount spread. | One week supports these bands. More visits are needed before they are trusted. |

**Limits of this rule, stated now.**
- **Size of change it can see.** With a remount on every visit, a change smaller than about 25–30 % in these levels cannot be told apart from a reseat. Finer changes would need a mount that stays on the plate, which is not proposed now.
- **False flags.** Five measures are judged, and the bands come from one evening, so a CHANGED verdict can happen with nothing wrong. That is part of what visit 2 tests.
- **Median of seatings.** Visit 2's value is a median of 6 seatings, which varies less than a single seating does. So bands built from the full spread of single seatings are cautious.

**Reported, not judged:**
- the other lines (240, 240−1×, 6×, 9×, 120 and 120+1×) on x, y and z;
- the four judged measures on x and y;
- visit 2's own seating spreads, which say whether the remount spread repeats;
- board temperature (visit 1 read 18.6–19.4 °C) and the notes from the site;
- plate temperature from the PT100, if it rode along (see above).
- absolute levels in corrected g, with `exhaust_baseline.py --calibrated`.

## Analysis (after all captures)

Use `main` (it has PR #25, and PR #27 if the temperature rode along). Put the visit-2 date in place of `20261206` if the visit falls on another day.

```bash
git checkout main && git pull
source .venv/bin/activate
R=data/measured/adxl355/raw
python python/scripts/exhaust_visit_compare.py --ref $R/20261129-*_exhaust-plate_*.csv* --new $R/20261206-*_exhaust-plate_*.csv*
echo "exit code $?"
python python/scripts/exhaust_baseline.py $R/20261206-*_exhaust-plate_*.csv*
# only if the PT100 rode along: plate temperature per capture
for f in $R/20261206-*_exhaust-plate_*.csv; do python python/scripts/rtd_report.py "$f"; done
```

- **The first command** prints the seatings, any left-out captures with the reason, the judged ratios and the verdict.
- **Exit codes:** 0 = WITHIN, 2 = CHANGED, 3 = NO VERDICT.
- **The second command** is the descriptive visit-2 report, in the same form as visit 1.
- **The loop** prints each capture's plate temperature (mean, min, max, faults). It has no pass mark here.
- **What to send back:** paste the outputs and the site notes. The results note will quote them, and nothing in it will be estimated.

## Acceptance tests (before the visit)

```bash
cd python && python -m pytest -q                              # 213 passed on main with this PR (196 + 17 new)
python -m pytest tests/test_visit_compare.py -q                # 17 passed
cd .. && R=data/measured/adxl355/raw
python python/scripts/exhaust_visit_compare.py --ref $R/20261129-*_exhaust-plate_*.csv* --new $R/20261129-*_exhaust-plate_*.csv*
# expected: visit 1 against itself, 6 seatings each, all ratios 1.000, WITHIN REMOUNT SPREAD, exit 0
```

**The new tests.**
- **SYNTHETIC tests** (made-up measures, plus one set of sines in noise) check:
  - the seatings for the visit-1 order and the visit-2 plan;
  - each band, just inside and just outside;
  - a single odd seating not moving the median;
  - the speed limits;
  - fan not found;
  - bad data and a rotated mount being left out;
  - too few seatings.
- **Two MEASURED tests** use the visit-1 captures. They check that:
  - the bands above follow from the visit-1 seating spreads;
  - visit 1 compared with itself reads WITHIN.
