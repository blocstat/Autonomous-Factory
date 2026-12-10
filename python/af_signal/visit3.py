"""Exhaust-fan visit 3: extra checks that help tell causes apart (pre-registered).

Written on 10 December 2026 for docs/PHASE1_EXHAUST_FAN_VISIT3_PLAN.md, before
any visit-3 capture. The verdict itself still comes, unchanged, from
af_signal.visit_compare (the visit-2 rule). This module adds three things that
are reported against fixed limits, written down before the data:

1. Where the strongest line sits. Is visit 3's 240+1x z level at visit 1's
   level, at visit 2's, or neither? "At" means within the rule's band
   (BANDS["240+1x"], 0.80-1.25x). The two zones do not overlap, because visit 2
   read 0.35x visit 1.
2. Floor shape. z noise floor 330-410 Hz over 250-280 Hz (median ASD in each
   band, so lines barely count). Found AFTER visit 2, by looking: visit 1's
   captures read 0.20-0.33, visit 2's 0.82-0.95, with no overlap. Fixed zones:
   <= SHAPE_V1_MAX is "visit-1 shape", >= SHAPE_V2_MIN is "visit-2 shape".
   Because it was found after the fact, visit 3 is its first fair test.
3. Probe test. In one seating, steady captures with the PT100 probe taped to
   the plate, then "probe-off" captures after the probe and its tape come off.
   ratio = median 240+1x z (probe off) / median (probe on).
   - VOID if fewer than PROBE_MIN_CAPTURES clean captures on either side, or if
     any probe-off capture's mean g moved more than PROBE_MOVE_LIMIT_G from the
     probe-on median on any axis (the magnet was disturbed).
   - PROBE EFFECT if ratio >= PROBE_EFFECT or <= 1 / PROBE_EFFECT.
   - NO PROBE EFFECT if 1 / PROBE_NONE <= ratio <= PROBE_NONE.
   - UNCLEAR otherwise.
   Same-seating spread on visit 1 was 1.01-1.03x for this line, so 1.10x is
   already generous and 1.25x is far outside it.

None of this is fault detection. It does not diagnose the fan.
"""

from __future__ import annotations

from typing import Sequence

import numpy as np

from af_signal.visit_compare import BANDS

FLOOR_LOW_HZ = (250.0, 280.0)
FLOOR_HIGH_HZ = (330.0, 410.0)
SHAPE_V1_MAX = 0.35
SHAPE_V2_MIN = 0.70

PROBE_EFFECT = 1.25
PROBE_NONE = 1.10
PROBE_MOVE_LIMIT_G = 0.01
PROBE_MIN_CAPTURES = 2

V1_SHAPE = "visit-1 shape"
V2_SHAPE = "visit-2 shape"
BETWEEN = "in between"

AT_V1 = "at visit-1 level"
AT_V2 = "at visit-2 level"
NEITHER = "at neither"

PROBE_YES = "PROBE EFFECT"
PROBE_NO = "NO PROBE EFFECT"
PROBE_UNCLEAR = "UNCLEAR"
PROBE_VOID = "VOID"


def floor_shape(freqs: np.ndarray, asd: np.ndarray, axis: int = 2) -> float:
    """Median ASD over FLOOR_HIGH_HZ divided by median ASD over FLOOR_LOW_HZ, one axis."""
    freqs = np.asarray(freqs, dtype=np.float64)
    col = np.asarray(asd, dtype=np.float64)
    col = col[:, axis] if col.ndim == 2 else col
    lo = col[(freqs >= FLOOR_LOW_HZ[0]) & (freqs < FLOOR_LOW_HZ[1])]
    hi = col[(freqs >= FLOOR_HIGH_HZ[0]) & (freqs < FLOOR_HIGH_HZ[1])]
    if lo.size == 0 or hi.size == 0 or not np.median(lo) > 0:
        return float("nan")
    return float(np.median(hi) / np.median(lo))


def shape_zone(value: float) -> str:
    if not np.isfinite(value):
        return BETWEEN
    if value <= SHAPE_V1_MAX:
        return V1_SHAPE
    if value >= SHAPE_V2_MIN:
        return V2_SHAPE
    return BETWEEN


def where_level(new: float, visit1: float, visit2: float, measure: str = "240+1x") -> str:
    """Which earlier visit's band (the rule's band for ``measure``) the new value falls in."""
    band = BANDS[measure]

    def inside(ref: float) -> bool:
        return ref > 0 and 1.0 / band <= new / ref <= band

    in1, in2 = inside(visit1), inside(visit2)
    if in1 and not in2:
        return AT_V1
    if in2 and not in1:
        return AT_V2
    return NEITHER if not (in1 or in2) else f"{AT_V1} and {AT_V2}"


def probe_test(on_level: Sequence[float], off_level: Sequence[float],
               on_mean_g: Sequence[Sequence[float]], off_mean_g: Sequence[Sequence[float]]
               ) -> tuple[str, float, str]:
    """(result, ratio off/on, reason). Inputs are clean captures only, z 240+1x in g."""
    if len(on_level) < PROBE_MIN_CAPTURES or len(off_level) < PROBE_MIN_CAPTURES:
        return (PROBE_VOID, float("nan"),
                f"{len(on_level)} probe-on and {len(off_level)} probe-off clean captures "
                f"(need {PROBE_MIN_CAPTURES} each)")
    ref_g = np.median(np.asarray(on_mean_g, dtype=np.float64), axis=0)
    moved = float(np.max(np.abs(np.asarray(off_mean_g, dtype=np.float64) - ref_g)))
    ratio = float(np.median(off_level) / np.median(on_level))
    if moved > PROBE_MOVE_LIMIT_G:
        return (PROBE_VOID, ratio,
                f"mean g moved {moved:.4f} g (limit {PROBE_MOVE_LIMIT_G} g): magnet disturbed")
    if ratio >= PROBE_EFFECT or ratio <= 1.0 / PROBE_EFFECT:
        return PROBE_YES, ratio, f"ratio {ratio:.3f}x is beyond {PROBE_EFFECT}x either way"
    if 1.0 / PROBE_NONE <= ratio <= PROBE_NONE:
        return PROBE_NO, ratio, f"ratio {ratio:.3f}x is within {PROBE_NONE}x either way"
    return PROBE_UNCLEAR, ratio, f"ratio {ratio:.3f}x is between {PROBE_NONE}x and {PROBE_EFFECT}x"
