"""Tests for af_signal.visit_compare (exhaust-fan visit comparison rule).

Most tests use SYNTHETIC inputs (data_origin "synthetic"): made-up per-capture
measures, or sines plus white noise. Passing shows the rule does what the
pre-registration says; it says nothing about the fan.

The last tests use MEASURED data (visit 1, 29 Nov 2026,
data/measured/adxl355/raw/20261129-*_exhaust-plate_*): the bands in the
pre-registration must match the visit-1 seating spreads, and visit 1 compared
with itself must be WITHIN. Skipped if the captures are not in the checkout.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

from af_signal.visit_compare import (
    BANDS, BROADBAND, CHANGED, NO_VERDICT, WITHIN, CaptureMeasures, assign_seatings, compare,
    levels, seating_spread, summarize_visit,
)
from af_signal.weight_test import spectrum  # noqa: F401  (levels uses it)

RATE = 4010.3
T0 = datetime(2026, 12, 6, 18, 0)

# Visit-1 order of conditions (16 captures).
VISIT1_CONDITIONS = (["steady"] * 3 + ["steady-long"] + ["remount"] * 4 + ["wall-ref"] * 2
                     + ["steady"] * 6)
# Visit-2 plan: steady r1-r3, remount r1-r4, reseat, steady r4-r6.
VISIT2_CONDITIONS = ["steady"] * 3 + ["remount"] * 4 + ["reseat"] + ["steady"] * 3
BASE_Z = {"1x": 0.033, "3x": 0.032, "240+1x": 0.206, BROADBAND: 0.271}
MEAN_G = (1.02, -0.01, 0.015)


def fake(i: int, condition: str, speed: float = 28.65, scale: dict | None = None,
         mean_g=MEAN_G, problems=()) -> CaptureMeasures:
    scale = scale or {}
    lv = {m: (v * 0.2, v * 0.5, v * scale.get(m, 1.0)) for m, v in BASE_Z.items()}
    return CaptureMeasures(name=f"c{i}_{condition}", condition=condition,
                           time=T0 + timedelta(minutes=i), speed_hz=speed, levels=lv,
                           mean_g=mean_g, problems=tuple(problems), temp_c=19.0)


def visit(conditions, start=0, **kw) -> list[CaptureMeasures]:
    return [fake(start + i, c, **kw) for i, c in enumerate(conditions) if c != "reseat"]


def visit2(**kw) -> list[CaptureMeasures]:
    # "reseat" is only a step in the plan, not a capture: the condition change
    # from remount back to steady starts the last seating.
    return visit(VISIT2_CONDITIONS, start=100, **kw)


REF = visit(VISIT1_CONDITIONS)


def test_seatings_on_visit1_order():
    assert assign_seatings(VISIT1_CONDITIONS) == [0, 0, 0, 0, 1, 2, 3, 4, None, None,
                                                  5, 5, 5, 5, 5, 5]


def test_seatings_on_visit2_plan():
    conds = [c for c in VISIT2_CONDITIONS if c != "reseat"]
    assert assign_seatings(conds) == [0, 0, 0, 1, 2, 3, 4, 5, 5, 5]


def test_same_levels_within():
    result = compare(REF, visit2())
    assert result.verdict == WITHIN
    assert all(r == pytest.approx(1.0) for r in result.ratios.values())
    assert result.later.n_seatings == 6


@pytest.mark.parametrize("measure", list(BANDS))
def test_each_level_just_inside_and_outside_its_band(measure):
    band = BANDS[measure]
    assert compare(REF, visit2(scale={measure: band * 0.99})).verdict == WITHIN
    assert compare(REF, visit2(scale={measure: 1 / band * 1.01})).verdict == WITHIN
    up = compare(REF, visit2(scale={measure: band * 1.02}))
    down = compare(REF, visit2(scale={measure: 1 / band * 0.98}))
    assert up.verdict == CHANGED and measure in up.reasons[0]
    assert down.verdict == CHANGED and measure in down.reasons[0]


def test_one_odd_seating_does_not_move_the_median():
    caps = visit2()
    caps[3] = fake(103, "remount", scale={"3x": 2.0})  # one remount reads 2x on blade pass
    assert compare(REF, caps).verdict == WITHIN


def test_speed_change_over_one_percent_is_a_change():
    assert compare(REF, visit2(speed=28.65 * 1.009)).verdict == WITHIN
    result = compare(REF, visit2(speed=28.65 * 1.012))
    assert result.verdict == CHANGED and "speed" in result.reasons[0]


def test_another_operating_point_gives_no_verdict():
    result = compare(REF, visit2(speed=19.0))  # e.g. wired on LO
    assert result.verdict == NO_VERDICT
    assert "operating point" in result.reasons[0]


def test_fan_not_found_gives_no_verdict():
    result = compare(REF, visit2(speed=float("nan")))
    assert result.verdict == NO_VERDICT
    assert result.later.n_seatings == 0


def test_bad_data_and_rotated_mount_are_left_out():
    caps = visit2()
    caps[0] = fake(100, "steady", problems=("missing_sets=12",), scale={"3x": 5.0})
    caps[4] = fake(104, "remount", mean_g=(1.02, 0.06, 0.015), scale={"3x": 5.0})  # 0.07 g off
    s = summarize_visit(caps, reference_mean_g=np.array(MEAN_G))
    assert len(s.left_out) == 2
    assert s.n_seatings == 5  # seating 0 keeps r2, r3; remount r2 is gone
    assert compare(REF, caps).verdict == WITHIN


def test_too_few_seatings_gives_no_verdict():
    caps = visit2()
    for i in (3, 4, 5):  # three of the four remounts unusable
        caps[i] = fake(100 + i, "remount", problems=("crc_errors=3",))
    result = compare(REF, caps)
    assert result.later.n_seatings == 3
    assert result.verdict == NO_VERDICT


def test_seating_spread_is_reported():
    caps = visit2()
    caps[3] = fake(103, "remount", scale={"240+1x": 1.2})
    s = summarize_visit(caps)
    assert seating_spread(s, "240+1x") == pytest.approx(1.2)


def test_levels_known_answer_synthetic():
    rng = np.random.default_rng(3)
    t = np.arange(int(30 * RATE)) / RATE
    f0 = 28.65
    g = rng.normal(0, 20e-6 * np.sqrt(RATE / 2), size=(t.size, 3))
    g[:, 2] += 0.03 * np.sin(2 * np.pi * 3 * f0 * t)
    g[:, 2] += 0.3 * np.sin(2 * np.pi * (240 + f0) * t)
    lv = levels(g, RATE, f0)
    assert lv["3x"][2] == pytest.approx(0.03 / np.sqrt(2), rel=0.03)
    assert lv["240+1x"][2] == pytest.approx(0.3 / np.sqrt(2), rel=0.03)
    total = np.sqrt(0.03**2 + 0.3**2) / np.sqrt(2)
    assert lv[BROADBAND][2] == pytest.approx(total, rel=0.03)


# ---------------------------------------------------------------- measured visit 1

RAW = Path(__file__).resolve().parents[2] / "data" / "measured" / "adxl355" / "raw"
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture(scope="module")
def visit1():
    files = sorted(RAW.glob("20261129-*_exhaust-plate_*.csv*"))
    if len(files) != 16:
        pytest.skip("visit-1 captures not in this checkout")
    sys.path.insert(0, str(SCRIPTS))
    from exhaust_visit_compare import load  # noqa: E402
    return [load(p) for p in files]


def test_measured_visit1_bands_match_the_prereg(visit1):
    s = summarize_visit(visit1)
    assert s.n_seatings == 6 and not s.left_out
    spreads = {m: seating_spread(s, m) for m in BANDS}
    assert spreads["1x"] == pytest.approx(1.04, abs=0.005)
    assert spreads["3x"] == pytest.approx(1.30, abs=0.005)
    assert spreads["240+1x"] == pytest.approx(1.18, abs=0.005)
    assert spreads[BROADBAND] == pytest.approx(1.12, abs=0.005)
    for m, spread in spreads.items():  # band = spread rounded up to 0.05, at least 1.25
        assert BANDS[m] == max(1.25, np.ceil(round(spread, 2) * 20) / 20)
    assert s.speed_hz == pytest.approx(28.649, abs=0.001)
    assert s.level_z["240+1x"] * 1e3 == pytest.approx(206.56, abs=0.01)


def test_measured_visit1_against_itself_is_within(visit1):
    result = compare(visit1, visit1)
    assert result.verdict == WITHIN
    assert all(r == pytest.approx(1.0) for r in result.ratios.values())
