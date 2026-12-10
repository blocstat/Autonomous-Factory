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

from datetime import datetime, timedelta

from af_signal.adxl355_stream import DATA_ORIGIN_ADXL355, Capture, Frame, write_capture_csv
from af_signal.product_report import (
    BRAND,
    DISCLAIMER,
    IntegrityRow,
    LineLevels,
    ReportModel,
    describe_indicator,
    executive_text,
    interpolate_asd,
    seating_equal_z,
    spectrum_markers,
    spectrum_series,
)
from af_signal.visit_compare import (
    BANDS,
    BROADBAND,
    CHANGED,
    NO_VERDICT,
    WITHIN,
    CaptureMeasures,
    VisitSummary,
    compare,
)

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
    assert "lower than visit 1" in html
    assert "inside the pre-registered band" in html
    assert "not a diagnosed fault" in html
    assert "own frequency grid" in html
    assert "unchanged" not in html.lower()
    assert "dropped to" not in html.lower()
    assert "+1.038" in html
    assert "Résumé (français)" in html
    assert "inférieur à la visite 1" in html
    assert "per-capture means" in html
    assert "A planned evening visit 3, with the same rule, will help separate these possible causes." in html
    assert "Une 3e visite prévue en soirée, avec la même règle, aidera à séparer ces causes possibles." in html
    french = html.split("Résumé (français)", 1)[1].split("<h2>Asset overview</h2>", 1)[0]
    for english_hyp in (
        "Morning visit (visit 2) vs evening visit",
        "Outdoor air about",
        "Building elevator back in service",
    ):
        assert english_hyp not in french
    assert "Ascenseur de l" in french
    opening = html.split("<h2>Executive summary</h2>", 1)[1].split("</p>", 1)[0]
    for banned in ("remount spread", "pre-registered", "band", "1×", "3×", "asd", "raw", "hz",
                   "improved", "better", "worse", "healthier"):
        assert banned not in opening.lower()
    assert "about one third" in opening
    assert "did not change" in opening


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
    lowered = html.lower()
    assert "unchanged" not in lowered
    assert "dropped to" not in lowered
    assert "decreased" not in lowered
    assert "magnet turned about 2°" not in html
    assert "+1.038" not in html
    assert "elevator" not in lowered
    assert "not applied to this input set" in html
    assert "planned evening visit 3" not in html
    assert "3e visite" not in html
    opening = html.split("<h2>Executive summary</h2>", 1)[1].split("</p>", 1)[0]
    assert "chang" not in opening.lower()
    for banned in ("remount spread", "pre-registered", "band", "1×", "3×", "asd", "raw", "hz",
                   "improved", "better", "worse", "healthier"):
        assert banned not in opening.lower()


# ---------------------------------------------------------------- narrative fixtures

T0 = datetime(2026, 12, 6, 18, 0)
BASE_Z = {"1x": 0.033, "3x": 0.032, "240+1x": 0.206, BROADBAND: 0.271, "240": 0.115}
MEAN_G = (1.02, -0.01, 0.015)
VISIT1_CONDITIONS = (["steady"] * 3 + ["steady-long"] + ["remount"] * 4 + ["wall-ref"] * 2
                     + ["steady"] * 6)
VISIT2_CONDITIONS = ["steady"] * 3 + ["remount"] * 4 + ["steady"] * 3


def _fake(i, condition, speed=28.65, scale=None, mean_g=MEAN_G):
    scale = scale or {}
    levels = {m: (v * 0.2, v * 0.5, v * scale.get(m, 1.0)) for m, v in BASE_Z.items()}
    return CaptureMeasures(
        name=f"c{i}_{condition}", condition=condition, time=T0 + timedelta(minutes=i),
        speed_hz=speed, levels=levels, mean_g=mean_g, problems=(), temp_c=19.0,
    )


def _visit(conditions, start, **kw):
    return [_fake(start + i, c, **kw) for i, c in enumerate(conditions)]


def _report_model(result, **kw) -> ReportModel:
    return ReportModel(
        asset_name="fixture",
        visit1_label="Visit 1",
        visit2_label="Visit 2",
        visit1_dates="t1",
        visit2_dates="t2",
        sensor="fixture",
        odr_range_hz="unavailable",
        speed_hz=float("nan"),
        speed_rpm=float("nan"),
        blade_count=3,
        bpf_hz=float("nan"),
        capture_ids_visit1=("a",),
        capture_ids_visit2=("b",),
        comparison=result,
        integrity=kw.get("integrity", ()),
        line_levels=LineLevels({}, {}, {}),
        spectrum_png_b64=None,
        spectrum_caption="unavailable",
        plate_temp_range_c="unavailable",
        seating_note="n/a",
        git_commit="test",
        generated_at="test",
        data_origin=kw.get("data_origin", "synthetic"),
        context_applies=kw.get("context_applies", False),
        site_hypotheses=kw.get("site_hypotheses", ()),
    )


def _row(**kw) -> IntegrityRow:
    base = dict(
        name="c.csv", visit="Visit 1", condition="steady", odr_hz=4010.0,
        missing_sets="0", crc_errors="0", frames_flagged_overrun="0",
        frames_flagged_dropped="0", fifo_overruns="0", dropped_words="0",
        spi_errors="0", sensor_values="PASS", mount_note="within limit",
        plate_temp_c=None, kept=True,
    )
    base.update(kw)
    return IntegrityRow(**base)


def test_changed_narrative_uses_computed_ratios_in_both_languages():
    ref = _visit(VISIT1_CONDITIONS, 0)
    later = _visit(VISIT2_CONDITIONS, 100, scale={"240+1x": 0.35, "1x": 1.02, "3x": 1.02})
    result = compare(ref, later)
    assert result.verdict == CHANGED
    model = _report_model(result, context_applies=False)
    en = executive_text(model, "en")
    fr = executive_text(model, "fr")
    assert "CHANGED BEYOND REMOUNT SPREAD" in en
    assert "CHANGED BEYOND REMOUNT SPREAD" in fr
    assert "not a diagnosed fault" in en
    assert "pas un diagnostic de panne" in fr
    assert "Electrical-related component" in en
    assert "lower than visit 1" in en
    assert "outside the pre-registered band" in en
    assert "Rotational vibration amplitude" in en
    assert "inside the pre-registered band" in en
    assert "Rotational speed (shaft rate, not the 1× vibration amplitude)" in en
    for banned in ("unchanged", "dropped", "decreased"):
        assert banned not in en.lower()
    assert "inférieur à la visite 1" in fr
    assert "dans la bande préenregistrée" in fr
    assert "hors de la bande préenregistrée" in fr
    assert "tomb" not in fr.lower()
    en_ratios = set(__import__("re").findall(r"\d+\.\d+×", en))
    fr_ratios = set(__import__("re").findall(r"\d+\.\d+×", fr))
    assert en_ratios and en_ratios == fr_ratios
    assert "not applied to this input set" in en
    assert "elevator" not in en.lower()


def test_within_narrative_does_not_claim_a_change():
    ref = _visit(VISIT1_CONDITIONS, 0)
    later = _visit(VISIT2_CONDITIONS, 100)
    result = compare(ref, later)
    assert result.verdict == WITHIN
    text = executive_text(_report_model(result), "en")
    french = executive_text(_report_model(result), "fr")
    assert "WITHIN REMOUNT SPREAD" in text
    assert "WITHIN REMOUNT SPREAD" in french
    assert "outside the pre-registered band" not in text
    assert "lower than visit 1" not in text
    assert "higher than visit 1" not in text
    for banned in ("unchanged", "dropped", "decreased"):
        assert banned not in text.lower()
    assert "hors de la bande" not in french
    assert "inférieur" not in french
    assert "supérieur" not in french
    assert "shaft rate, not the 1×" in text


def test_no_verdict_has_no_actionable_level_conclusion():
    ref = _visit(VISIT1_CONDITIONS, 0)
    later = _visit(VISIT2_CONDITIONS, 100, speed=19.0)
    result = compare(ref, later)
    assert result.verdict == NO_VERDICT
    text = executive_text(_report_model(result), "en")
    french = executive_text(_report_model(result), "fr")
    assert "NO VERDICT" in text and "NO VERDICT" in french
    assert "not an engineering conclusion" in text
    assert "not actionable" in text
    assert "pas une conclusion technique" in french
    assert "outside the pre-registered band" not in text
    assert "lower than visit 1" not in text
    assert "inside the pre-registered band" not in text
    assert "dans la bande préenregistrée" not in french
    assert "does not diagnose a fault" in text


def test_missing_speed_is_not_replaced():
    ref = _visit(VISIT1_CONDITIONS, 0)
    later = _visit(VISIT2_CONDITIONS, 100, speed=float("nan"))
    result = compare(ref, later)
    assert result.verdict == NO_VERDICT
    text = executive_text(_report_model(result), "en")
    assert "Rotational speed: unavailable" in text
    assert "No substitute speed is used" in text
    assert "28.64" not in text
    markers = spectrum_markers(float("nan"), 3)
    names = [name for name, _hz in markers]
    assert "240 Hz" in names
    assert "1×" not in names
    assert "BPF" not in names
    assert "240+1×" not in names
    assert all(abs(hz - 28.64) > 1 for _name, hz in markers)


def test_unavailable_indicator_is_not_a_finding():
    sentence = describe_indicator("1x", float("nan"), BANDS["1x"], "en")
    assert "unavailable" in sentence
    assert "Not stated as a finding" in sentence
    assert "0.00×" not in sentence
    row = _row(missing_sets="unavailable", crc_errors="unavailable", sensor_values="invalid capture")
    from af_signal.product_report import describe_integrity
    summary = describe_integrity((row,), "en")
    assert "unavailable" in summary
    assert "invalid" in summary


def test_spectrum_alignment_uses_each_frequency_grid():
    freqs_a = np.linspace(0.0, 200.0, 201)  # 1 Hz bins
    asd_a = np.exp(-0.5 * ((freqs_a - 100.0) / 1.5) ** 2)
    freqs_b = np.linspace(0.0, 200.0, 401)  # 0.5 Hz bins, different length
    asd_b = np.exp(-0.5 * ((freqs_b - 80.0) / 1.5) ** 2)
    f1, a1, f2, a2 = spectrum_series(freqs_a, asd_a, freqs_b, asd_b)
    assert f1.size == 201 and f2.size == 401
    assert f1[int(np.argmax(a1))] == pytest.approx(100.0)
    assert f2[int(np.argmax(a2))] == pytest.approx(80.0)
    # Truncating the longer series onto the shorter index grid moves the peak.
    truncated_hz = float(freqs_a[int(np.argmax(asd_b[: freqs_a.size]))])
    assert abs(truncated_hz - 80.0) > 5.0
    aligned = interpolate_asd(freqs_b, asd_b, freqs_a)
    assert float(freqs_a[int(np.nanargmax(aligned))]) == pytest.approx(80.0, abs=0.6)


def test_seating_equal_weight_not_capture_count():
    def cap(i, z):
        return CaptureMeasures(
            name=f"s{i}", condition="steady", time=T0 + timedelta(minutes=i),
            speed_hz=28.6, levels={"240": (0.0, 0.0, z)}, mean_g=MEAN_G,
        )
    summary = VisitSummary(
        seatings={0: [cap(0, 0.10)], 1: [cap(1, 0.40), cap(2, 0.40), cap(3, 0.40)]},
        left_out=[],
        speed_hz=28.6,
        level_z={},
        seating_level_z={},
        seating_speed_hz=[28.6, 28.6],
        mean_g=np.array(MEAN_G),
        temp_c=float("nan"),
    )
    assert seating_equal_z(summary, "240") == pytest.approx(0.25)
    capture_median = float(np.median([0.10, 0.40, 0.40, 0.40]))
    assert capture_median == pytest.approx(0.40)
    assert seating_equal_z(summary, "missing") != pytest.approx(0.40)


def test_synthetic_report_is_not_labelled_measured(tmp_path: Path):
    path = tmp_path / "syn.csv"
    _synthetic_capture(path)
    sys.path.insert(0, str(SCRIPTS))
    from product_demonstrator import _origin_label
    from af_signal.product_report import render_html

    assert _origin_label([path]) == "synthetic"
    ref = _visit(VISIT1_CONDITIONS, 0)
    later = _visit(VISIT2_CONDITIONS, 100)
    model = _report_model(compare(ref, later), data_origin="synthetic", context_applies=False)
    html = render_html(model)
    assert "data origin: synthetic fixture" in html
    assert "not measured machine data" in html
    assert "data origin: measured ADXL355" not in html
    assert "elevator" not in html.lower()
    assert "+1.038" not in html

    out = tmp_path / "should-not-exist.html"
    proc = _run([
        "--repo-root", str(REPO),
        "--ref", str(path),
        "--new", str(path),
        "--output", str(out),
    ])
    assert proc.returncode == 1
    assert "too short" in proc.stderr.lower() or "invalid" in proc.stderr.lower()
    assert not out.exists()
