"""Exhaust-fan visit 3: the extra pre-registered checks (not the verdict).

The verdict comes from exhaust_visit_compare.py, run twice (visit 3 against
visit 1, and against visit 2). This script adds, with limits fixed in
af_signal/visit3.py and docs/PHASE1_EXHAUST_FAN_VISIT3_PLAN.md:

1. where visit 3's 240+1x z level sits (visit-1 level, visit-2 level, neither);
2. the z floor shape (330-410 Hz over 250-280 Hz) per visit;
3. the probe test (same seating, PT100 probe on the plate, then off).

Usage, from the repository root (visit 3 on 15 Dec 2026 as an example):

    R=data/measured/adxl355/raw
    python python/scripts/exhaust_visit3_checks.py --v1 $R/20261129-*_exhaust-plate_*.csv* \\
        --v2 $R/20261208-*_exhaust-plate_*.csv --new $R/20261215-*_exhaust-plate_*.csv

Real measurements, raw (uncalibrated). Not fault detection.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, Path(__file__).resolve().parent):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from af_signal.adxl355_stream import LSB_PER_G, load_capture_csv  # noqa: E402
from af_signal.visit3 import (  # noqa: E402
    floor_shape, probe_test, shape_zone, where_level,
)
from af_signal.visit_compare import AXIS_Z, summarize_visit  # noqa: E402
from af_signal.weight_test import ODR_FALLBACK_HZ, spectrum  # noqa: E402
from exhaust_visit_compare import load  # noqa: E402


def capture_floor(path: Path) -> float:
    loaded = load_capture_csv(path)
    try:
        rate = float(loaded.header.get("odr_estimate_hz", ""))
    except ValueError:
        rate = ODR_FALLBACK_HZ
    freqs, asd = spectrum(loaded.counts.astype(np.float64) / LSB_PER_G, rate)
    return floor_shape(freqs, asd, AXIS_Z)


def visit_floor(summary, floors: dict[str, float]) -> tuple[float, list[float]]:
    """Median of seating medians, as in the rule; plus the per-capture values."""
    seats = [float(np.median([floors[c.name] for c in g])) for g in summary.seatings.values()]
    per_cap = [floors[c.name] for g in summary.seatings.values() for c in g]
    return (float(np.median(seats)) if seats else float("nan")), per_cap


def probe_sides(captures):
    """(probe-on, probe-off) clean captures: the steady captures of the seating just
    before the first probe-off capture, and the probe-off captures."""
    caps = sorted(captures, key=lambda c: c.time)
    clean = [c for c in caps if not c.problems and np.isfinite(c.speed_hz)]
    off = [c for c in clean if c.condition == "probe-off"]
    first_off = next((c.time for c in caps if c.condition == "probe-off"), None)
    if first_off is None:
        return [], []
    on: list = []
    for c in reversed([c for c in caps if c.time < first_off]):
        if c.condition != "steady":
            break
        if c in clean:
            on.append(c)
    return list(reversed(on)), off


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--v1", nargs="+", type=Path, required=True, help="visit 1 captures")
    ap.add_argument("--v2", nargs="+", type=Path, required=True, help="visit 2 captures")
    ap.add_argument("--new", nargs="+", type=Path, required=True, help="visit 3 captures")
    args = ap.parse_args(argv)

    visits = {name: [load(p) for p in paths]
              for name, paths in (("visit 1", args.v1), ("visit 2", args.v2), ("visit 3", args.new))}
    floors = {p.name: capture_floor(p) for paths in (args.v1, args.v2, args.new) for p in paths}
    s1 = summarize_visit(visits["visit 1"])
    summaries = {"visit 1": s1}
    for name in ("visit 2", "visit 3"):
        summaries[name] = summarize_visit(visits[name], reference_mean_g=s1.mean_g)

    print("data_origin: adxl355 (real measurement, raw, uncalibrated). Pre-registered visit-3 "
          "checks; the verdict is exhaust_visit_compare.py's. NOT fault detection.")

    print("\n1. Strongest line, 240+1x z (median of seatings):")
    lv = {n: s.level_z["240+1x"] for n, s in summaries.items()}
    for n, v in lv.items():
        print(f"    {n}: {v * 1e3:7.1f} mg  ({summaries[n].n_seatings} kept seatings)")
    print(f"    visit 3 is {where_level(lv['visit 3'], lv['visit 1'], lv['visit 2'])} "
          f"(ratio to visit 1 {lv['visit 3'] / lv['visit 1']:.3f}x, "
          f"to visit 2 {lv['visit 3'] / lv['visit 2']:.3f}x; band 0.80-1.25x)")

    print("\n2. Floor shape, z, 330-410 Hz / 250-280 Hz (zones: <=0.35 visit-1 shape, "
          ">=0.70 visit-2 shape):")
    for n, s in summaries.items():
        value, per_cap = visit_floor(s, floors)
        rng = f"{min(per_cap):.2f}-{max(per_cap):.2f}" if per_cap else "none"
        print(f"    {n}: {value:.2f} -> {shape_zone(value)}  (kept captures {rng})")

    print("\n3. Probe test (visit 3, same seating, 240+1x z):")
    on, off = probe_sides(visits["visit 3"])
    result, ratio, why = probe_test(
        [c.levels["240+1x"][AXIS_Z] for c in on], [c.levels["240+1x"][AXIS_Z] for c in off],
        [c.mean_g for c in on], [c.mean_g for c in off])
    for label, group in (("probe on ", on), ("probe off", off)):
        for c in group:
            print(f"    {label}: {c.name}  240+1x z {c.levels['240+1x'][AXIS_Z] * 1e3:6.1f} mg  "
                  f"floor shape {floors[c.name]:.2f}  mean g "
                  + " ".join(f"{v:+.4f}" for v in c.mean_g))
    if on and off:
        pair = []
        for label, group in (("on", on), ("off", off)):
            median = float(np.median([c.levels["240+1x"][AXIS_Z] for c in group]))
            zone = where_level(median, lv["visit 1"], lv["visit 2"])
            pair.append(f"{label} {median * 1e3:.1f} mg ({zone})")
        print(f"    Same seating: {' -> '.join(pair)}; off/on {ratio:.3f}x ({result})")
    print(f"    RESULT: {result}  ({why})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
