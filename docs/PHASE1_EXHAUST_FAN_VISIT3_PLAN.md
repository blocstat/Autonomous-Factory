# Wall exhaust fan, visit 3: did the visit-2 change stay, and why? (pre-registered)

**Status:** draft written on 10 December 2026, before any visit-3 capture. **Rami approved the plan ("Plan appouve") at 1:37 PM Toronto on 11 December 2026, before any visit-3 capture.** He had approved the probe-off block (block 4) separately at 1:34 PM the same day. **Nothing here changes after the first visit-3 capture.**

**Question.** On visit 2 (8 Dec, morning) the strongest line, 240+1× (268.6 Hz) on z, read **0.35×** its visit-1 level, and broadband read 0.67×. Speed, 1× and blade pass did not move. The rule's verdict was CHANGED BEYOND REMOUNT SPREAD, cause unknown (`docs/PHASE1_EXHAUST_FAN_VISIT2_RESULT_2026-12-08.md`). Visit 3 asks:
1. Does the change stay? (Same rule as visit 2, unchanged.)
2. Which of the candidate causes can be ruled out?

**What this is not.** It is not fault detection and not predictive maintenance. Nothing is changed on the fan on purpose. A cause "ruled out" here means "does not fit these captures", not "proven".

**Time needed:** about 1 h 50 min on site, of which about 25 minutes is captures.

## Facts, assumptions and recommendations

**Established (from the repo and the visit records):**
- Visit 1: 29 Nov, 6:18–7:23 PM Toronto, outdoor about 10 °C (Rami), elevator out of service, visit-1 firmware, no probe on the plate.
- Visit 2: 8 Dec, 7:50–8:22 AM Toronto, outdoor about −2 °C (Rami), elevator back in service (testing), PT100 firmware (PR #27), PT100 probe taped to the plate 1–2 cm left of the magnet.
- Within each visit, remounts move 240+1× z by at most 1.18× (visit 1) and 1.11× (visit 2). Every visit-2 seating (69.5–76.7 mg) is below every visit-1 seating (189.9–223.9 mg).
- The line did not move in frequency (268.65 vs 268.64 Hz).
- The ADXL355 driver code is identical in both firmwares: `git diff 8cfd1d7 7918206 -- firmware` changes `main.cpp` and adds the MAX31865 files, but touches no `adxl355.*` file. The sensor's range, rate and filter settings are the same. Visit 2's data path was clean, at 4,008.4–4,008.6 Hz.

**New, found after visit 2 by looking (post hoc, 10 Dec):** the noise floor between the lines changed too, not only the line.
- z floor (median ASD) at 250–280 Hz roughly halved, while at 330–410 Hz it roughly doubled. At 100–140 Hz it did not move.
- The ratio "floor 330–410 Hz / floor 250–280 Hz" on z read **0.20–0.33** in all 13 visit-1 plate captures and **0.82–0.95** in all 10 visit-2 plate captures. There is no overlap, and remounts did not move it across that gap.
- **Why it matters.** The floor there is broadband noise (air and mechanics), not the motor's electrical lines. A line and the floor around it dropping together fits a change in **how the plate carries vibration near 260–280 Hz** (a resonance that moved or was damped) better than a change in the motor's electrical forces alone. This is a hypothesis, not a finding: it was found by looking at visit 2, so visit 3 is its first fair test.

**Candidate causes, and what visit 3 can do about each:**

| Candidate | Differs v1 → v2? | How visit 3 tests it |
| --- | --- | --- |
| A. Time of day (building electrical load) | evening → morning | Visit 3 in the **evening**, like visit 1. |
| B. Outdoor or air temperature | ~10 °C → ~−2 °C | Recorded only. Can't be chosen; December evenings are likely cold. |
| C. Elevator in service | off → on | Recorded. Likely still on at visit 3, so it stays the same as visit 2. |
| D. PT100 probe and tape on the plate (added damping or mass near the magnet) | none → taped 1–2 cm away | **Probe test:** same seating, probe on, then probe off (block 4). |
| E. Firmware (PR #27) | visit-1 → PT100 firmware | Kept the same as visit 2. Ruled out if the line returns with this firmware. Not swapped on site (see "Not in this plan"). |
| F. A change in the fan itself | unknown | Not separable from the others by visits alone. |

## Safety (same as visits 1 and 2, not optional)

All of the safety rules in `docs/PHASE1_EXHAUST_FAN_PLAN.md` apply. In short:
- Record only. **Never switch the fan or the disconnect on or off**, and never touch the disconnect, conduit, motor or guard.
- Leave the dusty guard as it is.
- The magnet goes on the grey steel panel, on the outline, away from the guard opening.
- Cables (ribbon and PT100) are taped flat, and nothing hangs near the blades. When the probe comes off the plate in block 4, it is taped flat to the wall, away from the guard, never left dangling.
- Use a stable stepladder with someone else present. If the plate can't be reached safely, stop.
- Take everything away at the end.

## Before the visit (at home)

1. **Approve the rule.** Rami reads this plan and writes his approval before any visit-3 capture (the approval line at the top).
2. **Merge this PR** so the Mac's `main` has `exhaust_visit3_checks.py`.
3. **Firmware: leave it as it is.** The board keeps the PT100 firmware used on visit 2. Check at boot that the `AF,rtd_id` line appears. Don't reflash.
4. **Pick an evening.** Start captures at about **6:15–6:30 PM** Toronto (visit 1 started at 6:18 PM). About one week after visit 2, e.g. 14–16 Dec, works.
5. **Pack:** stepladder, painter's tape, marker, the PT100 already wired to the MAX31865, phone (photos, outdoor temperature), Mac charger.

## Setup on site (lessons from visits 1 and 2)

- **Mac.** On mains power, lid open, on a stable surface. Don't let it sleep.
- **RST.** Press RST on the ESP32 before the first capture. If CRC errors or a stall appear, press RST again before a redo.
- **Connector blocks.** Reseat them, then wrap each one in a turn of tape.
- **USB cable.** Tape it down. Don't touch it during captures.
- **Ribbon.** Tape it to the panel a few cm from the magnet.
- **Stand still.** Nobody walks nearby during a capture. If a car passes or the garage door runs, write it down.
- **Outline.** Check that the outline tape is still on the plate. Photograph the magnet face and the plate spot before the first seating. If anything is stuck to either (grit, tape, paint flakes), photograph it, wipe it off with a dry cloth, and write it down.
- **Square the edges.** Every time the magnet goes on, press its edges flat against the outline tape. On visit 2, remounts 1–2 sat about 2° turned (y +0.031 g) until the edges were squared.
- **PT100 probe.** Taped flat to the plate in the **same place as visit 2** (1–2 cm left of the magnet), same tape. Note the time it went on; wait at least 5 minutes before block 1.
- **Remote Control.** Captures start only on Rami's own words ("ready", "go"). For remounts: Rami reseats, writes "ready", the Mac waits 30 s and captures.

## Captures

All are run from `autonomous-factory/` on the Mac, with `--port /dev/cu.usbserial-0001 --mount exhaust-plate`, 30 s each. Nobody touches the plate, the wall or the cables during a capture.

| # | Block | `--condition` | Repeats | Before it |
| --- | --- | --- | --- | --- |
| 0 | Setup check | `setup-check` | r1 | setup done; check the ID lines, data path and `mean g` |
| 1 | Steady | `steady` | r1–r3 | hands off, wait 1 min |
| 2 | Remount | `remount` | r1–r4 | magnet off, back on the outline with edges squared, wait 30 s, capture. Repeat 4 times. |
| 3 | Reseat and steady (probe on) | `steady` | r4–r6 | magnet off once more, back on squared, wait 1 min |
| 4 | **Probe off** (same seating) | `probe-off` | r1–r3 | **without touching the magnet or the ribbon,** peel the PT100 probe and all of its tape off the plate and tape it flat to the wall, away from the guard. Wait 1 min. |

Blocks 0–3 are visit 2's sequence, unchanged. Block 4 is new. `probe-off` is not a plate condition in the rule, so the verdict ignores it.

Example command, block 4, first capture:

```bash
python python/scripts/capture_adxl355.py --port /dev/cu.usbserial-0001 --mount exhaust-plate --condition probe-off --repeat 1
```

**After each capture, read the printed `mean g` line.** Visits 1 and 2 read about **x +1.02, y −0.01, z +0.015**.

**Redo, at most once per capture,** with the next unused repeat number and a `--note` saying why. Same reasons as visit 2:

| Reason | What to do | The first file |
| --- | --- | --- |
| Data-path check failed (missing sets, CRC errors, gaps, SPI errors) or `sensor values` FAIL | press RST, redo | kept; the scripts leave it out |
| Any axis of `mean g` more than 0.05 g from the values above (blocks 1–3) | reseat squared on the outline, redo | kept; the scripts leave it out |
| Someone touched the plate, cable or ribbon, or walked by | redo | moved to `data/measured/adxl355/raw/discard/` |
| Block 4 only: `mean g` moved more than 0.01 g from block 3 (magnet disturbed while removing the probe) | **don't** reseat; write it down. The probe test is then VOID. | kept |

## Timeline on site (about 1 h 50 min)

| Time | What |
| --- | --- |
| 0:00–0:30 | Arrive, safety look, stepladder, outline and magnet photos, connectors, cables, probe on, Mac on power, RST |
| 0:30–0:35 | Setup check (block 0); probe settles from when it went on |
| 0:35–0:40 | Block 1 |
| 0:40–0:55 | Block 2 (4 remounts) |
| 0:55–1:00 | Block 3 |
| 1:00–1:07 | Block 4 (probe off) |
| 1:07–1:20 | Site notes, photos of the final setup |
| 1:20–1:50 | Pack up, captures pushed by the Mac; buffer for redos |

## Notes to write down on site (reported, not judged)

- Start and end times.
- Outdoor temperature (phone weather app, at the start) and the weather.
- **Elevator:** in service or not; heard running during any capture?
- Cars or the garage door during captures.
- Whether the outline was still there, and whether the magnet face or plate spot had anything on it.
- Whether the guard dust looks different, and whether anything near the fan changed.
- Probe on and off times.

## Rule (fixed once Rami approves)

### Verdict: unchanged from visit 2

The rule of `docs/PHASE1_EXHAUST_FAN_VISIT2_PREREG.md` and `python/af_signal/visit_compare.py`, unchanged: the same captures counted, the same seatings, the same five judged measures, the same bands. It is run twice:

- **Primary: visit 3 against visit 1** (the baseline). This is the verdict.
- **Secondary: visit 3 against visit 2.** Same code, same bands, with visit 2 as `--ref`. It shows whether visit 3 matches visit 2. (The script's printed text says "visit 1" for whatever `--ref` is.)

The yardstick is still the remount spread: visit 1's seatings spread up to 1.18× on 240+1× and visit 2's up to 1.11×. The bands (0.80–1.25×, 3× 0.77–1.30×) are not widened or narrowed.

### Extra checks (reported against fixed limits; they do not change the verdict)

Code: `python/af_signal/visit3.py`, script `python/scripts/exhaust_visit3_checks.py`.

**1. Where the strongest line sits.** Visit 3's 240+1× z (median of seatings) is:
- **at visit-1 level** if within 0.80–1.25× of visit 1 (165–258 mg);
- **at visit-2 level** if within 0.80–1.25× of visit 2 (59–92 mg);
- **at neither** otherwise. The two zones don't overlap.

**2. Floor shape.** z floor 330–410 Hz / 250–280 Hz, median of seatings:
- **visit-1 shape** if ≤ 0.35;
- **visit-2 shape** if ≥ 0.70;
- **in between** otherwise.

**3. Probe test** (block 3 against block 4, one seating). Ratio = median 240+1× z with the probe off / with it on:
- **VOID** if fewer than 2 clean captures on either side, or `mean g` moved more than 0.01 g (magnet disturbed).
- **PROBE EFFECT** if the ratio is ≥ 1.25× or ≤ 0.80×.
- **NO PROBE EFFECT** if the ratio is within 0.91–1.10×.
- **UNCLEAR** otherwise.
- Why these limits: within one seating, visit 1's 240+1× moved 1.01–1.03× over 3 captures and 1.03× over 10 minutes. So 1.10× is already generous, and 1.25× is far beyond anything one seating has shown.
- The floor shape of each probe-off capture is printed too (reported).

### What the outcomes mean (written before the data)

**Step 1, the line in the evening (from check 1):**

| Visit 3, 240+1× z | Reading |
| --- | --- |
| **At visit-1 level** | The visit-2 drop did not stay. Firmware (E) is ruled out: visit 3 runs the same firmware as visit 2. The elevator (C) is ruled out if it is in service again. A change in the fan (F) that stays is unlikely. Time of day (A) fits. If visit 3 is cold too, cold weather (B) alone is ruled out. |
| **At visit-2 level** | The drop stays, in the evening too. Time of day (A) alone is ruled out. Still open: probe (D, see step 2), weather (B, if cold again), elevator (C), firmware (E), the fan (F). |
| **At neither** | The line moves from visit to visit by more than a remount explains. The bands may be too tight for this machine over weeks. Report and rethink the bands before visit 4, by a new rule written before visit 4's data. |

**Step 1 if the visit runs in the morning.** _Added on 12 Dec 2026 at about 7:50 AM Toronto, before any visit-3 capture, when Rami started visit 3 on a Saturday morning instead of an evening. Nothing else changes: the verdict rule, the bands, the extra checks and their limits are as approved._ A morning visit repeats visit 2's hour (7:50 AM), so it can't test time of day the way an evening visit would. Read check 1 this way instead:

| Visit 3 (morning), 240+1× z | Reading |
| --- | --- |
| **At visit-1 level** | The visit-2 drop did not stay, at the same hour. Time of day (A) alone is ruled out, and so is the firmware (E). The elevator (C) is ruled out if it is in service. Weather (B) fits only if visit 3 is clearly milder than visit 2's −2 °C. |
| **At visit-2 level** | The drop stays at the same hour. Time of day (A) is still possible; an evening visit is still needed to test it. Still open: probe (D, see step 2), weather (B), elevator (C), firmware (E), the fan (F). |
| **At neither** | As above. |

Weekday against weekend is a further difference from visit 2 (Monday): write it down, and treat it as part of "building load" (A).

**Step 2, the same-seating probe test (check 3).** _Amended on 11 Dec 2026 (PR #36), after Rami's 1:37 PM approval and before any visit-3 capture: wording of this step and the probe-on/off pairing in the script only. Thresholds unchanged. Rami approved the amended wording at 2:08 PM Toronto._ Use the clean block 3 captures immediately before the first file labelled `probe-off`, then the clean block 4 captures. Report both medians in mg, their historical zones from check 1, and the off/on ratio together. The visit-wide median belongs to step 1.

| Paired observation | Interpretation |
| --- | --- |
| Starts at visit-2 level and rises to visit-1 level after removal | Supports a contribution from the probe and tape to the earlier drop. |
| Starts and stays at visit-2 level within the no-effect band | Removal had little measurable effect under visit-3 conditions. The earlier drop remains unexplained. |
| Already at visit-1 level before removal | Recovery occurred with the probe attached. Report any subsequent change separately. |
| Starts between the visit-1 and visit-2 levels | Report both medians and the ratio class. The pair cannot show whether the probe explains the visit-2 drop. |
| Falls to 0.80× or less (PROBE EFFECT, downward), or lands between historical levels | Report direction and magnitude. An effect in this visit may explain only part of the earlier drop or run in the opposite direction. |
| UNCLEAR or VOID | Keep the classification. The pair does not establish a probe effect. |

**If the result is PROBE EFFECT, in either direction:** the probe and tape change what the sensor sees. From the next visit, keep the probe at least 10 cm from the magnet (or off this plate), and start a new baseline with that layout.

**Step 3, the floor shape (check 2)**, tests the post-hoc hypothesis:
- If the line and the floor shape move together (both visit-1, or both visit-2), it supports "the plate's response near 260–280 Hz changed", not the motor's electrical forces alone.
- If they split (for example, line at visit-1 level but visit-2 shape), the hypothesis is weakened. Report it as such.

**What none of these can do.** Visits alone can't separate cold weather from a slow change in the fan or the building. If visit 3 reads at visit-2 level with no probe effect, the next useful step is a fixed condition that differs only in one thing, not more visits of the same kind. That gets its own plan.

## Analysis (after all captures)

Use `main` with this PR merged. Put the visit-3 date in place of `20261215`.

```bash
git checkout main && git pull
source .venv/bin/activate
R=data/measured/adxl355/raw
V1="$R/20261129-*_exhaust-plate_*.csv*"; V2="$R/20261208-*_exhaust-plate_*.csv"; V3="$R/20261215-*_exhaust-plate_*.csv"
python python/scripts/exhaust_visit_compare.py --ref $V1 --new $V3; echo "primary exit $?"
python python/scripts/exhaust_visit_compare.py --ref $V2 --new $V3; echo "secondary exit $?"
python python/scripts/exhaust_visit3_checks.py --v1 $V1 --v2 $V2 --new $V3
python python/scripts/exhaust_baseline.py $V3
for f in $V3; do python python/scripts/rtd_report.py "$f"; done
```

- **Exit codes:** 0 = WITHIN, 2 = CHANGED, 3 = NO VERDICT.
- **The plate temperature** of block 4 is not plate temperature: the probe is on the wall by then. Report it as such.
- **What to send back:** paste the outputs and the site notes. The results note will quote them, and nothing in it will be estimated.

## Acceptance tests (before the visit)

```bash
cd python && python -m pytest -q                       # 270 passed on main with this PR (248 + 22 new)
python -m pytest tests/test_visit3.py -q                # 22 passed
cd .. && R=data/measured/adxl355/raw
python python/scripts/exhaust_visit3_checks.py --v1 $R/20261129-*_exhaust-plate_*.csv* \
    --v2 $R/20261208-*_exhaust-plate_*.csv --new $R/20261208-*_exhaust-plate_*.csv
# expected (visit 2 standing in for visit 3): 240+1x "at visit-2 level";
# floor shape visit 1 0.23 visit-1 shape, visit 2 0.86 visit-2 shape; probe test VOID (no probe-off captures)
python python/scripts/exhaust_visit_compare.py --ref $R/20261208-*_exhaust-plate_*.csv --new $R/20261208-*_exhaust-plate_*.csv
# expected: visit 2 against itself, WITHIN REMOUNT SPREAD, exit 0
```

**The new tests** (`tests/test_visit3.py`):
- **SYNTHETIC:** floor shape known answer (lines don't move it); each zone edge; where-level edges; probe test effect either way, none, unclear, void (too few captures, magnet moved); picking the probe-on and probe-off captures from the visit-3 order, skipping bad data.
- **MEASURED:** every visit-1 plate capture falls in "visit-1 shape" and every visit-2 one in "visit-2 shape".

## Not in this plan (and why)

- **Swapping firmware on site** to test E directly. It would add a reflash on site (about 15 minutes, and a chance of a stall). The ADXL355 code is identical in both firmwares, and outcome "at visit-1 level" already rules E out. Worth doing only if visit 3 reads at visit-2 level with no probe effect, and then at home, not on site.
- **Measuring supply voltage.** That needs a meter on the fan's circuit, which means touching electrical gear we have agreed not to touch.
- **A morning repeat at visit 3.** Two sessions in one day would add hours. If needed, that is visit 4.
- **Calibrated levels, ML, any "health" score.** Not until the visits agree with themselves.
