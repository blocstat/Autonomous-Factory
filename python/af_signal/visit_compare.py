"""Compare a later visit to the exhaust fan with visit 1 (pre-registered rule).

Written on 3 December 2026 for exhaust-fan visit 2
(docs/PHASE1_EXHAUST_FAN_VISIT2_PREREG.md), before any visit-2 capture.
The bands below come from the visit-1 captures of 29 November 2026
(docs/PHASE1_EXHAUST_FAN_RESULT_2026-11-29.md) and are fixed from now on.

What it answers: does the fan, seen through this sensor and this magnet mount,
look the same as on visit 1, within what taking the magnet off and putting it
back on explains? It does NOT detect faults and predicts nothing.

Method (fixed):
1. Plate captures are the conditions in PLATE_CONDITIONS. Others ("wall-ref")
   are left out, but they end the seating they interrupt.
2. Seatings: a new seating starts at every "remount" capture, and whenever the
   condition changes ("steady-long" counts as "steady"). On visit 1 that gives
   6 seatings: steady r1-r3 + steady-long, remount r1, r2, r3, r4, and steady
   r4-r9 after the wall reference.
3. A capture is left out if its data path is not clean, if the sensor-value
   check FAILs (stuck or full scale, when available), if no fan speed is found,
   or if its mean g differs from visit 1's by more than MOUNT_LIMIT_G on any
   axis (magnet not back on the outline the same way round).
4. Each seating's value is the median of its kept captures. The visit's value
   is the median of its seating values (each seating counts once, however many
   captures it has).
5. Judged: fan speed, and four z levels (z points through the plate):
   1x, 3x (blade pass), 240+1x (strongest line), broadband 10-1000 Hz.
   ratio = later visit / visit 1.
6. Verdict, in this order:
   - NO VERDICT: fewer than MIN_SEATINGS kept seatings in either visit, or the
     speed is more than OPERATING_POINT_PCT away (another speed setting, or a
     different fan state; levels are not compared).
   - CHANGED BEYOND REMOUNT SPREAD: speed more than SPEED_CHANGE_PCT away, or
     any judged level ratio above its band or below 1 / band.
   - WITHIN REMOUNT SPREAD: otherwise.
Everything else (other lines, x and y, absolute mg) is reported, not judged.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Sequence

import numpy as np

from af_signal.baseline import EXHAUST_LINES, line_rms, max_over_min
from af_signal.rotor import BROADBAND_HZ
from af_signal.six_x import MOUNT_LIMIT_G
from af_signal.weight_test import spectrum

PLATE_CONDITIONS = ("steady", "steady-long", "remount")
BROADBAND = "10-1000 Hz"
AXIS_Z = 2

# Judged z levels and their bands (max ratio either way). Each band is the
# visit-1 max / min over its 6 seatings, rounded up to 0.05, and never below
# 1.25: one evening cannot show what a week adds (temperature, supply voltage,
# building load, dust). Visit-1 seating spreads: 1x 1.04, 3x 1.30,
# 240+1x 1.18, broadband 1.12.
BANDS = {"1x": 1.25, "3x": 1.30, "240+1x": 1.25, BROADBAND: 1.25}
SPEED_CHANGE_PCT = 1.0
OPERATING_POINT_PCT = 5.0
MIN_SEATINGS = 4

WITHIN = "WITHIN REMOUNT SPREAD"
CHANGED = "CHANGED BEYOND REMOUNT SPREAD"
NO_VERDICT = "NO VERDICT"


def levels(g: np.ndarray, rate_hz: float, f0: float) -> dict[str, tuple[float, ...]]:
    """Line RMS (g, per axis) of every exhaust line at speed f0, plus broadband 10-1000 Hz."""
    freqs, asd = spectrum(g, rate_hz)
    out = {line.name: line_rms(freqs, asd, line.freq(f0)) for line in EXHAUST_LINES}
    band = (freqs >= BROADBAND_HZ[0]) & (freqs <= BROADBAND_HZ[1])
    step = float(freqs[1] - freqs[0])
    out[BROADBAND] = tuple(float(v) for v in np.sqrt((asd[band] ** 2).sum(axis=0) * step))
    return out


@dataclass
class CaptureMeasures:
    name: str
    condition: str
    time: datetime
    speed_hz: float
    levels: dict[str, tuple[float, ...]]
    mean_g: tuple[float, float, float]  # raw, uncalibrated
    problems: tuple[str, ...] = ()
    temp_c: float = float("nan")


def assign_seatings(conditions: Sequence[str]) -> list[int | None]:
    """Seating number per capture (None for non-plate captures), inputs in time order."""
    out: list[int | None] = []
    current = -1
    previous: str | None = None
    for raw in conditions:
        c = raw.strip().lower()
        if c not in PLATE_CONDITIONS:
            out.append(None)
            previous = c
            continue
        norm = "steady" if c == "steady-long" else c
        if c == "remount" or norm != previous:
            current += 1
        out.append(current)
        previous = norm
    return out


@dataclass
class VisitSummary:
    seatings: dict[int, list[CaptureMeasures]]  # kept captures per seating
    left_out: list[tuple[str, str]]  # (capture name, reason)
    speed_hz: float
    level_z: dict[str, float]  # visit value per judged measure (g)
    seating_level_z: dict[str, list[float]]
    seating_speed_hz: list[float]
    mean_g: np.ndarray
    temp_c: float

    @property
    def n_seatings(self) -> int:
        return len(self.seatings)


def _median(values: Sequence[float]) -> float:
    vals = [v for v in values if np.isfinite(v)]
    return float(np.median(vals)) if vals else float("nan")


def summarize_visit(captures: Sequence[CaptureMeasures],
                    reference_mean_g: np.ndarray | None = None) -> VisitSummary:
    """Seatings, kept captures and visit values. ``reference_mean_g`` (visit 1's)
    turns on the mount-orientation check; without it the visit is its own reference."""
    caps = sorted(captures, key=lambda c: c.time)
    seat_of = assign_seatings([c.condition for c in caps])
    plate = [(c, s) for c, s in zip(caps, seat_of) if s is not None]
    clean = [c for c, _s in plate if not c.problems and np.isfinite(c.speed_hz)]
    ref = (np.asarray(reference_mean_g, dtype=np.float64) if reference_mean_g is not None
           else (np.median([c.mean_g for c in clean], axis=0) if clean else np.full(3, np.nan)))
    seatings: dict[int, list[CaptureMeasures]] = {}
    left_out: list[tuple[str, str]] = []
    for c, s in plate:
        if c.problems:
            left_out.append((c.name, "bad data: " + ", ".join(c.problems)))
        elif not np.isfinite(c.speed_hz):
            left_out.append((c.name, "no fan speed found"))
        elif np.any(np.abs(np.asarray(c.mean_g) - ref) > MOUNT_LIMIT_G):
            off = np.max(np.abs(np.asarray(c.mean_g) - ref))
            left_out.append((c.name, f"mean g {off:.3f} g from visit 1 (limit {MOUNT_LIMIT_G} g)"))
        else:
            seatings.setdefault(s, []).append(c)
    seating_speed = [_median([c.speed_hz for c in group]) for group in seatings.values()]
    seating_level = {m: [_median([c.levels[m][AXIS_Z] for c in group])
                         for group in seatings.values()] for m in BANDS}
    kept = [c for group in seatings.values() for c in group]
    return VisitSummary(
        seatings=seatings,
        left_out=left_out,
        speed_hz=_median(seating_speed),
        level_z={m: _median(v) for m, v in seating_level.items()},
        seating_level_z=seating_level,
        seating_speed_hz=seating_speed,
        mean_g=(np.median([c.mean_g for c in kept], axis=0) if kept else np.full(3, np.nan)),
        temp_c=_median([c.temp_c for c in kept]),
    )


@dataclass
class Comparison:
    verdict: str
    reasons: list[str]
    speed_change_pct: float
    ratios: dict[str, float]
    reference: VisitSummary
    later: VisitSummary
    outside: list[str] = field(default_factory=list)


def compare(reference: Sequence[CaptureMeasures], later: Sequence[CaptureMeasures]) -> Comparison:
    ref = summarize_visit(reference)
    new = summarize_visit(later, reference_mean_g=ref.mean_g)
    speed_pct = 100.0 * (new.speed_hz / ref.speed_hz - 1.0) if ref.speed_hz > 0 else float("nan")
    ratios = {m: (new.level_z[m] / ref.level_z[m] if ref.level_z[m] > 0 else float("nan"))
              for m in BANDS}
    reasons: list[str] = []
    for label, summary in (("visit 1", ref), ("later visit", new)):
        if summary.n_seatings < MIN_SEATINGS:
            reasons.append(f"{label}: {summary.n_seatings} kept seatings (need {MIN_SEATINGS})")
    if not reasons and not (np.isfinite(speed_pct) and abs(speed_pct) <= OPERATING_POINT_PCT):
        reasons.append(f"speed {speed_pct:+.2f} % from visit 1 (beyond +/-{OPERATING_POINT_PCT} %: "
                       "another operating point; levels not compared)")
    if reasons:
        return Comparison(NO_VERDICT, reasons, speed_pct, ratios, ref, new)
    outside: list[str] = []
    if abs(speed_pct) > SPEED_CHANGE_PCT:
        outside.append(f"speed {speed_pct:+.2f} % (limit +/-{SPEED_CHANGE_PCT} %)")
    for m, band in BANDS.items():
        r = ratios[m]
        if not np.isfinite(r) or r > band or r < 1.0 / band:
            outside.append(f"{m} z {r:.3f}x (band {1 / band:.3f}-{band:.2f}x)")
    if outside:
        return Comparison(CHANGED, outside, speed_pct, ratios, ref, new, outside)
    return Comparison(WITHIN, ["speed and all four z levels within their bands"],
                      speed_pct, ratios, ref, new)


def seating_spread(summary: VisitSummary, measure: str) -> float:
    """max / min of the seating values of one judged z measure (reported, not judged)."""
    return max_over_min(summary.seating_level_z[measure])
