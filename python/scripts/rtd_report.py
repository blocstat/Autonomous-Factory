"""Report the PT100 temperature series stored in an ADXL355 capture file.

Bench tests T0-T4 of docs/PHASE1_TEMPERATURE_PLAN.md. The capture is made
as usual with capture_adxl355.py while the temperature firmware runs; its
AF,rtd lines hold one temperature reading per second.

Usage, from the repository root:

    python python/scripts/rtd_report.py <capture.csv> --test room
    python python/scripts/rtd_report.py <capture.csv> --test ice
    python python/scripts/rtd_report.py <capture.csv> --test warm
    python python/scripts/rtd_report.py <capture.csv> --test fault

--test room: T1, last 60 s (sd < 0.05 degC, no faults).
--test ice:  T2, last 120 s (mean within +/-1.0 degC, no faults).
--test warm: T3, time to 63 % of the step (no pass mark).
--test fault: T4, capture with one probe wire out: every reading faulted.
Every run also prints T0 (register read-back) and saves a plot.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from af_signal.adxl355_stream import load_capture_csv  # noqa: E402
from af_signal.rtd import (  # noqa: E402
    ICE_WINDOW_S,
    ROOM_WINDOW_S,
    check_fault,
    check_ice,
    check_room,
    parse_rtd_lines,
    rtd_id,
    step_response,
    summarize,
    window,
)

DEFAULT_OUT = ROOT.parent / "data" / "measured" / "adxl355" / "out"


def plot(readings, path: Path, title: str) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 3.5))
    ax.plot([r.t_s for r in readings], [r.temp_c for r in readings], ".-", ms=3, lw=0.8)
    faults = [r.t_s for r in readings if r.faulted]
    for t in faults:
        ax.axvline(t, color="tab:red", alpha=0.3, lw=0.8)
    ax.set_xlabel("time since start of streaming (s)")
    ax.set_ylabel("PT100 temperature (degC)")
    ax.set_title(title + "  [measured, MAX31865 + PT100, offset not corrected]", fontsize=9)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=120)
    plt.close(fig)


def print_checks(checks) -> bool:
    ok = True
    for c in checks:
        print(f"  {'PASS' if c.passed else 'FAIL'}  {c.name}  {c.detail}")
        ok = ok and c.passed
    return ok


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("capture", type=Path)
    ap.add_argument("--test", choices=["room", "ice", "warm", "fault", "none"], default="none")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args(argv)

    cap = load_capture_csv(args.capture)
    ident = rtd_id(cap.text_lines)
    if ident is None:
        print("T0: no AF,rtd_id line: was the temperature firmware flashed?")
        return 1
    t0_ok = ident.get("result") == "PASS"
    print(f"T0 register read-back: {'PASS' if t0_ok else 'FAIL'}  "
          f"config={ident.get('config')} expected={ident.get('expected')}")
    readings = parse_rtd_lines(cap.text_lines)
    if not readings:
        print("No AF,rtd readings in this capture.")
        return 1

    whole = summarize(readings)
    print(f"Readings: {whole.n} over {whole.end_s - whole.start_s:.0f} s, "
          f"{whole.n_fault} faulted, MAX31865 SPI errors {whole.spi_errors}")
    if not math.isnan(whole.mean_c):
        print(f"Whole capture: mean {whole.mean_c:.3f} degC, min {whole.min_c:.3f}, "
              f"max {whole.max_c:.3f}; firmware vs host arithmetic within "
              f"{whole.max_code_mismatch_c:.4f} degC")

    ok = t0_ok
    if args.test == "room":
        s = summarize(window(readings, last_s=ROOM_WINDOW_S))
        print(f"T1 room, last {ROOM_WINDOW_S:.0f} s: mean {s.mean_c:.3f} degC, sd {s.sd_c:.4f}")
        ok = print_checks(check_room(s)) and ok
    elif args.test == "ice":
        s = summarize(window(readings, last_s=ICE_WINDOW_S))
        print(f"T2 ice, last {ICE_WINDOW_S:.0f} s: mean {s.mean_c:+.3f} degC, sd {s.sd_c:.4f}")
        ok = print_checks(check_ice(s)) and ok
        print(f"  Offset to note for this probe: {-s.mean_c:+.3f} degC (not applied anywhere yet)")
    elif args.test == "warm":
        step = step_response(readings)
        if step is None:
            print("T3: no clear step (less than 0.5 degC change) found.")
        else:
            print(f"T3 warm: {step.initial_c:.2f} -> {step.final_c:.2f} degC, "
                  f"63 % reached {step.t63_s:.0f} s after the change began "
                  f"(at {step.start_s:.0f} s). Descriptive only, no pass mark.")
    elif args.test == "fault":
        ok = print_checks(check_fault(readings)) and ok

    out = args.out_dir / f"{args.capture.name.split('.')[0]}_rtd.png"
    plot(readings, out, args.capture.name)
    print(f"Plot: {out}")
    if args.test != "none":
        print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
