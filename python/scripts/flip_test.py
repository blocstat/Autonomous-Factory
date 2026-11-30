"""Analyse a six-position ADXL355 static flip test.

One capture per position, taken with python/scripts/capture_adxl355.py.
Condition labels: flip-xup, flip-xdown, flip-yup, flip-ydown, flip-zup,
flip-zdown. An axis pointing up reads about +1 g. flip-xdown means +X points
down.

Usage, from the repository root:

    python python/scripts/flip_test.py data/measured/adxl355/raw/*_adxl355_flip-*.csv

Prints one row per capture and one row per axis, and writes
data/measured/adxl355/out/flip_test_summary.csv (git ignores that directory).
Real files are labelled "data_origin: adxl355, uncalibrated input".

Exit 0 when every judged check passes, 2 when any judged check fails, 1 when
the inputs are not exactly one capture per position or a file cannot be read.
The limits are provisional and not yet pre-registered. Offsets are reported,
not judged. A steadiness CHECK does not fail the run.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from af_signal.flip_test import (  # noqa: E402
    CROSS_AXIS_MAX_G,
    GAIN_MAX,
    GAIN_MIN,
    RAW_G_MAX,
    RAW_G_MIN,
    STEADINESS_CHECK_MG,
    SUMMARY_FIELDS,
    VERTICAL_ABS_MAX_G,
    VERTICAL_ABS_MIN_G,
    Limits,
    analyse,
    format_report,
    load_positions,
    summary_rows,
)

DEFAULT_OUT = ROOT.parent / "data" / "measured" / "adxl355" / "out"
SUMMARY_NAME = "flip_test_summary.csv"


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.exit(1, f"ERROR: {message}\n")


def write_summary(path: Path, rows: list[dict[str, str]]) -> None:
    """Write the nine-row summary. ``path``'s parent is created if needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=SUMMARY_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    parser = _Parser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--vertical-min", type=float, default=VERTICAL_ABS_MIN_G)
    parser.add_argument("--vertical-max", type=float, default=VERTICAL_ABS_MAX_G)
    parser.add_argument("--gain-min", type=float, default=GAIN_MIN)
    parser.add_argument("--gain-max", type=float, default=GAIN_MAX)
    parser.add_argument("--cross-max", type=float, default=CROSS_AXIS_MAX_G)
    parser.add_argument("--raw-g-min", type=float, default=RAW_G_MIN)
    parser.add_argument("--raw-g-max", type=float, default=RAW_G_MAX)
    parser.add_argument(
        "--steadiness-mg",
        type=float,
        default=STEADINESS_CHECK_MG,
        help="CHECK, not a fail, when a 1 s block-mean range exceeds this",
    )
    args = parser.parse_args(argv)
    limits = Limits(
        vertical_abs_min_g=args.vertical_min,
        vertical_abs_max_g=args.vertical_max,
        gain_min=args.gain_min,
        gain_max=args.gain_max,
        cross_axis_max_g=args.cross_max,
        raw_g_min=args.raw_g_min,
        raw_g_max=args.raw_g_max,
        steadiness_check_mg=args.steadiness_mg,
    )
    if (
        limits.vertical_abs_min_g > limits.vertical_abs_max_g
        or limits.gain_min > limits.gain_max
        or limits.raw_g_min > limits.raw_g_max
    ):
        print("ERROR: a minimum limit is above its maximum")
        return 1
    try:
        report = analyse(load_positions(args.files), limits)
    except ValueError as error:
        print(f"ERROR: {error}")
        return 1
    print(format_report(report))
    print()
    summary = args.out_dir / SUMMARY_NAME
    write_summary(summary, summary_rows(report))
    print(f"Wrote {summary}")
    return 0 if report.overall == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
