"""Six-position static flip test for the ADXL355 (V1b sensor sanity).

The board is held still in six orientations so each axis points straight up,
then straight down. Gravity is the 1 g reference. An axis pointing up reads
about +1 g (the sign already seen on this board). ``flip-xdown`` means the
+X axis points down.

For each axis, with U the mean of that axis in its "up" capture and D the
mean in its "down" capture (both in g, after ``SETTLE_S``):

    gain   = (U - D) / 2          1.000 is the nominal 256,000 LSB/g
    offset = (U + D) / 2          reported in mg
    corrected = (mean - offset) / gain

Values in g divide raw counts by the data-sheet typical 256,000 LSB/g and
are uncalibrated. Real captures have ``data_origin: adxl355``.

This module does not print and does not write files. It loads captures only
through ``load_capture_csv``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping

import numpy as np

from af_signal.adxl355_noise import AXES, SETTLE_S, checks, summarize
from af_signal.adxl355_stream import LSB_PER_G, LoadedCapture, load_capture_csv

# PROVISIONAL pass/fail limits. Not pre-registered. The command line can
# override every one of them. Offsets are reported and are not judged.
# Steadiness is reported only: above STEADINESS_CHECK_MG is "CHECK", not a fail.
VERTICAL_ABS_MIN_G = 0.98
VERTICAL_ABS_MAX_G = 1.02
GAIN_MIN = 0.98
GAIN_MAX = 1.02
CROSS_AXIS_MAX_G = 0.05
RAW_G_MIN = 0.98
RAW_G_MAX = 1.02
STEADINESS_CHECK_MG = 5.0

OUTPUT_LABEL = "data_origin: adxl355, uncalibrated input"
LIMITS_NOTE = "provisional, not pre-registered"

DATA_PATH_CHECKS = (
    "missing sets",
    "CRC errors",
    "FIFO overruns",
    "dropped FIFO words",
    "SPI errors",
    "sensor values",
)

POSITIONS = tuple(f"flip-{axis}{sense}" for axis in AXES for sense in ("up", "down"))

SUMMARY_FIELDS = (
    "record",
    "data_origin",
    "calibration",
    "limits",
    "overall",
    "position",
    "file",
    "vertical_axis",
    "vertical_g",
    "vertical_result",
    "cross_a",
    "cross_a_g",
    "cross_b",
    "cross_b_g",
    "cross_result",
    "x_mean_g",
    "y_mean_g",
    "z_mean_g",
    "raw_g",
    "raw_g_result",
    "corrected_g",
    "steadiness_x_mg",
    "steadiness_y_mg",
    "steadiness_z_mg",
    "steadiness_mg",
    "steadiness_flag",
    "data_path",
    "data_path_detail",
    "result",
    "axis",
    "up_g",
    "down_g",
    "gain",
    "offset_mg",
    "lsb_per_g",
    "gain_result",
)


@dataclass(frozen=True)
class Limits:
    """Inclusive pass windows. Steadiness above the threshold is CHECK only."""

    vertical_abs_min_g: float = VERTICAL_ABS_MIN_G
    vertical_abs_max_g: float = VERTICAL_ABS_MAX_G
    gain_min: float = GAIN_MIN
    gain_max: float = GAIN_MAX
    cross_axis_max_g: float = CROSS_AXIS_MAX_G
    raw_g_min: float = RAW_G_MIN
    raw_g_max: float = RAW_G_MAX
    steadiness_check_mg: float = STEADINESS_CHECK_MG


@dataclass(frozen=True)
class CaptureRow:
    """One position after settling, plus the checks that apply to that file."""

    position: str
    file: str
    data_origin: str
    means_g: tuple[float, float, float]
    vertical_axis: str
    vertical_g: float
    cross: tuple[tuple[str, float], tuple[str, float]]
    raw_g: float
    corrected_g: float
    steadiness_mg: tuple[float, float, float]
    steadiness_flag: str
    data_path: str
    data_path_detail: str
    vertical_result: str
    cross_result: str
    raw_g_result: str

    @property
    def result(self) -> str:
        """PASS unless a judged check on this capture failed.

        Steadiness is not judged. ``corrected_g`` is a consistency check, not a rule.
        """
        judged = (self.vertical_result, self.cross_result, self.raw_g_result, self.data_path)
        return "FAIL" if "FAIL" in judged else "PASS"


@dataclass(frozen=True)
class AxisRow:
    """Gain and offset of one axis from its up and down captures."""

    axis: str
    up_g: float
    down_g: float
    gain: float
    offset_g: float
    lsb_per_g: float
    result: str

    @property
    def offset_mg(self) -> float:
        return self.offset_g * 1e3


@dataclass(frozen=True)
class FlipReport:
    """Six capture rows, three axis rows, and the labels that apply to the run."""

    captures: tuple[CaptureRow, ...]
    axes: tuple[AxisRow, ...]
    limits: Limits
    data_origin: str
    synthetic: bool

    @property
    def overall(self) -> str:
        """PASS or FAIL. A steadiness CHECK does not fail the run."""
        if any(row.result == "FAIL" for row in self.captures):
            return "FAIL"
        if any(row.result == "FAIL" for row in self.axes):
            return "FAIL"
        return "PASS"


def parse_position(condition: str) -> tuple[str, int]:
    """Return ``(axis, sign)`` for a flip condition.

    Sign is +1 when that axis points up and -1 when it points down.
    """
    if condition not in POSITIONS:
        raise ValueError(f"{condition!r} is not a flip position")
    axis = condition[5]
    sign = 1 if condition.endswith("up") else -1
    return axis, sign


def settled_samples(capture: LoadedCapture) -> np.ndarray:
    """Samples in g after ``SETTLE_S``, shape ``(N, 3)``."""
    start = int(round(SETTLE_S * capture.odr_hz))
    samples = capture.g[start:]
    if samples.shape[0] < 2:
        raise ValueError(
            f"{capture.source_file}: too short after settling ({samples.shape[0]} samples)"
        )
    return samples


def settled_means_g(capture: LoadedCapture) -> np.ndarray:
    """Mean of each axis in g after ``SETTLE_S``."""
    return settled_samples(capture).mean(axis=0)


def block_steadiness_mg(capture: LoadedCapture) -> np.ndarray:
    """Range of whole 1-second block means on each axis, in mg.

    Fewer than two complete blocks (a short capture) returns zeros: there is
    no range to report. The block length is ``round(odr_hz)`` samples.
    """
    samples = settled_samples(capture)
    block = int(round(capture.odr_hz))
    if block < 1:
        raise ValueError(f"{capture.source_file}: output data rate is {capture.odr_hz}")
    n_blocks = samples.shape[0] // block
    if n_blocks < 2:
        return np.zeros(3, dtype=np.float64)
    trimmed = samples[: n_blocks * block]
    means = trimmed.reshape(n_blocks, block, 3).mean(axis=1)
    return (means.max(axis=0) - means.min(axis=0)) * 1e3


def data_path_result(capture: LoadedCapture) -> tuple[str, str]:
    """PASS only when the five data-path counters from ``checks()`` are all zero
    and no axis is stuck or at full scale (``sensor values``).

    Reuses ``summarize()`` and ``checks()``. A capture too short to summarize
    raises ``ValueError`` (bad input, not a sensor fail).
    """
    row = summarize(capture)
    by_name = {item.name: item for item in checks(capture, row)}
    missing = [name for name in DATA_PATH_CHECKS if name not in by_name]
    if missing:
        raise ValueError(
            f"{capture.source_file}: data-path checks missing from checks(): {', '.join(missing)}"
        )
    selected = [by_name[name] for name in DATA_PATH_CHECKS]
    if all(item.result == "PASS" for item in selected):
        return "PASS", "all zero"
    failed = [item for item in selected if item.result != "PASS"]
    detail = "; ".join(f"{item.name} {item.detail}" for item in failed)
    return "FAIL", detail


def _label_matches(means: np.ndarray, position: str) -> bool:
    axis, sign = parse_position(position)
    index = AXES.index(axis)
    if float(means[index]) * sign <= 0.0:
        return False
    others = [abs(float(means[j])) for j in range(3) if j != index]
    return abs(float(means[index])) > max(others)


def _label_error(capture: LoadedCapture, position: str, means: np.ndarray) -> str:
    return (
        f"{capture.source_file}: position label looks wrong "
        f"(header condition {position}, means "
        f"x={means[0]:+.4f} y={means[1]:+.4f} z={means[2]:+.4f} g)"
    )


def load_positions(paths: Iterable[Path]) -> dict[str, LoadedCapture]:
    """Load exactly one capture per flip position.

    Position comes from the header ``condition``. A missing position, a
    duplicated position, or a file whose largest axis does not match that
    label raises ``ValueError``. Files are never swapped to make the set fit.
    ``load_capture_csv`` already rejects a file that is not ``data_origin: adxl355``.
    """
    groups: dict[str, list[LoadedCapture]] = {position: [] for position in POSITIONS}
    problems: list[str] = []
    for path in paths:
        capture = load_capture_csv(path)
        condition = capture.header.get("condition", "")
        if condition not in groups:
            problems.append(
                f"{capture.source_file}: condition {condition!r} is not a flip position"
            )
            continue
        groups[condition].append(capture)
    missing = [position for position in POSITIONS if len(groups[position]) == 0]
    duplicated = [position for position in POSITIONS if len(groups[position]) > 1]
    if missing:
        problems.append("missing position " + ", ".join(missing))
    if duplicated:
        described = []
        for position in duplicated:
            names = ", ".join(capture.source_file for capture in groups[position])
            described.append(f"{position} ({names})")
        problems.append("duplicated position " + "; ".join(described))
    if problems:
        raise ValueError("\n".join(problems))

    loaded = {position: groups[position][0] for position in POSITIONS}
    mismatched = []
    for position, capture in loaded.items():
        means = settled_means_g(capture)
        if not _label_matches(means, position):
            mismatched.append(_label_error(capture, position, means))
    if mismatched:
        raise ValueError("\n".join(mismatched))
    return loaded


def _pass_fail(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def analyse(
    captures: Mapping[str, LoadedCapture], limits: Limits | None = None
) -> FlipReport:
    """Gains, offsets, and per-capture checks for one complete flip set.

    ``captures`` is keyed by position. The position label is checked again
    here and is never corrected.
    """
    chosen = limits or Limits()
    missing = [position for position in POSITIONS if position not in captures]
    unknown = [position for position in captures if position not in POSITIONS]
    if missing or unknown or len(captures) != len(POSITIONS):
        parts = []
        if missing:
            parts.append("missing position " + ", ".join(missing))
        if unknown:
            parts.append("unknown position " + ", ".join(unknown))
        raise ValueError("; ".join(parts) or "expected exactly six flip positions")

    means = {position: settled_means_g(captures[position]) for position in POSITIONS}
    mismatched = [
        _label_error(captures[position], position, means[position])
        for position in POSITIONS
        if not _label_matches(means[position], position)
    ]
    if mismatched:
        raise ValueError("\n".join(mismatched))

    axis_rows: list[AxisRow] = []
    for index, axis in enumerate(AXES):
        up = float(means[f"flip-{axis}up"][index])
        down = float(means[f"flip-{axis}down"][index])
        gain = (up - down) / 2.0
        offset = (up + down) / 2.0
        axis_rows.append(
            AxisRow(
                axis=axis,
                up_g=up,
                down_g=down,
                gain=gain,
                offset_g=offset,
                lsb_per_g=LSB_PER_G * gain,
                result=_pass_fail(chosen.gain_min <= gain <= chosen.gain_max),
            )
        )
    gains = np.array([row.gain for row in axis_rows], dtype=np.float64)
    offsets = np.array([row.offset_g for row in axis_rows], dtype=np.float64)

    capture_rows: list[CaptureRow] = []
    for position in POSITIONS:
        capture = captures[position]
        axis, _sign = parse_position(position)
        vertical_index = AXES.index(axis)
        mean = means[position]
        other = [index for index in range(3) if index != vertical_index]
        cross = (
            (AXES[other[0]], float(mean[other[0]])),
            (AXES[other[1]], float(mean[other[1]])),
        )
        with np.errstate(divide="ignore", invalid="ignore"):
            corrected = (mean - offsets) / gains
        raw_g = float(np.linalg.norm(mean))
        corrected_g = float(np.linalg.norm(corrected))
        span = block_steadiness_mg(capture)
        steadiness = (float(span[0]), float(span[1]), float(span[2]))
        data_path, detail = data_path_result(capture)
        vertical_g = float(mean[vertical_index])
        cross_abs = max(abs(value) for _name, value in cross)
        capture_rows.append(
            CaptureRow(
                position=position,
                file=capture.source_file,
                data_origin=capture.data_origin,
                means_g=(float(mean[0]), float(mean[1]), float(mean[2])),
                vertical_axis=axis,
                vertical_g=vertical_g,
                cross=cross,
                raw_g=raw_g,
                corrected_g=corrected_g,
                steadiness_mg=steadiness,
                steadiness_flag=(
                    "CHECK" if max(steadiness) > chosen.steadiness_check_mg else ""
                ),
                data_path=data_path,
                data_path_detail=detail,
                vertical_result=_pass_fail(
                    chosen.vertical_abs_min_g <= abs(vertical_g) <= chosen.vertical_abs_max_g
                ),
                cross_result=_pass_fail(cross_abs <= chosen.cross_axis_max_g),
                raw_g_result=_pass_fail(chosen.raw_g_min <= raw_g <= chosen.raw_g_max),
            )
        )

    origins = {row.data_origin for row in capture_rows}
    if len(origins) != 1:
        raise ValueError(f"mixed data_origin: {', '.join(sorted(origins))}")
    synthetic = any(
        "SYNTHETIC" in captures[position].header.get("note", "") for position in POSITIONS
    )
    return FlipReport(
        captures=tuple(capture_rows),
        axes=tuple(axis_rows),
        limits=chosen,
        data_origin=capture_rows[0].data_origin,
        synthetic=synthetic,
    )


def _g(value: float) -> str:
    return f"{value:.6f}"


def _mg(value: float) -> str:
    return f"{value:.3f}"


def summary_rows(report: FlipReport) -> list[dict[str, str]]:
    """Nine rows for the summary CSV: six captures, then three axes.

    Every row carries ``data_origin`` and ``calibration`` (``uncalibrated input``).
    Capture rows leave the axis-calibration columns blank. Axis rows leave the
    per-capture columns blank. ``corrected_g`` is reported, not judged.
    """
    rows: list[dict[str, str]] = []
    shared = {
        "data_origin": report.data_origin,
        "calibration": "uncalibrated input",
        "limits": LIMITS_NOTE,
        "overall": report.overall,
    }
    blank = {field: "" for field in SUMMARY_FIELDS}
    for capture in report.captures:
        (cross_a, cross_a_g), (cross_b, cross_b_g) = capture.cross
        row = dict(blank)
        row.update(shared)
        row.update(
            {
                "record": "capture",
                "position": capture.position,
                "file": capture.file,
                "vertical_axis": capture.vertical_axis,
                "vertical_g": _g(capture.vertical_g),
                "vertical_result": capture.vertical_result,
                "cross_a": cross_a,
                "cross_a_g": _g(cross_a_g),
                "cross_b": cross_b,
                "cross_b_g": _g(cross_b_g),
                "cross_result": capture.cross_result,
                "x_mean_g": _g(capture.means_g[0]),
                "y_mean_g": _g(capture.means_g[1]),
                "z_mean_g": _g(capture.means_g[2]),
                "raw_g": _g(capture.raw_g),
                "raw_g_result": capture.raw_g_result,
                "corrected_g": _g(capture.corrected_g),
                "steadiness_x_mg": _mg(capture.steadiness_mg[0]),
                "steadiness_y_mg": _mg(capture.steadiness_mg[1]),
                "steadiness_z_mg": _mg(capture.steadiness_mg[2]),
                "steadiness_mg": _mg(max(capture.steadiness_mg)),
                "steadiness_flag": capture.steadiness_flag,
                "data_path": capture.data_path,
                "data_path_detail": capture.data_path_detail,
                "result": capture.result,
            }
        )
        rows.append(row)
    for axis in report.axes:
        row = dict(blank)
        row.update(shared)
        row.update(
            {
                "record": "axis",
                "axis": axis.axis,
                "up_g": _g(axis.up_g),
                "down_g": _g(axis.down_g),
                "gain": _g(axis.gain),
                "offset_mg": _mg(axis.offset_mg),
                "lsb_per_g": f"{axis.lsb_per_g:.2f}",
                "gain_result": axis.result,
                "result": axis.result,
            }
        )
        rows.append(row)
    return rows


def _aligned(rows: list[list[str]]) -> list[str]:
    widths = [max(len(row[index]) for row in rows) for index in range(len(rows[0]))]
    return ["  ".join(cell.ljust(widths[index]) for index, cell in enumerate(row)) for row in rows]


def format_report(report: FlipReport) -> str:
    """Text tables: one row per capture, then one row per axis, then PASS or FAIL."""
    limits = report.limits
    lines = [f"ADXL355 flip test ({OUTPUT_LABEL})"]
    if report.synthetic:
        lines.append("SYNTHETIC test data, not a measurement")
    lines.append("")

    capture_table = [[
        "position", "file", "vertical_g", "cross axes", "raw_|g|", "corrected_|g|",
        "steadiness_mg", "data_path", "result",
    ]]
    for capture in report.captures:
        cross = "  ".join(f"{name} {value:+.4f}" for name, value in capture.cross)
        steadiness = "  ".join(
            f"{axis} {value:.2f}" for axis, value in zip(AXES, capture.steadiness_mg)
        )
        if capture.steadiness_flag:
            steadiness += " CHECK"
        capture_table.append([
            capture.position,
            capture.file,
            f"{capture.vertical_g:+.4f}",
            cross,
            f"{capture.raw_g:.4f}",
            f"{capture.corrected_g:.4f}",
            steadiness,
            capture.data_path,
            capture.result,
        ])
    lines.extend(_aligned(capture_table))
    for capture in report.captures:
        if capture.data_path == "FAIL":
            lines.append(f"  {capture.file}: data path FAIL: {capture.data_path_detail}")
    lines.append("")

    axis_table = [["axis", "U_g", "D_g", "gain", "offset_mg", "lsb_per_g", "result"]]
    for axis in report.axes:
        axis_table.append([
            axis.axis,
            f"{axis.up_g:+.4f}",
            f"{axis.down_g:+.4f}",
            f"{axis.gain:.4f}",
            f"{axis.offset_mg:+.2f}",
            f"{axis.lsb_per_g:.1f}",
            axis.result,
        ])
    lines.extend(_aligned(axis_table))
    lines.append("")
    lines.append(f"OVERALL: {report.overall}")
    lines.append(
        "Applied limits: "
        f"|vertical| {limits.vertical_abs_min_g:.2f}-{limits.vertical_abs_max_g:.2f} g, "
        f"gain {limits.gain_min:.2f}-{limits.gain_max:.2f}, "
        f"|cross| <= {limits.cross_axis_max_g:.2f} g, "
        f"raw |g| {limits.raw_g_min:.2f}-{limits.raw_g_max:.2f}, "
        f"steadiness CHECK above {limits.steadiness_check_mg:g} mg."
    )
    lines.append("Limits are provisional and not yet pre-registered.")
    return "\n".join(lines)
