"""Known-answer tests for af_signal.baseline. All signals are SYNTHETIC
(data_origin "synthetic"): sines plus white noise. Passing shows the code
recovers what was put in; it says nothing about real machines."""

from __future__ import annotations

import numpy as np
import pytest

from af_signal.baseline import EXHAUST_LINES, Line, line_rms, max_over_min, split_blocks
from af_signal.weight_test import spectrum

RATE = 4010.3


def test_line_rms_of_a_sine_is_amplitude_over_root_two():
    rng = np.random.default_rng(1)
    t = np.arange(int(30 * RATE)) / RATE
    g = rng.normal(0, 20e-6 * np.sqrt(RATE / 2), size=(t.size, 3))
    g[:, 2] += 0.2 * np.sin(2 * np.pi * 268.65 * t)
    g[:, 0] += 0.01 * np.sin(2 * np.pi * 85.9 * t)
    f, a = spectrum(g, RATE)
    assert line_rms(f, a, 268.65)[2] == pytest.approx(0.2 / np.sqrt(2), rel=0.03)
    assert line_rms(f, a, 85.9)[0] == pytest.approx(0.01 / np.sqrt(2), rel=0.03)
    assert line_rms(f, a, 268.65)[0] < 1e-3  # nothing on x there


def test_line_frequencies():
    named = {line.name: line for line in EXHAUST_LINES}
    assert named["240+1x"].freq(28.63) == pytest.approx(268.63)
    assert named["240-1x"].freq(28.63) == pytest.approx(211.37)
    assert named["3x"].freq(28.63) == pytest.approx(85.89)
    assert Line("x", 0, 1).freq(10.0) == 120.0


def test_max_over_min():
    assert max_over_min([2.0, 1.0, 1.5]) == 2.0
    assert np.isnan(max_over_min([1.0]))
    assert max_over_min([1.0, np.nan, 1.1]) == pytest.approx(1.1)


def test_split_blocks_on_condition_and_time_gap():
    times = [0, 35, 70, 2000, 2035, 3200, 3235]
    conds = ["steady", "steady", "steady", "steady", "steady", "steady", "remount"]
    assert split_blocks(times, conds) == [0, 0, 0, 1, 1, 2, 3]
