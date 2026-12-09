"""Tests for Product Demonstrator V0.1 (presentation over existing visit compare).

Measured-data tests skip if exhaust-plate captures are not in the checkout.
Synthetic / fixture tests never invent machine results: they only check
ingestion, missing/invalid handling, HTML structure and units.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from af_signal.adxl355_stream import DATA_ORIGIN_ADXL355, Capture, Frame, write_capture_csv
from af_signal.product_report import DISCLAIMER, BRAND
from af_signal.visit_compare import CHANGED, WITHIN

REPO = Path(__file__).resolve().parents[2]
RAW = REPO / "data" / "measured" / "adxl355" / "raw"
SCRIPTS = REPO / "python" / "scripts"
SCRIPT = SCRIPTS / "product_demonstrator.py"
COMPARE = SCRIPTS / "exhaust_visit_compare.py"


def _run(args: list[str], cwd: Path = REPO) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
    )


def _synthetic_capture(path: Path, *, condition: str = "steady", bad: bool = False) -> None:
    """Write a tiny ADXL355-looking CSV. Labelled measured-format; for loader tests only."""
    n = 4000
    rng = np.random.default_rng(0)
    counts = (rng.normal(0, 50, size=(n, 3))).astype(np.int32)
    counts[:, 0] += 256000  # ~1 g on x
    if bad:
        # Not an ADXL355 file: missing data_origin / wrong header for load_capture_csv.
        path.write_text("index,x_raw,y_raw,z_raw\n0,1,2,3\n", encoding="utf-8")
        return
    capture = Capture()
    frame = Frame(sequence=0, first_index=0, flags=0, counts=counts)
    capture.add(frame)
    capture.add(
        "AF,status,uptime_us=1000000,sets=4000,fifo_overruns=0,"
        "dropped_words=0,spi_errors=0,temp_c=20.0"
    )
    header = {
        "sensor": "ADXL355 synthetic fixture for product_demonstrator tests",
        "captured_at": "2026-11-29T18:00:00-05:00",
        "condition": condition,
        "mount": "exhaust-plate",
        "repeat": "1",
        "odr_estimate_hz": "4010.0",
        "crc_errors": "0",
        "skipped_bytes": "0",
        "frames": "1",
        "missing_sets": "0",
        "sequence_gaps": "0",
        "restarts": "0",
        "frames_flagged_overrun": "0",
        "frames_flagged_dropped": "0",
    }
    write_capture_csv(path, capture, header)
    # Ensure data_origin line is present (write_capture_csv adds it).
    text = path.read_text(encoding="utf-8")
    assert f"data_origin: {DATA_ORIGIN_ADXL355}" in text


def test_missing_file_fails_report_generation(tmp_path: Path):
    out = tmp_path / "report.html"
    missing = tmp_path / "no_such_capture.csv"
    proc = _run([
        "--repo-root", str(REPO),
        "--ref", str(missing),
        "--new", str(missing),
        "--output", str(out),
    ])
    assert proc.returncode == 1
    assert "missing" in proc.stderr.lower() or "missing" in proc.stdout.lower()
    assert not out.exists()


def test_invalid_capture_fails_report_generation(tmp_path: Path):
    bad = tmp_path / "bad.csv"
    _synthetic_capture(bad, bad=True)
    out = tmp_path / "report.html"
    proc = _run([
        "--repo-root", str(REPO),
        "--ref", str(bad),
        "--new", str(bad),
        "--output", str(out),
    ])
    assert proc.returncode == 1
    assert "invalid" in proc.stderr.lower() or "not an adxl355" in proc.stderr.lower() or "error" in proc.stderr.lower()
    assert not out.exists()


def test_disclaimer_and_brand_constants():
    assert "Research prototype" in DISCLAIMER
    assert "Not a certified diagnostic" in DISCLAIMER
    assert BRAND == "The Autonomous Factory Company"


@pytest.mark.skipif(
    len(list(RAW.glob("20261129-*_exhaust-plate_*.csv*"))) != 16
    or len(list(RAW.glob("20261208-*_exhaust-plate_*.csv*"))) != 11,
    reason="exhaust visit 1/2 captures not in this checkout",
)
def test_measured_ingestion_and_report_builds(tmp_path: Path):
    out = tmp_path / "product_demonstrator_exhaust_v01.html"
    proc = _run([
        "--repo-root", str(REPO),
        "--output", str(out),
    ])
    assert proc.returncode == 0, proc.stderr
    assert out.exists()
    html = out.read_text(encoding="utf-8")
    assert BRAND in html
    assert DISCLAIMER in html
    assert CHANGED in html
    assert "data:image/png;base64," in html
    # Provenance: capture file IDs present
    assert "20261129" in html and "20261208" in html
    assert "exhaust-plate" in html
    # Units
    assert " mg" in html
    assert " Hz" in html
    assert "g / √Hz" in html or "g/√Hz" in html
    # Mandatory disclosures
    assert "RAW" in html
    assert "offset" in html.lower() or "not applied" in html.lower()
    assert "provisional" in html.lower()
    # Offline: no external script/link resources
    assert "<script src=" not in html
    assert "<link " not in html
    assert "cdn." not in html.lower()


@pytest.mark.skipif(
    len(list(RAW.glob("20261129-*_exhaust-plate_*.csv*"))) != 16
    or len(list(RAW.glob("20261208-*_exhaust-plate_*.csv*"))) != 11,
    reason="exhaust visit 1/2 captures not in this checkout",
)
def test_verdict_preserved_changed_exit_2():
    """Engineering comparison must still return CHANGED / exit 2; report stays separate."""
    ref = sorted(str(p) for p in RAW.glob("20261129-*_exhaust-plate_*.csv*"))
    new = sorted(str(p) for p in RAW.glob("20261208-*_exhaust-plate_*.csv*"))
    proc = subprocess.run(
        [sys.executable, str(COMPARE), "--ref", *ref, "--new", *new],
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 2
    assert CHANGED in proc.stdout

    # Report command succeeds even though comparison exit is 2.
    out = REPO / "data" / "measured" / "adxl355" / "out" / "_test_product_demonstrator.html"
    report = _run(["--repo-root", str(REPO), "--output", str(out)])
    assert report.returncode == 0
    assert CHANGED in out.read_text(encoding="utf-8")
    out.unlink(missing_ok=True)


@pytest.mark.skipif(
    len(list(RAW.glob("20261129-*_exhaust-plate_*.csv*"))) != 16,
    reason="visit-1 captures not in this checkout",
)
def test_visit1_against_itself_report_within(tmp_path: Path):
    ref = [str(p) for p in sorted(RAW.glob("20261129-*_exhaust-plate_*.csv*"))]
    out = tmp_path / "within.html"
    proc = _run([
        "--repo-root", str(REPO),
        "--ref", *ref,
        "--new", *ref,
        "--output", str(out),
        "--no-french",
    ])
    assert proc.returncode == 0
    html = out.read_text(encoding="utf-8")
    assert WITHIN in html
    assert "Résumé (français)" not in html
