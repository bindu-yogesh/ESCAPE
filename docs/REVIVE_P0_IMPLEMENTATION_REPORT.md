# Revive — P0 Implementation Report

**Project Location:** `C:\Users\bindu m y\OneDrive\Desktop\Escape`  
**Scope Completed:** Phase 0 Safety & Stability Fixes + All 8 P0 Features + Frontend Integration  
**Git Policy Followed:** Strictly local working-tree edits only; zero commits, zero `git add`, zero pushes.

---

## 1. Phase 0 Safety & Stability Fixes Completed

1. **PID Reuse Protection ([core/actions.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/actions.py)):**
   - `apply()` now captures `pid_create_time` (`psutil.Process.create_time()`) and `proc_name` in `ActionRecord.before` before modifying any process, and re-verifies identity right before executing `nice()` or `suspend()`.
   - `undo()` and `resume_all()` call `_validate_recorded_process()` to verify `create_time` (within `1.0s`), `proc_name`, and `is_protected()`, refusing cleanly (`status="failed"`) if a PID exited or was recycled by another process.
2. **Test Isolation ([core/undo.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/undo.py), [core/storage.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/storage.py), [lab/fake_startup.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/lab/fake_startup.py), [tests/test_e2e.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/tests/test_e2e.py), [tests/test_lab.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/tests/test_lab.py)):**
   - Added `REVIVE_DATA_DIR` support so tests isolate `revive.db`, `actions.json`, and `snapshots.json` in `tmp_path`.
   - Added validated `REVIVE_STARTUP_PREFIX` (`ReviveDemo*` / `revivedemo*`) so E2E and lab tests do not collide on `HKCU\...\Run` entries.
   - `test_e2e.py` asserts `status_code == 200` before calling `.json()` and cleans up all child processes and test startup entries in `finally`.
3. **Windows Paging-Pressure Accuracy ([core/os_windows.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/os_windows.py), [core/os_linux.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/os_linux.py), [core/collector.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/collector.py), [core/score.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/score.py)):**
   - Added in-process Windows PDH sampler (`_PdhPagingSampler` via `ctypes` `pdh.dll`) measuring `\Memory\Pages Input/sec`, `\Memory\Pages Output/sec`, and `\Memory\Page Reads/sec` (`hard_faults_per_s`), plus `GetPerformanceInfo` (`commit_pct`) and system `psutil.disk_io_counters()` (`disk_read_mb_s`, `disk_write_mb_s`).
   - Updated `paging_activity()` in `core/score.py` so real disk-backed paging (`pdh_disk_paging` / `linux_vmstat`) is scored directly without penalizing ordinary Windows soft faults (`84,257.4/s` soft+hard vs `6.1/s` hard reads on live Windows 11), and `"unavailable"` metrics are explicitly distinguished from `0.0`.
   - Deduplicated `STARTUP_PROTECTED_KEYWORDS` into [core/whitelist.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/whitelist.py).
4. **Scan Concurrency ([core/runtime.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/runtime.py), [app.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/app.py)):**
   - Added non-blocking `SCAN_RUN_LOCK`; overlapping `POST /scan` or `POST /verify` requests return HTTP `409 Conflict` (`"Scan already in progress"`) instead of corrupting state.

---

## 2. All 8 P0 Features Implemented

| Feature | Module(s) | Key Capabilities |
|---|---|---|
| **1. Personal Computer Digital Twin** | [core/storage.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/storage.py), [core/twin.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/twin.py), [routes/twin.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/routes/twin.py) | SQLite (`revive.db`) persistent samples & device baselines (`p50`/`p95`), configurable lightweight `TwinSampler` (`5–60s`, default `8s`) without full `process_iter`, drift classification (`normal`/`elevated`/`abnormal`/`unavailable`), and anomaly incident persistence. |
| **2. Root Cause Relationship Engine** | [core/root_cause.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/root_cause.py), [routes/twin.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/routes/twin.py) | Groups multi-process apps by `group_key`, links `ppid` trees and matching startup items, builds `EvidenceNode` + `EvidenceEdge` graph explicitly separating `measured_causation`, `structural_link`, and `correlated`, and surfaces `incomplete_telemetry`. |
| **3. Context-Aware Performance Advisor** | [core/context.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/context.py), [routes/repair.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/routes/repair.py) | Detects battery/AC, foreground app, and active call/meeting apps (`Teams`, `Zoom`, `Discord`, `OBS`); ranks actions with `relevance`, `expected_benefit`, `risk`, `confidence`, `reversibility`, `utility_score`; sets `no_action_needed=True` when healthy. |
| **4. Live What-If Performance Simulator** | [core/whatif.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/whatif.py), [routes/repair.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/routes/repair.py) | Evaluates hypothetical interventions on a deep copy of live telemetry (`current_score -> projected_score` with `score_range_low..high`, assumptions, blocked protected targets, `estimated=True`); zero OS changes and independent of `core/simulate.py`. |
| **5. Safe Self-Healing Engine** | [core/actions.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/actions.py), [core/self_heal.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/self_heal.py), [routes/repair.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/routes/repair.py) | Opt-in policy (`enabled=False` kill switch by default), per-target undo cooldowns, `source` provenance (`manual`/`self_heal`/`regression_rollback`), startup edits excluded from auto-heal, strict whitelist + `create_time` validation. |
| **6. Fix Verification & Regression Guardian** | [core/verify.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/verify.py), [routes/repair.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/routes/repair.py) | Stores explicit `before_metrics` & `after_metrics` (no regex parsing), classifies `Improved`/`Unchanged`/`Worsened`/`Inconclusive`, detects regressions (`rollback_recommended=True`), and only auto-rolls back if `auto_rollback_on_regression=True`. |
| **7. Computer Health Passport** | [core/passport.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/passport.py), [routes/platform.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/routes/platform.py) | Aggregates SQLite scans, baselines, incidents, diagnoses, actions, and verifications into privacy-redacted JSON and offline HTML downloads (`<redacted>` usernames/paths, no unverified tamper-proof claims). |
| **8. Performance Experiment Lab** | [core/lab_runner.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/lab_runner.py), [routes/platform.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/routes/platform.py) | Bounded presets (`memory_pressure`, `idle_memory`, `cpu_contention`, `startup_bloat`) capped at `<= 180s` and `<= min(1536 MB, 45% RAM)`, capturing `before`/`during`/`after` metrics, tagging `[Experiment]` PIDs, and cleaning up on Stop/exit. |

---

## 3. SQLite Database Schema (`data/revive.db`)

Managed in [core/storage.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/storage.py) (`WAL` mode, thread-safe `RLock`):
- `samples` (`idx_samples_device_ts` on `(device_id, ts DESC)`)
- `baselines` (`device_id` primary key)
- `incidents` (`idx_incidents_device_ts` on `(device_id, ts_start DESC)`)
- `diagnoses` (`idx_diagnoses_device_ts` on `(device_id, ts DESC)`)
- `actions` (`idx_actions_ts_target` on `(ts DESC, target, status)`)
- `verifications` (`idx_verifications_device_ts` on `(device_id, ts DESC)`)
- `experiments` (`id` primary key)
- `kv_settings` (`key` primary key for `self_heal_policy` and `active_mode`)

---

## 4. Modified & Newly Created Files

### Modified
- `schemas.py`, `app.py`, `core/collector.py`, `core/os_windows.py`, `core/os_linux.py`, `core/score.py`, `core/whitelist.py`, `core/undo.py`, `core/actions.py`, `core/verify.py`, `core/simulate.py`, `lab/fake_startup.py`, `web/index.html`, `web/style.css`, `web/app.js`, `tests/test_actions.py`, `tests/test_e2e.py`, `tests/test_lab.py`, `tests/test_score.py`, `tests/test_verify.py`.

### Created
- Core & Routes: `core/storage.py`, `core/runtime.py`, `core/twin.py`, `core/root_cause.py`, `core/context.py`, `core/whatif.py`, `core/self_heal.py`, `core/passport.py`, `core/lab_runner.py`, `routes/__init__.py`, `routes/twin.py`, `routes/repair.py`, `routes/platform.py`.
- Tests: `tests/test_concurrency.py`, `tests/test_dom_ids.py`, `tests/test_twin.py`, `tests/test_root_cause.py`, `tests/test_context_advisor.py`, `tests/test_whatif.py`, `tests/test_self_heal.py`, `tests/test_passport.py`, `tests/test_lab_runner.py`, `tests/test_p0_api.py`.
- Docs: `docs/REVIVE_P0_IMPLEMENTATION_REPORT.md`, `docs/REVIVE_P0_API_REFERENCE.md`, `docs/REVIVE_P0_TEST_RESULTS.md`.

### Frontend 8-Tab P0 Integration ([web/index.html](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/web/index.html), [web/style.css](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/web/style.css), [web/app.js](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/web/app.js))
- Promoted all 8 P0 capabilities to top-level navigation tabs: `Scan`, `Digital Twin`, `Root Cause`, `Advisor & What-If`, `Fix & Self-Heal`, `Verification`, `Passport`, `Experiment Lab`.
- Added Chart.js visualizations across `Digital Twin` (`#chart-twin-trends`), `Verification` (`#chart-ram`, `#chart-paging`, `#chart-cpu`, `#chart-startup`), `Passport` (`#chart-passport-score`), and `Experiment Lab` (`#chart-lab-compare`) with theme-aware palette redraws.
- Extended `core/simulate.py` and P0 route dispatch (`routes/twin.py`, `routes/repair.py`, `routes/platform.py`) so `REVIVE_SIMULATE=1` drives in-memory Twin sampling, Drift/Incidents, Context mode, Self-Heal kill switch/cycle, Passport history/export, and bounded in-memory Experiment Lab runs without touching `revive.db` or live OS processes.

---

## 5. Remaining Limitations & Safety Risks

- **Browser UI Verification (Completed in Simulate Mode):** All 8 top-level tabs, simulated telemetry workflows, Dark/Light themes, and `1440x900` + `390x844` responsive layouts were verified via headless browser at `http://127.0.0.1:8000` with `0` console/HTTP errors and `0` horizontal overflow. Remaining minor visual note from narrow viewport testing (~634px tablet): `Experiment Lab` toast notices briefly sit at the bottom right with `pointer-events: none`.
- **Real-Mode P0 Route Run Boundary:** Live Windows 11 PDH verification (`collect(3)` + `analyze()`), Windows HKCU registry + process tests (`46 passed` in `pytest`), and API contracts were verified directly; interactive multi-step browser click-through was executed in `REVIVE_SIMULATE=1` per safe UI testing requirements rather than mutating live host processes via browser automation.
- **Linux Runtime:** Tested on Windows 11 with mocked/temp-dir tests for `core/os_linux.py`, not on a live Linux kernel.
- **Process Privilege Boundaries:** Revive runs with standard user privileges; `HKLM\Run` disables fail safely unless launched elevated, and kernel/protected processes remain strictly read-only.
- **What-If Estimates:** All What-If projections are transparent heuristic ranges (`estimated=True`), never guarantees.
