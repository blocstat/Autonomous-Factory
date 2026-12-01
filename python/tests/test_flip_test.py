"""SYNTHETIC tests for the ADXL355 six-position flip test.

Every capture is generated here and written under tmp_path with the header
note "SYNTHETIC test data, not a measurement". Nothing in this module is a
measurement, and nothing is written under data/measured/.
"""

from __future__ import annotations

import csv
import importlib.util
from pathlib import Path

import numpy as np
import pytest

from af_signal.adxl355_stream import (
    Capture,
    StreamParser,
    build_frame,
    encode_sets,
    estimate_odr_hz,
    write_capture_csv,
)
from af_signal.flip_test import (
    CROSS_AXIS_MAX_G,
    GAIN_MAX,
    GAIN_MIN,
    POSITIONS,
    RAW_G_MAX,
    RAW_G_MIN,
    STEADINESS_CHECK_MG,
    VERTICAL_ABS_MAX_G,
    VERTICAL_ABS_MIN_G,
    analyse,
    load_positions,
)

ROOT = Path(__file__).resolve().parents[1]

# About the rate measured on this board, not the nominal 4,000 Hz.
ODR_HZ = 4010.3
# Two seconds: long enough for summarize() after SETTLE_S, short enough to stay fast.
N_SAMPLES = 8020
LSB_PER_G = 256000.0
NOISE_UG_PER_RTHZ = 20.0


def _load_script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _true_g(axis: str, sign: int, tilt_deg: float, toward: str) -> np.ndarray:
    """Unit gravity in the sensor frame. ``tilt_deg`` leans toward ``toward``."""
    vector = np.zeros(3)
    vertical = "xyz".index(axis)
    vector[vertical] = sign * np.cos(np.deg2rad(tilt_deg))
    if tilt_deg != 0.0:
        other = "xyz".index(toward)
        if other == vertical:
            raise ValueError("tilt must lean toward a different axis")
        vector[other] = np.sin(np.deg2rad(tilt_deg))
    return vector


def _counts(
    true_g: np.ndarray,
    gains: np.ndarray,
    offset_g: np.ndarray,
    n: int,
    seed: int,
) -> np.ndarray:
    """SYNTHETIC counts: gain and offset, then white noise at about 20 ug/sqrt(Hz)."""
    rng = np.random.default_rng(seed)
    sd_g = NOISE_UG_PER_RTHZ * 1e-6 * np.sqrt(ODR_HZ / 2.0)
    reading = gains * true_g + offset_g
    noisy = reading + sd_g * rng.normal(size=(n, 3))
    return np.rint(noisy * LSB_PER_G).astype(np.int64)


def _parsed(counts: np.ndarray, skip_frames: tuple[int, ...] = ()) -> tuple[Capture, float, int]:
    """Parse a SYNTHETIC stream built the way the firmware sends frames."""
    parts = [
        b"AF,id,devid_ad=0xAD,devid_mst=0x1D,partid=0xED,revid=0x01,result=PASS\n",
        b"AF,stream,version=1,odr_hz=4000,lpf_hz=1000,range_g=2,lsb_per_g=256000,"
        b"sets_per_frame=16,start_us=500000\n",
    ]
    per_frame = 16
    for number, first in enumerate(range(0, counts.shape[0], per_frame)):
        chunk = counts[first:first + per_frame]
        if number not in skip_frames:
            parts.append(build_frame(number, first, encode_sets(chunk)))
    # Two status lines, one second apart at ODR_HZ, so the header can carry a rate.
    # Placed after the frames; the flip-test checks read the counters, not the timing.
    for sets in (int(ODR_HZ), int(ODR_HZ) * 2):
        uptime = int(round(sets / ODR_HZ * 1e6))
        parts.append(
            f"AF,status,uptime_us={uptime},sets={sets},fifo_overruns=0,"
            f"dropped_words=0,spi_errors=0,temp_c=26.10\n".encode()
        )
    parser = StreamParser()
    capture = Capture()
    for event in parser.feed(b"".join(parts)):
        capture.add(event)
    odr = estimate_odr_hz(capture.status_lines())
    if odr is None:
        raise RuntimeError("SYNTHETIC stream did not produce two status lines")
    return capture, odr, parser.crc_errors


def write_capture(
    directory: Path,
    true_position: str,
    gains: tuple[float, float, float],
    offsets_mg: tuple[float, float, float],
    *,
    tilt_deg: float = 0.0,
    tilt_toward: str | None = None,
    header_condition: str | None = None,
    skip_frames: tuple[int, ...] = (),
    repeat: int = 1,
    seed: int = 1,
) -> Path:
    """Write one SYNTHETIC flip capture. ``true_position`` sets the gravity vector."""
    axis = true_position[5]
    sign = 1 if true_position.endswith("up") else -1
    toward = tilt_toward if tilt_toward is not None else {"x": "y", "y": "z", "z": "x"}[axis]
    counts = _counts(
        _true_g(axis, sign, tilt_deg, toward),
        np.array(gains, dtype=np.float64),
        np.array(offsets_mg, dtype=np.float64) / 1e3,
        N_SAMPLES,
        seed,
    )
    capture, odr, crc_errors = _parsed(counts, skip_frames)
    condition = header_condition or true_position
    header = {
        "note": "SYNTHETIC test data, not a measurement",
        "condition": condition,
        "mount": "synthetic-block",
        "odr_estimate_hz": f"{odr:.2f}",
        "crc_errors": str(crc_errors),
    }
    path = directory / f"20260101-1200_adxl355_{condition}_synthetic-block_r{repeat}.csv"
    write_capture_csv(path, capture, header)
    return path


def write_flip_set(
    directory: Path,
    gains: tuple[float, float, float] = (1.0, 1.0, 1.0),
    offsets_mg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    tilt_deg: dict[str, float] | None = None,
    header_condition: dict[str, str] | None = None,
    skip_frames: dict[str, tuple[int, ...]] | None = None,
) -> list[Path]:
    """Six SYNTHETIC captures, one per position, each tilted by at most the given angle."""
    directory.mkdir(parents=True, exist_ok=True)
    tilt_deg = tilt_deg or {}
    header_condition = header_condition or {}
    skip_frames = skip_frames or {}
    paths = []
    for index, position in enumerate(POSITIONS):
        paths.append(
            write_capture(
                directory,
                position,
                gains,
                offsets_mg,
                tilt_deg=tilt_deg.get(position, 0.0),
                header_condition=header_condition.get(position),
                skip_frames=skip_frames.get(position, ()),
                seed=1000 + index,
            )
        )
    return paths


# Tilts of 1 degree or less, one value per position. Used by the known-answer tests.
_SMALL_TILTS = {
    "flip-xup": 1.0,
    "flip-xdown": 0.8,
    "flip-yup": 0.6,
    "flip-ydown": 0.4,
    "flip-zup": 0.9,
    "flip-zdown": 0.5,
}


@pytest.fixture(scope="module")
def known_report(tmp_path_factory):
    """Gains (1, 0.990, 1.012) and offsets (+5, -12, +20) mg, with small tilts."""
    directory = tmp_path_factory.mktemp("known")
    paths = write_flip_set(
        directory,
        gains=(1.0, 0.990, 1.012),
        offsets_mg=(5.0, -12.0, 20.0),
        tilt_deg=_SMALL_TILTS,
    )
    return analyse(load_positions(paths))


def test_provisional_limits_match_the_stated_defaults():
    assert (VERTICAL_ABS_MIN_G, VERTICAL_ABS_MAX_G) == (0.98, 1.02)
    assert (GAIN_MIN, GAIN_MAX) == (0.98, 1.02)
    assert CROSS_AXIS_MAX_G == 0.05
    assert (RAW_G_MIN, RAW_G_MAX) == (0.98, 1.02)
    assert STEADINESS_CHECK_MG == 5.0


def test_known_gains_and_offsets_are_recovered(known_report):
    # This set can fail the provisional vertical window. The numbers are the check.
    expected_gain = {"x": 1.0, "y": 0.990, "z": 1.012}
    expected_offset_mg = {"x": 5.0, "y": -12.0, "z": 20.0}
    for row in known_report.axes:
        assert row.gain == pytest.approx(expected_gain[row.axis], abs=0.0005)
        assert row.offset_mg == pytest.approx(expected_offset_mg[row.axis], abs=0.5)
        assert row.lsb_per_g == pytest.approx(LSB_PER_G * expected_gain[row.axis], abs=0.0005 * LSB_PER_G)


def test_corrected_gravity_is_one_in_every_position(known_report):
    assert len(known_report.captures) == 6
    for row in known_report.captures:
        assert row.corrected_g == pytest.approx(1.0, abs=0.001)


def test_low_gain_fails_that_axis_only(tmp_path):
    report = analyse(
        load_positions(write_flip_set(tmp_path, gains=(0.96, 1.0, 1.0)))
    )
    by_axis = {row.axis: row.result for row in report.axes}
    assert by_axis == {"x": "FAIL", "y": "PASS", "z": "PASS"}
    by_position = {row.position: row.result for row in report.captures}
    assert by_position["flip-xup"] == "FAIL"
    assert by_position["flip-xdown"] == "FAIL"
    for position in ("flip-yup", "flip-ydown", "flip-zup", "flip-zdown"):
        assert by_position[position] == "PASS"
    assert report.overall == "FAIL"


def test_four_degree_tilt_fails_the_cross_axis_rule(tmp_path):
    report = analyse(
        load_positions(write_flip_set(tmp_path, tilt_deg={"flip-xup": 4.0}))
    )
    tilted = next(row for row in report.captures if row.position == "flip-xup")
    cross = {name: value for name, value in tilted.cross}
    assert cross["y"] == pytest.approx(np.sin(np.deg2rad(4.0)), abs=0.002)
    assert tilted.cross_result == "FAIL"
    assert tilted.vertical_result == "PASS"
    assert tilted.raw_g_result == "PASS"
    others = [row for row in report.captures if row.position != "flip-xup"]
    assert all(row.cross_result == "PASS" for row in others)
    assert report.overall == "FAIL"


def test_missing_position_names_the_position(tmp_path):
    paths = [path for path in write_flip_set(tmp_path) if "_flip-yup_" not in path.name]
    with pytest.raises(ValueError, match="missing position flip-yup"):
        load_positions(paths)


def test_duplicated_position_names_the_position(tmp_path):
    paths = write_flip_set(tmp_path)
    extra = write_capture(tmp_path, "flip-xup", (1.0, 1.0, 1.0), (0.0, 0.0, 0.0), repeat=2, seed=7)
    with pytest.raises(ValueError, match="duplicated position flip-xup"):
        load_positions(paths + [extra])


def test_swapped_labels_are_reported_and_not_fixed(tmp_path):
    paths = write_flip_set(
        tmp_path,
        header_condition={"flip-xup": "flip-xdown", "flip-xdown": "flip-xup"},
    )
    with pytest.raises(ValueError, match="position label looks wrong"):
        load_positions(paths)


def test_lost_frame_fails_the_data_path_only(tmp_path):
    report = analyse(
        load_positions(write_flip_set(tmp_path, skip_frames={"flip-zup": (100,)}))
    )
    by_position = {row.position: row for row in report.captures}
    broken = by_position["flip-zup"]
    assert broken.data_path == "FAIL"
    assert "missing sets" in broken.data_path_detail
    assert broken.vertical_result == "PASS"
    for position, row in by_position.items():
        if position != "flip-zup":
            assert row.data_path == "PASS"
            assert row.result == "PASS"
    assert report.overall == "FAIL"


def test_script_passes_and_writes_six_plus_three_rows(tmp_path, capsys):
    paths = write_flip_set(tmp_path, offsets_mg=(3.0, -4.0, 6.0))
    script = _load_script("flip_test")
    out_dir = tmp_path / "out"
    code = script.main([str(path) for path in paths] + ["--out-dir", str(out_dir)])
    assert code == 0
    output = capsys.readouterr().out
    assert "data_origin: adxl355, uncalibrated input" in output
    assert "SYNTHETIC test data, not a measurement" in output
    assert "OVERALL: PASS" in output
    assert "Limits are provisional and not yet pre-registered." in output
    summary = out_dir / "flip_test_summary.csv"
    assert summary.is_file()
    rows = list(csv.DictReader(summary.open(encoding="utf-8")))
    # Layout: six capture rows, then three axis rows. See summary_rows().
    assert [row["record"] for row in rows] == ["capture"] * 6 + ["axis"] * 3
    assert [row["position"] for row in rows[:6]] == list(POSITIONS)
    assert [row["axis"] for row in rows[6:]] == ["x", "y", "z"]
    assert all(row["data_origin"] == "adxl355" for row in rows)
    assert all(row["calibration"] == "uncalibrated input" for row in rows)
    assert all(row["limits"] == "provisional, not pre-registered" for row in rows)
