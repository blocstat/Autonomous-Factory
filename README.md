# The Autonomous Factory Company — AI Engineering Workspace

This starter pack aligns ChatGPT, Claude, Claude Code and Cursor around the same project context.

## Start here
1. Read `docs/MASTER_CONTEXT.md`.
2. Open the folder in Cursor.
3. Keep `CLAUDE.md` at repository root for Claude Code.
4. Keep `.cursor/rules/engineering.mdc` for Cursor project rules.
5. Use `docs/AI_STARTER_PROMPTS.md` for the first assignments.
6. Track the first week using `docs/WEEK_01_SPRINT.md`.

These files are instructions and planning artifacts, **not** a completed firmware or monitoring application.

## Foundation code

- `docs/DEVELOPMENT_SETUP.md` — Mac setup, what was installed, and commands that were actually run.
- `docs/CURSOR_SETUP.md` — open the repo in Cursor, select `.venv`, run the tests from the Testing panel.
- `docs/PHASE0B_PHONE_SESSION.md` — phone-accelerometer session: setup, safety, phyphox, file naming, analysis.
- `firmware/` — ESP-IDF skeleton for ESP32-S3. Heartbeat log only. Not built or flashed here.
- `python/` — signal-processing harness, visit comparison, product demonstrator, and pytest suite.
- `data/synthetic/` and `data/measured/` — synthetic output versus measured recordings (keep them separate).

## Product Demonstrator V0.1 (exhaust fan visit 1 vs visit 2)

Customer-readable HTML report from existing Phase 1 measured captures. Demonstration only — not a production monitoring system.

### Runbook

From the repository root (after `pip install -r python/requirements.txt`):

```bash
python python/scripts/product_demonstrator.py
```

Default inputs are the in-repo exhaust-plate captures for visit 1 (`20261129-*`) and visit 2 (`20261208-*`). Default output:

`data/measured/adxl355/out/product_demonstrator_exhaust_v01.html` (gitignored; recreate with the command above).

Open the HTML in a browser and print if needed. No network, CDN, or paid dependency is required.

Engineering comparison (unchanged thresholds) remains:

```bash
R=data/measured/adxl355/raw
python python/scripts/exhaust_visit_compare.py \
  --ref $R/20261129-*_exhaust-plate_*.csv* \
  --new $R/20261208-*_exhaust-plate_*.csv*
# exit 0 = WITHIN REMOUNT SPREAD, 2 = CHANGED BEYOND REMOUNT SPREAD, 3 = NO VERDICT
```

Report generation succeeds for exit codes 0, 2 and 3; those codes are engineering outcomes embedded in the report, not report failures. The executive summary is generated from the computed verdict, ratios and bands (WITHIN, CHANGED and NO VERDICT each get their own wording). Site notes, the ice-bath disclosure and the visit-2 seating-angle note are attached only to the default 29 Nov vs 8 Dec exhaust-plate pair.

### Architecture notes (V0.1)

- Presentation: `python/af_signal/product_report.py` and `python/scripts/product_demonstrator.py`.
- Analysis: reused as-is via `exhaust_visit_compare.load` and `af_signal.visit_compare.compare`.
- Captures are read in place; raw data, calibration, firmware and acceptance bands are not modified.
- Verdicts and integrity checks use RAW data (pre-registered). PT100 is descriptive; ice-bath offset not applied.

### Known limitations (V0.1)

- Single asset, two visits only.
- Electrical-related spectral labels are not a confirmed fault class.
- Absolute temperature accuracy remains provisional.
- No remaining-life, health score, failure probability, automatic maintenance advice, or machine control.
