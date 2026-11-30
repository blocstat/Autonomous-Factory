"""Describe a single-rotor fan from ADXL355 captures: speed, line levels, spreads.

Written for floor-fan session 1 (docs/PHASE1_FLOOR_FAN_PLAN.md), with the
definitions fixed there before the data. It measures and reports; it does not
decide PASS / FAIL. Bench test on a household fan, not a machine.

Per capture (Welch, Hann, 32,768 points, first 0.5 s skipped, as in weight_test):

- speed f0: for every candidate f in 8-30 Hz, the geometric mean over the lines
  1x, 2x, 3x and 6x f of the x+y+z spectrum divided by its running median
  (10 Hz wide); the best candidate, refined to the 1x peak within +/-0.3 Hz.
- 1x level: peak within +/-0.3 Hz of f0, per axis.
- blade-pass level: peak within +/-0.5 Hz of 3 f0, per axis (3 blades).
- 120 Hz level: peak between 119 and 121 Hz, per axis (twice the mains frequency).
- broadband: RMS from 10 to 1,000 Hz, per axis, from the spectrum.
- knocks: 800-1500 Hz z kurtosis (above 5 = a bump).

Settings (RotorConfig). The definitions above are the floor-fan defaults
(FLOOR_FAN: 3 blades, 8-30 Hz). Another fan passes its own config:

- ``blades``: the blade count, or None when it is not known. With None, the
  comb is tried for every blade count in ``blade_candidates`` (1x, 2x, B, 2B
  each time), the best (speed, B) pair is kept, and the blade count is
  reported as found, not assumed. This needs a visible 1x (or 2x) line:
  with only the B and 2B lines, (f, B) and (f B / B', B') fit equally well,
  and the speed and blade count found are then not trustworthy. Check the
  1x level against the floor before using a found blade count.
- ``speed_range_hz``: where the speed is searched, e.g. around a nameplate.

EXHAUST_FAN is the wall exhaust fan of docs/PHASE1_EXHAUST_FAN_PLAN.md: blade
count unknown, speed searched over 20-30 Hz (nameplate 1625 rpm = 27.1 Hz).

Warm-up: the long capture is cut into 30 s pieces; f0 and the 1x level are
measured in each. "Settled" is the start of the first piece from which every
later piece's f0 is within 0.5 % of the final value (median f0 of the last
2 minutes).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

import numpy as np
from scipy import ndimage

from af_signal.weight_test import (
    AXES,
    BUMP_KURTOSIS,
    COMB_FLOOR_WIDTH_HZ,
    NPERSEG,
    SETTLE_S,
    rub_level,
    spectrum,
)

# Floor-fan defaults (FLOOR_FAN below); other fans pass a RotorConfig.
BLADES = 3
HARMONICS = (1, 2, BLADES, 2 * BLADES)
SPEED_RANGE_HZ = (8.0, 30.0)
SPEED_STEP_HZ = 0.01
ONE_X_HALF_WIDTH_HZ = 0.3
BLADE_PASS_HALF_WIDTH_HZ = 0.5
MAINS_LINE_HZ = (119.0, 121.0)
BROADBAND_HZ = (10.0, 1000.0)
DEFAULT_BLADE_CANDIDATES = tuple(range(2, 13))
WARMUP_PIECE_S = 30.0
SETTLED_TOLERANCE = 0.005
SETTLED_TAIL_S = 120.0


@dataclass(frozen=True)
class RotorConfig:
    """Fan-specific settings; see the module docstring."""

    blades: int | None = BLADES
    speed_range_hz: tuple[float, float] = SPEED_RANGE_HZ
    blade_candidates: tuple[int, ...] = field(default=DEFAULT_BLADE_CANDIDATES)

    def __post_init__(self) -> None:
        low, high = self.speed_range_hz
        if not 0 < low < high:
            raise ValueError(f"speed range must be 0 < low < high, got {self.speed_range_hz}")
        if self.blades is not None and self.blades < 1:
            raise ValueError(f"blades must be >= 1 or None, got {self.blades}")
        if self.blades is None and (not self.blade_candidates or min(self.blade_candidates) < 1):
            raise ValueError("blade_candidates must be non-empty whole numbers >= 1")

    def blade_options(self) -> tuple[int, ...]:
        return (self.blades,) if self.blades is not None else tuple(self.blade_candidates)


FLOOR_FAN = RotorConfig()
EXHAUST_FAN = RotorConfig(blades=None, speed_range_hz=(20.0, 30.0))


def harmonics(blades: int) -> tuple[int, ...]:
    """The comb lines for a rotor with this blade count: 1x, 2x, B, 2B (no repeats)."""
    return tuple(dict.fromkeys((1, 2, blades, 2 * blades)))


@dataclass
class RotorMeasure:
    name: str
    speed_hz: float
    comb_score: float
    one_x_g: tuple[float, float, float]  # peak ASD per axis, g/sqrt(Hz)
    blade_pass_g: tuple[float, float, float]
    mains_line_g: tuple[float, float, float]
    broadband_g: tuple[float, float, float]  # RMS, g
    kurtosis_z: float
    quality_problems: tuple[str, ...] = ()
    blades: int = BLADES
    blades_found: bool = False  # True when the blade count came from this capture

    @property
    def bumped(self) -> bool:
        return self.kurtosis_z > BUMP_KURTOSIS


def _peak(freqs: np.ndarray, asd: np.ndarray, low: float, high: float) -> tuple[float, ...]:
    sel = (freqs >= low) & (freqs <= high)
    if not sel.any():
        raise ValueError(f"no spectrum bins between {low} and {high} Hz")
    return tuple(float(v) for v in asd[sel].max(axis=0))


def _log_ratio(freqs: np.ndarray, asd: np.ndarray) -> np.ndarray:
    """log(x+y+z spectrum / running median), allowing +/-1 bin."""
    summed = asd.sum(axis=1)
    step = float(freqs[1] - freqs[0])
    width = int(COMB_FLOOR_WIDTH_HZ / step) | 1
    floor = ndimage.median_filter(summed, size=width, mode="nearest")
    log_ratio = np.log(np.maximum(summed, 1e-30) / np.maximum(floor, 1e-30))
    return ndimage.maximum_filter1d(log_ratio, size=3)


def speed_comb(freqs: np.ndarray, asd: np.ndarray, config: RotorConfig = FLOOR_FAN,
               blades: int | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Candidate speeds and their comb score over the 1x, 2x, B and 2B lines.

    ``blades`` defaults to the config's blade count (it must then be known).
    """
    if blades is None:
        if config.blades is None:
            raise ValueError("blade count unknown: pass blades, or use rotor_speed")
        blades = config.blades
    log_ratio = _log_ratio(freqs, asd)
    speeds = np.arange(config.speed_range_hz[0], config.speed_range_hz[1], SPEED_STEP_HZ)
    score = np.exp(np.mean([np.interp(k * speeds, freqs, log_ratio) for k in harmonics(blades)],
                           axis=0))
    return speeds, score


def rotor_speed_and_blades(freqs: np.ndarray, asd: np.ndarray,
                           config: RotorConfig = FLOOR_FAN) -> tuple[float, float, int]:
    """(f0 in Hz, comb score, blade count): best comb over the config's blade options.

    f0 is refined to the 1x peak +/-0.3 Hz. Ties keep the smaller blade count.
    """
    best: tuple[float, float, int] | None = None
    for b in config.blade_options():
        speeds, score = speed_comb(freqs, asd, config, b)
        i = int(np.argmax(score))
        if best is None or score[i] > best[1]:
            best = (float(speeds[i]), float(score[i]), b)
    assert best is not None
    guess, score_best, blades = best
    sel = np.flatnonzero(np.abs(freqs - guess) <= ONE_X_HALF_WIDTH_HZ)
    refined = float(freqs[sel[np.argmax(asd[sel].sum(axis=1))]])
    return refined, score_best, blades


def rotor_speed(freqs: np.ndarray, asd: np.ndarray,
                config: RotorConfig = FLOOR_FAN) -> tuple[float, float]:
    """(f0 in Hz, comb score): best comb candidate, refined to the 1x peak +/-0.3 Hz."""
    f0, score, _ = rotor_speed_and_blades(freqs, asd, config)
    return f0, score


def measure_spectrum(freqs: np.ndarray, asd: np.ndarray,
                     config: RotorConfig = FLOOR_FAN) -> dict:
    f0, score, blades = rotor_speed_and_blades(freqs, asd, config)
    band = (freqs >= BROADBAND_HZ[0]) & (freqs <= BROADBAND_HZ[1])
    step = float(freqs[1] - freqs[0])
    return {
        "speed_hz": f0,
        "comb_score": score,
        "one_x_g": _peak(freqs, asd, f0 - ONE_X_HALF_WIDTH_HZ, f0 + ONE_X_HALF_WIDTH_HZ),
        "blade_pass_g": _peak(
            freqs, asd, blades * f0 - BLADE_PASS_HALF_WIDTH_HZ, blades * f0 + BLADE_PASS_HALF_WIDTH_HZ
        ),
        "blades": blades,
        "blades_found": config.blades is None,
        "mains_line_g": _peak(freqs, asd, *MAINS_LINE_HZ),
        "broadband_g": tuple(float(v) for v in np.sqrt((asd[band] ** 2).sum(axis=0) * step)),
    }


def measure_capture(name: str, g: np.ndarray, rate_hz: float,
                    quality: tuple[str, ...] = (),
                    config: RotorConfig = FLOOR_FAN) -> RotorMeasure:
    freqs, asd = spectrum(g, rate_hz)
    _, kurt = rub_level(g, rate_hz)
    return RotorMeasure(name=name, kurtosis_z=kurt, quality_problems=quality,
                        **measure_spectrum(freqs, asd, config))


@dataclass
class WarmupPiece:
    start_s: float
    speed_hz: float
    one_x_g: tuple[float, float, float]


def warmup(g: np.ndarray, rate_hz: float, index: np.ndarray | None = None,
           config: RotorConfig = FLOOR_FAN) -> tuple[list[WarmupPiece], float | None]:
    """Pieces of WARMUP_PIECE_S and the settled time (s), or None if it never settles.

    ``index`` is the file's set number per row. With it, pieces are cut by set
    number (time since the stream started), and a piece holding a gap (missing
    sets) is left out, so a data-path loss never splices two moments together.
    """
    piece = int(round(WARMUP_PIECE_S * rate_hz))
    if index is None:
        index = np.arange(g.shape[0])
    index = np.asarray(index, dtype=np.int64)
    pieces: list[WarmupPiece] = []
    for i in range(int(index[-1] - index[0] + 1) // piece):
        lo, hi = index[0] + i * piece, index[0] + (i + 1) * piece
        rows = np.flatnonzero((index >= lo) & (index < hi))
        if rows.size != piece or np.any(np.diff(index[rows]) != 1):
            continue  # gap in this piece
        chunk = g[rows]
        if chunk.shape[0] - int(round(SETTLE_S * rate_hz)) < NPERSEG:
            break
        freqs, asd = spectrum(chunk, rate_hz)
        m = measure_spectrum(freqs, asd, config)
        pieces.append(WarmupPiece(i * WARMUP_PIECE_S, m["speed_hz"], m["one_x_g"]))
    tail = max(1, int(round(SETTLED_TAIL_S / WARMUP_PIECE_S)))
    if len(pieces) <= tail:
        return pieces, None
    final = float(np.median([p.speed_hz for p in pieces[-tail:]]))
    within = [abs(p.speed_hz - final) <= SETTLED_TOLERANCE * final for p in pieces]
    settled = None
    for i in range(len(pieces)):
        if all(within[i:]):
            settled = pieces[i].start_s
            break
    return pieces, settled


def spread(values: Sequence[float]) -> float:
    """max / min (1.0 = no spread); NaN for fewer than two values."""
    vals = [v for v in values if np.isfinite(v) and v > 0]
    if len(vals) < 2:
        return float("nan")
    return max(vals) / min(vals)


def speed_range_pct(speeds: Sequence[float]) -> float:
    if len(speeds) < 2:
        return float("nan")
    return 100.0 * (max(speeds) - min(speeds)) / float(np.median(speeds))


MEASURE_NAMES = ("one_x_g", "blade_pass_g", "mains_line_g", "broadband_g")


def block_spreads(measures: Sequence[RotorMeasure]) -> dict:
    """Spreads in one block, leaving out bumped and bad-data captures."""
    use = [m for m in measures if not m.bumped and not m.quality_problems]
    out: dict = {"n": len(use), "speed_range_pct": speed_range_pct([m.speed_hz for m in use])}
    for key in MEASURE_NAMES:
        for i, axis in enumerate(AXES):
            out[f"{key}_{axis}"] = spread([getattr(m, key)[i] for m in use])
    return out
