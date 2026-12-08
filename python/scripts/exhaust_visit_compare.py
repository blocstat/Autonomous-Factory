"""Compare a later exhaust-fan visit with visit 1, by the pre-registered rule.

Rule and its reasons: docs/PHASE1_EXHAUST_FAN_VISIT2_PREREG.md and
python/af_signal/visit_compare.py. It says whether the fan looks the same as on
visit 1 within the remount spread. It is not fault detection.

Usage, from the repository root (visit 2 on 6 Dec 2026 as an example):

    R=data/measured/adxl355/raw
    python python/scripts/exhaust_visit_compare.py \\
        --ref $R/20261129-*_exhaust-plate_*.csv* --new $R/20261206-*_exhaust-plate_*.csv*

Exit code: 0 WITHIN REMOUNT SPREAD, 2 CHANGED BEYOND REMOUNT SPREAD, 3 NO VERDICT.
All levels are raw (uncalibrated), as in the visit-1 results. The rule uses
ratios between visits of the same sensor, so the calibration gain cancels.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from af_signal.adxl355_stream import LSB_PER_G, load_capture_csv, parse_text_line  # noqa: E402
from af_signal.fine_speed import fine_speed  # noqa: E402
from af_signal.visit_compare import (  # noqa: E402
    BANDS, CHANGED, NO_VERDICT, WITHIN, CaptureMeasures, compare, levels, seating_spread,
)
from af_signal.weight_test import ODR_FALLBACK_HZ, quality_problems  # noqa: E402

try:  # stuck / full-scale check (PR #25); used when present
    from af_signal.adxl355_noise import sensor_value_problems  # noqa: E402
except ImportError:  # pragma: no cover - depends on the checkout
    sensor_value_problems = None

EXIT = {WITHIN: 0, CHANGED: 2, NO_VERDICT: 3}
REPORTED_LINES = ("240", "240-1x", "6x", "9x", "120", "120+1x")


def load(path: Path) -> CaptureMeasures:
    loaded = load_capture_csv(path)
    h = loaded.header
    try:
        rate = float(h.get("odr_estimate_hz", ""))
    except ValueError:
        rate = ODR_FALLBACK_HZ
    g = loaded.counts.astype(np.float64) / LSB_PER_G
    problems = quality_problems(h)
    if sensor_value_problems is not None:
        problems += tuple(f"{axis} {text}" for axis, (result, text)
                          in sensor_value_problems(loaded).items() if result == "FAIL")
    speed = fine_speed(g, rate).speed_hz
    temps = [parse_text_line(t)[1].get("temp_c") for t in loaded.text_lines
             if t.startswith("AF,status,")]
    try:
        temp = float(temps[-1]) if temps else float("nan")
    except (TypeError, ValueError):
        temp = float("nan")
    return CaptureMeasures(
        name=path.name, condition=h.get("condition", "?"),
        time=datetime.fromisoformat(h["captured_at"]),
        speed_hz=speed,
        levels=levels(g, rate, speed) if np.isfinite(speed) else {},
        mean_g=tuple(float(v) for v in g.mean(axis=0)),
        problems=problems, temp_c=temp,
    )


def mg(v: float) -> str:
    return f"{v * 1e3:7.2f}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--ref", nargs="+", type=Path, required=True, help="visit 1 captures")
    ap.add_argument("--new", nargs="+", type=Path, required=True, help="later visit captures")
    args = ap.parse_args(argv)

    ref = [load(p) for p in args.ref]
    new = [load(p) for p in args.new]
    result = compare(ref, new)

    print("data_origin: adxl355 (real measurement, raw, uncalibrated +/-8 %). "
          "Pre-registered visit comparison; NOT fault detection.")
    if sensor_value_problems is None:
        print("NOTE: stuck / full-scale check not in this checkout (needs PR #25); "
              "data-path counters only.")
    for label, s in (("Visit 1", result.reference), ("Later visit", result.later)):
        print(f"\n{label}: {s.n_seatings} kept seatings, "
              f"{sum(len(g) for g in s.seatings.values())} kept captures; "
              f"speed {s.speed_hz:.3f} Hz ({s.speed_hz * 60:.0f} rpm); "
              f"mean g {' '.join(f'{v:+.4f}' for v in s.mean_g)}; board {s.temp_c:.1f} C")
        for n, (seat, group) in enumerate(sorted(s.seatings.items())):
            names = ", ".join(c.name.split("_adxl355_")[-1].removesuffix(".gz").removesuffix(".csv")
                              for c in group)
            vals = "  ".join(f"{m} {mg(s.seating_level_z[m][n])}" for m in BANDS)
            print(f"    seating {seat}: speed {s.seating_speed_hz[n]:.3f} Hz; z mg: {vals}  [{names}]")
        for name, why in s.left_out:
            print(f"    LEFT OUT {name}: {why}")
        if s.n_seatings >= 2:
            print("    seating spread (max/min, reported): "
                  + "  ".join(f"{m} {seating_spread(s, m):.2f}x" for m in BANDS))

    print("\nJudged (z axis, later / visit 1, median of seatings):")
    print(f"    speed: {result.speed_change_pct:+.3f} %  (limit +/-1 %)")
    for m, band in BANDS.items():
        r = result.ratios[m]
        flag = "" if np.isfinite(r) and 1 / band <= r <= band else "   <-- outside"
        print(f"    {m:>11}: visit 1 {mg(result.reference.level_z[m])} mg, later "
              f"{mg(result.later.level_z[m])} mg, ratio {r:.3f}x "
              f"(band {1 / band:.3f}-{band:.2f}x){flag}")

    def median_level(summary, line, axis):
        vals = [c.levels[line][axis] for g in summary.seatings.values() for c in g]
        return float(np.median(vals)) if vals else float("nan")

    print("\nReported, not judged (median of kept captures, ratio later / visit 1, x y z):")
    for line in REPORTED_LINES:
        ratios = []
        for axis in range(3):
            a = median_level(result.reference, line, axis)
            b = median_level(result.later, line, axis)
            ratios.append(b / a if a > 0 else float("nan"))
        print(f"    {line:>11}: " + "  ".join(f"{a} {r:.2f}x" for a, r in zip("xyz", ratios)))
    for m in BANDS:
        ratios = []
        for axis in (0, 1):
            a = median_level(result.reference, m, axis)
            b = median_level(result.later, m, axis)
            ratios.append(b / a if a > 0 else float("nan"))
        print(f"    {m:>11}: x {ratios[0]:.2f}x  y {ratios[1]:.2f}x")

    print(f"\nVERDICT: {result.verdict}")
    for reason in result.reasons:
        print(f"    - {reason}")
    if result.verdict == CHANGED:
        print("    Something differs from visit 1 by more than a remount explains. The cause is "
              "unknown (fan, building, weather or mount). This is not a fault diagnosis.")
    return EXIT[result.verdict]


if __name__ == "__main__":
    sys.exit(main())
