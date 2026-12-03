"""Describe an exhaust-fan visit: speed, line levels, spreads, wall reference, mount check.

Measures only; no PASS / FAIL. Definitions: python/af_signal/baseline.py,
python/af_signal/fine_speed.py and docs/PHASE1_EXHAUST_FAN_PLAN.md.

Usage, from the repository root:

    python python/scripts/exhaust_baseline.py data/measured/adxl355/raw/20261129-*_exhaust-plate_*.csv*

Fan speed: fine speed (1x, 2x, 3x, 6x; 3 blades) per capture on the plate.
Wall-reference captures ("wall-ref") are measured at the plate's median speed,
so the same lines are compared. A "steady-long" capture is also cut into 30 s
pieces. The mount check is max - min of the mean g over the "steady" captures.

--calibrated reports line levels in corrected g, using the V1b calibration
(calibration/adxl355_2026-11-30.json, locked 2026-12-03) or --calibration-file.
Each capture's mean g is then printed raw and corrected. Spreads and wall
ratios do not change (the gain cancels). The mount check stays on raw mean g,
because its limit was set on raw values. Without the flag, everything is raw,
as in the 2026-11-29 results.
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

from af_signal.adxl355_noise import sensor_value_problems  # noqa: E402
from af_signal.adxl355_stream import LSB_PER_G, load_capture_csv  # noqa: E402
from af_signal.baseline import EXHAUST_LINES, line_rms, max_over_min, split_blocks  # noqa: E402
from af_signal.calibration import DEFAULT_CALIBRATION, load_calibration  # noqa: E402
from af_signal.fine_speed import fine_speed  # noqa: E402
from af_signal.rotor import BROADBAND_HZ, WARMUP_PIECE_S  # noqa: E402
from af_signal.six_x import MOUNT_LIMIT_G, mount_drift_g  # noqa: E402
from af_signal.weight_test import ODR_FALLBACK_HZ, quality_problems, rub_level, spectrum  # noqa: E402

AXES = "xyz"
WALL = "wall-ref"


def measures(g: np.ndarray, rate: float, f0: float) -> dict[str, tuple[float, ...]]:
    freqs, asd = spectrum(g, rate)
    out = {line.name: line_rms(freqs, asd, line.freq(f0)) for line in EXHAUST_LINES}
    band = (freqs >= BROADBAND_HZ[0]) & (freqs <= BROADBAND_HZ[1])
    step = float(freqs[1] - freqs[0])
    out["10-1000 Hz"] = tuple(float(v) for v in np.sqrt((asd[band] ** 2).sum(axis=0) * step))
    return out


def mg(v: float) -> str:
    return f"{v * 1e3:7.2f}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--calibrated", action="store_true",
                    help="report levels corrected with the stored calibration")
    ap.add_argument("--calibration-file", type=Path, default=DEFAULT_CALIBRATION,
                    help="calibration JSON used with --calibrated (default: V1b 2026-11-30)")
    args = ap.parse_args(argv)
    calibration = None
    if args.calibrated:
        try:
            calibration = load_calibration(args.calibration_file)
        except ValueError as error:
            print(f"ERROR: {error}")
            return 1

    caps = []
    for path in sorted(args.files, key=lambda p: p.name):
        loaded = load_capture_csv(path)
        h = loaded.header
        try:
            rate = float(h.get("odr_estimate_hz", ""))
        except ValueError:
            rate = ODR_FALLBACK_HZ
        raw = loaded.counts.astype(np.float64) / LSB_PER_G
        g = raw if calibration is None else calibration.apply(raw)
        caps.append({
            "name": path.name, "condition": h.get("condition", "?"), "g": g, "rate": rate,
            "index": loaded.index,
            "quality": quality_problems(h) + tuple(
                f"{axis} {text}" for axis, (result, text) in sensor_value_problems(loaded).items()
                if result == "FAIL"),
            "time": datetime.fromisoformat(h["captured_at"]),
            "mean_g": g.mean(axis=0), "mean_g_raw": raw.mean(axis=0),
        })
    t0 = caps[0]["time"]
    blocks = split_blocks([(c["time"] - t0).total_seconds() for c in caps],
                          [c["condition"] for c in caps])
    for c, b in zip(caps, blocks):
        c["block"] = b
        if c["condition"] != WALL:
            fs = fine_speed(c["g"], c["rate"])
            c["speed"], c["harmonics"], c["spread"] = fs.speed_hz, fs.harmonics_used, fs.spread_hz
    plate_speed = float(np.nanmedian([c["speed"] for c in caps if "speed" in c]))
    for c in caps:
        f0 = c.get("speed", plate_speed)
        if not np.isfinite(f0):
            f0 = plate_speed
        c["m"] = measures(c["g"], c["rate"], f0)
        c["kurt"] = rub_level(c["g"], c["rate"])[1]

    if calibration is None:
        print("data_origin: adxl355 (real measurement, uncalibrated +/-8 %). Descriptive only; "
              "not fault detection.")
    else:
        print("data_origin: adxl355 (real measurement), CORRECTED with "
              f"{calibration.label}. Descriptive only; not fault detection.")
        print(f"Correction (raw - offset) / gain: {calibration.describe()}. "
              "Mean g shown raw | corrected; mount check uses raw.")
    print("Line levels: RMS within +/-0.5 Hz of the line, in mg. Broadband: RMS 10-1000 Hz, mg.\n")
    names = [line.name for line in EXHAUST_LINES] + ["10-1000 Hz"]
    for c in caps:
        q = f"  BAD DATA: {', '.join(c['quality'])}" if c["quality"] else ""
        if "speed" in c:
            sp = (f"speed {c['speed']:.3f} Hz ({c['speed'] * 60:.0f} rpm; harmonics "
                  f"{','.join(map(str, c['harmonics']))}; spread {c['spread'] * 1e3:.0f} mHz)")
        else:
            sp = f"measured at the plate's median speed {plate_speed:.3f} Hz"
        mean = " ".join(f"{v:+.4f}" for v in c["mean_g_raw"])
        if calibration is not None:
            mean += " | " + " ".join(f"{v:+.4f}" for v in c["mean_g"])
        print(f"[block {c['block']}] {c['name']}: {sp}; kurtosis z {c['kurt']:.1f}; "
              f"mean g {mean}{q}")
        for n in names:
            v = c["m"][n]
            print(f"    {n:>11}: x {mg(v[0])}  y {mg(v[1])}  z {mg(v[2])}")

    def spread_table(title: str, group: list[dict]) -> None:
        group = [c for c in group if not c["quality"]]
        if len(group) < 2:
            return
        speeds = [c["speed"] for c in group if "speed" in c]
        sp = (f", speed {min(speeds):.3f}-{max(speeds):.3f} Hz"
              f" ({100 * (max(speeds) - min(speeds)) / np.median(speeds):.2f} %)" if speeds else "")
        print(f"{title}: n={len(group)}{sp}")
        for n in names:
            vals = "  ".join(f"{a} {max_over_min([c['m'][n][i] for c in group]):.2f}x"
                             for i, a in enumerate(AXES))
            print(f"    {n:>11} max/min: {vals}")

    print("\nSpreads per block (max / min over the block's clean captures):")
    for b in sorted(set(blocks)):
        group = [c for c in caps if c["block"] == b]
        spread_table(f"[block {b}, {group[0]['condition']}]", group)
    steady = [c for c in caps if c["condition"] == "steady"]
    print()
    spread_table("[all steady captures]", steady)

    plate = [c for c in steady if not c["quality"]]
    wall = [c for c in caps if c["condition"] == WALL and not c["quality"]]
    if plate and wall:
        print("\nWall reference: median wall level / median steady plate level")
        for n in names:
            ratios = []
            for i in range(3):
                p = float(np.median([c["m"][n][i] for c in plate]))
                w = float(np.median([c["m"][n][i] for c in wall]))
                ratios.append(w / p if p > 0 else float("nan"))
            print(f"    {n:>11}: " + "  ".join(f"{a} {r:.4f}" for a, r in zip(AXES, ratios)))

    for c in caps:
        if c["condition"] != "steady-long":
            continue
        print(f"\nLong capture {c['name']}, 30 s pieces: start s / speed Hz / "
              "240+1x z mg / 3x z mg / 10-1000 Hz z mg")
        piece = int(round(WARMUP_PIECE_S * c["rate"]))
        idx = np.asarray(c["index"], dtype=np.int64)
        rows_all = []
        for i in range(int(idx[-1] - idx[0] + 1) // piece):
            lo, hi = idx[0] + i * piece, idx[0] + (i + 1) * piece
            rows = np.flatnonzero((idx >= lo) & (idx < hi))
            if rows.size != piece:
                continue
            chunk = c["g"][rows]
            fs = fine_speed(chunk, c["rate"])
            m = measures(chunk, c["rate"], fs.speed_hz if np.isfinite(fs.speed_hz) else plate_speed)
            rows_all.append((i * WARMUP_PIECE_S, fs.speed_hz, m))
            print(f"    {i * WARMUP_PIECE_S:5.0f}  {fs.speed_hz:7.3f}  {mg(m['240+1x'][2])}  "
                  f"{mg(m['3x'][2])}  {mg(m['10-1000 Hz'][2])}")
        if rows_all:
            sp = [r[1] for r in rows_all]
            print(f"    pieces {len(rows_all)}; speed {min(sp):.3f}-{max(sp):.3f} Hz; "
                  + "; ".join(f"{n} z {max_over_min([r[2][n][2] for r in rows_all]):.2f}x"
                              for n in ("240+1x", "3x", "10-1000 Hz")))

    means = [c["mean_g_raw"] for c in plate]
    drift = mount_drift_g(means)
    print(f"\nMount check over {len(means)} steady captures: max - min of mean g per axis "
          + " ".join(f"{a} {v:.4f}" for a, v in zip(AXES, np.ptp(np.asarray(means), axis=0)))
          + f" g; largest {drift:.4f} g (limit {MOUNT_LIMIT_G} g)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
