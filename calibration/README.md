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
| `adxl355_2026-11-30.json` | V1b flip test, 30 Nov 2026, 22–24 °C (PR #21, `docs/PHASE1_V1B_FLIP_RESULT_2026-11-30.md`) | **Provisional** |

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

## Before it is locked

The 2026-11-30 values are one session at one temperature. Repeat the six-position
flip test on another day. If every gain moves by less than about 0.5 %, the
calibration is considered stable; then update `status` in the JSON. Until then,
say "provisional" wherever corrected values are reported.

To add a new calibration, write a new dated file with the same keys (the loader
refuses gains outside 0.92–1.08 and offsets beyond ±150 mg) and keep the old one.

## Tests

```bash
cd python && python -m pytest tests/test_calibration.py -q
```

Synthetic tests (labelled) cover the formula, loading, refusal of bad files, and a
flip → save → load → apply round trip. One measured regression test checks that the
stored file brings all six 2026-11-30 flip captures to 1.000–1.0015 g.
