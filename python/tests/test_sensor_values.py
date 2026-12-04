"""Tests for the stuck / full-scale sensor check (``sensor values``).

Most tests use SYNTHETIC captures written under tmp_path (header note
"SYNTHETIC test data, not a measurement"). One regression test reads the
MEASURED discarded capture of 3 Dec 2026 (x and z stuck at full scale while
every data-path counter read zero) and is skipped if it is not in the checkout.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from af_signal.adxl355_noise import (
    COUNTS_MAX,
    COUNTS_MIN,
    checks,
    sensor_value_problems,
    summarize,
)
from af_signal.adxl355_stream import load_capture_csv
from af_signal.flip_test import data_path_result
from tests.test_adxl355_stream import _capture_file, _white_counts

RAW = Path(__file__).resolve().parents[2] / "data" / "measured" / "adxl355" / "raw"
N = 40000  # 10 s at 4,000 Hz


def _result(capture) -> tuple[str, str]:
    by_name = {c.name: c for c in checks(capture, summarize(capture))}
    check = by_name["sensor values"]
    return check.result, check.detail


def test_normal_noise_passes(tmp_path):
    capture = load_capture_csv(_capture_file(tmp_path, _white_counts(N)))
    assert sensor_value_problems(capture) == {}
    assert _result(capture)[0] == "PASS"


def test_axis_stuck_at_full_scale_fails(tmp_path):
    counts = _white_counts(N)
    counts[:, 0] = COUNTS_MAX  # what the 3 Dec 2026 file showed on x and z
    capture = load_capture_csv(_capture_file(tmp_path, counts))
    problems = sensor_value_problems(capture)
    assert list(problems) == ["x"]
    assert problems["x"][0] == "FAIL"
    assert "full scale" in problems["x"][1] and "stuck (1 distinct value)" in problems["x"][1]
    result, detail = _result(capture)
    assert result == "FAIL" and "sensor or wiring" in detail


def test_axis_stuck_away_from_full_scale_fails(tmp_path):
    counts = _white_counts(N)
    counts[:, 1] = 12345  # frozen register, not at the limit
    capture = load_capture_csv(_capture_file(tmp_path, counts))
    assert sensor_value_problems(capture) == {"y": ("FAIL", "stuck (1 distinct value)")}


def test_brief_clipping_is_a_check_not_a_fail(tmp_path):
    counts = _white_counts(N)
    counts[20000:20010, 2] = COUNTS_MAX  # a 2.5 ms knock: 10 samples
    counts[30000:30002, 2] = COUNTS_MIN
    capture = load_capture_csv(_capture_file(tmp_path, counts))
    problems = sensor_value_problems(capture)
    assert problems["z"][0] == "CHECK"
    assert problems["z"][1].startswith("12 of ")
    assert _result(capture)[0] == "CHECK"


def test_heavy_clipping_fails(tmp_path):
    counts = _white_counts(N)
    counts[::500, 0] = COUNTS_MAX  # 80 samples, 0.2 % of the capture
    capture = load_capture_csv(_capture_file(tmp_path, counts))
    assert sensor_value_problems(capture)["x"][0] == "FAIL"


def test_start_up_samples_are_ignored(tmp_path):
    counts = _white_counts(N)
    counts[:100, :] = COUNTS_MAX  # inside the first 0.5 s (sensor leaving standby)
    capture = load_capture_csv(_capture_file(tmp_path, counts))
    assert sensor_value_problems(capture) == {}


def test_flip_test_data_path_now_fails_a_stuck_capture(tmp_path):
    counts = _white_counts(N)
    counts[:, 2] = COUNTS_MAX
    capture = load_capture_csv(_capture_file(tmp_path, counts))
    result, detail = data_path_result(capture)
    assert result == "FAIL"
    assert "sensor values" in detail


def test_measured_stuck_capture_of_3_dec_is_caught():
    """MEASURED: discarded Y-down capture, x and z at +524,287 counts, counters all zero."""
    path = RAW / "discard" / "20261203-0023_adxl355_flip-ydown_flip-pole_r1.csv"
    if not path.exists():
        pytest.skip("3 Dec 2026 discarded capture not in this checkout")
    capture = load_capture_csv(path)
    problems = sensor_value_problems(capture)
    assert set(problems) == {"x", "z"}
    assert all(result == "FAIL" for result, _detail in problems.values())
    assert data_path_result(capture)[0] == "FAIL"


def test_measured_good_capture_of_3_dec_passes():
    """MEASURED: the Y-down redo taken right after it."""
    path = RAW / "20261203-0025_adxl355_flip-ydown_flip-pole_r2.csv"
    if not path.exists():
        pytest.skip("3 Dec 2026 capture not in this checkout")
    capture = load_capture_csv(path)
    assert sensor_value_problems(capture) == {}
    assert data_path_result(capture) == ("PASS", "all zero")
