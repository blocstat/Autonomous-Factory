# V1b repeat flip test: is the calibration stable? (pre-registered)

**Status:** written 2 December 2026, about 9:50 PM Toronto, before any capture of this session. **Rami approved the rule at 9:53 PM Toronto on 2 December 2026 ("Limit ok"), before the first capture.** Nothing here changes after the first capture.

**Question:** do the gains measured on 30 November (`calibration/adxl355_2026-11-30.json`, PR #21, applied in software by PR #22) hold on another day, after the sensor is placed in the box again? If they do, the calibration is locked. If they don't, it stays provisional.

**Not the question:** whether the sensor meets the strict ±2 % limits. It already failed those on 30 November ("within tolerance, needs calibration"). `flip_test.py` will print FAIL and exit 2 again; that is expected and is not tonight's verdict.

No machine is involved. This says nothing about fault detection.

## Procedure

Same as `docs/PHASE1_V1B_FLIP_PREREG.md` (PR #20), except the X and Y mount below: Z in the same box (`flip-box`) on the same table, 5 minutes of warm-up, one 30 s capture per position in the order zup, zdown, xup, xdown, yup, ydown, same redo rule (one redo per position, only for a wrong label, a data-path failure, or a touch or bump, stated in `--note`, first file moved to `raw/discard/`).

Re-taping the sensor in the box is allowed. Gain is a property of the sensor, so a different placement makes the test stronger, not weaker.

**X and Y positions on the pole with the magnet mount (Rami's choice, 2 Dec, before any capture):** for xup, xdown, yup and ydown the sensor leaves the box and sits on its magnet base, stuck to a vertical pole (a painted wall corner with a steel corner bead). With the magnet under the sensor, Z points straight out of the pole (horizontal), and X and Y lie along the pole. The four positions are made by turning the sensor in 90° steps on the pole. Labels: `--mount flip-pole` and `--note "magnet on pole"`. Z up and Z down stay in the box on the table (`--mount flip-box`), as on 30 November. Each axis's gain and offset use only its own up and down captures, so mixing the two mounts for different axes is fine. Mixing them within one axis is not allowed.

The magnet must sit flat and firm on the pole. If it grips only on an edge or corner and can rock, the pole is not used and X and Y go back in the box (decided now, so no choice after seeing data). Before each pole capture: let go, wait 5 seconds, and check that the sensor has not slid or turned. The board's pins must not touch the pole (the paint is not relied on as insulation); USB 5 V only.

Why tilt matters tonight: tilt lowers the gain estimate by 1 − cos(tilt), so 2° costs 0.06 %, but 5.7° would cost the whole 0.5 %. The cross-axis readings show the tilt (0.035 g is about 2°); on 30 November one position reached 0.068 g. On the pole, the z reading shows whether the pole is plumb, and the other in-plane axis shows how square the 90° turn is.

**Added redo reasons for tonight:** (a) either cross axis in the printed `mean g` line above 0.035 g, or (b) the sensor slid or turned on the pole. The sensor may then be reseated and that position redone once, with a note (same rules as the other redo reasons). The second capture is used whatever it reads.

**After each capture, read the printed `mean g` line before moving on.** The labelled axis must read about ±1 g with the right sign. (On 30 November, two files were mislabelled and X down was taken 4 times.)

```bash
python python/scripts/capture_adxl355.py --port /dev/cu.usbserial-0001 --condition flip-zup --mount flip-box --repeat 1
```

## Rule (fixed now)

The six captures used are the first valid capture of each position from this session. Their gains and offsets come from `python/scripts/flip_test.py`, exactly as on 30 November.

**Gain change, each axis**, compared with the stored value:

| Axis | Stored gain | Stable if tonight's gain is within ±0.5 % |
| --- | --- | --- |
| x | 1.009949 | 1.0049–1.0150 |
| y | 1.022107 | 1.0170–1.0272 |
| z | 1.036497 | 1.0313–1.0417 |

**Offset change, each axis:** stable if within ±5 mg of the stored value (x +10.6, y −1.4, z −41.2 mg). The data sheet's offset temperature drift is about 0.15 mg/°C, and a few degrees of tilt shifts the offset estimate by about 1 mg, so 5 mg leaves room for both.

**Verdict:**

| Result | Verdict | What happens |
| --- | --- | --- |
| All 6 data paths clean, all 3 gains and all 3 offsets stable | **STABLE** | Calibration locked: `status` in the JSON becomes "locked" and the 30 November values are kept. Tonight's values are recorded beside them. |
| All gains stable, an offset not | **GAINS STABLE, OFFSETS NOT** | Gains locked. Offsets stay provisional. Offsets do not affect vibration levels (they are the DC part), only static readings. |
| Any gain outside ±0.5 % | **NOT STABLE** | Calibration stays provisional. Check temperature and mounting; a third session another day. |
| Any data-path failure in the six files used | **NO VERDICT** | Fix the data path and repeat another day. |

**Reported, not judged:**

- Board temperature (firmware status lines). 30 November was 22.2–23.8 °C. If tonight is outside that range, the result also says a little about temperature, but from only one extra point.
- Corrected |g| of tonight's six captures using the **stored** calibration (`analyze_adxl355.py --calibrated`, column `corrected_gravity_g`). Expected close to 1.000 if the calibration holds.
- The strict ±2 % flip-test checks, as printed.

## Analysis (after all 6 captures)

Use `main` (it has PR #22). The 30 November files are in the same folder, so pick tonight's files by date:

```bash
git checkout main && git pull
source .venv/bin/activate
R=data/measured/adxl355/raw
python python/scripts/flip_test.py $R/2026120[23]-*_adxl355_flip-*_r*.csv
python python/scripts/analyze_adxl355.py $R/2026120[23]-*_adxl355_flip-*_r*.csv --calibrated
```

Expected from the first command: exit code 2 (strict limits) and the axis table with tonight's gains and offsets. Paste both outputs; the comparison with the stored values is plain subtraction and goes into the results note.
