# V1b static flip test: plan and pass limits (pre-registered)

**Status:** written 30 November 2026 (evening, Toronto), before any flip-test capture exists. **Rami approved the limits at 9:47 PM Toronto on 30 November 2026 ("LIMIT OK"), before the first capture.** Nothing here changes after the first capture.

**What it is:** the V1b "sensor sanity" step of the validation ladder (`docs/SYSTEMS_ENGINEERING_REVIEW.md`). The sensor is held still in 6 orientations so each axis points straight up, then straight down. Gravity is a free 1 g reference. The result gives each axis's **gain** (scale) and **offset** (zero error). No machine is involved. A pass says the sensor and the data path read gravity correctly; it says nothing about fault detection.

**Analysis:** `python/scripts/flip_test.py` (PR #19, synthetic tests only, 168 tests pass on that branch). It reads the 6 captures, checks each file's label against its readings, and prints one row per capture and one row per axis.

**Time needed:** about 30 minutes, plus 5 minutes of warm-up.

## Setup

- **Holder:** a small, rigid box with flat, square faces (a phone box, a tea box). Tape or putty the sensor board flat **inside** the box, against one inner face, so the board moves with the box and nothing presses on it. Bring the ribbon cable out through a small notch or the lid gap.
- **Why a box:** it lets the sensor sit on 6 square faces without resting on its pins. Small tilts barely matter for gain: a 3° tilt changes the vertical reading by only 0.14 %. Tilt shows up on the two cross axes instead.
- **Surface:** a flat, firm table, away from the washer, dishwasher and fans.
- **Cable:** reseat and tape the connectors. Leave the USB and ribbon cables slack so they don't pull the box. Don't touch them during a capture.
- **Electrical:** USB 5 V only. Keep the board's pins off metal (no magnet or steel surface against the pins).
- **Warm-up:** plug the board in 5 minutes before the first capture.

## Captures

Mount label: `flip-box`. One 30 s capture per position, in this order (start flat, since Z up is known):

| Order | Condition | Expected printed means |
| --- | --- | --- |
| 1 | `flip-zup` | z ≈ +1, x and y ≈ 0 |
| 2 | `flip-zdown` | z ≈ −1 |
| 3 | `flip-xup` | x ≈ +1 |
| 4 | `flip-xdown` | x ≈ −1 |
| 5 | `flip-yup` | y ≈ +1 |
| 6 | `flip-ydown` | y ≈ −1 |

Command for each (change `--condition`):

```bash
python python/scripts/capture_adxl355.py --port /dev/cu.usbserial-0001 --condition flip-zup --mount flip-box --repeat 1
```

After each capture, read the printed `mean g` line. The labelled axis must be about ±1 g with the expected sign. To find which face gives X or Y up, turn the box and use the printed means; nothing is judged until all 6 exist.

## Redo rule (fixed now)

A position may be redone **once**, with `--repeat 2`, only for one of these reasons, written in `--note`:

1. The printed means show a different axis or sign than the label (labelling mistake).
2. The capture's data path failed (missing sets, CRC, FIFO overrun, dropped words, SPI errors, or a restart warning).
3. The box or cable was touched or moved during the capture.

The first file is moved to `data/measured/adxl355/raw/discard/` and kept. Both are listed in the result. A redo for any other reason (for example, a number that "looks off") is not allowed.

## Pass limits (fixed now)

These are the script's defaults. Run it with no limit options.

**Overall PASS needs all of these, in all 6 captures and all 3 axes:**

| Check | Limit |
| --- | --- |
| Data path | missing sets, CRC errors, FIFO overruns, dropped FIFO words, SPI errors all 0 |
| Gain, each axis | 0.98–1.02 (that is, 250,880–261,120 LSB/g) |
| Vertical reading, each capture | \|reading\| 0.98–1.02 g |
| Cross axes, each capture | \|reading\| ≤ 0.05 g (about 3° of tilt) |
| Total \|g\|, raw, each capture | 0.98–1.02 g |

**Reported, not judged:** offsets (mg), measured LSB/g, corrected |g| (a math check, should be ≈ 1.000), steadiness (CHECK above 5 mg).

**How a FAIL will be read (fixed now):**

- **Data path FAIL:** the acquisition is at fault, not the sensor. Fix and rerun the whole set another day.
- **Gain or vertical FAIL, but every gain within 0.92–1.08** (the ±8 % sensitivity tolerance this repository uses for the uncalibrated sensor): "within tolerance, needs calibration". The sensor is not faulty; later vibration numbers use the measured per-axis gain.
- **Any gain outside 0.92–1.08:** "out of tolerance". Stop and check wiring, range setting and the board before more vibration work.
- **Cross-axis FAIL only:** the box or tape is crooked. Gains are still usable (tilt barely affects them); note it.

Local gravity in Toronto is about 0.9998 standard g. That 0.02 % is far inside the limits and is ignored.

## Analysis (after all 6 captures)

The raw files are not tracked by git, so they stay in place when you switch branches.

```bash
git fetch origin
git checkout v1b-flip-test-script
source .venv/bin/activate
python python/scripts/flip_test.py data/measured/adxl355/raw/*_adxl355_flip-*_flip-box_*.csv
```

Redone first files sit in `raw/discard/`, so the wildcard still finds exactly six. The script stops with an error if a position is missing, doubled or mislabelled.
