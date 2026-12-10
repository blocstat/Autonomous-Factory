# The Autonomous Factory Company — AI Engineering Workspace

This starter pack aligns ChatGPT, Claude, Claude Code and Cursor around the same project context.

## Start here
1. Read `docs/MASTER_CONTEXT.md`.
2. Open the folder in Cursor.
3. Keep `CLAUDE.md` at repository root for Claude Code.
4. Keep `.cursor/rules/engineering.mdc` for Cursor project rules.
5. Use `docs/AI_STARTER_PROMPTS.md` for the first assignments.
6. Track the first week using `docs/WEEK_01_SPRINT.md`.

These files are instructions. The monitoring code is under `firmware/` and `python/`. It is not a finished product.

## Foundation code

- `docs/DEVELOPMENT_SETUP.md` — dated records of what was actually run. The 18 November section is the first Mac inventory. Later sections record the Mac firmware build and flash. The 9 December 2026 section is a Linux re-run of the Python tests, not a new hardware result.
- `docs/CURSOR_SETUP.md` — open the repo in Cursor, select `.venv`, run the tests from the Testing panel.
- `docs/PHASE0B_PHONE_SESSION.md` — phone-accelerometer session: setup, safety, phyphox, file naming, analysis.
- `firmware/` — ESP-IDF project for the ESP32-S3. It streams the ADXL355 and reads a MAX31865. Build and flash evidence is in `docs/DEVELOPMENT_SETUP.md` (22 November 2026). The 9 December Linux check did not run `idf.py`.
- `python/` — signal-processing package and pytest suite. The tests use synthetic data. Some scripts read measured captures.
- `data/synthetic/` — generated previews. `data/synthetic/out/` is gitignored.
- `data/measured/` — phone and ADXL355 recordings. Do not copy synthetic files here.
