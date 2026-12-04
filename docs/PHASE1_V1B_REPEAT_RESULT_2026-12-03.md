# V1b repeat flip test, 3 December 2026: calibration STABLE

**Verdict, using the rule fixed beforehand (`docs/PHASE1_V1B_REPEAT_PREREG.md`, PR #23, approved 2 Dec 9:53 PM before the first capture): STABLE.** All six data paths are clean, every gain is within ±0.5 % of the stored value and every offset within ±5 mg. Per the rule, the 30 November calibration (`calibration/adxl355_2026-11-30.json`) is now **locked**, and its values are kept.

**Scope:** sensor and data path against gravity, on a table and a wall pole. No machine was involved. It says nothing about fault detection.

## Setup

- 3 Dec 2026, 00:01–00:25 Toronto, two days after the first flip test. The founder ran it on the Mac; Claude ran the analysis on the same files.
- Z up and Z down: sensor (on its magnet base) taped in the box, on the table (`flip-box`), as on 30 November.
- X and Y: sensor stuck on its magnet base to a vertical pole, turned in 90° steps (`flip-pole`, note "magnet on pole"). This is a different placement from 30 November for these axes.
- Board temperature 22.2–25.3 °C (30 November: 22.2–23.8 °C).

## Result

Official run: `python python/scripts/flip_test.py data/measured/adxl355/raw/2026120[23]-*_adxl355_flip-*_r*.csv` (exit 2, strict ±2 % limits, as expected and not the question).

| Axis | Stored gain (30 Nov) | Tonight's gain | Change | Within ±0.5 %? | Stored offset | Tonight's offset | Change | Within ±5 mg? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| x | 1.009949 | 1.009786 | −0.016 % | yes | +10.60 mg | +11.25 mg | +0.66 mg | yes |
| y | 1.022107 | 1.021636 | −0.046 % | yes | −1.44 mg | −1.37 mg | +0.07 mg | yes |
| z | 1.036497 | 1.036474 | −0.002 % | yes | −41.21 mg | −40.79 mg | +0.42 mg | yes |

The largest gain change (y, 0.046 %) is about a tenth of the limit. The X and Y gains repeat even though the sensor sat on a different mount (pole instead of box).

| Position | File | Vertical (g) | Cross axes (g) | Raw \|g\| | \|g\| with the **stored** calibration | Data path |
| --- | --- | --- | --- | --- | --- | --- |
| +X up | 0015 r1 | +1.0210 | y +0.010, z −0.007 | 1.0211 | 1.0011 | PASS |
| X down | 0018 r2 | −0.9985 | y −0.016, z −0.091 | 1.0028 | 1.0005 | PASS |
| +Y up | 0021 r1 | +1.0203 | x +0.005, z −0.007 | 1.0203 | 1.0002 | PASS |
| Y down | 0025 r2 | −1.0230 | x −0.005, z −0.008 | 1.0230 | 1.0001 | PASS |
| +Z up | 0001 r1 | +0.9957 | x −0.022, y +0.006 | 0.9959 | 1.0009 | PASS |
| Z down | 0013 r2 | −1.0773 | x +0.049, y +0.029 | 1.0788 | 1.0007 | PASS |

The stored calibration (not tonight's) brings all six new captures to 1.0001–1.0011 g (`analyze_adxl355.py --calibrated`). Data path: 0 missing sets, CRC errors, FIFO overruns, dropped words and SPI errors in all nine captures of the session, including the three redone first files. Steadiness ≤ 0.23 mg in every capture used.

## Redos (all allowed by the rule, each with a `--note`)

| Position | First file (in `raw/discard/`) | Reason in the note | Rule reason |
| --- | --- | --- | --- |
| Z down | 0009 r1: x +0.0358 g | cross axis above 0.035 g | tilt (added for tonight) |
| X down | 0017 r1: y +0.105, z −0.106 g | cross axes above 0.035 g | tilt |
| Y down | 0023 r1: x and z stuck at +2.048 g, y +1.346 g | wrong sign and impossible values | wrong reading |

As the rule says, the second capture is used whatever it reads. Two used files still have a cross axis above 0.035 g: Z down (x +0.049) and X down (z −0.091). Two notes on that:

- **The raw cross axes include the offsets.** z reads about −41 mg when perfectly level, and x about +11 mg. Corrected, X down's z is −0.048 g (about 2.8° of tilt) and Z down's x is +0.037 g (about 2.2°). The 0.035 g check on raw values was stricter than intended on z and x. Next time, compare the cross axes against the offsets, or read them corrected.
- **Tilt barely affects the result.** 2.8° lowers that one reading by 0.12 % and the x gain by about 0.06 %. The measured x change is 0.016 %, well inside the limit either way.

## Finding: a stuck-sensor file passed the data-path checks

The discarded Y-down file (0023 r1) shows x and z fixed at +2.048 g for the whole 30 s. That is the 20-bit full-scale value (2^19 counts), so the sensor or its wiring reported all-ones, most likely from a disturbed connection while the sensor was turned on the pole. The frames arrived intact, so **all five data-path counters read zero**. The noise check in `analyze_adxl355.py` does catch it (x and z noise density 0.0 µg/√Hz, FAIL), and the founder caught it from the printed means. **Fixed in PR #25:** a new `sensor values` check (in `af_signal/adxl355_noise.py`) FAILs an axis that is stuck (10 or fewer distinct values) or has more than 0.1 % of its samples at the 20-bit limit, and gives CHECK for brief clipping. It shows in the capture printout and `analyze_adxl355.py`, counts as part of the data path in `flip_test.py`, and marks the capture BAD DATA in `exhaust_baseline.py`. Scanning all 266 measured captures in the repository: only this file FAILs; three show brief clipping (CHECK): the 27 Nov tap test, the archived 30 Nov 22:19 capture where the box was moving, and one sample during the 28 Nov floor-fan cold start. No published verdict changes.

## What this means

- **The calibration is locked** (rule: STABLE). `status` in `calibration/adxl355_2026-11-30.json` becomes "locked"; the 30 November values are kept and tonight's are recorded beside them.
- **It is confirmed for 22–25 °C, two days apart, on two mounts.** It is not tested at other temperatures. A site well outside that range (a cold plant floor) would need its own check.
- Corrected values can now be reported without the "provisional" label. Comparisons with earlier raw results must still use the same mode on both sides.

## Files

- Used: `data/measured/adxl355/raw/20261203-{0001,0013,0015,0018,0021,0025}_adxl355_flip-*.csv`
- Redone first files: `data/measured/adxl355/raw/discard/20261203-{0009,0017,0023}_*.csv`
