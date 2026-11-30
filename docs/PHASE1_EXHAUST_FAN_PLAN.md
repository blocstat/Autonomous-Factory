# Wall exhaust fan, session 1: learn a real machine before judging any change

**Status:** draft written on 29 November 2026, before any data. Rami can change anything here until the first capture.

**Test object:** a Canarm wall exhaust fan.
- Hard-wired through flexible conduit to a Milbank disconnect labelled "PANNEAU S1 CIRCUIT 37".
- Kolostat service-contract sticker (PEP-2121, "VT INLINE").
- Mounted on a steel frame plate bolted to a block wall. It runs all the time.
- Rami has the building's permission to record it.

**From Rami's photos (29 Nov), as read off the labels:**
- **Fan.** Canarm HVAC, part and model P12-3, dated 03/20, made in Canada.
- **Motor.** Genteq U144RS, 1/4 HP, 115 V, 60 Hz, 3.40 A, **1625 rpm**, capacitor 7.5 µF / 370 V.
  - Thermally protected, class B insulation, "continuous air over" (cooled by its own airflow).
  - Two speeds, black = HI and red = LO. Which one is wired is unknown.
  - It is hung from a bracket behind the guard.
- **Expected lines.** 1625 rpm is about 27.1 Hz, the 1× line; the real speed may differ by a few %. 120 Hz comes from the mains. Blade pass is the blade count × 1×.
- **Blade count.** Not known. It does not need to be counted: the data shows it, because blade pass is the strongest k× line that is a whole multiple of 1×.
- **The guard.** It is heavily coated with dust. Leave it as it is. If it is cleaned later, that is a natural change worth noting, not something we do.

**What this is not:**
- It is the first real machine in the project, but a result here only says what this sensor sees on this fan.
- It is **not** evidence of fault detection or predictive maintenance.

**Time needed:** about 1 hour on site, plus setup.

## Why this session

The fan runs all the time, and we may not switch it. So, unlike the floor fan:
- there is no cold start;
- there is no fan-off reference;
- there is no deliberate change.

**Session 1 judges nothing.** It measures what any later comparison needs:

1. The fan's speed (1×) and its main lines: blade pass, 120 Hz and broadband 10–1000 Hz.
2. How much they move from one 30 s capture to the next, and over about an hour.
3. How much taking the magnet off and putting it back moves them (remount spread).
4. How much of what the sensor sees comes through the wall rather than the fan's own plate (wall reference).
5. Whether the magnet mount holds. This uses the mount check: the captures' mean g must stay within 0.05 g.

**What comes after.** The way to use this machine is repeated visits: the same mount, the same captures, every week or so. Each visit is compared with this baseline, with pass marks taken from the spreads above. Any rule for that will be written down before its data.

## Safety (not optional)

- **Record only.** Never switch the fan, and never touch the disconnect, the conduit or the motor.
- **The guard.** Never touch or remove the guard. Nothing goes through or near it.
- **Sensor placement.** The sensor (magnet) goes on the steel frame plate, near a mounting bolt, as far from the guard opening as the plate allows.
- **Cables.**
  - Route them away from the guard, and tape them flat to the plate and the wall a few cm from the sensor.
  - Nothing may hang where it could reach the blades.
- **ESP32.** It goes on the wall, beside the plate, far from the guard. Use painter's tape or a small plastic box taped to the wall. Drill no holes unless the building agrees.
- **Laptop.** On battery, on a stable surface, with the USB cable not across a walkway.
- **Height.** If the plate is above head height, use a stable stepladder, with someone else present. If it can't be reached safely, stop; the session is not worth a fall.
- **Leaving the site.** Don't leave the setup unattended in a shared space. Take everything away at the end.

## The sensor mount (made on 29 November)

- **Parts.** An Onward block magnet, 1-7/8" × 7/8" × 3/8", item 47847R. It looks like ceramic (ferrite), but this is not confirmed.
- **Assembly.**
  - A thin coat of 5-minute epoxy, cured, insulates the magnet face.
  - The EVAL-ADXL355-PMDZ board is epoxied flat on that coat, with its edges square to the magnet's long side.
  - The bond is permanent: from now on the magnet is part of the sensor.
- **Grip.** Before gluing, the magnet had to take a firm sideways push to slide on a fridge.
- **Mount tag.** `exhaust-plate`.
- **On site.**
  - Snap the magnet on gently. Ceramic is brittle, so don't let it slam onto the plate.
  - Trace its outline on the plate with painter's tape or a marker, so remounts go back to the same spot and the same orientation.
  - Photograph it with the axis arrows visible.
- **Wires.** The bring-up guide says to keep the Pmod wires under about 15 cm. The site ribbon is longer, about 30–40 cm, with a taped join. It passed a home test on 29 Nov at the normal 8 MHz:
  - a 300 s capture with no losses, no SPI errors, and noise on the reference;
  - a 60 s wiggle test of the join and both connectors, with no errors.
  - Captures: `data/measured/adxl355/raw/20261129-17*_desk-magnet_*`.
  - The sensor answered only after its wires were reseated, so wrap a turn of tape around each connector block.
- **Lessons from the home test.**
  - Moving the USB cable caused a 2.6 s burst of lost data, so the Mac sits on a stable surface and the USB cable is taped down.
  - Moving the ribbon shakes the board, so the ribbon is taped to the panel a few cm from the magnet.
  - The sensor picked up footsteps through the floor, so nobody walks nearby during captures.

## Captures

All are run from `autonomous-factory/` on the Mac, with `--port /dev/cu.usbserial-0001 --mount exhaust-plate`. Captures are 30 s unless a duration is given. Nobody touches the plate, the wall or the cables during a capture.

| # | Block | `--condition` | Repeats | Before it | Time |
| --- | --- | --- | --- | --- | --- |
| 0 | Steady | `steady` | r1–r3 | setup done, hands off, wait 1 min | 3 min |
| 1 | Long steady | `steady-long` | r1, `--seconds 600` | straight after block 0 | 10 min |
| 2 | Remount | `remount` | r1–r4 | pull the magnet off, put it back on the outline, wait 30 s, capture. Repeat 4 times. | 6 min |
| 3 | Wall reference | `wall-ref` | r1–r2 | tape the magnet flat on the block wall, about 50 cm from the plate, away from the fan. Then put it back on the outline. | 4 min |
| 4 | Steady again | `steady` | r4–r6 | magnet back on the outline, wait 1 min | 3 min |
| 5 | Late steady | `steady` | r7–r9 | about 20 min after block 4, untouched | 3 min |

**Total:** about 30 minutes of captures, spread over about an hour, plus setup.

Example command, block 0, first capture:

```bash
python python/scripts/capture_adxl355.py --port /dev/cu.usbserial-0001 --mount exhaust-plate --condition steady --repeat 1
```

**Failed captures.** A capture that fails the data path (missing sets, CRC errors, gaps) is re-taken with the next repeat number, and both files are kept.

## What will be reported (descriptive, no verdict)

- **Data path.** Per capture: missing sets, CRC errors, gaps, kurtosis (bumps).
- **Speed and lines.**
  - The fan's speed, and its spread within and between blocks.
  - The levels of the 1×, blade-pass and 120 Hz lines, and broadband 10–1000 Hz.
- **Long capture.** The 10-minute capture is cut into 30 s pieces, to see how steady the fan is.
- **Remount spread.** Max/min of each measure over the 4 remounts, against the steady repeats.
- **Wall reference.** Each measure on the wall, against on the plate.
- **Mount check.** Largest change in any axis of the captures' mean g, over the `steady` captures (blocks 0, 4 and 5). The limit is 0.05 g, as in the 6× rerun amendment.

**Analysis changes needed before the session.** The floor-fan helper (`af_signal/rotor.py`) assumes 3 blades and a speed of 8–30 Hz.
- Claude has added the blade count and speed range as settings (`RotorConfig` in `af_signal/rotor.py`), with synthetic known-answer tests in `tests/test_rotor.py`. This was done on 29 November, after the captures but before any analysis of them.
- `--fan exhaust` searches the speed over 20–30 Hz, around the nameplate's 27.1 Hz. The blade count is found from the data and reported, not assumed.
- Limit: finding the blade count needs a visible 1× (or 2×) line. If only the blade-pass lines show, the speed and blade count are ambiguous, and the report will say so.
- Command: `python python/scripts/fan_characterise.py --fan exhaust data/measured/adxl355/raw/20261129-*_exhaust-plate_*.csv.gz`

## Open questions for Rami

1. ~~Blade count and nameplate.~~ Answered by the photos, except the blade count, which the data will give.
2. How high is the plate off the floor?
3. Is the space shared? When is a quiet hour to record?
