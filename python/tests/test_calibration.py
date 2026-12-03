"""Tests for the software calibration (af_signal.calibration).

Most tests use SYNTHETIC values or SYNTHETIC captures written under tmp_path
(header note "SYNTHETIC test data, not a measurement"). One regression test
reads the MEASURED 2026-11-30 flip captures (data_origin adxl355, a sensor in
a box on a table, no machine) and is skipped if they are not in the checkout.
"""

from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from af_signal.adxl355_noise import summarize
from af_signal.adxl355_stream import load_capture_csv
from af_signal.calibration import DEFAULT_CALIBRATION, Calibration, load_calibration
from af_signal.flip_test import analyse, load_positions, settled_means_g
from tests.test_flip_test import write_capture, write_flip_set

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT.parent / "data" / "measured" / "adxl355" / "raw"


def _load_script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_calibration(path: Path, gains, offsets_mg, **changes) -> Path:
    data = {
        "date": "2026-01-01",
        "source": "SYNTHETIC test",
        "status": "SYNTHETIC test data, not a measurement",
        "nominal_lsb_per_g": 256000,
        "axes": {
            axis: {"gain": gain, "offset_mg": offset}
            for axis, gain, offset in zip("xyz", gains, offsets_mg)
        },
    }
    data.update(changes)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


# --- the stored V1b file -------------------------------------------------------


def test_stored_v1b_file_matches_the_results_doc():
    """Values from docs/PHASE1_V1B_FLIP_RESULT_2026-11-30.md (PR #21), to the doc's rounding."""
    cal = load_calibration()
    assert cal.file == DEFAULT_CALIBRATION.name == "adxl355_2026-11-30.json"
    assert cal.date == "2026-11-30"
    assert "PR #21" in cal.source
    assert cal.status.startswith("locked")  # repeat flip 2026-12-03 STABLE
    assert [round(g, 4) for g in cal.gains] == [1.0099, 1.0221, 1.0365]
    assert [round(o * 1e3, 1) for o in cal.offsets_g] == [10.6, -1.4, -41.2]


# --- apply: SYNTHETIC known answers --------------------------------------------


def test_apply_is_raw_minus_offset_over_gain():
    cal = Calibration((1.01, 1.02, 1.04), (0.010, -0.002, -0.040), "d", "s", "SYNTHETIC")
    raw = np.array([[1.01 + 0.010, -0.002, -0.040], [0.010, -1.02 - 0.002, 1.04 - 0.040]])
    np.testing.assert_allclose(cal.apply(raw), [[1.0, 0.0, 0.0], [0.0, -1.0, 1.0]], atol=1e-12)
    np.testing.assert_allclose(cal.apply(raw[0]), [1.0, 0.0, 0.0], atol=1e-12)


def test_apply_does_not_change_its_input():
    cal = Calibration((1.01, 1.02, 1.04), (0.01, 0.0, -0.04), "d", "s", "SYNTHETIC")
    raw = np.ones((4, 3))
    cal.apply(raw)
    np.testing.assert_array_equal(raw, np.ones((4, 3)))


def test_apply_rejects_wrong_shape():
    cal = Calibration((1.0, 1.0, 1.0), (0.0, 0.0, 0.0), "d", "s", "SYNTHETIC")
    with pytest.raises(ValueError, match="3 axes"):
        cal.apply(np.ones((5, 2)))


def test_identity_calibration_changes_nothing():
    cal = Calibration((1.0, 1.0, 1.0), (0.0, 0.0, 0.0), "d", "s", "SYNTHETIC")
    raw = np.random.default_rng(3).normal(size=(100, 3))
    np.testing.assert_array_equal(cal.apply(raw), raw)


# --- loading: bad files are refused --------------------------------------------


@pytest.mark.parametrize(
    "gains, offsets_mg, changes, message",
    [
        ((1.0, 1.0, 1.10), (0, 0, 0), {}, "z gain"),
        ((1.0, 0.0, 1.0), (0, 0, 0), {}, "y gain"),
        ((1.0, 1.0, 1.0), (0, 200, 0), {}, "y offset"),
        ((1.0, 1.0, 1.0), (0, 0, 0), {"nominal_lsb_per_g": 262144}, "nominal_lsb_per_g"),
        ((1.0, 1.0, 1.0), (0, 0, 0), {"axes": {"x": {"gain": 1.0, "offset_mg": 0}}}, "axis 'y'"),
    ],
)
def test_load_refuses_bad_values(tmp_path, gains, offsets_mg, changes, message):
    path = _write_calibration(tmp_path / "bad.json", gains, offsets_mg, **changes)
    with pytest.raises(ValueError, match=message):
        load_calibration(path)


def test_load_refuses_missing_key_bad_json_and_missing_file(tmp_path):
    path = _write_calibration(tmp_path / "c.json", (1, 1, 1), (0, 0, 0))
    data = json.loads(path.read_text())
    del data["status"]
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="'status'"):
        load_calibration(path)
    (tmp_path / "broken.json").write_text("{not json")
    with pytest.raises(ValueError, match="not valid JSON"):
        load_calibration(tmp_path / "broken.json")
    with pytest.raises(ValueError, match="not found"):
        load_calibration(tmp_path / "absent.json")


# --- SYNTHETIC round trip: flip test -> calibration file -> corrected capture ---


def test_flip_result_saved_and_applied_recovers_true_gravity(tmp_path):
    """Known gains and offsets in, flip test, save, load, apply: gravity back to 1 g."""
    gains = (1.010, 1.022, 1.037)
    offsets_mg = (11.0, -1.0, -41.0)
    report = analyse(load_positions(write_flip_set(tmp_path / "flip", gains, offsets_mg)))
    path = _write_calibration(
        tmp_path / "cal.json",
        [row.gain for row in report.axes],
        [row.offset_mg for row in report.axes],
    )
    cal = load_calibration(path)
    np.testing.assert_allclose(cal.gains, gains, atol=2e-4)
    np.testing.assert_allclose(np.array(cal.offsets_g) * 1e3, offsets_mg, atol=0.2)

    # A new SYNTHETIC capture, Z down tilted 3 degrees toward +y (raw |g| about 1.078).
    other = write_capture(
        tmp_path / "other", "flip-zdown", gains, offsets_mg, tilt_deg=3.0, tilt_toward="y", seed=77
    )
    capture = load_capture_csv(other)
    raw = settled_means_g(capture)
    corrected = cal.apply(raw)
    true = np.array([0.0, np.sin(np.deg2rad(3.0)), -np.cos(np.deg2rad(3.0))])
    assert abs(np.linalg.norm(raw) - 1.0) > 0.03  # raw is visibly off
    np.testing.assert_allclose(corrected, true, atol=5e-4)


def test_summarize_with_calibration_corrects_only_when_asked(tmp_path):
    gains, offsets_mg = (1.0, 1.0, 1.04), (0.0, 0.0, 20.0)
    capture = load_capture_csv(write_capture(tmp_path, "flip-zup", gains, offsets_mg, seed=5))
    cal = Calibration(gains, tuple(o / 1e3 for o in offsets_mg), "d", "s", "SYNTHETIC")
    raw = summarize(capture)
    corrected = summarize(capture, calibration=cal)
    assert raw["z_mean_g"] == pytest.approx(1.06, abs=1e-3)  # 1.04 x 1 g + 0.020
    assert corrected["z_mean_g"] == pytest.approx(1.0, abs=1e-3)
    # Gain divides the noise; the offset does not touch it.
    assert corrected["z_noise_ug_rthz"] == pytest.approx(raw["z_noise_ug_rthz"] / 1.04, rel=0.01)
    assert corrected["x_noise_ug_rthz"] == raw["x_noise_ug_rthz"]
    assert raw["gravity_g"] == summarize(capture)["gravity_g"]  # raw unchanged by the call


# --- scripts --------------------------------------------------------------------


def test_analyze_script_shows_raw_and_corrected(tmp_path, capsys):
    gains, offsets_mg = (1.0, 1.0, 1.04), (0.0, 0.0, 0.0)
    capture_path = write_capture(tmp_path, "flip-zup", gains, offsets_mg, seed=9)
    cal_path = _write_calibration(tmp_path / "cal.json", gains, offsets_mg)
    script = _load_script("analyze_adxl355")
    out = tmp_path / "out"
    code = script.main([
        str(capture_path), "--out-dir", str(out),
        "--calibrated", "--calibration-file", str(cal_path),
    ])
    printed = capsys.readouterr().out
    assert "value               raw  corrected" in printed
    assert "Checks above use raw values" in printed
    with (out / "summary.csv").open() as handle:
        row = next(csv.DictReader(handle))
    assert row["calibration"].startswith("cal.json")
    assert float(row["z_mean_g"]) == pytest.approx(1.04, abs=1e-3)
    assert float(row["corrected_z_mean_g"]) == pytest.approx(1.0, abs=1e-3)
    assert float(row["corrected_gravity_g"]) == pytest.approx(1.0, abs=1e-3)
    assert code == 0  # raw gravity 1.04 is inside the 0.92-1.08 check


def test_analyze_script_without_flag_stays_raw(tmp_path):
    capture_path = write_capture(tmp_path, "flip-zup", (1.0, 1.0, 1.04), (0.0, 0.0, 0.0), seed=9)
    script = _load_script("analyze_adxl355")
    out = tmp_path / "out"
    script.main([str(capture_path), "--out-dir", str(out)])
    with (out / "summary.csv").open() as handle:
        row = next(csv.DictReader(handle))
    assert row["calibration"] == "none (raw)"
    assert not any(key.startswith("corrected_") for key in row)


@pytest.mark.parametrize("script_name", ["analyze_adxl355", "exhaust_baseline"])
def test_scripts_stop_on_a_bad_calibration_file(tmp_path, script_name, capsys):
    bad = _write_calibration(tmp_path / "bad.json", (1.0, 1.0, 1.5), (0, 0, 0))
    script = _load_script(script_name)
    code = script.main(
        [str(tmp_path / "unused.csv"), "--calibrated", "--calibration-file", str(bad)]
    )
    assert code == 1
    assert "z gain" in capsys.readouterr().out


# --- MEASURED regression ----------------------------------------------------------


@pytest.mark.parametrize(
    "date, names",
    [
        ("20261130", ["2220_*xup", "2222_*xdown", "2237_*yup", "2241_*ydown", "2243_*zup",
                      "2245_*zdown"]),
        ("20261203", ["0015_*xup", "0018_*xdown", "0021_*yup", "0025_*ydown", "0001_*zup",
                      "0013_*zdown"]),
    ],
)
def test_stored_calibration_brings_the_measured_flip_sets_to_one_g(date, names):
    """MEASURED captures: corrected |g| was 1.0001-1.0011 in both results docs."""
    files = [next(iter(sorted(RAW.glob(f"{date}-{name}_*.csv"))), None) for name in names]
    if any(path is None for path in files):
        pytest.skip(f"{date} flip captures not in this checkout")
    cal = load_calibration()
    for path in files:
        raw = settled_means_g(load_capture_csv(path))
        corrected = float(np.linalg.norm(cal.apply(raw)))
        assert 0.9995 <= corrected <= 1.0015, path.name
