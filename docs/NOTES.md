# Revive — Engineering Notes

## STATUS
- **Milestones done:** M1 (Contract, simulate mode, API skeleton), M2 (Demo lab), M3 (Real collector + OS isolation), M4 (Analysis engine), M5 (Safety whitelist, undo log, reversible actions), M6 (Verification & real-mode API), M7 (Web dashboard UI + localhost browser QA), M8 (E2E integration tests, `README.md`, `PITCH.md`, `QA.md`, `pytest -q` 30/30 passing)
- **Current milestone:** Complete (pending optional M8 real-mode browser UI rerun once `flash` quota resets or user specifies an alternate browser model)
- **What is next:** Run `python run.py` for live mode or `REVIVE_SIMULATE=1 python run.py` for simulated mode.
- **Known issues:**
  - M8 real-mode browser subagent run (`d50ef905-9a6a-43a5-8cf5-ac8aaa5f3a6d`) hit `RESOURCE_EXHAUSTED (code 429)` on `Model: "flash"`, so the M8 UI walkthrough in real mode was not completed via the browser subagent (real-mode backend flow IS verified end-to-end by `tests/test_e2e.py`).
  - On Windows, `psutil.Process.memory_info().num_page_faults` includes soft faults (~8000+/s on a busy 16 GB desktop), which can saturate the `paging` penalty (`faults_per_s / 20`). Documented in `README.md` and `docs/QA.md`.
  - Linux (`core/os_linux.py`) paths (`/proc/vmstat`, `~/.config/autostart`, `nice(10)`) are verified via unit tests with temp directories/mocks, not executed on a live Linux kernel because development ran on Windows 11.

## File Map
- `run.py` — Starts uvicorn on `127.0.0.1:8000` (or `REVIVE_PORT`) and opens the browser.
- `app.py` — FastAPI server, threadpool execution, snapshot history (`data/snapshots.json`), shutdown `resume_all()`, static web mount.
- `schemas.py` — Pydantic v2 data contract models.
- `core/collector.py` — Cross-platform sampling loop, hog `--name` display resolution, top 25 RSS processes.
- `core/os_windows.py` & `core/os_linux.py` — Isolated OS-specific paging, startup discovery/disable/restore, foreground checks, priority values.
- `core/score.py` — `THRESHOLDS` dict, penalty calculation, bottleneck classifier.
- `core/analyzer.py` — Process impact ranking, cause builder, and `python -m core.analyzer` calibration CLI.
- `core/explain.py` — Five bottleneck explanation templates with analogies and 3-sentence OS lessons.
- `core/whitelist.py` — `is_protected`, `can_touch`, `is_foreground`, `is_startup_protected`.
- `core/undo.py` — Thread-safe, atomic JSON undo log at `data/actions.json` (`a1`, `a2`, ...).
- `core/actions.py` — `preview`, `apply`, `undo`, `resume_all` with undo-before-write and 2s idle re-check for `suspend`.
- `core/verify.py` — Pure `compare` and `run_verify` / `run_verify_with_after`.
- `core/simulate.py` — Four 4 GB laptop scenarios (`healthy`, `memory_bound`, `startup_bloat`, `cpu_bound`) + in-memory action/verify session.
- `lab/` — `hog.py`, `fake_startup.py`, `reset.py`, `README.md`.
- `web/` — `index.html`, `style.css`, `app.js`, `vendor/chart.min.js`.
- `tests/` — One test file per core module (`test_collector.py`, `test_os_layers.py`, `test_score.py`, `test_analyzer.py`, `test_explain.py`, `test_whitelist.py`, `test_undo.py`, `test_actions.py`, `test_verify.py`, `test_simulate.py`), `test_lab.py`, and `test_e2e.py`.

## How to Calibrate `THRESHOLDS` on a Demo Laptop
1. Close heavy non-demo apps, then start the demo workload: `python lab/hog.py --mem-mb 1500 --cpu 1 --seconds 300 --name chrome_sim` (adjust `--mem-mb` to stay under 70% of laptop RAM).
2. Run `python -m core.analyzer` to inspect the 10-second live baseline penalties and score.
3. Tune `lo` / `hi` / `max` values in `THRESHOLDS` inside `core/score.py` (for example raising `paging.faults_divisor` above `20.0` on Windows if soft faults dominate an otherwise idle machine), then re-run `python -m core.analyzer` and `pytest -q`.
- **Environment:** Windows 11, Python 3.12.10, 15,828 MB RAM (~80% baseline usage).

## Architecture
Revive measures system pressure (RAM, swap/pagefile activity, page faults, CPU, top processes, startup entries), scores health 0–100, diagnoses the dominant bottleneck with plain-language OS concepts, applies user-confirmed reversible fixes guarded by a strict safety whitelist and undo log, and re-measures to produce a before/after verification report.

## Decisions Made
- Workspace root (`Escape/`) serves directly as the `revive/` project root so commands like `python run.py`, `pytest -q`, and `python -m core.analyzer` run from the root without extra nesting.
- Simulated mode keeps per-session state in memory so `scan -> preview -> apply -> undo -> verify` works end-to-end without touching real OS state, while `GET /analysis?scenario=<name>` also works directly without a prior `POST /scan`.
- Added `core/__init__.py`, `lab/__init__.py`, and `tests/__init__.py` for clean Python package imports across modules and pytest.
