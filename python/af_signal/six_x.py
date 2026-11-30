"""Floor-fan 6x test: does carton on the intake raise the 6x line, beyond speed?

Written on 29 November 2026 for docs/PHASE1_FLOOR_FAN_SIXX_PREREG.md, before
its data. The lead comes from after the data of session 2 and the 28 Nov speed
test, so only new captures can confirm it.

The fan has 3 blades: 3x is blade pass and 6x is its second harmonic. A blocked
sector of the intake loads each blade once per turn, which can add energy at
blade-pass multiples.

Measure (fixed):
- f0 is the fine speed of the capture (af_signal.fine_speed).
- The 6x level is the RMS of the x-axis Welch spectrum (af_signal.weight_test.
  spectrum: Hann, 32,768 points, first 0.5 s skipped) over 6 f0 +/- 1.0 Hz.
  The band is wide enough to hold the line while the speed wanders by ~0.1 Hz.
- x is fixed because the 6x line is largest on x on this mount (sessions 1, 2
  and 28 Nov). y, z and the 3x level are reported, not used.

Rule: see six_x_verdict.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from af_signal.fine_speed import fine_speed
from af_signal.weight_test import spectrum

ORDER_6X = 6
BAND_HALF_WIDTH_HZ = 1.0
RULE_AXIS = 0  # x
MAINS_HZ = 120.0
MAINS_CLEARANCE_HZ = 3.0


@dataclass
class SixX:
    speed_hz: float
    level_g: tuple[float, float, float]  # 6x band RMS per axis, g
    three_x_g: tuple[float, float, float]  # 3x band RMS per axis, g (reported only)

    @property
    def rule_level_g(self) -> float:
        return self.level_g[RULE_AXIS]


def band_rms(freqs: np.ndarray, asd: np.ndarray, centre: float, half: float) -> tuple[float, ...]:
    sel = np.abs(freqs - centre) <= half
    step = float(freqs[1] - freqs[0])
    return tuple(float(v) for v in np.sqrt((asd[sel] ** 2).sum(axis=0) * step))


def six_x(g: np.ndarray, rate_hz: float) -> SixX:
    f0 = fine_speed(g, rate_hz).speed_hz
    nan3 = (float("nan"),) * 3
    if not np.isfinite(f0) or abs(ORDER_6X * f0 - MAINS_HZ) < MAINS_CLEARANCE_HZ:
        return SixX(f0, nan3, nan3)
    freqs, asd = spectrum(g, rate_hz)
    return SixX(f0, band_rms(freqs, asd, ORDER_6X * f0, BAND_HALF_WIDTH_HZ),
                band_rms(freqs, asd, 3 * f0, BAND_HALF_WIDTH_HZ))


WARMUP_PIECE_S = 30.0
WARMUP_SKIP_S = 60.0  # the first minute is start-up, not a steady speed


def warmup_reference(g: np.ndarray, rate_hz: float,
                     index: np.ndarray | None = None) -> list[tuple[float, float]]:
    """(fine speed Hz, 6x x level g) for each 30 s piece of the cold-start capture.

    Pieces start at WARMUP_SKIP_S. A piece holding a gap in the set numbers is
    left out. As the motor warms, the speed sweeps down through the carton's
    speed range with no carton on, so these pieces say what 6x does with speed
    alone.
    """
    piece = int(round(WARMUP_PIECE_S * rate_hz))
    index = np.arange(g.shape[0]) if index is None else np.asarray(index, dtype=np.int64)
    out = []
    first = int(round(WARMUP_SKIP_S * rate_hz))
    for start in range(first, g.shape[0] - piece + 1, piece):
        if np.any(np.diff(index[start:start + piece]) != 1):
            continue
        r = six_x(g[start:start + piece], rate_hz)
        out.append((r.speed_hz, r.rule_level_g))
    return out


# ---------------------------------------------------------------------------
# The rule (docs/PHASE1_FLOOR_FAN_SIXX_PREREG.md), fixed before its data.
#
# Blocks in time order: N0 C1 N1 F1 N2 C2 N3 F2 N4
#   N = no carton, C = carton (as on 28 Nov), F = frame: the same outline with
#   the middle cut out, taped the same way, so it touches the guard like the
#   carton but blocks almost no air.
# Block value: median 6x level of its clean captures (at least 2).
# Each C and F block is divided by the mean of the two N blocks around it:
#     ratio = X / ((N_before + N_after) / 2)
# Controls: N1, N2, N3 each divided by the mean of their two N neighbours.
# Speed check: the carton also speeds the fan up by ~1 %, which moves 6x by
# ~1.4 Hz, and 6x rises steeply with speed on this fan (seen in the warm-ups).
# The no-carton reference is every clean no-carton capture plus every 30 s
# warm-up piece. Each clean carton capture is compared with the reference
# points whose fine speed is within +/-0.3 % of its own; its matched ratio is
# its level over their median level.

PASS_RATIO = 1.6  # 28 Nov / session 2 no-carton blocks moved by up to 1.41x
AGREE_RATIO = 1.25  # every carton round must at least reach this
SPEED_MATCH = 0.003  # +/-0.3 %
MIN_MATCHED = 4  # of the 6 carton captures, with at least one speed-matched reference point
MATCHED_PASS = 1.35
FRAME_QUIET_RATIO = 1.25
MIN_CAPTURES = 2
ORDER = ("no-carton", "carton", "no-carton", "frame", "no-carton",
         "carton", "no-carton", "frame", "no-carton")


@dataclass
class SixXVerdict:
    verdict: str
    block_level_g: list[float]
    carton_ratio: list[float]
    frame_ratio: list[float]
    control_ratio: list[float]
    matched_ratio: list[float]  # one per carton capture that has a speed match
    reasons: list[str]


def _median(values: list[float]) -> float:
    vals = [v for v in values if np.isfinite(v)]
    return float(np.median(vals)) if len(vals) >= MIN_CAPTURES else float("nan")


def _gmean(values: list[float]) -> float:
    return float(np.exp(np.mean(np.log(values))))


def _clean(caps: list[tuple[float, float]]) -> list[tuple[float, float]]:
    return [(s, v) for s, v in caps if np.isfinite(s) and np.isfinite(v)]


def matched_ratios(carton: list[tuple[float, float]],
                   no_carton: list[tuple[float, float]]) -> list[float]:
    """Each carton capture's level over the median reference level within +/-0.3 % of its speed."""
    out = []
    for s, v in _clean(carton):
        near = [nv for ns, nv in _clean(no_carton) if abs(ns - s) <= SPEED_MATCH * s]
        if near:
            out.append(v / float(np.median(near)))
    return out


def six_x_verdict(blocks: list[list[tuple[float, float]]],
                  warmup: list[tuple[float, float]] = ()) -> SixXVerdict:
    """``blocks``: 9 lists, in ORDER, of (fine speed Hz, 6x level g) per capture.
    ``warmup``: warmup_reference() of the session's cold start.

    Captures left out for bad data or a bump are not passed in. A capture with a
    NaN speed or level does not count.
    """
    if len(blocks) != len(ORDER):
        raise ValueError(f"need {len(ORDER)} blocks in the order {ORDER}")
    blocks = [_clean(b) for b in blocks]
    level = [_median([v for _, v in b]) for b in blocks]
    reasons: list[str] = []
    out = SixXVerdict("INCONCLUSIVE", level, [], [], [], [], reasons)
    if not all(np.isfinite(level)):
        reasons.append(f"a block has fewer than {MIN_CAPTURES} clean captures with a 6x level")
        return out

    def around(i: int) -> float:
        return (level[i - 1] + level[i + 1]) / 2

    carton_idx = [i for i, c in enumerate(ORDER) if c == "carton"]
    frame_idx = [i for i, c in enumerate(ORDER) if c == "frame"]
    out.carton_ratio = [level[i] / around(i) for i in carton_idx]
    out.frame_ratio = [level[i] / around(i) for i in frame_idx]
    out.control_ratio = [level[i] / ((level[i - 2] + level[i + 2]) / 2) for i in (2, 4, 6)]
    no_caps = [cap for i, c in enumerate(ORDER) if c == "no-carton" for cap in blocks[i]]
    out.matched_ratio = matched_ratios([cap for i in carton_idx for cap in blocks[i]],
                                       no_caps + list(warmup))

    if any(not (1 / PASS_RATIO < x < PASS_RATIO) for x in out.control_ratio):
        reasons.append(f"a no-carton block moved by {PASS_RATIO}x or more against its neighbours")
        return out
    carton_mean = _gmean(out.carton_ratio)
    if carton_mean < PASS_RATIO:
        reasons.append(f"the carton rounds average {carton_mean:.2f}x, below {PASS_RATIO}x")
        out.verdict = "NOT DETECTED"
        return out
    if any(r < AGREE_RATIO for r in out.carton_ratio):
        reasons.append(f"a carton round is below {AGREE_RATIO}x: the rounds disagree")
        return out
    if len(out.matched_ratio) < MIN_MATCHED:
        reasons.append(f"only {len(out.matched_ratio)} carton captures have a no-carton capture "
                       f"within {SPEED_MATCH * 100:.1f} % of their speed (need {MIN_MATCHED})")
        out.verdict = "SPEED NOT RULED OUT"
        return out
    matched = float(np.median(out.matched_ratio))
    if matched < MATCHED_PASS:
        reasons.append(f"at matched speed the carton captures are {matched:.2f}x, "
                       f"below {MATCHED_PASS}x")
        out.verdict = "SPEED NOT RULED OUT"
        return out
    frame_mean = _gmean(out.frame_ratio)
    if frame_mean < FRAME_QUIET_RATIO:
        out.verdict = "DETECTED, FROM THE BLOCKED AIR"
    elif frame_mean >= PASS_RATIO:
        reasons.append(f"the frame alone averages {frame_mean:.2f}x, at or above {PASS_RATIO}x")
        out.verdict = "DETECTED, FROM THE CARTON ON THE GUARD"
    else:
        reasons.append(f"the frame averages {frame_mean:.2f}x, between {FRAME_QUIET_RATIO}x "
                       f"and {PASS_RATIO}x")
        out.verdict = "DETECTED, CAUSE UNCLEAR"
    return out


# ---------------------------------------------------------------------------
# Mount check, added on 29 November 2026 after the first 6x session (the sensor
# was found partly detached), before any rerun data. It does not change the
# verdict above; it says whether the session is valid.
#
# The static gravity reading (mean g per axis of each capture) shows a sensor
# that tilts or slides. From the first capture of block 2 to the end check,
# no axis may move by more than MOUNT_LIMIT_G (max minus min of the capture
# means). 0.05 g is about 3 degrees. On 28 Nov the same span moved 0.032 g;
# on 29 Nov, with the sensor partly detached, 0.12 g.

MOUNT_LIMIT_G = 0.05


def mount_drift_g(capture_means: list[np.ndarray]) -> float:
    """Largest max-minus-min, over the three axes, of the captures' mean g."""
    if len(capture_means) < 2:
        return float("nan")
    m = np.asarray(capture_means, dtype=np.float64)
    return float(np.max(m.max(axis=0) - m.min(axis=0)))


def mount_ok(capture_means: list[np.ndarray]) -> bool:
    drift = mount_drift_g(capture_means)
    return bool(np.isfinite(drift) and drift <= MOUNT_LIMIT_G)
