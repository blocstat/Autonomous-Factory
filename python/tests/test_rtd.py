"""Tests for the PT100 / MAX31865 reader (af_signal.rtd) and rtd_report.py.

Resistance values are the IEC 60751 PT100 table. Every AF,rtd line and
capture here is SYNTHETIC, written by the test; none of it is a
measurement.
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest

from af_signal.adxl355_stream import Capture, Frame, write_capture_csv
from af_signal.rtd import (
    RtdReading,
    check_fault,
    check_ice,
    check_room,
    code_to_ohms,
    cvd_ohms,
    ohms_to_celsius,
    parse_rtd_lines,
    rtd_id,
    step_response,
    summarize,
    window,
)

IEC_TABLE = [(-100, 60.26), (-50, 80.31), (-20, 92.16), (0, 100.00), (20, 107.79),
             (25, 109.73), (40, 115.54), (100, 138.51), (200, 175.86)]


@pytest.mark.parametrize("t_c, ohms", IEC_TABLE)
def test_cvd_matches_iec_table(t_c, ohms):
    assert cvd_ohms(t_c) == pytest.approx(ohms, abs=0.006)
    assert ohms_to_celsius(ohms) == pytest.approx(t_c, abs=0.02)


def test_round_trip_and_bad_input():
    for t in np.arange(-100.0, 200.5, 0.5):
        assert ohms_to_celsius(cvd_ohms(t)) == pytest.approx(t, abs=1e-6)
    assert math.isnan(ohms_to_celsius(0.0))
    assert math.isnan(ohms_to_celsius(float("nan")))


def test_code_to_ohms_matches_firmware_known_answers():
    # Same values as firmware/test/host/test_max31865.cpp.
    assert code_to_ohms(7620) == pytest.approx(99.99390, abs=1e-4)
    assert code_to_ohms(1) == pytest.approx(0.013123, abs=1e-6)


def line(t_s, n, temp_c, fault=0, fault_bit=0, spi=0):
    """A SYNTHETIC AF,rtd line, built the way the firmware formats it."""
    if fault or fault_bit:
        code, ohms, temp = 32767, code_to_ohms(32767), "nan"
    else:
        ohms_exact = cvd_ohms(temp_c)
        code = int(round(ohms_exact / 430.0 * 32768))
        ohms = code_to_ohms(code)
        temp = f"{ohms_to_celsius(ohms):.3f}"
    return (f"AF,rtd,uptime_us={int(t_s * 1e6)},n={n},code={code},ohms={ohms:.3f},"
            f"temp_c={temp},fault=0x{fault:02X},fault_bit={fault_bit},spi_errors={spi}")


ID_LINE = ("AF,rtd_id,config=0x10,expected=0x10,r_ref_ohm=430.0,wires=3,filter_hz=60,"
           "mode=one_shot_1hz,result=PASS")


def test_parse_lines_and_id():
    lines = ["AF,status,uptime_us=1,sets=4", ID_LINE, line(0.575, 1, 21.0),
             line(1.575, 2, 21.01), "AF,rtd,garbled", line(2.575, 3, 0, fault=0x80)]
    readings = parse_rtd_lines(lines)
    assert len(readings) == 3
    assert readings[0].t_s == pytest.approx(0.575)
    assert readings[0].temp_c == pytest.approx(21.0, abs=0.02)
    assert readings[2].faulted and math.isnan(readings[2].temp_c)
    assert rtd_id(lines)["result"] == "PASS"
    assert rtd_id(["AF,status,x=1"]) is None


def test_summary_and_firmware_arithmetic_agree():
    readings = parse_rtd_lines([line(i, i + 1, 21.0 + 0.01 * (i % 3)) for i in range(60)])
    s = summarize(readings)
    assert s.n == 60 and s.n_fault == 0
    assert s.mean_c == pytest.approx(21.01, abs=0.02)
    assert s.max_code_mismatch_c < 0.001  # temp_c on the line printed to 3 decimals


def test_room_check():
    quiet = parse_rtd_lines([line(i, i + 1, 21.0) for i in range(120)])
    assert all(c.passed for c in check_room(summarize(window(quiet, last_s=60))))
    noisy = parse_rtd_lines([line(i, i + 1, 21.0 + (0.3 if i % 2 else 0)) for i in range(120)])
    assert not all(c.passed for c in check_room(summarize(window(noisy, last_s=60))))


def test_ice_check_limits():
    near = parse_rtd_lines([line(i, i + 1, 0.4) for i in range(150)])
    assert all(c.passed for c in check_ice(summarize(window(near, last_s=120))))
    off = parse_rtd_lines([line(i, i + 1, 1.3) for i in range(150)])
    assert not all(c.passed for c in check_ice(summarize(window(off, last_s=120))))


def test_window_last_seconds():
    readings = parse_rtd_lines([line(i, i + 1, 20.0) for i in range(200)])
    w = window(readings, last_s=60)
    assert w[0].t_s == pytest.approx(139.0) and w[-1].t_s == pytest.approx(199.0)


def test_fault_check():
    wire_out = parse_rtd_lines([line(i, i + 1, 0, fault=0x84) for i in range(10)])
    assert all(c.passed for c in check_fault(wire_out))
    clean = parse_rtd_lines([line(i, i + 1, 21.0) for i in range(10)])
    assert not all(c.passed for c in check_fault(clean))
    partly = parse_rtd_lines([line(0, 1, 21.0)] + [line(i, i + 1, 0, fault=0x84) for i in range(1, 10)])
    assert not all(c.passed for c in check_fault(partly))
    assert not all(c.passed for c in check_fault([]))


def test_step_response_first_order():
    # SYNTHETIC first-order step: 21 -> 35 degC from t = 20 s, tau = 8 s.
    tau, t_step = 8.0, 20.0
    lines = []
    for i in range(120):
        t = float(i)
        temp = 21.0 if t < t_step else 35.0 - 14.0 * math.exp(-(t - t_step) / tau)
        lines.append(line(t, i + 1, temp))
    step = step_response(parse_rtd_lines(lines))
    assert step is not None
    assert step.initial_c == pytest.approx(21.0, abs=0.05)
    assert step.final_c == pytest.approx(35.0, abs=0.1)
    # start is the first 1-s reading past 0.2 degC; 63 % arrives ~tau later.
    assert step.start_s == pytest.approx(21.0)
    assert 6.0 <= step.t63_s <= 9.0


def test_step_response_none_without_step():
    assert step_response(parse_rtd_lines([line(i, i + 1, 21.0) for i in range(60)])) is None


def load_script(name):
    path = Path(__file__).resolve().parents[1] / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def synthetic_capture(path: Path, rtd_lines: list[str]) -> Path:
    cap = Capture()
    cap.add("AF,stream,version=1,odr_hz=4000")
    cap.add(ID_LINE)
    cap.add(Frame(sequence=0, first_index=0, flags=0,
                  counts=np.zeros((16, 3), dtype=np.int32)))
    for text in rtd_lines:
        cap.add(text)
    write_capture_csv(path, cap, {"note": "SYNTHETIC test capture"})
    return path


def test_report_script_ice_pass_and_fail(tmp_path, capsys):
    report = load_script("rtd_report")
    good = synthetic_capture(tmp_path / "ice_ok.csv", [line(i, i + 1, 0.2) for i in range(150)])
    assert report.main([str(good), "--test", "ice", "--out-dir", str(tmp_path)]) == 0
    assert "RESULT: PASS" in capsys.readouterr().out
    bad = synthetic_capture(tmp_path / "ice_bad.csv", [line(i, i + 1, 2.0) for i in range(150)])
    assert report.main([str(bad), "--test", "ice", "--out-dir", str(tmp_path)]) == 1
    assert (tmp_path / "ice_bad_rtd.png").exists()


def test_report_script_without_rtd_firmware(tmp_path):
    report = load_script("rtd_report")
    cap = Capture()
    cap.add(Frame(sequence=0, first_index=0, flags=0, counts=np.zeros((16, 3), dtype=np.int32)))
    path = tmp_path / "old.csv"
    write_capture_csv(path, cap, {})
    assert report.main([str(path), "--out-dir", str(tmp_path)]) == 1
