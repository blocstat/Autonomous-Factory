"""Floor-fan 6x test: does carton on the intake raise the 6x line, beyond speed?

Applies the pre-registered rule (python/af_signal/six_x.py,
docs/PHASE1_FLOOR_FAN_SIXX_PREREG.md) to the captures.

Usage, from the repository root (the shell glob sorts files in time order):

    python python/scripts/fan_six_x_test.py data/measured/adxl355/raw/2026MMDD-*_fan-box-top_*

The warmup capture gives the speed reference (30 s pieces from 60 s on).
Files with condition fan-off, tap-test or stream-check are listed and skipped.
The others must form, in time order, the 9 blocks N C N F N C N F N
(no-carton, carton, frame). Captures with bad data or a bump (800-1500 Hz z
kurtosis above 5) are left out.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from af_signal.adxl355_stream import LSB_PER_G, load_capture_csv  # noqa: E402
from af_signal.six_x import (  # noqa: E402
    MATCHED_PASS, MOUNT_LIMIT_G, ORDER, PASS_RATIO, SPEED_MATCH, mount_drift_g, mount_ok, six_x,
    six_x_verdict, warmup_reference,
)
from af_signal.weight_test import BUMP_KURTOSIS, ODR_FALLBACK_HZ, quality_problems, rub_level  # noqa: E402

SKIP = ("fan-off", "tap-test", "stream-check")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("files", nargs="+", type=Path)
    args = ap.parse_args(argv)

    print("data_origin: adxl355 (real measurement). Household fan, not a machine.\n")
    blocks: list[tuple[str, list[tuple[float, float]]]] = []
    warm: list[tuple[float, float]] = []
    means: list[tuple[str, np.ndarray]] = []  # from block 2 on, for the mount check
    for path in args.files:
        loaded = load_capture_csv(path)
        condition = loaded.header.get("condition", "?")
        if condition in SKIP:
            print(f"{path.name}: {condition}, skipped")
            if condition == "fan-off" and blocks:
                g_off = load_capture_csv(path).counts.astype(np.float64) / LSB_PER_G
                means.append((path.name, g_off.mean(axis=0)))
            continue
        try:
            rate = float(loaded.header.get("odr_estimate_hz", ""))
        except ValueError:
            rate = ODR_FALLBACK_HZ
        g = loaded.counts.astype(np.float64) / LSB_PER_G
        problems = list(quality_problems(loaded.header))
        if condition == "warmup":
            if problems:
                print(f"{path.name}: warmup, LEFT OUT: {', '.join(problems)}")
                continue
            pieces = warmup_reference(g, rate, loaded.index)
            warm += pieces
            print(f"{path.name}: warmup, {len(pieces)} reference pieces, speed "
                  + "  ".join(f"{s:.3f}" for s, _ in pieces))
            continue
        _, kurt = rub_level(g, rate)
        if kurt > BUMP_KURTOSIS:
            problems.append(f"bump (kurtosis {kurt:.1f})")
        r = six_x(g, rate)
        means.append((path.name, g.mean(axis=0)))
        flag = f"  LEFT OUT: {', '.join(problems)}" if problems else ""
        lv = " ".join(f"{v * 1e6:6.0f}" for v in r.level_g)
        print(f"{path.name}: {condition}, fine speed {r.speed_hz:.4f} Hz, 6x x/y/z {lv} ug, "
              f"3x x {r.three_x_g[0] * 1e6:6.0f} ug{flag}")
        cap = [] if problems else [(r.speed_hz, r.rule_level_g)]
        if blocks and blocks[-1][0] == condition:
            blocks[-1][1].extend(cap)
        else:
            blocks.append((condition, cap))

    found = tuple(c for c, _ in blocks)
    if found != ORDER:
        print(f"\nBlocks found {found}, expected {ORDER}. No verdict.")
        return 2
    v = six_x_verdict([b for _, b in blocks], warm)
    print("\nBlock median 6x level, x (ug), in order: "
          + "  ".join(f"{x * 1e6:.0f}" for x in v.block_level_g))
    if v.carton_ratio:
        print("Carton rounds (x):        " + "  ".join(f"{x:.2f}" for x in v.carton_ratio))
        print("Frame rounds (x):         " + "  ".join(f"{x:.2f}" for x in v.frame_ratio))
        print("No-carton controls (x):   " + "  ".join(f"{x:.2f}" for x in v.control_ratio))
        med = f"median {np.median(v.matched_ratio):.2f}" if v.matched_ratio else "none"
        print(f"Speed-matched carton (x): {len(v.matched_ratio)} captures, {med}  ("
              + "  ".join(f"{x:.2f}" for x in v.matched_ratio) + ")")
    print(f"Pass marks: carton rounds average >= {PASS_RATIO}x, each >= 1.25x; "
          f"speed-matched (+/-{SPEED_MATCH * 100:.1f} %) median >= {MATCHED_PASS}x; "
          f"controls within 1/{PASS_RATIO}-{PASS_RATIO}x.")
    print(f"\nVERDICT: {v.verdict}")
    for reason in v.reasons:
        print(f"  - {reason}")
    drift = mount_drift_g([m for _, m in means])
    status = "OK" if mount_ok([m for _, m in means]) else "MOUNT MOVED: the session is not valid"
    print(f"\nMOUNT CHECK: static g moved by {drift:.3f} g from block 2 to the end check "
          f"(limit {MOUNT_LIMIT_G} g): {status}")
    for name, m in means:
        print(f"  {name}: mean g x {m[0]:+.4f}  y {m[1]:+.4f}  z {m[2]:+.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
