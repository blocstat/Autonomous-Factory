"""PT100 readings from the MAX31865, as sent by the firmware on AF,rtd lines.

The firmware (firmware/main/max31865_logic.hpp) reads the converter once per
second and sends, next to the vibration frames:

    AF,rtd_id,config=0x10,expected=0x10,r_ref_ohm=430.0,...,result=PASS
    AF,rtd,uptime_us=...,n=...,code=...,ohms=...,temp_c=...,fault=0x00,
           fault_bit=0,spi_errors=0

Capture files keep these lines as '# AF,...' comments, so every ADXL355
capture made with the temperature firmware also holds its temperature
series. This module parses them, recomputes the temperature from the raw
code (to check the firmware's arithmetic), and runs the bench checks of
docs/PHASE1_TEMPERATURE_PLAN.md. The pass marks below were written on
3 December 2026, before any temperature was measured.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np

from af_signal.adxl355_stream import parse_text_line

R_REF_OHM = 430.0  # Adafruit 3328, 0.1 %, marked "4300"
R0_OHM = 100.0
CVD_A = 3.9083e-3
CVD_B = -5.775e-7
CVD_C = -4.183e-12

# Pass marks, set before any measurement (plan section 5).
ROOM_MAX_SD_C = 0.05  # T1: sd over the last 60 s
ICE_LIMIT_C = 1.0  # T2: mean within +/-1.0 degC of 0 degC
ROOM_WINDOW_S = 60.0
ICE_WINDOW_S = 120.0


def cvd_ohms(t_c: float) -> float:
    """PT100 resistance at t_c (IEC 60751 Callendar-Van Dusen)."""
    ratio = 1.0 + CVD_A * t_c + CVD_B * t_c * t_c
    if t_c < 0.0:
        ratio += CVD_C * (t_c - 100.0) * t_c**3
    return R0_OHM * ratio


def ohms_to_celsius(ohms: float) -> float:
    """Inverse of cvd_ohms; NaN for a non-positive or non-finite input."""
    if not (ohms > 0.0) or not math.isfinite(ohms):
        return math.nan
    disc = CVD_A * CVD_A - 4.0 * CVD_B * (1.0 - ohms / R0_OHM)
    if disc < 0.0:
        return math.nan
    t = (-CVD_A + math.sqrt(disc)) / (2.0 * CVD_B)
    if t < 0.0:
        for _ in range(8):
            h = 1e-4
            slope = (cvd_ohms(t + h) - cvd_ohms(t - h)) / (2.0 * h)
            t -= (cvd_ohms(t) - ohms) / slope
    return t


def code_to_ohms(code: int, r_ref: float = R_REF_OHM) -> float:
    return code * r_ref / 32768.0


@dataclass(frozen=True)
class RtdReading:
    t_s: float  # seconds since the start of streaming
    n: int
    code: int
    ohms: float
    temp_c: float  # as sent by the firmware; NaN on a fault
    fault: int
    fault_bit: bool
    spi_errors: int

    @property
    def faulted(self) -> bool:
        return self.fault != 0 or self.fault_bit

    @property
    def temp_from_code_c(self) -> float:
        return math.nan if self.faulted else ohms_to_celsius(code_to_ohms(self.code))


def _float(value: str) -> float:
    try:
        return float(value)
    except ValueError:
        return math.nan


def parse_rtd_lines(text_lines: Iterable[str]) -> list[RtdReading]:
    readings = []
    for line in text_lines:
        kind, f = parse_text_line(line)
        if kind != "rtd":
            continue
        try:
            readings.append(RtdReading(
                t_s=int(f["uptime_us"]) / 1e6,
                n=int(f["n"]),
                code=int(f["code"]),
                ohms=_float(f["ohms"]),
                temp_c=_float(f["temp_c"]),
                fault=int(f["fault"], 16),
                fault_bit=f.get("fault_bit", "0") == "1",
                spi_errors=int(f.get("spi_errors", "0")),
            ))
        except (KeyError, ValueError):
            continue  # a damaged line is skipped, never guessed
    return readings


def rtd_id(text_lines: Iterable[str]) -> dict[str, str] | None:
    """Fields of the last AF,rtd_id line (bench test T0), or None."""
    found = None
    for line in text_lines:
        kind, fields = parse_text_line(line)
        if kind == "rtd_id":
            found = fields
    return found


@dataclass(frozen=True)
class RtdSummary:
    n: int
    n_fault: int
    mean_c: float
    sd_c: float
    min_c: float
    max_c: float
    start_s: float
    end_s: float
    max_code_mismatch_c: float  # firmware temp_c vs recomputed from code
    spi_errors: int


def window(readings: Sequence[RtdReading], last_s: float | None = None,
           start_s: float | None = None, end_s: float | None = None) -> list[RtdReading]:
    """Readings in [start_s, end_s], or the last `last_s` seconds."""
    if not readings:
        return []
    if last_s is not None:
        end = readings[-1].t_s
        return [r for r in readings if r.t_s >= end - last_s]
    lo = -math.inf if start_s is None else start_s
    hi = math.inf if end_s is None else end_s
    return [r for r in readings if lo <= r.t_s <= hi]


def summarize(readings: Sequence[RtdReading]) -> RtdSummary:
    if not readings:
        raise ValueError("no AF,rtd readings")
    good = np.array([r.temp_c for r in readings if not r.faulted], dtype=float)
    mismatch = [abs(r.temp_c - r.temp_from_code_c) for r in readings if not r.faulted]
    nan = math.nan
    return RtdSummary(
        n=len(readings),
        n_fault=sum(r.faulted for r in readings),
        mean_c=float(good.mean()) if good.size else nan,
        sd_c=float(good.std(ddof=1)) if good.size > 1 else nan,
        min_c=float(good.min()) if good.size else nan,
        max_c=float(good.max()) if good.size else nan,
        start_s=readings[0].t_s,
        end_s=readings[-1].t_s,
        max_code_mismatch_c=max(mismatch) if mismatch else nan,
        spi_errors=max(r.spi_errors for r in readings),
    )


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    detail: str


def check_room(s: RtdSummary) -> list[Check]:
    """T1: probe in still room air."""
    return [
        Check("no faults", s.n_fault == 0, f"{s.n_fault} of {s.n} readings faulted"),
        Check(f"sd < {ROOM_MAX_SD_C} degC", s.sd_c < ROOM_MAX_SD_C, f"sd {s.sd_c:.4f} degC"),
    ]


def check_ice(s: RtdSummary) -> list[Check]:
    """T2: probe in a stirred ice-water bath (0 degC by definition)."""
    return [
        Check("no faults", s.n_fault == 0, f"{s.n_fault} of {s.n} readings faulted"),
        Check(f"mean within +/-{ICE_LIMIT_C} degC of 0",
              abs(s.mean_c) <= ICE_LIMIT_C, f"mean {s.mean_c:+.3f} degC"),
    ]


def check_fault(readings: Sequence[RtdReading]) -> list[Check]:
    """T4: a capture made with one probe wire taken out (board unpowered
    while the wire is moved). Every reading must be flagged as a fault and
    carry no temperature. Recovery is shown by the next capture with the
    wire back, which must have no faults.
    """
    n_fault = sum(r.faulted for r in readings)
    nan_on_fault = all(math.isnan(r.temp_c) for r in readings if r.faulted)
    codes = sorted({f"0x{r.fault:02X}" for r in readings if r.faulted})
    return [
        Check("every reading faulted", len(readings) > 0 and n_fault == len(readings),
              f"{n_fault} of {len(readings)}; fault codes " + (", ".join(codes) or "none")),
        Check("temperature is NaN on every fault", n_fault > 0 and nan_on_fault, ""),
    ]


@dataclass(frozen=True)
class StepResponse:
    initial_c: float
    final_c: float
    start_s: float  # first reading 0.2 degC away from the initial value
    t63_s: float  # time from start_s to 63 % of the change


def step_response(readings: Sequence[RtdReading], initial_s: float = 10.0,
                  final_s: float = 30.0) -> StepResponse | None:
    """T3: time to 63 % of a temperature step. Descriptive only, no pass mark."""
    good = [r for r in readings if not r.faulted]
    if len(good) < 5:
        return None
    t = np.array([r.t_s for r in good])
    y = np.array([r.temp_c for r in good])
    initial = float(np.median(y[t <= t[0] + initial_s]))
    final = float(np.median(y[t >= t[-1] - final_s]))
    change = final - initial
    if abs(change) < 0.5:
        return None
    moved = np.nonzero(np.abs(y - initial) > 0.2)[0]
    if moved.size == 0:
        return None
    i0 = int(moved[0])
    target = initial + 0.63 * change
    after = (y[i0:] - target) * math.copysign(1.0, change) >= 0
    if not after.any():
        return None
    i63 = i0 + int(np.argmax(after))
    return StepResponse(initial, final, float(t[i0]), float(t[i63] - t[i0]))
