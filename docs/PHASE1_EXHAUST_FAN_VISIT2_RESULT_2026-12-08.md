# Wall exhaust fan, visit 2 (8 December 2026): CHANGED BEYOND REMOUNT SPREAD

**Verdict, by the rule fixed before any capture** (`docs/PHASE1_EXHAUST_FAN_VISIT2_PREREG.md`, approved by Rami on 7 Dec at 11:14 PM Toronto): **CHANGED BEYOND REMOUNT SPREAD.**

- **What moved.** The strongest line, 240+1× (268.6 Hz) on z, read **0.35×** its visit-1 level. Broadband 10–1000 Hz on z read **0.67×**. Both bands allow 0.80–1.25×.
- **What did not move.** Speed changed by −0.03 % (limit ±1 %). The 1× and blade-pass (3×) lines on z read 1.02× and 1.02×.
- **What this is not.** It is not fault detection and not a diagnosis. Something about the fan's electrical lines differs from 29 Nov by more than a remount explains. The cause is unknown.

All numbers are real measurements: ADXL355, raw (uncalibrated), as in the rule. The plate temperature comes from the PT100, reported only.

## Where and when

- **When.** 8 Dec 2026, 7:50–8:22 AM Toronto. Visit 1 was 29 Nov, 6:18–7:23 PM, so this visit was in the morning, not the evening. The rule suggested the same hour but did not require it.
- **Who ran it.** Rami on site, with the captures run from his Mac by Remote Control. Each block started on Rami's own "go", "run it" or "ready".
- **Mount.** The magnet was on the visit-1 outline (`exhaust-plate`). The fan was only recorded; nobody touched the guard, motor, conduit or disconnect.
- **Temperature.** The PT100 probe was taped to the plate about 1–2 cm left of the magnet. The MAX31865 board sat on the frame lip, not on the breadboard. Bench tests T0–T5 had passed (PR #28), so the gate was met.
- **Captures.** 11 files, `data/measured/adxl355/raw/20261208-*_exhaust-plate_*.csv`:

| Block | Condition | Repeats | Start (Toronto) |
| --- | --- | --- | --- |
| setup check | `setup-check` | r1 | 7:50 (not a plate condition; the rule leaves it out) |
| 0 | `steady` | r1–r3 | 7:59 |
| 1 | `remount` | r1–r4 | 8:07, 8:09, 8:12, 8:16 |
| 2 | `steady` (after one more reseat) | r4–r6 | 8:20 |

## Data quality

- **Data path.** All 11 captures passed every check: 0 missing sets, CRC errors, FIFO overruns, dropped words and SPI errors. `sensor values` PASS. ODR 4,008.4–4,008.6 Hz. Both ID lines PASS. No redo was needed.
- **Mount orientation.** All kept captures were within 0.05 g of visit 1 on every axis. The largest was y +0.031 g on remounts 1 and 2 (40 mg off visit 1).
  - x and z stayed within 1 mg and 4 mg across the visit. The y swings come from the magnet being turned about ±2° on the plate, not lifted.
  - Remount 4 was placed with its edges pressed against the outline tape, and read y +0.006 g.
- **Mount check (steady captures).** Largest change 0.027 g (y), against the 0.05 g limit.

## Judged measures (z, median of 6 seatings per visit)

| Measure | Visit 1 | Visit 2 | Ratio | Band | |
| --- | --- | --- | --- | --- | --- |
| Speed | 28.649 Hz | 28.642 Hz | −0.03 % | ±1 % | within |
| 1× | 33.1 mg | 33.7 mg | 1.02× | 0.80–1.25× | within |
| 3× (blade pass) | 32.2 mg | 32.8 mg | 1.02× | 0.77–1.30× | within |
| 240+1× | 206.6 mg | 73.2 mg | **0.35×** | 0.80–1.25× | **outside** |
| Broadband 10–1000 Hz | 270.9 mg | 180.4 mg | **0.67×** | 0.80–1.25× | **outside** |

**Visit-2 seating values (z, mg).** 240+1× read 69.5, 73.2, 73.2, 72.5, 76.7 and 75.7. Every seating sits far below every visit-1 seating (189.9–223.9). So the change is not one odd seating.

**Visit 2's own seating spread** (max/min, reported): 1× 1.05×, 3× 1.07×, 240+1× 1.11×, broadband 1.09×. That is within visit 1's spread, so the remount spread repeated.

## Reported, not judged

- **Other lines (ratio visit 2 / visit 1, z).**
  - 240 Hz: 0.70×.
  - 9× (257.8 Hz): 0.42×.
  - 240−1×: 1.11×.
  - 6×: 0.90×.
  - 120: 0.86×.
  - 120+1×: 0.99×.
- **240+1× on the other axes.** x 0.68×, y 0.36×. The drop shows on all three axes.
- **The line did not move in frequency.** Checked after the verdict, on one capture per visit (steady r4): the z peak sat at 268.65 Hz on 29 Nov and 268.64 Hz on 8 Dec. RMS over 255–280 Hz on z fell from 226.6 to 77.7 mg. So the drop is a real fall in level, not the ±0.5 Hz window missing a shifted peak.
- **Plate temperature (PT100).** 15.03–15.07 °C across all 11 captures, 31 readings per capture, 0 faults, 0 SPI errors. The probe offset of about −0.87 °C (T2, PR #28) is not applied. Visit 1 has no plate temperature. The ADXL355's own reading was 18.1 °C, against 18.6–19.4 °C on visit 1 (uncalibrated, board temperature).
- **Site note (Rami, 8 Dec 8:44 AM).** The fan is in an underground parking garage. Outside, it was about **−2 °C** this morning, against about **10 °C** at visit 1. These are Rami's figures, not measured by the rig.
- **Site note (Rami, 8 Dec 8:51 AM).** The building's elevator was out of service for renovations at visit 1. At visit 2 it was back in service, for testing.
- **Re-taped probe.** After the setup check, the probe tip was taped flat (7:53 AM) and given 5 minutes before block 0. The reading moved only from 15.03 to 15.04 °C.

## What could explain it (unknown; nothing here is tested)

These are candidates to check, not findings.

1. **The pattern points at the motor's electrical lines, not the mechanics or the sensor.**
   - 240+1× and 240 fell.
   - 1×, 3× and 6× stayed within 10 %, and the speed matched to 0.03 %.
   - A sensor or mount problem would be expected to scale all lines alike, so it fits poorly. The magnet was also on the same outline, and the remount spread repeated.
2. **Possible causes of a change in the motor's magnetic forces.**
   - The supply voltage at that hour.
   - The building's electrical load: morning against evening, and the elevator, which was off at visit 1 and back in service (testing) at visit 2. An elevator motor on the same supply can change the voltage and its harmonics. Whether this fan shares a supply with the elevator is not known.
   - Motor or air temperature: about −2 °C outside this morning against about 10 °C at visit 1 (Rami's figures), and 15 °C on the plate. Colder, denser air also loads a fan a little more. This is the largest difference between the two visits that anyone noted, but nothing here links it to the drop.
   - None of these was measured on either visit.
3. **New firmware (PR #27).** T5 showed the vibration data path and noise floor unchanged on the bench. A firmware effect that cuts one frequency band and leaves 1× and 3× alone is not expected, but it was not tested at 268 Hz.
4. **A change in the fan itself.** The rule cannot tell this apart from 1–3.

## What happens next (from the rule)

- **Visit 3, with the same rule,** shows whether the change stays. Doing it in the evening, like visit 1, would test the time-of-day candidate. Writing down the time and the corridor temperature would help.
- **Site notes.** Outdoor temperature and the elevator's state are recorded above. Guard dust and changes near the fan were not noted.
- **Visit 3.** Note the outdoor temperature and the time. A visit on a milder day, or in the evening, would help separate temperature from time of day. The two may not be separable from visits alone. Also note whether the elevator is running; with it now in service, that may stay the same from here on.
- No change is made to the rule after the fact.

## Commands

```bash
R=data/measured/adxl355/raw
python python/scripts/exhaust_visit_compare.py --ref $R/20261129-*_exhaust-plate_*.csv* --new $R/20261208-*_exhaust-plate_*.csv*
# exit code 2 = CHANGED BEYOND REMOUNT SPREAD
python python/scripts/exhaust_baseline.py $R/20261208-*_exhaust-plate_*.csv
for f in $R/20261208-*_exhaust-plate_*.csv; do python python/scripts/rtd_report.py "$f"; done
```
