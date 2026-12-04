# Revive — 12-Hour Implementation Plan & Prioritization

**Constraint:** 3 Developers, 12 Hours total. **Goal:** One rock-solid, evidence-backed, end-to-end working product rather than 12 half-finished stubs.

---

## 1. Priority Ranking Matrix (12 Features)

Scores (`1–5`, higher = better, except Difficulty/Risk where `1 = low`, `5 = high`).

| Rank | Feature | Innovation | vs TaskMgr | Judging Impact | Diff | Reuse | Risk | Demo | Tier |
|---|---|---|---|---|---|---|---|---|---|
| 1 | **F6: What-If Simulator** | 4 | 5 | 5 | 2 | 5 | 1 | 5 | **P0** |
| 2 | **F4: Root Cause Relationship Engine** | 5 | 5 | 5 | 3 | 4 | 2 | 5 | **P0** |
| 3 | **F8: Verification & Regression Guardian** | 5 | 5 | 5 | 2 | 5 | 2 | 5 | **P0** |
| 4 | **F1: Personal Computer Digital Twin** | 5 | 5 | 5 | 3 | 4 | 2 | 4 | **P0** |
| 5 | **F7: Safe Self-Healing Engine** | 4 | 5 | 5 | 4 | 4 | 4 | 5 | **P0** |
| 6 | **F5: Context-Aware Advisor** | 4 | 5 | 4 | 2 | 4 | 2 | 4 | **P0** |
| 7 | **F10: Computer Health Passport** | 4 | 5 | 4 | 1 | 5 | 1 | 4 | **P0** |
| 8 | **F11: Performance Experiment Lab (UI)** | 4 | 5 | 4 | 2 | 5 | 1 | 5 | **P0** |
| 9 | **F2: Predictive Performance Doctor** | 4 | 5 | 4 | 3 | 4 | 3 | 4 | **P1** |
| 10 | **F3: Performance Incident Detective** | 4 | 5 | 4 | 3 | 3 | 2 | 4 | **P1** |
| 11 | **F9: Natural Language Computer Doctor** | 4 | 5 | 4 | 3 | 4 | 3 | 4 | **P1** |
| 12 | **F12: Fleet Intelligence** | 3 | 4 | 3 | 5 | 2 | 4 | 3 | **P2** |

---

## 2. Scope Tiers

- **P0 (Must Ship, Hours 0–7):**
  - **Hour 0–1.5 Shared Foundation:** Fix audit cracks (`PID create_time`, `VerifyReport` raw metrics, `REVIVE_DATA_DIR`, scan concurrency lock, deduplicated `STORAGE_KEYWORDS`), add `core/storage.py` (SQLite), split `app.py` into 3 FastAPI routers, freeze `schemas.py`.
  - **F1 (Digital Twin baseline)**, **F4 (Root Cause app-group + startup linkage)**, **F5 (Battery/Meeting/Study context)**, **F6 (Live What-If Simulator)**, **F7 (Safe Self-Healing with opt-in policy + cooldown + kill switch)**, **F8 (Regression Guardian w/ auto-rollback)**, **F10 (Health Passport HTML/JSON export)**, **F11 (1-click Experiment Lab runner)**.
- **P1 (High-Value Add-ons, Hours 7–10, only if P0 passes integration):**
  - **F2 (Predictive RAM/score slope forecast)**, **F3 (Incident timeline from SQLite snapshot diffs)**, **F9 (Tool-grounded NL Doctor with deterministic telemetry Q&A + optional LLM hook)**.
- **P2 (Defer / Static Demo Only, Hours 10–12+):**
  - **F12 (Fleet Intelligence):** Do **not** build networked multi-PC auth/sync in 12h. At most, allow importing 2–3 exported Health Passport JSONs on a local comparison drawer if P1 finishes early.

---

## 3. Hour-by-Hour Execution Schedule

### Phase 1: Foundation & Contracts (Hours 0.0 – 1.5) — *All 3 Together*
- **P1:** Create `core/storage.py` (SQLite schema + `REVIVE_DATA_DIR` support), extend `collector.py` (`ppid`, `create_time`, `disk_io`, `battery`).
- **P2:** Add `pid_create_time` guard to `actions.py`/`undo.py`, fix `VerifyReport.before_metrics`/`after_metrics`, add scan lock in `app.py`, merge `STARTUP_PROTECTED_KEYWORDS` into `whitelist.py`.
- **P3:** Freeze `schemas.py` PR, split `app.py` into `routes/{twin,repair,platform}.py`, add `web/` section stubs.
- **Checkpoint H1.5:** Existing `pytest -q` (`30/30`) passes on the new foundation before parallel work begins.

### Phase 2: P0 Core Engines (Hours 1.5 – 5.5) — *Parallel*
- **Person 1:** Build **F1** (`core/twin.py` baseline + drift) and **F4** (`core/root_cause.py` process-tree grouping + startup-to-process linking) + `routes/twin.py` + unit tests.
- **Person 2:** Build **F5** (`core/context.py` battery + meeting guard + mode), **F6** (`core/whatif.py` live projected score), **F7** (`core/self_heal.py` opt-in policy + cooldown + kill switch), and **F8** (`auto_rollback_on_regression` in `core/verify.py`) + `routes/repair.py` + red-team tests.
- **Person 3:** Build **F10** (`core/passport.py` JSON/HTML signed export with PII redaction) and **F11** (`core/lab_runner.py` wrapping `lab/hog.py` & `reset.py` with shutdown cleanup) + `routes/platform.py` + wire P0 UI into `web/`.

### Phase 3: P0 Integration & Hardening (Hours 5.5 – 7.5)
- Merge all 3 branches onto `main`.
- Remove regex chart parsing in `web/app.js` (use `VerifyReport.before_metrics`/`after_metrics`).
- Run full `pytest -q` + real-mode Windows smoke test (`lab` preset -> Scan -> Context/Root-Cause -> What-If -> Self-Heal/Manual Fix -> Verify -> Regression Check -> Passport Export -> Undo/Reset).

### Phase 4: P1 Differentiators (Hours 7.5 – 10.0) — *Only if P0 is 100% green*
- **Person 1:** Build **F2** (`core/predict.py`) + **F3** (`core/detective.py`) backed by SQLite snapshots.
- **Person 2:** Wire F2 predictive trigger into F7 opt-in policy + write regression & cooldown edge-case tests.
- **Person 3:** Build **F9** (`core/nl_doctor.py` deterministic grounded Q&A + "Ask Revive" UI drawer) and surface F2/F3 cards in `web/`.

### Phase 5: Freeze, Real-Mode Browser QA & Pitch Rehearsal (Hours 10.0 – 12.0)
- **H10.0 Code Freeze:** No new features; bug fixes and calibration only.
- Calibrate `THRESHOLDS` (especially Windows `faults_divisor` on the demo laptop via `python -m core.analyzer`).
- Run full `pytest -q`, full real-mode browser walkthrough (1440px + 390px, 0 console errors), and rehearse the 3-minute live demo (`lab/reset.py` verified clean).

---

## 4. Recommended Final Demo Scenario (Live on Windows)
1. **Launch live mode:** `python run.py` (`Live (Windows)` badge, `0` console errors).
2. **1-Click Lab Injection (F11):** Click **Experiment Lab -> Memory + Startup Pressure** (`chrome_sim` 800 MB active + `Teams_sim` 500 MB idle + 4 `ReviveDemo` entries) -> **Scan my PC**.
3. **Explainable Diagnosis (F1 + F4 + F5):** Show **PC Digital Twin** drift vs normal baseline, **Root Cause Group** (`Teams_sim` + `chrome_sim` + `ReviveDemo*`), and **Context Guard** (e.g., toggle `Meeting Mode` to show active call apps lock automatically).
4. **Simulate Before Touching (F6):** Check 2 fixes in **What-If Simulator** -> projected score `41 -> ~68 (estimated)`.
5. **Safe Repair & Regression Guard (F7 + F8):** Apply fixes (or run Opt-In Auto-Heal), run **Verify my fixes** -> live `before/after` Chart.js metrics + Health Passport download (**F10**). (Bonus: show **Regression Guardian** auto-rollback or one-click **Undo All** -> **Reset Lab** cleanly.)
