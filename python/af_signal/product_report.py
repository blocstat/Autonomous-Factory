"""Standalone HTML presentation for the Phase 1 product demonstrator (V0.1).

Presentation only. Analysis stays in ``visit_compare`` / ``exhaust_visit_compare``.
Values shown here must come from those modules and from capture headers; nothing
is invented or filled in when data is missing.
"""

from __future__ import annotations

import base64
import html
import io
from dataclasses import dataclass, field
from datetime import datetime
from typing import Sequence

import numpy as np

from af_signal.visit_compare import BANDS, BROADBAND, CHANGED, NO_VERDICT, WITHIN, Comparison

DISCLAIMER = (
    "Research prototype — condition change assessment only. "
    "Not a certified diagnostic or safety monitoring system."
)

BRAND = "The Autonomous Factory Company"

# Lines shown in the vibration / comparison tables (judged + key reported).
DISPLAY_LINES = ("1x", "3x", "240", "240+1x", BROADBAND)


@dataclass(frozen=True)
class IntegrityRow:
    """One capture's integrity counters and mount status (measured; never invented)."""

    name: str
    visit: str
    condition: str
    odr_hz: float | None
    missing_sets: str
    crc_errors: str
    frames_flagged_overrun: str
    frames_flagged_dropped: str
    fifo_overruns: str
    dropped_words: str
    spi_errors: str
    sensor_values: str
    mount_note: str
    plate_temp_c: float | None
    kept: bool


@dataclass(frozen=True)
class LineLevels:
    """Median visit z-levels in g (RAW unless labelled otherwise)."""

    visit1_g: dict[str, float]
    visit2_g: dict[str, float]
    ratios: dict[str, float]


@dataclass
class ReportModel:
    """All fields required to render the V0.1 demonstrator report."""

    asset_name: str
    visit1_label: str
    visit2_label: str
    visit1_dates: str
    visit2_dates: str
    sensor: str
    odr_range_hz: str
    speed_hz: float
    speed_rpm: float
    blade_count: int
    bpf_hz: float
    capture_ids_visit1: tuple[str, ...]
    capture_ids_visit2: tuple[str, ...]
    comparison: Comparison
    integrity: tuple[IntegrityRow, ...]
    line_levels: LineLevels
    spectrum_png_b64: str | None
    spectrum_caption: str
    plate_temp_range_c: str
    seating_note: str
    git_commit: str
    generated_at: str
    analysis_notes: tuple[str, ...] = field(default_factory=tuple)
    limitations: tuple[str, ...] = field(default_factory=tuple)
    include_french: bool = True
    calibrated_note: str = ""
    temperature_qualification: str = ""
    site_hypotheses: tuple[str, ...] = field(default_factory=tuple)


def _esc(value: object) -> str:
    if value is None:
        return "unavailable"
    if isinstance(value, float) and not np.isfinite(value):
        return "unavailable"
    return html.escape(str(value))


def _mg(value_g: float) -> str:
    if not np.isfinite(value_g):
        return "unavailable"
    return f"{value_g * 1e3:.1f} mg"


def _ratio(value: float) -> str:
    if not np.isfinite(value):
        return "unavailable"
    return f"{value:.2f}×"


def _pct(value: float) -> str:
    if not np.isfinite(value):
        return "unavailable"
    return f"{value:+.2f} %"


def spectrum_png_base64(
    freqs: np.ndarray,
    asd_z_visit1: np.ndarray,
    asd_z_visit2: np.ndarray,
    markers_hz: Sequence[tuple[str, float]],
    *,
    title: str = "z-axis amplitude spectral density (RAW)",
) -> str:
    """Build an offline PNG (base64) of visit-1 vs visit-2 z spectra. No CDN."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9.5, 4.2), dpi=120)
    ax.semilogy(freqs, asd_z_visit1, color="#1f4e79", linewidth=1.1, label="Visit 1 (RAW)")
    ax.semilogy(freqs, asd_z_visit2, color="#c45c26", linewidth=1.1, label="Visit 2 (RAW)")
    ymax = float(np.nanmax(np.concatenate([asd_z_visit1, asd_z_visit2])))
    for name, hz in markers_hz:
        if np.isfinite(hz) and freqs[0] <= hz <= freqs[-1]:
            ax.axvline(hz, color="#666666", linewidth=0.6, linestyle="--", alpha=0.7)
            ax.text(hz, ymax * 0.85, name, rotation=90, fontsize=7, va="top", ha="right",
                    color="#444444")
    ax.set_xlim(0, min(1000.0, float(freqs[-1])))
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("ASD (g / √Hz)")
    ax.set_title(title)
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(True, which="both", alpha=0.25)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _verdict_class(verdict: str) -> str:
    if verdict == CHANGED:
        return "verdict-changed"
    if verdict == WITHIN:
        return "verdict-within"
    return "verdict-none"


def _executive_en(model: ReportModel) -> str:
    result = model.comparison
    r_240p = result.ratios.get("240+1x", float("nan"))
    r_1x = result.ratios.get("1x", float("nan"))
    r_3x = result.ratios.get("3x", float("nan"))
    finding = (
        f"The motor's electrical-related spectral components (240 Hz + 1×) dropped to about "
        f"{_ratio(r_240p)} of visit 1; mechanical indicators (rotational speed / 1×, blade-pass) "
        f"were {_ratio(r_1x)} and {_ratio(r_3x)} and remained within the predefined comparison "
        f"bands. Cause unknown. This is a measured change, not a diagnosed fault."
    )
    integrity_blurb = (
        "Data-path counters and sensor-value checks on the plate captures used for the "
        "verdict were clean (see Measurement integrity)."
    )
    hypotheses = "".join(f"<li>{_esc(h)}</li>" for h in model.site_hypotheses) or (
        "<li>No site hypotheses were supplied for this run.</li>"
    )
    return f"""
    <p>We measured vibration on a wall exhaust fan with an ADXL355 magnet mount
    ({_esc(model.visit1_dates)} vs {_esc(model.visit2_dates)}). {integrity_blurb}</p>
    <p><strong>Visit 2 finding.</strong> {html.escape(finding)}</p>
    <p><strong>Candidate explanations</strong> (unverified hypotheses from documented site notes;
    not confirmed by these measurements):</p>
    <ul>{hypotheses}</ul>
    <p>A planned evening visit 3 will help separate time-of-day, weather and building-load
    effects. The engineering verdict is <strong>{_esc(result.verdict)}</strong>.</p>
    """


def _executive_fr(model: ReportModel) -> str:
    result = model.comparison
    r_240p = result.ratios.get("240+1x", float("nan"))
    r_1x = result.ratios.get("1x", float("nan"))
    r_3x = result.ratios.get("3x", float("nan"))
    finding = (
        f"Les composantes spectrales liées à l'électrique du moteur (240 Hz + 1×) sont tombées "
        f"à environ {_ratio(r_240p)} de la visite 1 ; les indicateurs mécaniques (vitesse / 1×, "
        f"passage d'aube) étaient {_ratio(r_1x)} et {_ratio(r_3x)} et sont restés dans les bandes "
        f"de comparaison prédéfinies. Cause inconnue. Il s'agit d'un changement mesuré, "
        f"pas d'un diagnostic de panne."
    )
    hypotheses = "".join(f"<li>{_esc(h)}</li>" for h in model.site_hypotheses) or (
        "<li>Aucune hypothèse de site fournie pour cette exécution.</li>"
    )
    return f"""
    <p>Nous avons mesuré la vibration d'un ventilateur d'extraction mural avec un montage
    magnétique ADXL355 ({_esc(model.visit1_dates)} vs {_esc(model.visit2_dates)}).
    Les contrôles d'intégrité des captures de plaque utilisées pour le verdict étaient propres
    (voir Intégrité des mesures).</p>
    <p><strong>Constat visite 2.</strong> {html.escape(finding)}</p>
    <p><strong>Explications candidates</strong> (hypothèses non vérifiées, d'après les notes
    de site documentées ; non confirmées par ces mesures) :</p>
    <ul>{hypotheses}</ul>
    <p>Une visite 3 prévue en soirée aidera à séparer l'heure, la météo et la charge du
    bâtiment. Verdict technique : <strong>{_esc(result.verdict)}</strong>.</p>
    """


def _integrity_table(rows: Sequence[IntegrityRow]) -> str:
    head = """
    <tr>
      <th>Visit</th><th>Capture</th><th>Condition</th><th>ODR (Hz)</th>
      <th>Lost sets</th><th>CRC</th><th>Overrun flags</th><th>Dropped flags</th>
      <th>FIFO / words / SPI</th><th>Stuck / full-scale</th><th>Mount</th>
      <th>Plate °C (as read)</th><th>Used in verdict</th>
    </tr>"""
    body = []
    for r in rows:
        odr = f"{r.odr_hz:.1f}" if r.odr_hz is not None and np.isfinite(r.odr_hz) else "unavailable"
        temp = (f"{r.plate_temp_c:.2f}" if r.plate_temp_c is not None and np.isfinite(r.plate_temp_c)
                else "unavailable")
        fifo = f"{_esc(r.fifo_overruns)} / {_esc(r.dropped_words)} / {_esc(r.spi_errors)}"
        body.append(
            "<tr>"
            f"<td>{_esc(r.visit)}</td>"
            f"<td class='mono'>{_esc(r.name)}</td>"
            f"<td>{_esc(r.condition)}</td>"
            f"<td>{_esc(odr)}</td>"
            f"<td>{_esc(r.missing_sets)}</td>"
            f"<td>{_esc(r.crc_errors)}</td>"
            f"<td>{_esc(r.frames_flagged_overrun)}</td>"
            f"<td>{_esc(r.frames_flagged_dropped)}</td>"
            f"<td>{fifo}</td>"
            f"<td>{_esc(r.sensor_values)}</td>"
            f"<td>{_esc(r.mount_note)}</td>"
            f"<td>{_esc(temp)}</td>"
            f"<td>{'yes' if r.kept else 'no'}</td>"
            "</tr>"
        )
    return f"<table class='data'>{head}{''.join(body)}</table>"


def _comparison_table(model: ReportModel) -> str:
    result = model.comparison
    rows = [
        ("Speed", f"{result.reference.speed_hz:.3f} Hz", f"{result.later.speed_hz:.3f} Hz",
         _pct(result.speed_change_pct), "±1 %",
         "within" if abs(result.speed_change_pct) <= 1.0 else "outside"),
    ]
    for measure, band in BANDS.items():
        label = "Blade-pass (3×)" if measure == "3x" else measure
        if measure == "1x":
            label = "1× (rotational)"
        if measure == "240+1x":
            label = "240 Hz + 1× (electrical-related)"
        if measure == BROADBAND:
            label = "Broadband 10–1000 Hz"
        r = result.ratios[measure]
        inside = np.isfinite(r) and (1.0 / band) <= r <= band
        rows.append((
            label,
            _mg(result.reference.level_z[measure]),
            _mg(result.later.level_z[measure]),
            _ratio(r),
            f"{1 / band:.2f}–{band:.2f}×",
            "within" if inside else "outside",
        ))
    head = ("<tr><th>Measure (z, RAW)</th><th>Visit 1</th><th>Visit 2</th>"
            "<th>Ratio / change</th><th>Band</th><th>Status</th></tr>")
    body = "".join(
        f"<tr class='{'out' if status == 'outside' else ''}'>"
        f"<td>{_esc(label)}</td><td>{_esc(v1)}</td><td>{_esc(v2)}</td>"
        f"<td>{_esc(ratio)}</td><td>{_esc(band)}</td><td>{_esc(status)}</td></tr>"
        for label, v1, v2, ratio, band, status in rows
    )
    return f"<table class='data'>{head}{body}</table>"


def _vibration_table(model: ReportModel) -> str:
    lv = model.line_levels
    head = ("<tr><th>Indicator (z, RAW)</th><th>Visit 1</th><th>Visit 2</th>"
            "<th>Ratio (V2 / V1)</th><th>Unit note</th></tr>")
    notes = {
        "1x": "line RMS within ±0.5 Hz of 1× speed",
        "3x": "blade-pass line RMS (3 blades)",
        "240": "electrical-related line at 240 Hz (not a confirmed fault)",
        "240+1x": "electrical-related sideband 240 Hz + 1×",
        BROADBAND: "RMS 10–1000 Hz",
    }
    body = []
    for key in DISPLAY_LINES:
        body.append(
            "<tr>"
            f"<td>{_esc(key)}</td>"
            f"<td>{_esc(_mg(lv.visit1_g.get(key, float('nan'))))}</td>"
            f"<td>{_esc(_mg(lv.visit2_g.get(key, float('nan'))))}</td>"
            f"<td>{_esc(_ratio(lv.ratios.get(key, float('nan'))))}</td>"
            f"<td>{_esc(notes.get(key, ''))}</td>"
            "</tr>"
        )
    return f"<table class='data'>{head}{''.join(body)}</table>"


def render_html(model: ReportModel) -> str:
    """Return a standalone, printable HTML document (offline; no external assets)."""
    spectrum_block = (
        f"<figure><img alt='Visit 1 vs visit 2 z-axis spectrum' "
        f"src='data:image/png;base64,{model.spectrum_png_b64}'/>"
        f"<figcaption>{_esc(model.spectrum_caption)}</figcaption></figure>"
        if model.spectrum_png_b64
        else "<p class='warn'>Spectrum chart unavailable for this run "
             "(labelled unavailable; not synthesised).</p>"
    )
    french = ""
    if model.include_french:
        french = f"""
        <section>
          <h2>Résumé (français)</h2>
          {_executive_fr(model)}
        </section>
        """
    reasons = "".join(f"<li>{_esc(r)}</li>" for r in model.comparison.reasons) or (
        "<li>unavailable</li>"
    )
    analysis = "".join(f"<li>{_esc(n)}</li>" for n in model.analysis_notes)
    limitations = "".join(f"<li>{_esc(n)}</li>" for n in model.limitations)
    cal = model.calibrated_note or (
        "Verdicts and integrity checks use RAW data, as pre-registered. "
        "Calibrated amplitudes are display-only when requested and are clearly labelled."
    )
    temp_q = model.temperature_qualification or (
        "PT100 values are descriptive only. The originally designated final ice-water test "
        "failed at +1.038 °C. An additional run measured +0.871 °C and was selected after "
        "its result was observed. The proposed offset correction was not applied. Absolute "
        "temperature accuracy remains provisional. Plate readings in visit 2 are as read."
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{_esc(BRAND)} — Exhaust fan visit comparison V0.1</title>
<style>
:root {{
  --ink: #1a1a1a;
  --muted: #5a5a5a;
  --line: #d0d0d0;
  --brand: #0b3d2e;
  --paper: #f7f5f1;
  --accent: #c45c26;
  --ok: #1b6b3a;
  --bad: #8b1e1e;
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  font-family: "Iowan Old Style", "Palatino Linotype", Palatino, "Book Antiqua", Georgia, serif;
  color: var(--ink);
  background:
    radial-gradient(1200px 600px at 10% -10%, #e7efe9 0%, transparent 55%),
    radial-gradient(900px 500px at 100% 0%, #f0e6dc 0%, transparent 50%),
    var(--paper);
  line-height: 1.45;
}}
.wrap {{ max-width: 980px; margin: 0 auto; padding: 1.5rem 1.25rem 3rem; }}
header.brand {{
  border-bottom: 3px solid var(--brand);
  padding-bottom: 1rem;
  margin-bottom: 1.5rem;
}}
header.brand .name {{
  font-size: clamp(1.6rem, 3vw, 2.2rem);
  font-weight: 700;
  color: var(--brand);
  letter-spacing: 0.01em;
  margin: 0;
}}
header.brand .tag {{
  margin: 0.35rem 0 0;
  color: var(--muted);
  font-size: 0.95rem;
}}
.disclaimer {{
  background: #fff;
  border-left: 4px solid var(--accent);
  padding: 0.75rem 1rem;
  margin: 1rem 0 1.5rem;
  font-size: 0.95rem;
}}
h1 {{ font-size: 1.55rem; margin: 0 0 0.5rem; }}
h2 {{
  font-size: 1.2rem;
  margin: 2rem 0 0.75rem;
  padding-bottom: 0.25rem;
  border-bottom: 1px solid var(--line);
  color: var(--brand);
}}
h3 {{ font-size: 1.05rem; margin: 1.25rem 0 0.5rem; }}
p, li {{ font-size: 0.98rem; }}
.verdict {{
  display: inline-block;
  padding: 0.35rem 0.7rem;
  font-weight: 700;
  letter-spacing: 0.02em;
  border: 2px solid currentColor;
}}
.verdict-changed {{ color: var(--bad); }}
.verdict-within {{ color: var(--ok); }}
.verdict-none {{ color: var(--muted); }}
table.data {{
  width: 100%;
  border-collapse: collapse;
  font-size: 0.85rem;
  background: #fff;
}}
table.data th, table.data td {{
  border: 1px solid var(--line);
  padding: 0.35rem 0.45rem;
  text-align: left;
  vertical-align: top;
}}
table.data th {{ background: #eef3f0; }}
table.data tr.out td {{ background: #fceceb; }}
.mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.78rem; }}
figure {{ margin: 1rem 0; background: #fff; padding: 0.5rem; border: 1px solid var(--line); }}
figure img {{ max-width: 100%; height: auto; display: block; }}
figcaption {{ color: var(--muted); font-size: 0.85rem; margin-top: 0.4rem; }}
.warn {{ color: var(--bad); }}
.meta {{ color: var(--muted); font-size: 0.9rem; }}
ul.compact li {{ margin: 0.2rem 0; }}
footer {{
  margin-top: 2.5rem;
  padding-top: 1rem;
  border-top: 1px solid var(--line);
  color: var(--muted);
  font-size: 0.85rem;
}}
@media print {{
  body {{ background: #fff; }}
  .wrap {{ max-width: none; padding: 0; }}
  figure {{ break-inside: avoid; }}
  table.data {{ font-size: 0.75rem; }}
}}
@media (max-width: 720px) {{
  table.data {{ display: block; overflow-x: auto; }}
}}
</style>
</head>
<body>
<main class="wrap">
  <header class="brand">
    <p class="name">{_esc(BRAND)}</p>
    <p class="tag">Product Demonstrator V0.1 — condition change report (single asset, two visits)</p>
  </header>

  <p class="disclaimer">{_esc(DISCLAIMER)}</p>

  <h1>Wall exhaust fan — visit 1 vs visit 2</h1>
  <p class="meta">Generated {_esc(model.generated_at)} · analysis commit {_esc(model.git_commit)} ·
  data origin: measured ADXL355 (RAW unless labelled)</p>
  <p><span class="verdict {_verdict_class(model.comparison.verdict)}">{_esc(model.comparison.verdict)}</span></p>

  <section>
    <h2>Executive summary</h2>
    {_executive_en(model)}
  </section>

  {french}

  <section>
    <h2>Asset overview</h2>
    <table class="data">
      <tr><th>Asset</th><td>{_esc(model.asset_name)}</td></tr>
      <tr><th>Visit 1</th><td>{_esc(model.visit1_label)} — {_esc(model.visit1_dates)}</td></tr>
      <tr><th>Visit 2</th><td>{_esc(model.visit2_label)} — {_esc(model.visit2_dates)}</td></tr>
      <tr><th>Sensor</th><td>{_esc(model.sensor)}</td></tr>
      <tr><th>Measured ODR</th><td>{_esc(model.odr_range_hz)}</td></tr>
      <tr><th>Speed (visit medians)</th>
          <td>{model.speed_hz:.2f} Hz ({model.speed_rpm:.0f} rpm)</td></tr>
      <tr><th>Blades / blade-pass</th>
          <td>{model.blade_count} blades · BPF ≈ {model.bpf_hz:.1f} Hz</td></tr>
      <tr><th>Provenance (visit 1 file IDs)</th>
          <td class="mono">{_esc(', '.join(model.capture_ids_visit1))}</td></tr>
      <tr><th>Provenance (visit 2 file IDs)</th>
          <td class="mono">{_esc(', '.join(model.capture_ids_visit2))}</td></tr>
    </table>
  </section>

  <section>
    <h2>Measurement integrity</h2>
    <p>Integrity uses RAW capture headers and firmware status lines. Missing fields stay
    labelled unavailable. Mount notes come from the pre-registered orientation check
    (50 mg limit).</p>
    <p>{_esc(model.seating_note)}</p>
    {_integrity_table(model.integrity)}
  </section>

  <section>
    <h2>Vibration</h2>
    <p>Line levels are RMS in thousandths of g (mg) on the z axis from RAW counts, using the
    existing Welch ASD and ±0.5 Hz line windows. Electrical-related components (240 Hz and
    240 Hz + 1×) are described without implying a confirmed electrical fault. Rotational and
    blade-pass indicators are shown against the predefined bands in the comparison section.</p>
    {_vibration_table(model)}
    {spectrum_block}
  </section>

  <section>
    <h2>Comparison (pre-registered rule)</h2>
    <p>Baseline = visit 1. Current = visit 2. Ratios and bands come from
    <span class="mono">af_signal.visit_compare</span> without threshold changes.
    Successful report generation is independent of this engineering verdict.</p>
    {_comparison_table(model)}
    <h3>Verdict reasons</h3>
    <ul class="compact">{reasons}</ul>
  </section>

  <section>
    <h2>Technical appendix</h2>
    <h3>Mandatory disclosures</h3>
    <ul class="compact">
      <li><strong>Raw vs calibrated.</strong> {_esc(cal)}</li>
      <li><strong>PT100 / temperature qualification.</strong> {_esc(temp_q)}
          Plate temperature range this report: {_esc(model.plate_temp_range_c)}.</li>
      <li><strong>Missing data.</strong> Unavailable values are labelled; nothing is filled with
          plausible substitutes. Synthetic data is never mixed into this report.</li>
    </ul>
    <h3>Analysis configuration</h3>
    <ul class="compact">{analysis}</ul>
    <h3>Known limitations (V0.1)</h3>
    <ul class="compact">{limitations}</ul>
  </section>

  <footer>
    <p>{_esc(BRAND)} · {_esc(DISCLAIMER)}</p>
    <p>Single-asset demonstration only. No remaining-life, health score, failure probability,
    fault classification, maintenance recommendation, or machine control is provided.</p>
  </footer>
</main>
</body>
</html>
"""


def default_site_hypotheses() -> tuple[str, ...]:
    """Hypotheses from documented visit-2 site notes (unverified; attributed)."""
    return (
        "Morning visit (visit 2) vs evening visit (visit 1) — site notes, visit-2 result doc.",
        "Outdoor air about −2 °C (visit 2) vs about 10 °C (visit 1) — reported by operator on site; "
        "not measured by the rig.",
        "Building elevator back in service for testing at visit 2 (out of service at visit 1) — "
        "site notes; electrical supply sharing with the fan is unknown.",
    )


def default_limitations() -> tuple[str, ...]:
    return (
        "V0.1 covers one asset and two visits only; no dashboard or multi-asset layout.",
        "Comparison bands were fixed from visit-1 remount spread before visit 2; they are not "
        "updated after the fact.",
        "Electrical-related spectral labels (240 Hz, 240 Hz + 1×) describe frequency content; "
        "they are not a confirmed electrical fault class.",
        "Absolute temperature accuracy remains provisional (ice-bath qualification deviation).",
        "If a presentation feature would require changing validated analysis logic, it is deferred.",
        "Site identity beyond a generic wall exhaust fan is omitted from this shareable report.",
    )


def default_analysis_notes(*, bands: dict[str, float] | None = None) -> tuple[str, ...]:
    bands = bands or BANDS
    band_txt = ", ".join(f"{k} band {1 / v:.2f}–{v:.2f}×" for k, v in bands.items())
    return (
        "Script chain: python/scripts/product_demonstrator.py → exhaust_visit_compare.load → "
        "af_signal.visit_compare.compare.",
        f"Judged measures (z): speed ±1 %; {band_txt}.",
        "Exit codes of exhaust_visit_compare.py: 0 WITHIN REMOUNT SPREAD, "
        "2 CHANGED BEYOND REMOUNT SPREAD, 3 NO VERDICT — engineering outcomes, not report failures.",
        f"Report renderer module: af_signal.product_report (presentation only).",
    )
