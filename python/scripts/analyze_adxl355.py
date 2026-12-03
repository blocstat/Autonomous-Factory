"""Check ADXL355 captures taken at rest: data path, rate, gravity, noise floor.

Every result is labelled data_origin=adxl355: a real measurement from the
product sensor, uncalibrated (+/-8 % in g). Nothing here describes a machine.

Usage, from the repository root:

    python python/scripts/analyze_adxl355.py data/measured/adxl355/raw/*_adxl355_*.csv

Prints PASS/FAIL/CHECK per capture and writes data/measured/adxl355/out/
summary.csv plus one noise-density PNG per capture.

--calibrated also prints each value raw and corrected side by side, using the
V1b calibration (calibration/adxl355_2026-11-30.json, locked 2026-12-03) or the file
given with --calibration-file. The checks stay on raw values, because their
limits were set on raw values; the plot stays raw too. The raw files are
never changed.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from af_signal.adxl355_noise import (  # noqa: E402
    checks,
    format_report,
    overall,
    plot_noise,
    summarize,
)
from af_signal.adxl355_stream import load_capture_csv  # noqa: E402
from af_signal.calibration import (  # noqa: E402
    DEFAULT_CALIBRATION,
    Calibration,
    load_calibration,
)

DEFAULT_OUT = ROOT.parent / "data" / "measured" / "adxl355" / "out"
CORRECTED_KEYS = tuple(
    f"{axis}_{name}" for name in ("mean_g", "sd_mg", "noise_ug_rthz") for axis in "xyz"
) + ("gravity_g",)


def raw_vs_corrected(row: dict[str, object], corrected: dict[str, object]) -> str:
    """Side-by-side lines: each value raw, then corrected."""
    lines = ["  value               raw  corrected"]
    for key in CORRECTED_KEYS:
        lines.append(f"  {key:<15} {float(row[key]):>9.4f}  {float(corrected[key]):>9.4f}")
    lines.append("  Checks above use raw values (their limits were set on raw values).")
    return "\n".join(lines)


def analyse(
    path: Path, out_dir: Path, calibration: Calibration | None = None
) -> dict[str, object]:
    capture = load_capture_csv(path)
    row = summarize(capture)
    results = checks(capture, row)
    print(format_report(row, results))
    row["calibration"] = "none (raw)"
    if calibration is not None:
        corrected = summarize(capture, calibration=calibration)
        print(f"  Calibrated with {calibration.label}")
        print(f"  {calibration.describe()}")
        print(raw_vs_corrected(row, corrected))
        row["calibration"] = calibration.label
        for key in CORRECTED_KEYS:
            row[f"corrected_{key}"] = corrected[key]
    out_dir.mkdir(parents=True, exist_ok=True)
    plot_noise(capture, out_dir / f"{path.name.split('.')[0]}_noise.png")
    row["overall"] = overall(results)
    for check in results:
        row[f"check_{check.name.replace(' ', '_')}"] = check.result
    return row


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--calibrated",
        action="store_true",
        help="also show values corrected with the stored calibration, beside the raw ones",
    )
    parser.add_argument(
        "--calibration-file",
        type=Path,
        default=DEFAULT_CALIBRATION,
        help="calibration JSON used with --calibrated (default: the V1b 2026-11-30 file)",
    )
    args = parser.parse_args(argv)

    calibration = None
    if args.calibrated:
        try:
            calibration = load_calibration(args.calibration_file)
        except ValueError as error:
            print(f"ERROR: {error}")
            return 1

    rows = []
    for path in args.files:
        try:
            rows.append(analyse(path, args.out_dir, calibration))
        except ValueError as error:
            print(f"SKIP {path.name}: {error}")
        print()
    if not rows:
        return 1
    summary = args.out_dir / "summary.csv"
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with summary.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {summary} and {len(rows)} noise plot(s).")
    return 0 if all(row["overall"] != "FAIL" for row in rows) else 2


if __name__ == "__main__":
    raise SystemExit(main())
