# ADXL355 software calibration

The sensor is calibrated in software, during analysis. The firmware and the raw
captures are never changed: captures keep raw counts, so a better calibration
can be applied later without redoing any capture.

```
corrected_g = (raw_counts / 256,000 − offset) / gain      (each axis)
```

## Files

| File | From | Status |
| --- | --- | --- |
| `adxl355_2026-11-30.json` | V1b flip test, 30 Nov 2026, 22–24 °C (PR #21, `docs/PHASE1_V1B_FLIP_RESULT_2026-11-30.md`) | **Locked** 3 Dec 2026 (repeat flip STABLE, `docs/PHASE1_V1B_REPEAT_RESULT_2026-12-03.md`) |

Values (exact, from the official `flip_test.py` run): x gain 1.009949 / offset +10.597 mg,
y gain 1.022107 / −1.440 mg, z gain 1.036497 / −41.206 mg.

## Using it

Off by default. Add `--calibrated` to show corrected values:

```bash
# Rest / noise check: prints each value raw and corrected side by side
python python/scripts/analyze_adxl355.py data/measured/adxl355/raw/<files>.csv --calibrated

# Exhaust-fan description: line levels in corrected g, mean g raw | corrected
python python/scripts/exhaust_baseline.py data/measured/adxl355/raw/<files>.csv* --calibrated
```

`--calibration-file <path>` picks another JSON file.

Rules the scripts follow:

- Checks with limits set on raw values stay on raw values: gravity 0.92–1.08 g,
  the mount check, and every flip-test limit. Calibration changes reported
  amplitudes only, never a verdict.
- Ratios (spreads, wall/plate, on/off) are the same raw or corrected, because
  the gain cancels. Earlier verdicts do not change.
- Comparisons with earlier results (for example exhaust visit 1, reported raw)
  must use the same mode on both sides.
- `flip_test.py` always reads raw values, because it is what measures the calibration.

## Locked

The repeat flip test on 3 December 2026 (rule pre-registered in PR #23: each gain within ±0.5 %, each offset within ±5 mg) gave **STABLE**: gain changes −0.016 / −0.046 / −0.002 %, offset changes +0.7 / +0.1 / +0.4 mg (x / y / z), with X and Y on a different mount. The stored values were kept and the repeat's values are recorded under `confirmation` in the JSON.

Checked at 22–25 °C only. A site well outside that range needs its own flip check.

To add a new calibration, write a new dated file with the same keys (the loader
refuses gains outside 0.92–1.08 and offsets beyond ±150 mg) and keep the old one.

## Tests

```bash
cd python && python -m pytest tests/test_calibration.py -q
```

Synthetic tests (labelled) cover the formula, loading, refusal of bad files, and a
flip → save → load → apply round trip. Measured regression tests check that the
stored file brings all six 2026-11-30 and all six 2026-12-03 flip captures to 1.000–1.0015 g.
