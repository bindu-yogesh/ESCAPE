# Revive — Engineering Notes

## STATUS
- **Milestones done:** M1 (Contract, simulate mode, API skeleton), M2 (Demo lab), M3 (Real collector + OS isolation), M4 (Analysis engine), M5 (Safety whitelist, undo log, reversible actions)
- **Current milestone:** M6 — Verification and real-mode API (`core/verify.py`, `app.py`)
- **What is next:** Implement `core/verify.py` and replace real-mode stubs in `app.py`, run M6 acceptance (`POST /scan`, `POST /actions/apply`, `POST /verify`), git commit, then M7.
- **Known issues:** Fixed `lab/reset.py` `stop_hog_processes()` so it checks `python` process name + exact `hog.py` script arg instead of substring match on shell command lines (which otherwise matched a PowerShell parent invoking `hog.py` in `-Command`). On Windows, `winreg` HKCU operations require `BypassSandbox: true` when executed via the agent tool.
- **Environment:** Windows 11, Python 3.12.10, 15,828 MB RAM (~80% baseline usage).

## Architecture
Revive measures system pressure (RAM, swap/pagefile activity, page faults, CPU, top processes, startup entries), scores health 0–100, diagnoses the dominant bottleneck with plain-language OS concepts, applies user-confirmed reversible fixes guarded by a strict safety whitelist and undo log, and re-measures to produce a before/after verification report.

## Decisions Made
- Workspace root (`Escape/`) serves directly as the `revive/` project root so commands like `python run.py`, `pytest -q`, and `python -m core.analyzer` run from the root without extra nesting.
- Simulated mode keeps per-session state in memory so `scan -> preview -> apply -> undo -> verify` works end-to-end without touching real OS state, while `GET /analysis?scenario=<name>` also works directly without a prior `POST /scan`.
- Added `core/__init__.py`, `lab/__init__.py`, and `tests/__init__.py` for clean Python package imports across modules and pytest.
