# Revive — Engineering Notes

## STATUS
- **Milestones done:** M1 (Contract, simulate mode, API skeleton)
- **Current milestone:** M2 — Demo lab (`lab/hog.py`, `lab/fake_startup.py`, `lab/reset.py`, `lab/README.md`)
- **What is next:** Implement M2 demo lab scripts, run acceptance recipes, git commit, then start M3 (collector).
- **Known issues:** None. Real-mode API endpoints return 501/409 until M3–M6.
- **Environment:** Windows 11, Python 3.12.10, 15,828 MB RAM (~80% baseline usage).

## Architecture
Revive measures system pressure (RAM, swap/pagefile activity, page faults, CPU, top processes, startup entries), scores health 0–100, diagnoses the dominant bottleneck with plain-language OS concepts, applies user-confirmed reversible fixes guarded by a strict safety whitelist and undo log, and re-measures to produce a before/after verification report.

## Decisions Made
- Workspace root (`Escape/`) serves directly as the `revive/` project root so commands like `python run.py`, `pytest -q`, and `python -m core.analyzer` run from the root without extra nesting.
- Simulated mode keeps per-session state in memory so `scan -> preview -> apply -> undo -> verify` works end-to-end without touching real OS state, while `GET /analysis?scenario=<name>` also works directly without a prior `POST /scan`.
- Added `core/__init__.py`, `lab/__init__.py`, and `tests/__init__.py` for clean Python package imports across modules and pytest.
