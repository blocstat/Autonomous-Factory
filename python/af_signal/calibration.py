"""Software calibration of the ADXL355: correct readings during analysis, never on the board.

Raw captures stay exactly as recorded (counts). The correction is applied
only when an analysis asks for it, so the calibration can change later
without redoing any capture:

    corrected_g = (raw_counts / 256,000 - offset) / gain      (per axis)

Gains and offsets come from a six-position flip test (``af_signal.flip_test``)
and are stored as JSON under ``calibration/`` at the repository root. The
2026-11-30 values were locked after the repeat flip test of 2026-12-03
(docs/PHASE1_V1B_REPEAT_RESULT_2026-12-03.md), checked at 22-25 C.

Judged checks whose limits were set on raw values (gravity 0.92-1.08 g,
mount drift, flip-test limits) keep using raw values. The calibration only
changes reported amplitudes.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from af_signal.adxl355_stream import LSB_PER_G

AXES = ("x", "y", "z")
DEFAULT_CALIBRATION = (
    Path(__file__).resolve().parents[2] / "calibration" / "adxl355_2026-11-30.json"
)
# Loading refuses values outside these, so a typo cannot pass silently.
# Gain: the data sheet's sensitivity tolerance (+/-8 %). Offset: well beyond
# the data sheet's +/-75 mg zero-g offset.
GAIN_RANGE = (0.92, 1.08)
OFFSET_LIMIT_MG = 150.0


@dataclass(frozen=True)
class Calibration:
    """Per-axis gain (1.000 = 256,000 LSB/g) and offset (g)."""

    gains: tuple[float, float, float]
    offsets_g: tuple[float, float, float]
    date: str
    source: str
    status: str
    file: str = ""

    def apply(self, g: np.ndarray) -> np.ndarray:
        """``(g - offset) / gain`` per axis. ``g`` is raw g, shape ``(N, 3)`` or ``(3,)``."""
        g = np.asarray(g, dtype=np.float64)
        if g.shape[-1] != 3:
            raise ValueError(f"expected 3 axes in the last dimension, got shape {g.shape}")
        return (g - np.asarray(self.offsets_g)) / np.asarray(self.gains)

    @property
    def label(self) -> str:
        """One line for printed output, e.g. for a report header."""
        name = self.file or "calibration"
        return f"{name} ({self.date}; {self.status})"

    def describe(self) -> str:
        """The gains and offsets, so a reader can undo the correction by hand."""
        parts = [
            f"{axis} gain {gain:.4f} offset {offset * 1e3:+.1f} mg"
            for axis, gain, offset in zip(AXES, self.gains, self.offsets_g)
        ]
        return "; ".join(parts)


def load_calibration(path: Path | str = DEFAULT_CALIBRATION) -> Calibration:
    """Read and check a calibration JSON file. Bad or missing values raise ``ValueError``."""
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"calibration file not found: {path}") from None
    except json.JSONDecodeError as error:
        raise ValueError(f"{path.name}: not valid JSON ({error})") from None

    for key in ("date", "source", "status", "nominal_lsb_per_g", "axes"):
        if key not in data:
            raise ValueError(f"{path.name}: missing {key!r}")
    if float(data["nominal_lsb_per_g"]) != LSB_PER_G:
        raise ValueError(
            f"{path.name}: nominal_lsb_per_g is {data['nominal_lsb_per_g']}, "
            f"analysis uses {LSB_PER_G:.0f}"
        )

    gains: list[float] = []
    offsets: list[float] = []
    for axis in AXES:
        entry = data["axes"].get(axis)
        if not isinstance(entry, dict) or "gain" not in entry or "offset_mg" not in entry:
            raise ValueError(f"{path.name}: axis {axis!r} needs 'gain' and 'offset_mg'")
        gain = float(entry["gain"])
        offset_mg = float(entry["offset_mg"])
        if not (math.isfinite(gain) and GAIN_RANGE[0] <= gain <= GAIN_RANGE[1]):
            raise ValueError(
                f"{path.name}: {axis} gain {gain} outside {GAIN_RANGE[0]}-{GAIN_RANGE[1]}"
            )
        if not (math.isfinite(offset_mg) and abs(offset_mg) <= OFFSET_LIMIT_MG):
            raise ValueError(
                f"{path.name}: {axis} offset {offset_mg} mg beyond +/-{OFFSET_LIMIT_MG:g} mg"
            )
        gains.append(gain)
        offsets.append(offset_mg / 1e3)

    return Calibration(
        gains=(gains[0], gains[1], gains[2]),
        offsets_g=(offsets[0], offsets[1], offsets[2]),
        date=str(data["date"]),
        source=str(data["source"]),
        status=str(data["status"]),
        file=path.name,
    )
