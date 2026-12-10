# Week 1 — Engineering Foundation (14 hours)

**Outcome:** Reproducible development setup, documented MVP architecture, and a tested synthetic sensor-data analysis baseline. Hardware is not assumed available.

- [ ] **Day 1 (2h):** Load master context into Claude; review architecture and risks. Evidence: review notes.
- [x] **Day 2 (2h):** Set up Git, Cursor, Claude Code instructions and repository. Evidence: initial commit.
- [ ] **Day 3 (2h):** Review ESP32-S3 architecture, sensor candidates, BOM and safety. Evidence: decision log.
- [ ] **Day 4 (2h):** Prepare ESP-IDF environment and a minimal firmware skeleton (without claiming device flashing). Evidence: configuration and documented build status.
- [x] **Day 5 (2h):** Generate clearly labeled synthetic vibration samples and visualization. Evidence: script and chart.
- [x] **Day 6 (2h):** Implement and test simple time-domain/FFT features. Evidence: passing tests and saved outputs.
- [ ] **Day 7 (2h):** Review actual evidence, blockers, costs and next sprint. Evidence: weekly report.

**Acceptance:** Repo and setup instructions exist; sample data is reproducible and marked synthetic; tests can be run locally; hardware gaps and safety assumptions are documented. Record failures honestly.

## Evidence note — 18 November 2026

The first development assignment added `firmware/` (unbuilt ESP-IDF skeleton) and `python/af_signal` (synthetic tone, RMS/crest factor, dominant FFT bin, pytest). Setup and the commands that were run are in `docs/DEVELOPMENT_SETUP.md`.

Git commits exist, including `e965262`, `7a237a6`, and `5fa76ba`. `main` was `1e28067` when this note was corrected, so day 2 is checked. Days 1, 3, 4, and 7 stay unchecked. The weekly report is still open.

## Evidence note — 9 December 2026

Linux x86_64, Python 3.12.3, not the MacBook Pro. `.venv/bin/python -m pytest python -q` exited 0 (`234 passed in 47.75s`). `python/scripts/preview_synthetic.py` exited 0 and wrote CSV and PNG files under `data/synthetic/out/` whose header says `data_origin: synthetic`. Days 5 and 6 are checked from that run. Day 4 stays unchecked. This host had no `idf.py`, so this session did not build firmware. The build and flash evidence is the 22 November 2026 record in `docs/DEVELOPMENT_SETUP.md`, not this run.
