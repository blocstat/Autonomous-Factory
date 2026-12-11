"""Tests for af_signal.visit3 and scripts/exhaust_visit3_checks.py (visit-3 extra checks).

Most tests use SYNTHETIC inputs (data_origin "synthetic"): made-up spectra and
per-capture numbers. Passing shows the checks do what the visit-3 plan says; it
says nothing about the fan.

The last test uses MEASURED data (visits 1 and 2, 29 Nov and 8 Dec 2026): the
floor-shape zones must put each visit's captures where the plan says they fall.
Skipped if the captures are not in the checkout.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

from af_signal.visit3 import (
    AT_V1, AT_V2, NEITHER, PROBE_NO, PROBE_UNCLEAR, PROBE_VOID, PROBE_YES, V1_SHAPE, V2_SHAPE,
    BETWEEN, floor_shape, probe_test, shape_zone, where_level,
)
from af_signal.visit_compare import CaptureMeasures

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
RAW = Path(__file__).resolve().parents[2] / "data" / "measured" / "adxl355" / "raw"
G = (1.02, -0.01, 0.015)


def test_floor_shape_known_answer_ignores_lines():
    freqs = np.arange(0, 1000, 0.125)
    asd = np.full((freqs.size, 3), 5.0)
    asd[(freqs >= 250) & (freqs < 280), 2] = 4.0
    asd[(freqs >= 330) & (freqs < 410), 2] = 1.0
    asd[np.isclose(freqs, 268.625), 2] = 500.0  # a strong line barely moves a median
    asd[np.isclose(freqs, 360.0), 2] = 500.0
    assert floor_shape(freqs, asd) == pytest.approx(0.25)
    assert floor_shape(freqs, asd, axis=0) == pytest.approx(1.0)


@pytest.mark.parametrize("value,zone", [(0.20, V1_SHAPE), (0.35, V1_SHAPE), (0.36, BETWEEN),
                                        (0.69, BETWEEN), (0.70, V2_SHAPE), (0.95, V2_SHAPE),
                                        (float("nan"), BETWEEN)])
def test_shape_zones(value, zone):
    assert shape_zone(value) == zone


@pytest.mark.parametrize("new,where", [(0.2066, AT_V1), (0.166, AT_V1), (0.258, AT_V1),
                                       (0.0732, AT_V2), (0.0590, AT_V2), (0.0910, AT_V2),
                                       (0.120, NEITHER), (0.300, NEITHER), (0.040, NEITHER)])
def test_where_level(new, where):
    assert where_level(new, 0.2066, 0.0732) == where


def _probe(on, off, moved=0.0):
    off_g = [(G[0], G[1] + moved, G[2])] * len(off)
    return probe_test(on, off, [G] * len(on), off_g)


def test_probe_effect_either_way():
    assert _probe([0.073, 0.074, 0.072], [0.20, 0.21, 0.19])[0] == PROBE_YES
    assert _probe([0.20, 0.21, 0.19], [0.073, 0.074, 0.072])[0] == PROBE_YES
    assert _probe([0.100] * 3, [0.1251] * 3)[0] == PROBE_YES


def test_no_probe_effect_and_unclear():
    assert _probe([0.073, 0.074, 0.072], [0.075, 0.074, 0.073])[0] == PROBE_NO
    assert _probe([0.100] * 3, [0.110] * 3)[0] == PROBE_NO
    assert _probe([0.100] * 3, [0.115] * 3)[0] == PROBE_UNCLEAR
    assert _probe([0.100] * 3, [0.087] * 3)[0] == PROBE_UNCLEAR


def test_probe_void_when_too_few_or_magnet_moved():
    assert _probe([0.1], [0.1, 0.1])[0] == PROBE_VOID
    assert _probe([0.1] * 3, [0.2] * 3, moved=0.011)[0] == PROBE_VOID
    assert _probe([0.1] * 3, [0.1] * 3, moved=0.009)[0] == PROBE_NO


def _cap(i, condition, problems=()):
    return CaptureMeasures(name=f"c{i}_{condition}", condition=condition,
                           time=datetime(2026, 12, 15, 18) + timedelta(minutes=i),
                           speed_hz=28.65, levels={}, mean_g=G, problems=tuple(problems))


def test_probe_sides_take_the_last_steady_seating_and_skip_bad_data():
    sys.path.insert(0, str(SCRIPTS))
    from exhaust_visit3_checks import probe_sides
    conds = (["setup-check"] + ["steady"] * 3 + ["remount"] * 4 + ["steady"] * 3
             + ["probe-off"] * 3)
    caps = [_cap(i, c) for i, c in enumerate(conds)]
    caps[9] = _cap(9, "steady", problems=("CRC errors 3",))
    on, off = probe_sides(caps)
    assert [c.name for c in on] == ["c8_steady", "c10_steady"]
    assert [c.name for c in off] == ["c11_probe-off", "c12_probe-off", "c13_probe-off"]
    assert probe_sides(caps[:11]) == ([], [])


def test_bad_first_probe_off_preserves_final_steady_seating():
    sys.path.insert(0, str(SCRIPTS))
    from exhaust_visit3_checks import probe_sides

    conditions = ["steady", "remount", "steady", "steady", "probe-off", "probe-off", "probe-off"]
    captures = [_cap(i, condition) for i, condition in enumerate(conditions)]
    captures[4] = _cap(4, "probe-off", problems=("CRC error",))

    on, off = probe_sides(captures)
    assert on == captures[2:4]
    assert off == captures[5:7]


def test_measured_floor_shape_zones_visits_1_and_2():
    v1 = sorted(RAW.glob("20261129-*_exhaust-plate_*.csv*"))
    v2 = sorted(RAW.glob("20261208-*_exhaust-plate_*.csv"))
    if len(v1) != 16 or len(v2) != 11:
        pytest.skip("visit-1/2 captures not in this checkout")
    sys.path.insert(0, str(SCRIPTS))
    from exhaust_visit3_checks import capture_floor
    plate = ("_steady_", "_remount_")
    f1 = [capture_floor(p) for p in v1 if any(k in p.name for k in plate)]
    f2 = [capture_floor(p) for p in v2 if any(k in p.name for k in plate)]
    assert len(f1) == 13 and len(f2) == 10
    assert all(shape_zone(v) == V1_SHAPE for v in f1)  # 0.20-0.33
    assert all(shape_zone(v) == V2_SHAPE for v in f2)  # 0.82-0.95
