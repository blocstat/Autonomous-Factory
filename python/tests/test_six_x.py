"""Known-answer tests for af_signal.six_x (floor-fan 6x test).

All signals and block values are SYNTHETIC (data_origin "synthetic"). Passing
shows the code recovers what was put in and applies the rule as written; it
says nothing about real fans.
"""

from __future__ import annotations

import numpy as np
import pytest

from af_signal.six_x import ORDER, six_x, six_x_verdict, warmup_reference
from tests.test_rotor import NOISE_ASD_G, RATE


def fan(speed_hz, six_x_amp, seconds=30.0, seed=0, speed_profile=None):
    """Synthetic 3-blade rotor with a 6x line of ``six_x_amp`` g (peak) on x."""
    rng = np.random.default_rng(seed)
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    if speed_profile is None:
        phase = 2 * np.pi * speed_hz * t
    else:
        phase = 2 * np.pi * np.cumsum(speed_profile(t)) / RATE
    g = rng.normal(0, NOISE_ASD_G * np.sqrt(RATE / 2), size=(n, 3))
    g[:, 1] += 400e-6 * np.sin(phase)
    g[:, 0] += 120e-6 * np.sin(2 * phase + 0.4)
    g[:, 2] += 800e-6 * np.sin(3 * phase + 1.1)
    g[:, 0] += six_x_amp * np.sin(6 * phase + 0.2)
    g[:, 2] += 1.0
    return g


def test_six_x_level_is_the_line_rms():
    r = six_x(fan(22.8, 400e-6, seed=1), RATE)
    assert r.speed_hz == pytest.approx(22.8, abs=0.003)
    assert r.level_g[0] == pytest.approx(400e-6 / np.sqrt(2), rel=0.03)


def test_six_x_level_scales_with_the_line():
    a = six_x(fan(22.8, 200e-6, seed=2), RATE).level_g[0]
    b = six_x(fan(22.8, 500e-6, seed=3), RATE).level_g[0]
    assert b / a == pytest.approx(2.5, rel=0.05)


def test_warmup_pieces_follow_the_speed_sweep():
    # 23.4 -> 22.4 Hz over 4 minutes, as a cold start does
    g = fan(0, 300e-6, seconds=240, seed=4, speed_profile=lambda t: 23.4 - t / 240)
    pieces = warmup_reference(g, RATE)
    assert len(pieces) == 6  # 60-240 s
    speeds = [s for s, _ in pieces]
    assert speeds[0] == pytest.approx(23.4 - 75 / 240, abs=0.01)
    assert all(a > b for a, b in zip(speeds, speeds[1:]))


def test_warmup_piece_with_a_gap_is_left_out():
    g = fan(22.8, 300e-6, seconds=150, seed=5)
    index = np.arange(g.shape[0])
    index[int(100 * RATE):] += 50  # 50 sets lost at 100 s
    assert len(warmup_reference(g, RATE, index)) == 2  # 60-90 s kept, 90-120 s has the gap


# --- the rule, on made-up block values ---------------------------------------

BASE = 25e-6


def session(carton=1.0, frame=1.0, carton_speed_pct=0.0, slope=0.0, wild=None):
    """Blocks in ORDER as (speed, level), 3 captures each, plus a warm-up sweep."""
    def level(s):
        return BASE * (s / 22.6) ** slope
    blocks = []
    for k, c in enumerate(ORDER):
        s = 22.6 + 0.01 * k
        if c == "carton":
            s *= 1 + carton_speed_pct / 100
        f = carton if c == "carton" else frame if c == "frame" else 1.0
        if wild is not None and k == wild:
            f *= 1.8
        blocks.append([(s + d, level(s + d) * f * m)
                       for d, m in ((-0.02, 0.97), (0.0, 1.0), (0.02, 1.03))])
    warm = [(s, level(s)) for s in np.arange(23.4, 22.4, -0.04)]
    return blocks, warm


def test_air_effect_beyond_speed_is_detected_from_the_blocked_air():
    v = six_x_verdict(*session(carton=1.8, carton_speed_pct=1.1, slope=30))
    assert v.verdict == "DETECTED, FROM THE BLOCKED AIR"
    assert np.median(v.matched_ratio) == pytest.approx(1.8, rel=0.05)


def test_no_change_is_not_detected():
    assert six_x_verdict(*session()).verdict == "NOT DETECTED"


def test_speed_alone_is_not_taken_for_the_carton():
    # speed +1.5 % with a steep 6x-speed slope gives ~1.9x by itself
    v = six_x_verdict(*session(carton_speed_pct=1.5, slope=45))
    assert min(v.carton_ratio) > 1.6
    assert v.verdict == "SPEED NOT RULED OUT"


def test_frame_doing_the_same_points_to_the_carton_on_the_guard():
    v = six_x_verdict(*session(carton=1.8, frame=1.8))
    assert v.verdict == "DETECTED, FROM THE CARTON ON THE GUARD"


def test_frame_in_between_leaves_the_cause_unclear():
    assert six_x_verdict(*session(carton=1.8, frame=1.4)).verdict == "DETECTED, CAUSE UNCLEAR"


def test_wild_no_carton_block_makes_it_inconclusive():
    v = six_x_verdict(*session(carton=1.8, wild=4))  # N2 1.8x high
    assert v.verdict == "INCONCLUSIVE"


def test_too_few_captures_is_inconclusive():
    blocks, warm = session(carton=1.8)
    blocks[5] = blocks[5][:1]
    assert six_x_verdict(blocks, warm).verdict == "INCONCLUSIVE"


def test_no_speed_match_means_speed_not_ruled_out():
    blocks, _ = session(carton=1.8, carton_speed_pct=3.0)  # carton far above every N speed
    assert six_x_verdict(blocks, []).verdict == "SPEED NOT RULED OUT"


def test_mount_check_passes_a_steady_mount_and_flags_a_creeping_one():
    from af_signal.six_x import mount_drift_g, mount_ok
    steady = [np.array([0.018, 0.06, 0.99]) + d for d in (0, 0.01, -0.012, 0.02)]
    creeping = [np.array([-0.089 + 0.0125 * k, 0.06, 0.99]) for k in range(11)]
    assert mount_ok(steady)
    assert mount_drift_g(creeping) == pytest.approx(0.125, abs=1e-6)
    assert not mount_ok(creeping)
