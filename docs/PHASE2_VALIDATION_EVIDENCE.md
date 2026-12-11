# Phase 2 validation evidence — through 8 December 2026

Reviewed `origin/main` at `1707a6de6b5e5b2db846a1db71326ee772c85929`. Measured,
uncalibrated ADXL355 only: [raw CSVs and CSV.gz](../data/measured/adxl355/raw).
Against the [proposed ladder, §§4.2, 6.1, 6.3](SYSTEMS_ENGINEERING_REVIEW.md):
**V2 partial; V3 not demonstrated.** No pass inferred from a different test.

## V2 — five unmoved captures at one speed, then five independent remounts

| Evidence (file date / mount / conditions) | Captures and physical seatings in order | Missing from the sequence |
|---|---|---|
| [Floor fan, session 1](PHASE1_FLOOR_FAN_RESULTS_2026-11-27.md), `20261127`, `fan-box-top`, [blocks 3–7](PHASE1_FLOOR_FAN_PLAN.md) | 16 relevant files. Initial seating: `speed-3` ×3, `speed-2` ×3, `speed-1` ×3, then `speed-3` ×3 after a four-hour pause. Four `remount` singles at 3 → five seats total. | At 3, two more consecutive repeats before moving and one more remount. Six at the same setting across speed changes are not five uninterrupted repeats. At 1 and 2 each: two more repeats and all five remounts. |
| [Exhaust visit 1](PHASE1_EXHAUST_FAN_RESULT_2026-11-29.md), `20261129`, `exhaust-plate` | 14 plate files of 16: `steady` r1–3 + one `steady-long`, four `remount` singles, then `steady` r4–9 on return from two excluded `wall-ref` files. Six plate seats. | One more initial file even counting the long run (two if matching 30 s). Five physical reseats including the return. Six repeats on the last seat came **after**, not before, the moves. |
| [Exhaust visit 2](PHASE1_EXHAUST_FAN_VISIT2_RESULT_2026-12-08.md), `20261208`, `exhaust-plate` | 10 plate files of 11: exclude `setup-check`; `steady` r1–3, four `remount` singles, one more reseat for `steady` r4–6. Six seats. | Two more initial repeats; all five reseats represented. |

No such sequence on the multi-rotor cooling pad: changes of weight, board vs frame,
and restarts are not controlled reseats. No warm-up slices, sham restarts, later
load tests or separate visits counted as repeats. Only the three series above
have `remount` captures. Missing counts describe the old blocks, not files that
can be appended now.

### New descriptive CVs (%), not max/min spreads

Within = individual files on one undisturbed seating. Across = one median per
physical seating, equally weighted; “reseats” omits the original. Singletons
have no within CV. `n` counts files or seats respectively. Sample CV = 100 ×
SD (n−1 denominator) / mean. Small samples; differences include speed and time
drift. The ladder specifies reporting, not a CV cutoff.

Use floor **y** (strong 1×), exhaust **z** (plate normal), separately. `fine_speed`
locates 1× from vibration; amplitude is `line_rms` in g within ±0.5 Hz, not
peak spectral density. Band energy = integrated Welch power (g²), **not RMS**,
over [low, high) Hz using each file's rate. These are reanalysed features, not
the floor session's original peak method. The long file contributes once.
The floor remounts (22.150–22.342 Hz) follow the return to 3 (22.169–22.347 Hz),
not the earlier run (22.380–22.499 Hz). Exhaust seating medians span
28.622–28.662 Hz on visit 1 and 28.619–28.655 Hz on visit 2.

| Fan / block | Scope | n | 1× | 0–50 | 50–200 | 200–500 | 500–1000 |
|---|---|---:|---:|---:|---:|---:|---:|
| Floor 1 | within | 3 | 5.83 | 11.59 | 2.91 | 16.59 | 8.93 |
| Floor 2 | within | 3 | 0.47 | 0.95 | 1.32 | 2.36 | 8.37 |
| Floor 3 r1–3 | within | 3 | 1.85 | 3.72 | 6.58 | 11.38 | 5.51 |
| Floor 3 r4–6 | within | 3 | 1.80 | 3.58 | 8.13 | 35.34 | 4.25 |
| Floor 3 reseats | across | 4 | 1.97 | 3.91 | 3.85 | 29.34 | 10.37 |
| Floor 3 r4–6 + reseats | across | 5 | 1.79 | 3.58 | 6.78 | 28.51 | 9.01 |
| Exhaust visit 1 initial, short only | within | 3 | 0.20 | 0.45 | 4.83 | 1.68 | 1.72 |
| Visit 1 initial incl. long | within | 4 | 0.28 | 0.64 | 4.55 | 1.83 | 1.67 |
| Visit 1 final | within | 6 | 0.34 | 1.01 | 2.80 | 1.52 | 1.54 |
| Visit 1 `remount` only | across | 4 | 0.97 | 2.13 | 9.15 | 9.18 | 5.64 |
| Visit 1 reseats | across | 5 | 1.38 | 2.58 | 8.73 | 9.92 | 12.31 |
| Visit 1 all seats | across | 6 | 1.24 | 2.39 | 7.91 | 9.24 | 16.46 |
| Exhaust visit 2 initial | within | 3 | 0.49 | 1.00 | 5.88 | 1.00 | 1.60 |
| Visit 2 final | within | 3 | 0.36 | 0.38 | 1.12 | 2.06 | 2.32 |
| Visit 2 `remount` only | across | 4 | 1.36 | 1.96 | 3.94 | 3.34 | 4.05 |
| Visit 2 reseats | across | 5 | 1.20 | 1.78 | 3.42 | 3.13 | 3.58 |
| Visit 2 all seats | across | 6 | 1.55 | 2.72 | 3.61 | 6.16 | 3.58 |

## V3 — controlled imbalance is not established

| Criterion | Evidence | Result / gap |
|---|---|---|
| Baseline vs small and large at **each** speed, with separation margin | [Havit weight runs](PHASE1_WEIGHT_TEST_2026-11-24.md), [analysis rules](WEIGHT_TEST_ANALYSIS.md) | Baselines and reversals exist. No matched low, mid or high triplet: the pad has one nominal setting, multiple drifting rotors and unquantified loads. Tape and screw are attempts, not a verified two-size series. Two bags caused knocks, not a clean large class. No defensible per-speed class margin. |
| Independent 1× agreement within one FFT bin | [Pad has no tach wire](PHASE1_FLOOR_FAN_PLAN.md); [Welch analysis](../python/af_signal/weight_test.py) | No paired tach RPM. Cannot test `abs(f_peak − RPM/60) ≤ odr_estimate_hz / 32768` on this grid. Harmonics, blade-pass and fine speed reuse the accelerometer, not ground truth. |
| Other changes | [Floor speed](PHASE1_FLOOR_FAN_SPEED_RESULT_2026-11-28.md); [exhaust visit 2](PHASE1_EXHAUST_FAN_VISIT2_RESULT_2026-12-08.md) | **DETECTED** = intake restriction changed speed. **CHANGED BEYOND REMOUNT SPREAD** = unexplained between-visit change. Neither tests imbalance. |

**Weight evidence.** November 2026 file times (Toronto, EST); 24th `board-beside`,
25th `frame-left`. First five rows: three off / three on / three off, with some
baselines reused. Last three: six on and twelve off including sham. Medians
follow contiguous off/on groups (sham joins preceding off). Descriptive gap =
weakest weighted − strongest unweighted capture including controls, in µg/√Hz
before rounding. This checks for overlap, **not** a new rule or speed-matched
margin. Tracked y 1× peak across candidate fans except the last row.

| Start / load | Group medians | Gap | Recorded verdict and limitation |
|---|---|---:|---|
| 24 07:11 two bags | 22/21/24 | −15.5 | Rub DETECTED; imbalance untested / script INCONCLUSIVE |
| 24 07:42 middle tape | 39/26/25 | −16.2 | NOT DETECTED; script INCONCLUSIVE (drift) |
| 24 08:20 middle screw | 29/30/34 | −20.7 | NOT DETECTED; script INCONCLUSIVE (too few speed matches) |
| 24 10:32 middle screw repeat | 29/39/45 | −16.2 | INCONCLUSIVE (drift); no growth beyond baseline spread |
| 24 11:09 left screw | 27/108/22 | −0.4 | Growth, but INCONCLUSIVE (drift) |
| [24 21:30 left confirmation](PHASE1_LEFT_FAN_CONFIRM_2026-11-24.md) | 21/23/25/78/21 | −10.9 | NOT CONFIRMED / NOT DETECTED; first round weak |
| [25 00:52 left screw](PHASE1_FRAME_MOUNT_2026-11-25.md) | 22/90/24/20/20 | −165.1 | INCONCLUSIVE (session rub guard); scripted 1× NOT DETECTED. Post-hoc band not a pass. |
| [25 21:59 left screw, z 13–19 Hz](PHASE1_PREREG_FRAME_15HZ_RESULT_2026-11-25.md) | 493/5584/1140/23395/565 | +3664.9 | NOT DETECTED: sham also crossed the fixed 3× threshold. Not identified as 1×. |

## One decision for Rami

Close V2 first. Reanalysis cannot supply missing physical repeats in order.
Run **one** warmed, unobstructed floor-fan block at knob 3, `fan-box-top`, subject
to the [existing safety and mounting rules](PHASE1_FLOOR_FAN_PLAN.md): five
clean 30 s captures untouched, then one after each of five independent reseats
on the outline. Log seating IDs and speed; no weights, speed changes or restarts.
Count V2 documented for that condition only if all ten are clean at the same
operating point and both CV sets above are reported; otherwise keep it open.
No V3 claim follows.

## Reproduce from repository root

Use Python with [repository requirements](../python/requirements.txt) installed.
The first command lists all remount series; the Python block prints counts, CVs,
weight medians, gaps and script verdicts. It uses the documented 22:03 retake
instead of the corrupt 22:00 r3 on 25 Nov (Toronto, EST).

```bash
git ls-files 'data/measured/adxl355/raw/*_adxl355_remount_*'
PYTHONPATH=python python - <<'PY'
from pathlib import Path
import numpy as np
from af_signal.weight_test import capture_from_file, spectrum, analyse
from af_signal.baseline import line_rms
from af_signal.fine_speed import fine_speed
from af_signal.visit_compare import assign_seatings

R = Path("data/measured/adxl355/raw")
def cv(label, rows):
    x = np.array(rows)
    assert np.isfinite(x).all() and len(x) > 1
    print(label, len(x), "Hz", x[:,0].min().round(3), x[:,0].max().round(3),
          "CV", (100*x.std(0, ddof=1)/x.mean(0))[1:].round(2))

for day in ["20261127", "20261129", "20261208"]:
    floor = day == "20261127"
    mount, a = ("fan-box-top", 1) if floor else ("exhaust-plate", 2)
    paths = sorted(R.glob(f"{day}-*_adxl355_*_{mount}_r*.csv*"))
    tags = [p.name.split("_")[2] for p in paths]
    if floor:
        ids = [t if t.startswith("speed-") else ("R"+p.stem[-1] if t=="remount" else None)
               for t,p in zip(tags,paths)]
    else:
        ids = assign_seatings(tags)
    groups = {}
    for p,i in zip(paths,ids):
        if i is None: continue
        c = capture_from_file(p, "off")
        assert c.data_origin == "adxl355" and not c.quality_problems
        f,s = spectrum(c.g,c.rate_hz)
        hz = fine_speed(c.g,c.rate_hz).speed_hz
        edges = [0,50,200,500,1000]
        e = [sum(s[(lo<=f)&(f<hi),a]**2)*f[1] for lo,hi in zip(edges,edges[1:])]
        groups.setdefault(i,[]).append([hz,line_rms(f,s,hz)[a],*e])
    print(day, len(paths), sum(map(len,groups.values())), {k:len(v) for k,v in groups.items()})
    if floor:
        for k in ["speed-1","speed-2","speed-3"]: cv(k,groups[k][:3])
        cv("return",groups["speed-3"][3:])
        re = [groups["R"+str(j)][0] for j in range(1,5)]
        cv("reseats",re)
        cv("all seats",[np.median(groups["speed-3"][3:],0),*re])
    else:
        cv("initial short",groups[0][:3])
        if len(groups[0])>3: cv("initial incl. long",groups[0])
        cv("final",groups[5])
        m = [np.median(groups[j],0) for j in range(6)]
        cv("remount only",m[1:5])
        cv("reseats",m[1:])
        cv("all seats",m)

for run in ["24-0711 0744","24-0742 0821","24-0820 0850","24-1032 1110",
            "24-1109 1153","24-2130 2323","25-0052 0202","25-2159 2255"]:
    lo,hi = run.split()
    files = sorted(p for p in R.glob("202611"+lo[:3]+"*_adxl355_*.csv")
                   if lo[3:]<=p.name[9:13]<=hi and "steady-check" not in p.name
                   and "2200_adxl355_baseline_frame-left_r3" not in p.name)
    assert len(files) == (9 if lo<"24-2130" else 18)
    args = dict(axis="z",band=(13,19)) if lo=="25-2159" else {}
    r = analyse([capture_from_file(p) for p in files],**args)
    assert r.data_origin=="adxl355"
    off,on = [[c.level*1e6 for g in r.groups if g.state==state for c in g.captures]
              for state in ["off","on"]]
    print(lo,len(off),len(on),[round(g.level*1e6) for g in r.groups],
          round(min(on)-max(off),1),r.rub_verdict,r.verdict,r.notes,r.reasons)
PY
```
