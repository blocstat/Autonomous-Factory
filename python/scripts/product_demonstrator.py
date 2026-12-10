"""Build the Phase 1 Product Demonstrator V0.1 HTML report (one asset, two visits).

ONE command → ONE standalone, printable HTML report from repo measured data.
Analysis is delegated unchanged to ``exhaust_visit_compare.load`` and
``af_signal.visit_compare.compare``. Presentation lives in
``af_signal.product_report``.

Execution semantics:
  - Comparison exit codes 0 / 2 / 3 are valid engineering outcomes and do not
    prevent report generation.
  - This script exits 0 when the HTML report is written successfully.
  - Unexpected load/analysis/render failures exit non-zero and print the error.

Usage (from repository root):

    python python/scripts/product_demonstrator.py

Optional overrides:

    python python/scripts/product_demonstrator.py \\
        --ref data/measured/adxl355/raw/20261129-*_exhaust-plate_*.csv* \\
        --new data/measured/adxl355/raw/20261208-*_exhaust-plate_*.csv* \\
        --output data/measured/adxl355/out/product_demonstrator_exhaust_v01.html
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from af_signal.adxl355_noise import sensor_value_problems  # noqa: E402
from af_signal.adxl355_stream import LSB_PER_G, load_capture_csv, parse_text_line  # noqa: E402
from af_signal.product_report import (  # noqa: E402
    IntegrityRow,
    LineLevels,
    ReportModel,
    default_analysis_notes,
    default_limitations,
    default_site_hypotheses,
    render_html,
    seating_equal_z,
    spectrum_markers,
    spectrum_png_base64,
)
from af_signal.rtd import parse_rtd_lines  # noqa: E402
from af_signal.visit_compare import (  # noqa: E402
    BANDS,
    compare,
)
from af_signal.weight_test import spectrum  # noqa: E402
from exhaust_visit_compare import EXIT, load  # noqa: E402

DEFAULT_REF_GLOB = "data/measured/adxl355/raw/20261129-*_exhaust-plate_*.csv*"
DEFAULT_NEW_GLOB = "data/measured/adxl355/raw/20261208-*_exhaust-plate_*.csv*"
DEFAULT_OUTPUT = "data/measured/adxl355/out/product_demonstrator_exhaust_v01.html"
BLADE_COUNT = 3


def _expand(patterns: list[str], repo: Path) -> list[Path]:
    """Expand path globs relative to ``repo``. Exact missing paths are kept for errors."""
    paths: list[Path] = []
    for pattern in patterns:
        raw = Path(pattern)
        if any(ch in pattern for ch in "*?[]"):
            matched = sorted(raw.parent.glob(raw.name)) if raw.is_absolute() else sorted(repo.glob(pattern))
            paths.extend(matched)
            continue
        path = raw if raw.is_absolute() else (repo / raw)
        paths.append(path)
    seen: set[str] = set()
    out: list[Path] = []
    for path in paths:
        key = str(path.resolve()) if path.exists() else str(path)
        if key not in seen:
            seen.add(key)
            out.append(path)
    return out


def _git_commit(repo: Path) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--short", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except OSError:
        pass
    return "unavailable"


def _status_field(text_lines: list[str], key: str) -> str:
    for line in reversed(text_lines):
        if not line.startswith("AF,status,"):
            continue
        fields = parse_text_line(line)[1]
        if key in fields:
            return str(fields[key])
    return "unavailable"


def _plate_temp(text_lines: list[str]) -> tuple[float, float, float] | None:
    """Per-capture mean and the min/max of individual readings. Offset is not applied."""
    readings = parse_rtd_lines(text_lines)
    temps = [r.temp_c for r in readings if np.isfinite(r.temp_c)]
    if not temps:
        return None
    return float(np.mean(temps)), float(min(temps)), float(max(temps))


def _short_id(path: Path) -> str:
    name = path.name
    for suffix in (".csv.gz", ".csv"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]
            break
    return name


def _integrity_rows(
    paths: list[Path],
    visit_label: str,
    measures,
    summary,
) -> list[IntegrityRow]:
    kept_names = {c.name for group in summary.seatings.values() for c in group}
    left = {name: why for name, why in summary.left_out}
    rows: list[IntegrityRow] = []
    by_name = {m.name: m for m in measures}
    for path in sorted(paths, key=lambda p: p.name):
        try:
            loaded = load_capture_csv(path)
        except (OSError, ValueError) as exc:
            rows.append(
                IntegrityRow(
                    name=path.name,
                    visit=visit_label,
                    condition="unavailable",
                    odr_hz=None,
                    missing_sets="unavailable",
                    crc_errors="unavailable",
                    frames_flagged_overrun="unavailable",
                    frames_flagged_dropped="unavailable",
                    fifo_overruns="unavailable",
                    dropped_words="unavailable",
                    spi_errors="unavailable",
                    sensor_values=f"load error: {exc}",
                    mount_note="unavailable",
                    plate_temp_c=None,
                    kept=False,
                )
            )
            continue
        h = loaded.header
        try:
            odr = float(h.get("odr_estimate_hz", ""))
        except ValueError:
            odr = None
        sensor = sensor_value_problems(loaded)
        if sensor:
            sensor_txt = "; ".join(f"{ax}: {res} ({txt})" for ax, (res, txt) in sensor.items())
        else:
            sensor_txt = "PASS"
        measure = by_name.get(path.name)
        if path.name in kept_names:
            mount_note = "within 50 mg of visit-1 mean g"
        elif path.name in left:
            mount_note = left[path.name]
        elif measure and measure.problems:
            mount_note = "left out: " + ", ".join(measure.problems)
        else:
            cond = h.get("condition", "").lower()
            if cond not in ("steady", "steady-long", "remount"):
                mount_note = "not a plate seating condition (left out of verdict by rule)"
            else:
                mount_note = "unavailable"
        rows.append(
            IntegrityRow(
                name=path.name,
                visit=visit_label,
                condition=h.get("condition", "unavailable"),
                odr_hz=odr,
                missing_sets=h.get("missing_sets", "unavailable"),
                crc_errors=h.get("crc_errors", "unavailable"),
                frames_flagged_overrun=h.get("frames_flagged_overrun", "unavailable"),
                frames_flagged_dropped=h.get("frames_flagged_dropped", "unavailable"),
                fifo_overruns=_status_field(loaded.text_lines, "fifo_overruns"),
                dropped_words=_status_field(loaded.text_lines, "dropped_words"),
                spi_errors=_status_field(loaded.text_lines, "spi_errors"),
                sensor_values=sensor_txt,
                mount_note=mount_note,
                plate_temp_c=None if (stats := _plate_temp(loaded.text_lines)) is None else stats[0],
                kept=path.name in kept_names,
                reading_min_c=None if stats is None else stats[1],
                reading_max_c=None if stats is None else stats[2],
            )
        )
    return rows


def _line_levels(result) -> LineLevels:
    """Judged lines use visit_compare's seating-equal values. Other lines use the same weighting."""
    visit1: dict[str, float] = {}
    visit2: dict[str, float] = {}
    ratios: dict[str, float] = {}
    keys = list(BANDS) + ["240"]
    for key in dict.fromkeys(keys):
        if key in result.reference.level_z and key in result.later.level_z:
            a = result.reference.level_z[key]
            b = result.later.level_z[key]
        else:
            a = seating_equal_z(result.reference, key)
            b = seating_equal_z(result.later, key)
        visit1[key] = a
        visit2[key] = b
        ratios[key] = (b / a) if a > 0 and np.isfinite(a) and np.isfinite(b) else float("nan")
    return LineLevels(visit1_g=visit1, visit2_g=visit2, ratios=ratios)


def _pick_spectrum_capture(summary) -> str | None:
    """Prefer a kept steady capture name for the spectrum chart."""
    for _seat, group in sorted(summary.seatings.items()):
        for cap in group:
            if "steady" in cap.condition.lower():
                return cap.name
    for group in summary.seatings.values():
        if group:
            return group[0].name
    return None


def _asd_z(path: Path) -> tuple[np.ndarray, np.ndarray, float] | None:
    """ASD on this file's measured ODR. Missing ODR returns None (no fallback rate)."""
    loaded = load_capture_csv(path)
    try:
        rate = float(loaded.header["odr_estimate_hz"])
    except (KeyError, TypeError, ValueError):
        return None
    if not np.isfinite(rate) or rate <= 0:
        return None
    g = loaded.counts.astype(np.float64) / LSB_PER_G
    freqs, asd = spectrum(g, rate)
    return freqs, asd[:, 2], rate


def _documented_pair(ref_paths: list[Path], new_paths: list[Path]) -> bool:
    """True only for the V0.1 exhaust-plate visit files this report was written to describe."""
    def _ok(paths: list[Path], prefix: str) -> bool:
        if not paths:
            return False
        return all(
            path.name.startswith(prefix) and "exhaust-plate" in path.name
            for path in paths
        )

    return _ok(ref_paths, "20261129") and _ok(new_paths, "20261208")


def _origin_label(paths: list[Path]) -> str:
    """measured, synthetic, or unavailable. Mixed measured+synthetic is rejected by the caller."""
    labels: set[str] = set()
    for path in paths:
        try:
            header = load_capture_csv(path).header
        except (OSError, ValueError):
            labels.add("unavailable")
            continue
        blob = " ".join(
            header.get(key, "") for key in ("sensor", "note", "data_origin", "condition")
        ).lower()
        if "synthetic" in blob:
            labels.add("synthetic")
        elif header.get("data_origin") == "adxl355":
            labels.add("measured")
        else:
            labels.add("unavailable")
    if labels == {"measured"}:
        return "measured"
    if labels == {"synthetic"}:
        return "synthetic"
    if "synthetic" in labels and "measured" in labels:
        raise ValueError(
            "unsupported input combination: synthetic and measured captures in one report"
        )
    return "unavailable"


def _seating_note(result, *, documented: bool) -> str:
    notes = [
        "Mount check limit: 50 mg (0.05 g) versus the visit-1 mean on each axis (RAW).",
    ]
    ref_mean = result.reference.mean_g
    ref_y = float(ref_mean[1]) if ref_mean is not None and np.isfinite(ref_mean[1]) else None
    observed: list[str] = []
    documented_hits: list[str] = []
    for _seat, group in sorted(result.later.seatings.items()):
        for cap in group:
            if "remount" not in cap.condition.lower() or ref_y is None:
                continue
            dy = float(cap.mean_g[1]) - ref_y
            if abs(dy) < 0.025:
                continue
            observed.append(f"{cap.name}: y {dy:+.3f} g versus visit-1 mean")
            name = cap.name.lower()
            if documented and ("remount" in name) and ("_r1" in name or "_r2" in name) and dy > 0:
                documented_hits.append(cap.name)
    if observed:
        notes.append("Computed remount y offsets at or above 25 mg: " + "; ".join(observed[:6]) + ".")
    else:
        notes.append("No kept remount capture shows a y offset at or above 25 mg versus the visit-1 mean.")
    if documented and documented_hits:
        notes.append(
            "Documented for this 8 Dec 2026 visit only: remounts 1–2 had the magnet turned "
            "about 2° (y about +0.031 g), within the 50 mg limit. "
            f"Matching kept files: {', '.join(documented_hits[:4])}."
        )
    elif not documented:
        notes.append(
            "The about-2° seating note from the documented 8 Dec 2026 visit is not applied "
            "to this input set."
        )
    return " ".join(notes)


def _date_span(measures) -> str:
    times = [m.time for m in measures if m.time is not None]
    if not times:
        return "unavailable"
    start, end = min(times), max(times)
    if start.date() == end.date():
        return f"{start.strftime('%Y-%m-%d %H:%M')}–{end.strftime('%H:%M')} (local capture timestamps)"
    return f"{start.isoformat()} – {end.isoformat()}"


def _odr_range(paths: list[Path]) -> str:
    values: list[float] = []
    for path in paths:
        if not path.exists():
            continue
        try:
            h = load_capture_csv(path).header
            values.append(float(h["odr_estimate_hz"]))
        except (OSError, ValueError, KeyError):
            continue
    if not values:
        return "unavailable"
    return f"{min(values):.0f}–{max(values):.0f} Hz (measured, per-file estimate)"


def _plate_temp_range(rows: list[IntegrityRow]) -> str:
    """Range of per-capture means, plus the span of individual readings. Visit 2 when present."""
    pool = [r for r in rows if r.visit == "Visit 2" and r.plate_temp_c is not None]
    if not pool:
        pool = [r for r in rows if r.plate_temp_c is not None and np.isfinite(r.plate_temp_c)]
    means = [r.plate_temp_c for r in pool if r.plate_temp_c is not None and np.isfinite(r.plate_temp_c)]
    los = [r.reading_min_c for r in pool if r.reading_min_c is not None and np.isfinite(r.reading_min_c)]
    his = [r.reading_max_c for r in pool if r.reading_max_c is not None and np.isfinite(r.reading_max_c)]
    if not means or not los or not his:
        return "unavailable"
    return (f"{min(means):.2f}–{max(means):.2f} °C (range of per-capture means; "
            f"individual readings {min(los):.2f}–{max(his):.2f} °C), as read, offset not applied")


def build_report(
    ref_paths: list[Path],
    new_paths: list[Path],
    *,
    repo: Path,
    include_french: bool = True,
) -> tuple[str, object, int]:
    """Load captures, compare, render HTML.

    Returns ``(html, comparison, compare_exit_code)``.
    Raises on unexpected load/analysis failures.
    """
    missing = [p for p in ref_paths + new_paths if not p.exists()]
    if missing:
        raise FileNotFoundError(
            "missing capture file(s): " + ", ".join(str(p) for p in missing)
        )
    if not ref_paths or not new_paths:
        raise FileNotFoundError("need at least one --ref and one --new capture")

    origin = _origin_label(ref_paths + new_paths)
    documented = origin == "measured" and _documented_pair(ref_paths, new_paths)

    ref = [load(p) for p in ref_paths]
    new = [load(p) for p in new_paths]
    result = compare(ref, new)
    compare_exit = EXIT[result.verdict]

    integrity = (
        _integrity_rows(ref_paths, "Visit 1", ref, result.reference)
        + _integrity_rows(new_paths, "Visit 2", new, result.later)
    )
    levels = _line_levels(result)

    spectrum_b64 = None
    spectrum_caption = "Spectrum chart unavailable (missing spectrum or measured sample rate)."
    name1 = _pick_spectrum_capture(result.reference)
    name2 = _pick_spectrum_capture(result.later)
    path_by_name = {p.name: p for p in ref_paths + new_paths}
    if name1 and name2 and name1 in path_by_name and name2 in path_by_name:
        series1 = _asd_z(path_by_name[name1])
        series2 = _asd_z(path_by_name[name2])
        if series1 is None or series2 is None:
            spectrum_caption = (
                "Spectrum chart unavailable: a selected capture has no measured ODR. "
                "No fallback sample rate is used."
            )
        else:
            f1, a1, rate1 = series1
            f2, a2, rate2 = series2
            marker_speed = result.reference.speed_hz
            if not np.isfinite(marker_speed):
                marker_speed = result.later.speed_hz
            markers = spectrum_markers(marker_speed, BLADE_COUNT)
            spectrum_b64 = spectrum_png_base64(f1, a1, f2, a2, markers)
            origin_word = "Measured" if origin == "measured" else origin.capitalize()
            spectrum_caption = (
                f"{origin_word} RAW z-axis ASD from kept captures "
                f"{_short_id(path_by_name[name1])} (visit 1, ODR {rate1:.2f} Hz) and "
                f"{_short_id(path_by_name[name2])} (visit 2, ODR {rate2:.2f} Hz). "
                "Each trace uses its own frequency grid. Units: g/√Hz."
            )

    speed_for_bpf = result.later.speed_hz if np.isfinite(result.later.speed_hz) else float("nan")
    if documented:
        temperature_qualification = (
            "Applies only to the PT100 used with the documented 8 Dec 2026 exhaust visit. "
            "PT100 is descriptive only. The originally designated final ice-water test "
            "failed at +1.038 °C (r4). The additional run measured +0.871 °C (r5) and was "
            "selected after its result was observed. The proposed offset (−0.87 °C) was "
            "not applied. Absolute temperature accuracy remains provisional. "
            "Plate temperatures in this report are the values read from these captures."
        )
        hypotheses = default_site_hypotheses()
    else:
        temperature_qualification = (
            "Ice-bath qualification and plate-temperature notes from the documented "
            "7–8 Dec 2026 records are not applied to this input set. "
            "Any plate temperature shown is as read from these captures only; "
            "an offset is not applied. If none is listed, plate temperature is unavailable."
        )
        hypotheses = ()
    model = ReportModel(
        asset_name="Wall exhaust fan (magnet mount tag: exhaust-plate)",
        visit1_label="Visit 1",
        visit2_label="Visit 2",
        visit1_dates=_date_span(ref),
        visit2_dates=_date_span(new),
        sensor="ADXL355 (EVAL-ADXL355-PMDZ), ±2 g, magnet mount",
        odr_range_hz=_odr_range(ref_paths + new_paths),
        speed_hz=float(speed_for_bpf) if np.isfinite(speed_for_bpf) else float("nan"),
        speed_rpm=float(speed_for_bpf * 60.0) if np.isfinite(speed_for_bpf) else float("nan"),
        blade_count=BLADE_COUNT,
        bpf_hz=float(BLADE_COUNT * speed_for_bpf) if np.isfinite(speed_for_bpf) else float("nan"),
        capture_ids_visit1=tuple(_short_id(p) for p in ref_paths),
        capture_ids_visit2=tuple(_short_id(p) for p in new_paths),
        comparison=result,
        integrity=tuple(integrity),
        line_levels=levels,
        spectrum_png_b64=spectrum_b64,
        spectrum_caption=spectrum_caption,
        plate_temp_range_c=_plate_temp_range(integrity),
        seating_note=_seating_note(result, documented=documented),
        git_commit=_git_commit(repo),
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        analysis_notes=default_analysis_notes(),
        limitations=default_limitations(),
        include_french=include_french,
        calibrated_note=(
            "Verdicts and integrity checks use RAW data, as pre-registered in "
            "docs/PHASE1_EXHAUST_FAN_VISIT2_PREREG.md. Optional calibrated display "
            "(--calibrated on other scripts) is not applied in this V0.1 verdict path."
        ),
        temperature_qualification=temperature_qualification,
        site_hypotheses=hypotheses,
        data_origin=origin,
        context_applies=documented,
    )
    return render_html(model), result, compare_exit


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--ref", nargs="+", default=None,
                    help="visit 1 capture globs/paths (default: 2026-11-29 exhaust-plate)")
    ap.add_argument("--new", nargs="+", default=None,
                    help="visit 2 capture globs/paths (default: 2026-12-08 exhaust-plate)")
    ap.add_argument("--output", type=Path, default=None,
                    help=f"HTML output path (default: {DEFAULT_OUTPUT})")
    ap.add_argument("--repo-root", type=Path, default=REPO, help="repository root for relative globs")
    ap.add_argument("--no-french", action="store_true", help="omit the French executive summary")
    args = ap.parse_args(argv)

    repo = args.repo_root.resolve()
    ref_patterns = args.ref or [DEFAULT_REF_GLOB]
    new_patterns = args.new or [DEFAULT_NEW_GLOB]
    ref_paths = _expand(ref_patterns, repo)
    new_paths = _expand(new_patterns, repo)
    output = args.output or (repo / DEFAULT_OUTPUT)
    if not output.is_absolute():
        output = repo / output

    try:
        html_text, result, compare_exit = build_report(
            ref_paths,
            new_paths,
            repo=repo,
            include_french=not args.no_french,
        )
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"ERROR: invalid capture or analysis input: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # unexpected execution errors must be explicit
        print(f"ERROR: unexpected failure while building report: {exc}", file=sys.stderr)
        return 1

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html_text, encoding="utf-8")
    print(f"Wrote {output}")
    print(f"Engineering verdict: {result.verdict} (exhaust_visit_compare exit {compare_exit})")
    print("Report generation: OK (exit 0). Comparison exit codes 0/2/3 do not fail this command.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
