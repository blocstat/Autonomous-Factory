"""Baseline measures for a constant-speed machine visited again and again.

Written on 29 November 2026 for exhaust-fan session 1
(docs/PHASE1_EXHAUST_FAN_PLAN.md), after the captures, as a description only.
It measures and reports spreads; it does not decide PASS / FAIL.

Line level: the RMS (g) of one line, from the Welch ASD of
af_signal.weight_test.spectrum, summed over +/-LINE_HALF_WIDTH_HZ of the line:
    rms = sqrt(sum(ASD**2) * bin width)
A pure sine of amplitude A gives about A / sqrt(2). This is easier to read
than a peak ASD, whose value depends on the FFT length.

Lines are named by how they relate to the fan speed f0 and the 120 Hz mains
line (twice 60 Hz), e.g. "3x" = 3 f0, "240+1x" = 240 Hz + f0.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

LINE_HALF_WIDTH_HZ = 0.5
MAINS_HZ = 120.0


@dataclass(frozen=True)
class Line:
    name: str
    k: int  # multiple of f0
    mains: int  # multiple of 120 Hz

    def freq(self, f0: float) -> float:
        return self.mains * MAINS_HZ + self.k * f0


# The lines that stood out in the session 1 spectra (description, not a rule).
EXHAUST_LINES = (
    Line("1x", 1, 0),
    Line("3x", 3, 0),
    Line("6x", 6, 0),
    Line("9x", 9, 0),
    Line("120", 0, 1),
    Line("120+1x", 1, 1),
    Line("240-1x", -1, 2),
    Line("240", 0, 2),
    Line("240+1x", 1, 2),
)


def line_rms(freqs: np.ndarray, asd: np.ndarray, centre_hz: float,
             half_width_hz: float = LINE_HALF_WIDTH_HZ) -> tuple[float, ...]:
    """RMS per axis (g) of the ASD within +/-half_width_hz of centre_hz."""
    sel = np.abs(freqs - centre_hz) <= half_width_hz
    if not sel.any():
        raise ValueError(f"no spectrum bins near {centre_hz} Hz")
    step = float(freqs[1] - freqs[0])
    return tuple(float(v) for v in np.sqrt((asd[sel] ** 2).sum(axis=0) * step))


def max_over_min(values: Sequence[float]) -> float:
    """max / min of the finite positive values (1.0 = no spread); NaN for fewer than 2."""
    vals = [v for v in values if np.isfinite(v) and v > 0]
    if len(vals) < 2:
        return float("nan")
    return max(vals) / min(vals)


def split_blocks(times_s: Sequence[float], conditions: Sequence[str],
                 max_gap_s: float = 300.0) -> list[int]:
    """Block number per capture: a new block when the condition changes or the
    start times are more than max_gap_s apart. Inputs in time order."""
    blocks: list[int] = []
    for i, (t, c) in enumerate(zip(times_s, conditions)):
        if i == 0:
            blocks.append(0)
        elif c != conditions[i - 1] or t - times_s[i - 1] > max_gap_s:
            blocks.append(blocks[-1] + 1)
        else:
            blocks.append(blocks[-1])
    return blocks
