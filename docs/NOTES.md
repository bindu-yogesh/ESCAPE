# Revive — Engineering Notes

## STATUS
- **Milestones done:** M1 (Contract, simulate mode, API skeleton), M2 (Demo lab), M3 (Real collector + OS isolation), M4 (Analysis engine), M5 (Safety whitelist, undo log, reversible actions), M6 (Verification & real-mode API)
- **Current milestone:** M7 — Web dashboard (`web/index.html`, `web/style.css`, `web/app.js`, `web/vendor/chart.min.js`)
- **What is next:** Download Chart.js 4.4.x UMD into `web/vendor/chart.min.js` (or SVG fallback), build the full accessible light/dark web dashboard, test end-to-end with the browser agent at 1440px and 390px, git commit, then M8.
- **Known issues:** On Windows, `psutil.Process.memory_info().num_page_faults` includes soft faults (~8000+/s on a busy 16 GB desktop), which can max out the `paging` penalty (divisor 20) even when RAM is ~77%. Documented for calibration & limitations.
- **Environment:** Windows 11, Python 3.12.10, 15,828 MB RAM (~80% baseline usage).

## Architecture
Revive measures system pressure (RAM, swap/pagefile activity, page faults, CPU, top processes, startup entries), scores health 0–100, diagnoses the dominant bottleneck with plain-language OS concepts, applies user-confirmed reversible fixes guarded by a strict safety whitelist and undo log, and re-measures to produce a before/after verification report.

## Decisions Made
- Workspace root (`Escape/`) serves directly as the `revive/` project root so commands like `python run.py`, `pytest -q`, and `python -m core.analyzer` run from the root without extra nesting.
- Simulated mode keeps per-session state in memory so `scan -> preview -> apply -> undo -> verify` works end-to-end without touching real OS state, while `GET /analysis?scenario=<name>` also works directly without a prior `POST /scan`.
- Added `core/__init__.py`, `lab/__init__.py`, and `tests/__init__.py` for clean Python package imports across modules and pytest.
