"""Known-answer tests for af_signal.rotor (floor-fan session 1 measures).

Every signal here is SYNTHETIC (data_origin "synthetic"): a made-up single
rotor (3 blades unless a test says otherwise) with lines at 1x, 2x, B and 2B x its speed, a 120 Hz line and
white noise near the board's floor. Passing shows the code recovers what was
put in. It says nothing about real fans, sensors or machines.
"""

from __future__ import annotations

import numpy as np
import pytest

from af_signal.rotor import (
    EXHAUST_FAN,
    FLOOR_FAN,
    RotorConfig,
    block_spreads,
    harmonics,
    measure_capture,
    spread,
    warmup,
)

RATE = 4010.3
NOISE_ASD_G = 20e-6


def rotor_signal(speed_hz, seconds=30.0, seed=0, one_x=400e-6, blade=800e-6, mains=300e-6,
                 speed_profile=None, blades=3):
    rng = np.random.default_rng(seed)
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    if speed_profile is None:
        phase = 2 * np.pi * speed_hz * t
    else:
        phase = 2 * np.pi * np.cumsum(speed_profile(t)) / RATE
    g = rng.normal(0, NOISE_ASD_G * np.sqrt(RATE / 2), size=(n, 3))
    g[:, 1] += one_x * np.sin(phase)
    g[:, 0] += 0.3 * one_x * np.sin(2 * phase + 0.4)
    g[:, 2] += blade * np.sin(blades * phase + 1.1)
    g[:, 2] += 0.5 * blade * np.sin(2 * blades * phase + 0.2)
    g[:, 2] += mains * np.sin(2 * np.pi * 120.0 * t)
    g[:, 2] += 1.0  # gravity
    return g


@pytest.mark.parametrize("speed", [12.4, 19.7, 23.15, 27.6])
def test_speed_recovered_within_0p1_hz(speed):
    m = measure_capture("synthetic", rotor_signal(speed), RATE)
    assert m.speed_hz == pytest.approx(speed, abs=0.1)


def test_levels_scale_with_the_lines_within_5_percent():
    a = measure_capture("a", rotor_signal(21.0, seed=1), RATE)
    b = measure_capture("b", rotor_signal(21.0, seed=2, one_x=800e-6, blade=1600e-6,
                                          mains=600e-6), RATE)
    assert b.one_x_g[1] / a.one_x_g[1] == pytest.approx(2.0, rel=0.05)
    assert b.blade_pass_g[2] / a.blade_pass_g[2] == pytest.approx(2.0, rel=0.05)
    assert b.mains_line_g[2] / a.mains_line_g[2] == pytest.approx(2.0, rel=0.05)


def test_broadband_matches_the_signal_rms():
    g = rotor_signal(21.0, seed=3, mains=0.0)
    m = measure_capture("c", g, RATE)
    # z: blade pass 800 ug and 6x 400 ug sines plus noise from 10 to 1000 Hz
    expected = np.sqrt(800e-6**2 / 2 + 400e-6**2 / 2 + NOISE_ASD_G**2 * 990)
    assert m.broadband_g[2] == pytest.approx(expected, rel=0.05)


def test_no_knock_in_steady_signal():
    m = measure_capture("d", rotor_signal(21.0, seed=4), RATE)
    assert not m.bumped


def test_warmup_settles_when_the_ramp_ends():
    # speed rises 19 -> 21 Hz over the first 4 minutes, then holds (10 min in all)
    profile = lambda t: np.where(t < 240, 19.0 + 2.0 * t / 240, 21.0)  # noqa: E731
    g = rotor_signal(None, seconds=600.0, seed=5, speed_profile=profile)
    pieces, settled = warmup(g, RATE)
    assert len(pieces) == 20
    assert pieces[-1].speed_hz == pytest.approx(21.0, abs=0.1)
    # within 0.5 % (0.105 Hz) of 21 Hz once the speed passes ~20.9 Hz, i.e. by about 3.5-4 min
    assert settled is not None and 180 <= settled <= 240


def test_spreads_and_bad_data_left_out():
    good = [measure_capture(f"r{i}", rotor_signal(21.0 + 0.02 * i, seed=10 + i), RATE)
            for i in range(3)]
    bad = measure_capture("bad", rotor_signal(25.0, seed=20, one_x=4e-3), RATE,
                          quality=("missing_sets=3",))
    out = block_spreads(good + [bad])
    assert out["n"] == 3
    assert out["speed_range_pct"] < 0.5
    assert 1.0 <= out["one_x_g_y"] < 1.2
    assert np.isnan(spread([1.0]))


def test_warmup_skips_pieces_with_a_gap():
    g = rotor_signal(21.0, seconds=180.0, seed=6)
    index = np.arange(g.shape[0])
    lost = slice(int(65 * RATE), int(66.5 * RATE))  # 1.5 s lost in the third piece
    keep = np.ones(g.shape[0], bool)
    keep[lost] = False
    pieces, _ = warmup(g[keep], RATE, index[keep])
    starts = [p.start_s for p in pieces]
    assert 60.0 not in starts and len(pieces) == 5
    assert starts == [0.0, 30.0, 90.0, 120.0, 150.0]


# --- Settings (RotorConfig): blade count and speed range. SYNTHETIC signals. ---


def test_floor_fan_default_is_unchanged():
    assert FLOOR_FAN.blades == 3 and FLOOR_FAN.speed_range_hz == (8.0, 30.0)
    assert harmonics(3) == (1, 2, 3, 6)
    assert harmonics(2) == (1, 2, 4)  # no repeated line


@pytest.mark.parametrize("blades", [4, 5, 6, 7, 9])
def test_unknown_blade_count_is_found(blades):
    g = rotor_signal(28.6, seed=30 + blades, blades=blades)
    m = measure_capture("synthetic", g, RATE, config=EXHAUST_FAN)
    assert m.blades == blades and m.blades_found
    assert m.speed_hz == pytest.approx(28.6, abs=0.1)


def test_blade_count_found_with_a_weak_1x():
    # 1x at 40 ug, twice the 20 ug/rtHz floor: still enough to pin the speed
    g = rotor_signal(28.6, seed=45, one_x=40e-6, blades=6)
    m = measure_capture("w", g, RATE, config=EXHAUST_FAN)
    assert m.blades == 6 and m.speed_hz == pytest.approx(28.6, abs=0.1)


def test_blade_pass_level_uses_the_found_blade_count():
    a = measure_capture("a", rotor_signal(27.1, seed=40, blades=5), RATE, config=EXHAUST_FAN)
    b = measure_capture("b", rotor_signal(27.1, seed=41, blades=5, blade=1600e-6), RATE,
                        config=EXHAUST_FAN)
    assert a.blades == b.blades == 5
    assert b.blade_pass_g[2] / a.blade_pass_g[2] == pytest.approx(2.0, rel=0.05)


def test_known_blade_count_is_used_not_searched():
    cfg = RotorConfig(blades=5, speed_range_hz=(20.0, 30.0))
    m = measure_capture("c", rotor_signal(24.3, seed=42, blades=5), RATE, config=cfg)
    assert m.blades == 5 and not m.blades_found
    assert m.speed_hz == pytest.approx(24.3, abs=0.1)


def test_speed_range_limits_the_search():
    # a 3-blade rotor at 12 Hz: its 2x line (24 Hz) is inside 20-30 Hz, the true speed is not
    g = rotor_signal(12.0, seed=43)
    inside = measure_capture("d", g, RATE, config=RotorConfig(speed_range_hz=(8.0, 16.0)))
    assert inside.speed_hz == pytest.approx(12.0, abs=0.1)
    narrow = measure_capture("e", g, RATE, config=RotorConfig(speed_range_hz=(20.0, 30.0)))
    assert 20.0 - 0.3 <= narrow.speed_hz <= 30.0 + 0.3


def test_warmup_accepts_a_config():
    g = rotor_signal(28.6, seconds=90.0, seed=44, blades=6)
    pieces, _ = warmup(g, RATE, config=EXHAUST_FAN)
    assert len(pieces) == 3
    assert all(p.speed_hz == pytest.approx(28.6, abs=0.1) for p in pieces)


@pytest.mark.parametrize("kwargs", [
    {"speed_range_hz": (30.0, 20.0)},
    {"speed_range_hz": (0.0, 20.0)},
    {"blades": 0},
    {"blades": None, "blade_candidates": ()},
])
def test_bad_settings_are_refused(kwargs):
    with pytest.raises(ValueError):
        RotorConfig(**kwargs)
