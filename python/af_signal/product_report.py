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

from af_signal.visit_compare import (
    BANDS,
    BROADBAND,
    CHANGED,
    NO_VERDICT,
    SPEED_CHANGE_PCT,
    WITHIN,
    Comparison,
    VisitSummary,
)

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
    reading_min_c: float | None = None
    reading_max_c: float | None = None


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
    # "measured" | "synthetic" | "unavailable"
    data_origin: str = "measured"
    # Site notes, ice-bath plate claims and the 2° seating story only for the
    # documented 2026-11-29 vs 2026-12-08 exhaust-plate pair.
    context_applies: bool = False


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


def interpolate_asd(freqs_src: np.ndarray, asd_src: np.ndarray, freqs_dst: np.ndarray) -> np.ndarray:
    """Linear interpolation of an ASD onto another frequency grid.

    Samples outside the source grid are NaN. Equal array length is not treated
    as equal frequency.
    """
    src_f = np.asarray(freqs_src, dtype=np.float64)
    src_a = np.asarray(asd_src, dtype=np.float64)
    dst_f = np.asarray(freqs_dst, dtype=np.float64)
    if src_f.shape != src_a.shape:
        raise ValueError("source frequency grid and ASD length differ")
    if src_f.size < 2:
        raise ValueError("source frequency grid needs at least two bins")
    order = np.argsort(src_f)
    aligned = np.interp(dst_f, src_f[order], src_a[order], left=np.nan, right=np.nan)
    return aligned


def spectrum_series(
    freqs1: np.ndarray,
    asd1: np.ndarray,
    freqs2: np.ndarray,
    asd2: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Keep each spectrum on its own frequency grid. Do not truncate to a shared length."""
    f1 = np.asarray(freqs1, dtype=np.float64)
    a1 = np.asarray(asd1, dtype=np.float64)
    f2 = np.asarray(freqs2, dtype=np.float64)
    a2 = np.asarray(asd2, dtype=np.float64)
    if f1.shape != a1.shape or f2.shape != a2.shape:
        raise ValueError("each spectrum must use its own matching frequency grid")
    return f1, a1, f2, a2


def spectrum_markers(speed_hz: float, blade_count: int) -> tuple[tuple[str, float], ...]:
    """Marker lines. Speed-dependent markers are omitted when speed is unavailable.

    No numeric speed is substituted.
    """
    markers: list[tuple[str, float]] = [("240 Hz", 240.0)]
    if speed_hz is None or not np.isfinite(speed_hz) or blade_count <= 0:
        return tuple(markers)
    markers.extend((
        ("1×", float(speed_hz)),
        ("BPF", float(blade_count) * float(speed_hz)),
        ("240+1×", 240.0 + float(speed_hz)),
    ))
    return tuple(markers)


def spectrum_png_base64(
    freqs1: np.ndarray,
    asd_z_visit1: np.ndarray,
    freqs2: np.ndarray,
    asd_z_visit2: np.ndarray,
    markers_hz: Sequence[tuple[str, float]],
    *,
    title: str = "z-axis amplitude spectral density (RAW)",
) -> str:
    """Offline PNG of two z spectra, each drawn on its own frequency grid."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    f1, a1, f2, a2 = spectrum_series(freqs1, asd_z_visit1, freqs2, asd_z_visit2)
    fig, ax = plt.subplots(figsize=(9.5, 4.2), dpi=120)
    ax.semilogy(f1, a1, color="#1f4e79", linewidth=1.1, label="Visit 1 (own frequency grid)")
    ax.semilogy(f2, a2, color="#c45c26", linewidth=1.1, label="Visit 2 (own frequency grid)")
    finite = np.concatenate([a1[np.isfinite(a1)], a2[np.isfinite(a2)]])
    ymax = float(np.max(finite)) if finite.size else 1.0
    f_min = float(min(f1[0], f2[0]))
    f_max = float(max(f1[-1], f2[-1]))
    for name, hz in markers_hz:
        if np.isfinite(hz) and f_min <= hz <= f_max:
            ax.axvline(hz, color="#666666", linewidth=0.6, linestyle="--", alpha=0.7)
            ax.text(hz, ymax * 0.85, name, rotation=90, fontsize=7, va="top", ha="right",
                    color="#444444")
    ax.set_xlim(0, min(1000.0, f_max))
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


def seating_equal_z(summary: VisitSummary, line: str) -> float:
    """Visit-level z indicator: median of per-seating medians (each seating counts once)."""
    per_seating: list[float] = []
    for group in summary.seatings.values():
        vals: list[float] = []
        for cap in group:
            level = cap.levels.get(line) if cap.levels else None
            if not level or len(level) < 3:
                continue
            z = float(level[2])
            if np.isfinite(z):
                vals.append(z)
        if vals:
            per_seating.append(float(np.median(vals)))
    if not per_seating:
        return float("nan")
    return float(np.median(per_seating))


def _verdict_class(verdict: str) -> str:
    if verdict == CHANGED:
        return "verdict-changed"
    if verdict == WITHIN:
        return "verdict-within"
    return "verdict-none"


_INDICATORS = (
    ("1x", "Rotational vibration amplitude (1×, z)", "Amplitude vibratoire de rotation (1×, z)"),
    ("3x", "Blade-pass vibration (3×, z)", "Vibration de passage d'aube (3×, z)"),
    ("240+1x", "Electrical-related component (240 Hz + 1×, z)", "Composante liée à l'électrique (240 Hz + 1×, z)"),
    (BROADBAND, "Broadband vibration (10–1000 Hz, z)", "Vibration large bande (10–1000 Hz, z)"),
)


def _indicator_place(ratio: float, band: float) -> str:
    if not np.isfinite(ratio):
        return "unavailable"
    if ratio > band or ratio < 1.0 / band:
        return "outside"
    return "within"


def describe_indicator(measure: str, ratio: float, band: float, lang: str) -> str:
    """One judged vibration ratio. Direction words only when the ratio is outside its band."""
    labels = {key: (en, fr) for key, en, fr in _INDICATORS}
    en, fr = labels[measure]
    label = en if lang == "en" else fr
    place = _indicator_place(ratio, band)
    if place == "unavailable":
        if lang == "en":
            return f"{label}: unavailable. Not stated as a finding."
        return f"{label} : indisponible. Non présenté comme un constat."
    shown = _ratio(ratio)
    lo = f"{1.0 / band:.2f}"
    hi = f"{band:.2f}"
    if place == "within":
        if lang == "en":
            return f"{label}: {shown} of visit 1, inside the pre-registered band ({lo}–{hi}×)."
        return f"{label} : {shown} de la visite 1, dans la bande préenregistrée ({lo}–{hi}×)."
    if ratio < 1.0:
        if lang == "en":
            return (f"{label}: {shown} of visit 1, lower than visit 1, outside the "
                    f"pre-registered band ({lo}–{hi}×).")
        return (f"{label} : {shown} de la visite 1, inférieur à la visite 1, hors de la "
                f"bande préenregistrée ({lo}–{hi}×).")
    if lang == "en":
        return (f"{label}: {shown} of visit 1, higher than visit 1, outside the "
                f"pre-registered band ({lo}–{hi}×).")
    return (f"{label} : {shown} de la visite 1, supérieur à la visite 1, hors de la "
            f"bande préenregistrée ({lo}–{hi}×).")


def describe_speed(result: Comparison, lang: str, *, conclude: bool) -> str:
    """Rotational speed in Hz. Separate from 1× vibration amplitude. No fallback speed."""
    a = result.reference.speed_hz
    b = result.later.speed_hz
    pct = result.speed_change_pct
    if not (np.isfinite(a) and np.isfinite(b) and np.isfinite(pct)):
        if lang == "en":
            return "Rotational speed: unavailable. No substitute speed is used."
        return "Vitesse de rotation : indisponible. Aucune vitesse de remplacement n'est utilisée."
    numbers_en = (f"Rotational speed (shaft rate, not the 1× vibration amplitude): "
                  f"visit 1 {a:.3f} Hz, visit 2 {b:.3f} Hz, change {pct:+.2f} %.")
    numbers_fr = (f"Vitesse de rotation (régime d'arbre, distincte de l'amplitude vibratoire 1×) : "
                  f"visite 1 {a:.3f} Hz, visite 2 {b:.3f} Hz, variation {pct:+.2f} %.")
    if not conclude:
        if lang == "en":
            return numbers_en + " Reported only; not an engineering conclusion under NO VERDICT."
        return numbers_fr + " Chiffre rapporté seulement ; pas une conclusion technique sous NO VERDICT."
    inside = abs(pct) <= SPEED_CHANGE_PCT
    if lang == "en":
        place = (f"inside the ±{SPEED_CHANGE_PCT:.0f} % rotational-speed limit"
                 if inside else
                 f"outside the ±{SPEED_CHANGE_PCT:.0f} % rotational-speed limit")
        return numbers_en + f" This speed change is {place}."
    place = (f"dans la limite de vitesse de ±{SPEED_CHANGE_PCT:.0f} %"
             if inside else
             f"hors de la limite de vitesse de ±{SPEED_CHANGE_PCT:.0f} %")
    return numbers_fr + f" Cette variation de vitesse est {place}."


def describe_integrity(rows: Sequence[IntegrityRow], lang: str) -> str:
    """Count problems from the integrity table. Do not call a visit clean by default."""
    if not rows:
        if lang == "en":
            return "Measurement integrity: unavailable."
        return "Intégrité des mesures : indisponible."
    invalid = 0
    nonzero = 0
    unavailable = 0
    for row in rows:
        sensor = row.sensor_values.lower()
        if row.condition == "unavailable" or "load error" in sensor or "invalid" in sensor:
            invalid += 1
        if "fail" in sensor or "error" in sensor:
            nonzero += 1
        for val in (
            row.missing_sets, row.crc_errors, row.frames_flagged_overrun,
            row.frames_flagged_dropped, row.fifo_overruns, row.dropped_words, row.spi_errors,
        ):
            text = str(val).strip().lower()
            if text in ("", "unavailable"):
                unavailable += 1
            elif text not in ("0", "pass"):
                nonzero += 1
    kept = sum(1 for row in rows if row.kept)
    left = len(rows) - kept
    if lang == "en":
        return (f"Measurement integrity: {len(rows)} capture rows, {kept} used in the verdict, "
                f"{left} not used, {invalid} invalid or unreadable, {nonzero} non-zero or failed "
                f"checks, {unavailable} unavailable counters (see the integrity table).")
    return (f"Intégrité des mesures : {len(rows)} lignes de capture, {kept} utilisées pour le "
            f"verdict, {left} non utilisées, {invalid} invalides ou illisibles, {nonzero} contrôles "
            f"non nuls ou en échec, {unavailable} compteurs indisponibles (voir le tableau).")


def describe_origin(model: ReportModel, lang: str) -> str:
    if model.data_origin == "synthetic":
        if lang == "en":
            return ("Inputs are synthetic fixtures, not measured machine data "
                    f"({model.visit1_dates} vs {model.visit2_dates}).")
        return ("Les entrées sont des jeux synthétiques, pas des mesures de machine "
                f"({model.visit1_dates} vs {model.visit2_dates}).")
    if model.data_origin == "measured":
        if lang == "en":
            return (f"Inputs are measured ADXL355 captures "
                    f"({model.visit1_dates} vs {model.visit2_dates}).")
        return (f"Les entrées sont des captures ADXL355 mesurées "
                f"({model.visit1_dates} vs {model.visit2_dates}).")
    if lang == "en":
        return "Data origin: unavailable. These inputs are not described as measured machine data."
    return "Origine des données : indisponible. Ces entrées ne sont pas décrites comme des mesures de machine."


def _bucket(ratio: float) -> str:
    """Word bucket for the plain opening. Not used for the exact-ratio lines."""
    if not np.isfinite(ratio):
        return "missing"
    if 0.85 <= ratio <= 1.15:
        return "same"
    if ratio <= 0.42:
        return "third"
    if ratio <= 0.58:
        return "half"
    if ratio <= 0.78:
        return "two_thirds"
    return "other"


def _plain_opening(model: ReportModel, lang: str) -> str:
    """2–3 sentences for a maintenance manager. No spectra, bands, or axis labels."""
    result = model.comparison
    verdict = result.verdict
    dated = "2026-11-29" in model.visit1_dates
    when = "29 November" if dated else "the earlier visit"
    when_fr = "29 novembre" if dated else "la visite précédente"
    fr_que = "que le " if dated else "que "
    if verdict == NO_VERDICT:
        if lang == "fr":
            return ("Cette visite ne permet pas de conclure. Aucune cause n'est énoncée. "
                    "Ce n'est pas un diagnostic de panne.")
        return ("This visit does not support a conclusion. No cause is stated. "
                "This is not a fault diagnosis.")
    speed_same = np.isfinite(result.speed_change_pct) and abs(result.speed_change_pct) <= SPEED_CHANGE_PCT
    mech = _bucket(result.ratios.get("1x", float("nan"))) == "same" and _bucket(
        result.ratios.get("3x", float("nan"))) == "same"
    elec = _bucket(result.ratios.get("240+1x", float("nan")))
    broad = _bucket(result.ratios.get(BROADBAND, float("nan")))
    fell_en = {"third": "fell to about one third", "half": "fell to about half",
               "two_thirds": "fell by about one third", "same": "stayed at the same level"}
    fell_fr = {"third": "est passée à environ un tiers", "half": "est passée à environ la moitié",
               "two_thirds": "a baissé d'environ un tiers", "same": "est restée au même niveau"}
    if verdict == WITHIN or (mech and elec == "same" and broad == "same" and speed_same):
        if lang == "fr":
            return (f"Le ventilateur a tourné à la même vitesse {fr_que}{when_fr}, et sa vibration "
                    "mécanique principale (arbre et pales) est restée au même niveau. La vibration "
                    "globale est restée au même niveau. Ce n'est pas un diagnostic de panne.")
        return (f"The fan ran at the same speed as on {when}, and its main mechanical vibration "
                "(shaft and blades) stayed at the same level. Overall vibration stayed at the same "
                "level. This is not a fault diagnosis.")
    elec_en = fell_en.get(elec, "moved")
    broad_en = fell_en.get(broad, "moved")
    elec_fr = fell_fr.get(elec, "a bougé")
    broad_fr = fell_fr.get(broad, "a bougé")
    if elec == "third":
        elec_en = f"fell to about one third of its {when} level"
        elec_fr = ("est passée à environ un tiers de son niveau du 29 novembre" if dated
                   else "est passée à environ un tiers")
    mech_en = ("did not change" if mech else "is not the same")
    mech_fr = ("n'a pas varié" if mech else "n'est pas la même")
    speed_en = "ran at the same speed" if speed_same else "did not run at the same speed"
    speed_fr = "a tourné à la même vitesse" if speed_same else "n'a pas tourné à la même vitesse"
    if lang == "fr":
        return (f"Le ventilateur {speed_fr} {fr_que}{when_fr}, et sa vibration mécanique principale "
                f"(arbre et pales) {mech_fr}. Une composante vibratoire liée à l'électricité {elec_fr}, "
                f"et la vibration globale {broad_fr}. La cause n'est pas encore connue : c'est un "
                "changement mesuré, pas un diagnostic de panne.")
    return (f"The fan {speed_en} as on {when}, and its main mechanical vibration (shaft and blades) "
            f"{mech_en}. One electrically related vibration component {elec_en}, and overall vibration "
            f"{broad_en}. The cause is not known yet: this is a measured change, not a fault diagnosis.")


def executive_sentences(model: ReportModel, lang: str) -> list[str]:
    """Plain-language summary built from the computed verdict, ratios and bands."""
    if lang not in ("en", "fr"):
        raise ValueError("lang must be 'en' or 'fr'")
    result = model.comparison
    verdict = result.verdict
    conclude = verdict in (WITHIN, CHANGED)
    sentences = [
        _plain_opening(model, lang),
        describe_origin(model, lang),
        describe_integrity(model.integrity, lang),
        describe_speed(result, lang, conclude=conclude),
    ]
    if verdict == NO_VERDICT:
        reasons = "; ".join(result.reasons) if result.reasons else "unavailable"
        if lang == "en":
            sentences.append(
                "Engineering verdict: NO VERDICT. Judged vibration ratios are not an "
                "engineering conclusion for this run and are not actionable. "
                f"Reasons from the pre-registered rule: {reasons}."
            )
            sentences.append("This comparison does not diagnose a fault.")
        else:
            sentences.append(
                "Verdict technique : NO VERDICT. Les rapports vibratoires jugés ne sont pas "
                "une conclusion technique pour cette exécution et ne sont pas actionnables. "
                f"Motifs de la règle préenregistrée : {reasons}."
            )
            sentences.append("Cette comparaison ne pose pas de diagnostic de panne.")
    elif verdict == WITHIN:
        if lang == "en":
            sentences.append(
                "Engineering verdict: WITHIN REMOUNT SPREAD. Each available judged vibration "
                "ratio is stated against its band below. This comparison does not diagnose a fault."
            )
        else:
            sentences.append(
                "Verdict technique : WITHIN REMOUNT SPREAD. Chaque rapport vibratoire jugé "
                "disponible est indiqué ci-dessous par rapport à sa bande. "
                "Cette comparaison ne pose pas de diagnostic de panne."
            )
        for key, _en, _fr in _INDICATORS:
            band = BANDS[key]
            sentences.append(describe_indicator(key, result.ratios.get(key, float("nan")), band, lang))
    elif verdict == CHANGED:
        outside = [
            key for key, _en, _fr in _INDICATORS
            if _indicator_place(result.ratios.get(key, float("nan")), BANDS[key]) == "outside"
        ]
        speed_outside = np.isfinite(result.speed_change_pct) and abs(result.speed_change_pct) > SPEED_CHANGE_PCT
        if lang == "en":
            if outside:
                lead = ("Judged vibration ratios outside their bands are listed below. "
                        "Cause unknown. This is a measured change, not a diagnosed fault.")
            elif speed_outside:
                lead = ("The rotational-speed change exceeds its limit. Vibration ratios are "
                        "listed against their bands. Cause unknown. This is a measured change, "
                        "not a diagnosed fault.")
            else:
                lead = ("The rule returned CHANGED. An unavailable ratio is not stated as a "
                        "numeric finding. Cause unknown. This is a measured change, not a "
                        "diagnosed fault.")
            sentences.append("Engineering verdict: CHANGED BEYOND REMOUNT SPREAD. " + lead)
        else:
            if outside:
                lead = ("Les rapports vibratoires jugés hors de leur bande sont listés ci-dessous. "
                        "Cause inconnue. C'est un changement mesuré, pas un diagnostic de panne.")
            elif speed_outside:
                lead = ("La variation de vitesse de rotation dépasse sa limite. Les rapports "
                        "vibratoires sont listés par rapport à leur bande. Cause inconnue. "
                        "C'est un changement mesuré, pas un diagnostic de panne.")
            else:
                lead = ("La règle a renvoyé CHANGED. Un rapport indisponible n'est pas présenté "
                        "comme un constat chiffré. Cause inconnue. C'est un changement mesuré, "
                        "pas un diagnostic de panne.")
            sentences.append("Verdict technique : CHANGED BEYOND REMOUNT SPREAD. " + lead)
        for key, _en, _fr in _INDICATORS:
            band = BANDS[key]
            sentences.append(describe_indicator(key, result.ratios.get(key, float("nan")), band, lang))
    else:
        if lang == "en":
            sentences.append(f"Engineering verdict: {verdict}. No narrative is attached to an unknown verdict.")
        else:
            sentences.append(f"Verdict technique : {verdict}. Aucun texte n'est attaché à un verdict inconnu.")

    if model.context_applies and verdict != NO_VERDICT:
        hyps = default_site_hypotheses(lang)
        if lang == "en":
            sentences.append(
                "Unverified hypotheses from the documented site notes for this visit pair only "
                "(not confirmed by these measurements): " + " ".join(hyps)
            )
        else:
            sentences.append(
                "Hypothèses non vérifiées, uniquement pour cette paire de visites documentée "
                "(non confirmées par ces mesures) : " + " ".join(hyps)
            )
        if verdict == CHANGED:
            sentences.append(
                "A planned evening visit 3, with the same rule, will help separate these possible causes."
                if lang == "en" else
                "Une 3e visite prévue en soirée, avec la même règle, aidera à séparer ces causes possibles."
            )
    elif not model.context_applies:
        if lang == "en":
            sentences.append(
                "Site notes, outdoor-temperature remarks and the seating-angle note from the "
                "documented 29 Nov / 8 Dec exhaust visits are not applied to this input set."
            )
        else:
            sentences.append(
                "Les notes de site, les remarques de température extérieure et la note d'angle "
                "de pose des visites documentées du 29 nov. / 8 déc. ne sont pas appliquées "
                "à ce jeu d'entrées."
            )
    return sentences


def executive_text(model: ReportModel, lang: str) -> str:
    return " ".join(executive_sentences(model, lang))


def _executive_html(model: ReportModel, lang: str) -> str:
    paragraphs = "".join(f"<p>{html.escape(sentence)}</p>" for sentence in executive_sentences(model, lang))
    return paragraphs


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


def _hz(value: float) -> str:
    if not np.isfinite(value):
        return "unavailable"
    return f"{value:.3f} Hz"


def _comparison_status(verdict: str, finite: bool, inside: bool) -> str:
    if verdict == NO_VERDICT:
        return "not concluded"
    if not finite:
        return "unavailable"
    return "within" if inside else "outside"


def _comparison_table(model: ReportModel) -> str:
    result = model.comparison
    speed_finite = np.isfinite(result.speed_change_pct)
    speed_inside = bool(speed_finite and abs(result.speed_change_pct) <= SPEED_CHANGE_PCT)
    rows = [
        ("Rotational speed (Hz)", _hz(result.reference.speed_hz), _hz(result.later.speed_hz),
         _pct(result.speed_change_pct), f"±{SPEED_CHANGE_PCT:.0f} %",
         _comparison_status(result.verdict, speed_finite, speed_inside)),
    ]
    labels = {
        "1x": "1× rotational vibration amplitude (z)",
        "3x": "Blade-pass vibration (3×, z)",
        "240+1x": "240 Hz + 1× electrical-related (z)",
        BROADBAND: "Broadband 10–1000 Hz (z)",
    }
    for measure, band in BANDS.items():
        ratio = result.ratios.get(measure, float("nan"))
        finite = bool(np.isfinite(ratio))
        inside = bool(finite and (1.0 / band) <= ratio <= band)
        rows.append((
            labels.get(measure, measure),
            _mg(result.reference.level_z.get(measure, float("nan"))),
            _mg(result.later.level_z.get(measure, float("nan"))),
            _ratio(ratio),
            f"{1 / band:.2f}–{band:.2f}×",
            _comparison_status(result.verdict, finite, inside),
        ))
    head = ("<tr><th>Measure (RAW)</th><th>Visit 1</th><th>Visit 2</th>"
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
          {_executive_html(model, "fr")}
        </section>
        """
    if model.data_origin == "measured":
        origin_line = "data origin: measured ADXL355 (RAW unless labelled)"
    elif model.data_origin == "synthetic":
        origin_line = "data origin: synthetic fixture (not a machine measurement)"
    else:
        origin_line = "data origin: unavailable (not described as a machine measurement)"
    speed_v1 = _hz(model.comparison.reference.speed_hz)
    speed_v2 = _hz(model.comparison.later.speed_hz)
    if np.isfinite(model.comparison.reference.speed_hz):
        rpm1 = f"{model.comparison.reference.speed_hz * 60:.0f} rpm"
    else:
        rpm1 = "unavailable"
    if np.isfinite(model.comparison.later.speed_hz):
        rpm2 = f"{model.comparison.later.speed_hz * 60:.0f} rpm"
    else:
        rpm2 = "unavailable"
    if np.isfinite(model.bpf_hz):
        bpf_text = f"{model.blade_count} blades · BPF ≈ {model.bpf_hz:.1f} Hz from the finite visit speed used below"
    else:
        bpf_text = f"{model.blade_count} blades · BPF unavailable (rotational speed unavailable; no substitute)"
    comparison_note = (
        "NO VERDICT: ratios in this table are not actionable engineering conclusions."
        if model.comparison.verdict == NO_VERDICT else
        "Status uses the pre-registered bands. A ratio inside a band is reported as that ratio and its band position."
    )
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
        "Temperature qualification: unavailable for this input set. "
        "No ice-bath result is attached unless this report is the documented exhaust visit pair."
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
  {_esc(origin_line)}</p>
  <p><span class="verdict {_verdict_class(model.comparison.verdict)}">{_esc(model.comparison.verdict)}</span></p>

  <section>
    <h2>Executive summary</h2>
    {_executive_html(model, "en")}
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
      <tr><th>Rotational speed (visit medians)</th>
          <td>Visit 1 { _esc(speed_v1) } ({_esc(rpm1)}); Visit 2 {_esc(speed_v2)} ({_esc(rpm2)}).
          Distinct from 1× vibration amplitude.</td></tr>
      <tr><th>Blades / blade-pass</th>
          <td>{_esc(bpf_text)}</td></tr>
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
    existing Welch ASD and ±0.5 Hz line windows. Visit-level figures weight each sensor seating
    equally (median of seating medians). Electrical-related components (240 Hz and
    240 Hz + 1×) are frequency labels, not a confirmed electrical fault. Rotational speed
    (Hz) is separate from 1× rotational vibration amplitude (mg).</p>
    <p>{_esc(comparison_note)}</p>
    {_vibration_table(model)}
    {spectrum_block}
  </section>

  <section>
    <h2>Comparison (pre-registered rule)</h2>
    <p>Baseline = visit 1. Current = visit 2. Ratios and bands come from
    <span class="mono">af_signal.visit_compare</span> without threshold changes.
    Successful report generation is independent of this engineering verdict.
    {_esc(comparison_note)}</p>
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
      <li><strong>Missing data.</strong> Unavailable values stay labelled unavailable.
          Synthetic inputs are labelled synthetic and are not described as machine measurements.
          Measured and synthetic captures are not combined in one report.</li>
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


def default_site_hypotheses(lang: str = "en") -> tuple[str, ...]:
    """Hypotheses from documented visit-2 site notes (unverified; attributed)."""
    if lang == "fr":
        return (
            "Visite le matin (visite 2) contre le soir (visite 1) — notes de site, "
            "document de résultat de la visite 2.",
            "Air extérieur d'environ −2 °C (visite 2) contre environ 10 °C (visite 1) — "
            "rapporté sur place par l'opérateur ; non mesuré par le montage.",
            "Ascenseur de l'immeuble remis en service pour essais à la visite 2 "
            "(hors service à la visite 1) — notes de site ; on ne sait pas s'il partage "
            "l'alimentation électrique du ventilateur.",
        )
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
