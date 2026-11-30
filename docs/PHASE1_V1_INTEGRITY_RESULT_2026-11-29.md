# V1 acquisition integrity run, 29 November 2026: PASS

**Test.** This is V1 from `docs/SYSTEMS_ENGINEERING_REVIEW.md` §6.3: stream for at least 60 minutes, untouched.
- **Pass criteria:** zero CRC failures, zero sequence gaps and zero FIFO or ring overflows. The measured ODR is reported with its deviation from nominal.
- **Scope:** this tests the data path only. The sensor sat at rest on a desk, with no machine involved. It says nothing about fault detection.

**Setup.**
- 29 Nov 2026, 21:26–22:31 Toronto (65.0 min), run via Remote Control on the founder's Mac.
- ADXL355 (EVAL-ADXL355-PMDZ) epoxied on the block magnet, flat on the desk (mount tag `desk-magnet`).
- ESP32-S3 on a breadboard, with the 30–40 cm ribbon. SPI at 8 MHz, USB serial at 921,600 baud.
- Mac on mains power, kept awake with `caffeinate`. USB cable and ribbon taped down. Nobody touched anything during the run.

```bash
caffeinate -dimsu python python/scripts/capture_adxl355.py --port /dev/cu.usbserial-0001 \
    --mount desk-magnet --condition integrity --repeat 1 --seconds 3900
```

**A first try failed before any data.** At 21:23 the sensor ID read 0x00, the same fault as in the 29 Nov afternoon cable test. Reseating the ribbon and jumpers fixed it. Nothing was recorded from that try. Lesson: the Pmod wiring is the weak point, so the connector blocks stay taped.

## Result

| Check | Value | V1 criterion |
| --- | --- | --- |
| Duration streamed | 3,900 s (board clock); 3,901 s of sets | ≥ 3,600 s ✔ |
| Sets / frames | 15,641,568 sets in 977,598 frames | — |
| CRC errors (host) | 0 | 0 ✔ |
| Missing sets / sequence gaps | 0 / 0 | 0 ✔ |
| Stream restarts | 0 | — |
| Frames flagged overrun / dropped | 0 / 0 | 0 ✔ |
| Firmware FIFO overruns, dropped FIFO words, SPI errors | 0 on all 3,901 status lines (one per second) | 0 ✔ |
| Skipped bytes (host) | 7,907 | — |
| ODR, whole run | 4,009.47 Hz, +0.237 % (+2,366 ppm) from 4,000 Hz | reported ✔ |
| ODR, first / last 10 min | 4,009.54 / 4,009.35 Hz (+2,384 / +2,338 ppm) | — |

- **Skipped bytes.** The 7,907 skipped bytes match earlier captures (7,904–7,907): that is the board's start-up text. The counter gives only a total. With 0 CRC errors and 0 gaps, no corrupted data reached the file.
- **ODR.** It is measured against the ESP32's crystal, so that crystal's own error is inside the figure. Over the hour it fell by about 46 ppm, while the board temperature fell about 0.7 °C. This matches the step 3 runs (4,010.3 Hz on 23 Nov; about 4,009.5 Hz on 29 Nov). Analyses must keep using each file's measured ODR, not 4,000 Hz.

**Sensor sanity, for reference.** This is uncalibrated, and it is not the V1b flip test.
- **Gravity.** |g| = 0.9959 g (mean x −0.0268, y +0.0035, z +0.9956 g).
- **Noise.** Density 12.6 / 12.1 / 16.4 µg/√Hz (x / y / z; data sheet 22.5). This matches the 23 Nov reference runs and the 29 Nov cable test.
- **Temperature.** The sensor read 23.12 °C at the start and 22.46 °C at the end (range 22.24–23.34).

**Verdict: V1 PASS.** Every loss and overflow counter was 0 over 65 minutes of continuous streaming.

## Files

- **Full capture.** `data/measured/adxl355/raw/20261129-2126_adxl355_integrity_desk-magnet_r1.csv.gz` is 128.4 MB, over GitHub's 100 MB limit, so it is **not in git**. It is kept on the founder's Mac.
  - `gzip -t` OK. The gz sha256 is `5f2911fe40f5dc67b7444b7a805020ec3505e200df91c0e263b05489caac5f47`.
  - The uncompressed CSV, 398 MB, matched byte for byte before it was deleted.
- **In git.** `data/measured/adxl355/raw/20261129-2126_adxl355_integrity_desk-magnet_r1.header.txt` holds:
  - the capture header;
  - all 3,901 firmware status lines;
  - the ID and stream lines;
  - the script's check report;
  - both sha256 hashes.
- **Noise plot** (on the Mac): `data/measured/adxl355/out/20261129-2126_adxl355_integrity_desk-magnet_r1_noise.png`.

**Next on the validation ladder:** V1b, the static flip test on each axis.
