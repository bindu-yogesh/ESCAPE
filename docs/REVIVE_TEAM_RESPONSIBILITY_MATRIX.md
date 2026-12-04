# Revive — Team Responsibility Matrix & Conflict Prevention

**Team Size:** 3 Developers | **Timebox:** 12 Hours

---

## 1. Evaluation of the Proposed 3-Person Division

The proposed functional split is **technically sound** because it follows the natural dataflow pipeline:
1. **Person 1 (Learning & Detection — Features 1, 2, 3, 4):** Owns telemetry enrichment, SQLite time-series storage, PC Digital Twin baselines, predictive trends, incident detection, and process-tree root-cause grouping.
2. **Person 2 (Decision & Repair — Features 5, 6, 7, 8):** Owns context detection (battery/meeting/study), live What-If simulation, PID `create_time`-guarded self-healing policies/cooldowns, and post-fix regression verification with auto-rollback.
3. **Person 3 (UX & Platform — Features 9, 10, 11, 12):** Owns the Natural Language Doctor, Computer Health Passport export, UI Experiment Lab runner wrapping `lab/`, Fleet JSON aggregation (P2), and frontend dashboard integration.

### Key Adjustment Required Before Coding
- **SQLite Foundation (`core/storage.py`) & Contracts (`schemas.py`) MUST be merged in Hour 0–1** by Person 1 + Person 2 together before parallel branching, otherwise all 3 developers will write incompatible JSON files and collide on `schemas.py` and `app.py`.
- **Split `app.py` into FastAPI `APIRouter` modules** (`routes/twin.py`, `routes/repair.py`, `routes/platform.py`) so each developer registers routes in their own file instead of editing `app.py` simultaneously.

---

## 2. File Ownership & Conflict Matrix

| File / Directory | Primary Owner | Secondary Readers / Consumers | Conflict Risk | Mitigation Rule |
|---|---|---|---|---|
| `schemas.py` | **Shared (Frozen at H1.5)** | P1, P2, P3 | **HIGH** | Freeze base contracts (`ProcessInfo` extensions, `TwinProfile`, `Forecast`, `Incident`, `CausalChain`, `ContextState`, `WhatIfResult`, `HealthPassport`) in Hour 1. After H1.5, additive PRs only. |
| `core/storage.py` *(new)* | **Person 1** | P2 (healing log/cooldowns), P3 (passport/fleet) | **HIGH** | P1 creates SQLite schema (`snapshots`, `twin_baselines`, `incidents`, `actions`, `passports`) in Hour 1; P2/P3 call typed repository functions only. |
| `core/collector.py` | **Person 1** | P2 (`context.py`, `verify.py`) | **MEDIUM** | P1 adds `ppid`, `create_time`, `disk_io`, `battery` in Hour 1–2; lock `Snapshot` fields afterwards. |
| `core/os_windows.py`, `core/os_linux.py` | **Person 1** (metrics) / **Person 2** (actions) | P2 (`whitelist.py`, `actions.py`) | **MEDIUM** | P1 only edits read-only telemetry helpers; P2 only edits action/power/context helpers. |
| `core/score.py`, `core/analyzer.py` | **Person 1** (F4) & **Person 2** (F5/F6) | P3 (F9 NL Doctor) | **HIGH** | Keep `score.py` pure (`compute_score(snap)`). P1 adds `core/root_cause.py`; P2 adds `core/whatif.py` and `core/context.py` rather than rewriting `analyzer.py` simultaneously. |
| `core/whitelist.py`, `core/undo.py`, `core/actions.py`, `core/verify.py` | **Person 2** | P1 (incident correlation), P3 (UI/passport) | **LOW** (cleanly isolated to P2) | P2 owns all safety/remediation/verification mutations. P3 reads `ActionRecord` & `VerifyReport` via API only. |
| `core/twin.py`, `core/predict.py`, `core/detective.py`, `core/root_cause.py` *(new)* | **Person 1** | P2 (context/self-heal triggers), P3 (NL/Passport) | **LOW** | Strictly isolated to P1. |
| `core/context.py`, `core/whatif.py`, `core/self_heal.py` *(new)* | **Person 2** | P3 (UI controls, NL Doctor) | **LOW** | Strictly isolated to P2. |
| `core/nl_doctor.py`, `core/passport.py`, `core/lab_runner.py`, `core/fleet.py` *(new)* | **Person 3** | P1/P2 (read-only API hooks) | **LOW** | Strictly isolated to P3. |
| `app.py` | **P3 (Shell) + Router imports** | P1, P2 | **HIGH** | Move feature endpoints into `routes/twin.py` (P1), `routes/repair.py` (P2), `routes/platform.py` (P3). `app.py` mounts routers once. |
| `web/index.html`, `web/style.css`, `web/app.js` | **Person 3** | P1 & P2 (provide JSON shapes) | **HIGH** | Only Person 3 edits `web/` directly (or split into `web/twin.js`, `web/repair.js`, `web/platform.js` imported in `index.html`). |
| `lab/*` | **Person 3** (wraps in `lab_runner.py`) | P1 & P2 (for tests) | **LOW** | Keep CLI contracts of `hog.py`, `fake_startup.py`, `reset.py` unchanged so existing tests stay green. |
| `tests/*` | Each owner writes tests for their modules | All | **LOW** | Keep existing 12 test files green; add `test_twin.py`, `test_whatif.py`, `test_self_heal.py`, `test_passport.py`, etc. |

---

## 3. Feature-to-Developer Responsibility Matrix

| Feature | Owner | Inputs Consumed | Outputs Produced | Cross-Team Dependency |
|---|---|---|---|---|
| **F1 Digital Twin** | Person 1 | `Snapshot` stream (`collector.py`) | `TwinProfile`, `DriftReport` in SQLite | Provides baseline to F2, F3, F9, F10 |
| **F2 Predictive Doctor** | Person 1 | `snapshots` SQLite series + F1 | `ForecastReport` (RAM/CPU slope, ETA) | Used by F7 (proactive warning) & F9 |
| **F3 Incident Detective** | Person 1 | `snapshots` + `actions` timestamps | `IncidentRecord` list | Used by F9 & F10 |
| **F4 Root Cause Engine** | Person 1 | `Snapshot` (`ppid`, `startup`, `processes`) | `CausalChain` / grouped causes | Consumed by F5, F6, F7, UI Fix tab |
| **F5 Context Advisor** | Person 2 | `psutil.sensors_battery`, foreground HWND, active calls | `ContextState` (`battery`, `meeting`, `study`) | Filters F4/F7 recommendations |
| **F6 What-If Simulator** | Person 2 | Current `Snapshot` + selected `ActionRequest[]` | `WhatIfReport` (`estimated` score/deltas) | Reuses `score.compute_score`; drives Fix UI |
| **F7 Safe Self-Healing** | Person 2 | F4 causes + F5 context + `whitelist.py` | `ActionRecord[]` (with `create_time` + cooldown) | Calls `actions.py` / `undo.py` |
| **F8 Regression Guardian** | Person 2 | Pre/post `Snapshot` + `ActionRecord[]` | `VerifyReport` + auto-rollback actions | Calls `actions.undo()` on regression |
| **F9 NL Computer Doctor** | Person 3 | F1 Twin + `Analysis` + F4 + F8 + F3 | Grounded answer + cited metric chips | Read-only consumer of P1 & P2 services |
| **F10 Health Passport** | Person 3 | `HealthResponse` + F1 + `VerifyReport` + `ActionRecord[]` | Signed JSON + standalone HTML certificate | Read-only export; feeds F12 |
| **F11 Experiment Lab** | Person 3 | `lab/hog.py`, `lab/fake_startup.py`, `lab/reset.py` | UI-triggered lab runs + A/B result | Integrates with Scan/Verify flow |
| **F12 Fleet Intelligence** | Person 3 *(P2)* | Multiple F10 Health Passports (JSON) | Fleet summary & common culprit ranking | Zero backend dependency on P1/P2 |
