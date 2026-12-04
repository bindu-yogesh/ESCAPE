# Revive — 12-Feature Status Audit

> Strict rule applied: A feature is **never** marked implemented merely because a related helper or simulated placeholder exists.

---

## Summary Table

| # | Proposed Feature | Status | Reusable Existing Code | Difficulty | 12h Priority |
|---|---|---|---|---|---|
| 1 | Personal Computer Digital Twin | **Missing** | `collector.py`, `schemas.Snapshot`, `data/snapshots.json` | Medium | **P0** |
| 2 | Predictive Performance Doctor | **Missing** | `score.py`, `Snapshot` history | Medium | **P1** |
| 3 | Performance Incident Detective | **Missing** | `collector.py`, `undo.py` | Medium | **P1** |
| 4 | Root Cause Relationship Engine | **Missing** | `analyzer.py`, `collector.py` | Medium | **P0** |
| 5 | Context-Aware Performance Advisor | **Partially implemented** (5%) | `whitelist.is_foreground`, `os_windows.py` | Medium | **P0** |
| 6 | What-If Performance Simulator | **Missing** (`simulate.py` is canned scenarios) | `score.py`, `analyzer.py`, `verify.compare` | Low–Med | **P0** |
| 7 | Safe Self-Healing Engine | **Partially implemented** (45%) | `whitelist.py`, `undo.py`, `actions.py`, `app.py` lifespan | High | **P0** |
| 8 | Fix Verification & Regression Guardian | **Partially implemented** (40%) | `verify.py`, `actions.undo`, `app.py` | Medium | **P0** |
| 9 | Natural Language Computer Doctor | **Missing** | `explain.py`, `analyzer.py`, `schemas.py` | Medium | **P1** |
| 10 | Computer Health Passport | **Missing** (only 5-line text copy + print CSS) | `verify.py`, `app.js`, `snapshots.json` | Low | **P0** |
| 11 | Performance Experiment Lab | **Partially implemented** (35% — load generators only) | `lab/hog.py`, `lab/fake_startup.py`, `lab/reset.py` | Low | **P0** |
| 12 | Fleet Intelligence | **Missing** | `schemas.py`, JSON export | High | **P2** |

---

## Detailed Feature-by-Feature Assessment

### 1. Personal Computer Digital Twin
- **Existing status:** **Missing.** `data/snapshots.json` only stores the last 20 raw scans (`MAX_SNAPSHOTS = 20` in `app.py:38`) and is never read back on startup or used to build a machine model.
- **Files involved:** [app.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/app.py), [core/collector.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/collector.py), [schemas.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/schemas.py).
- **Working now:** Point-in-time `Snapshot` capture (`ram`, `swap`, `faults_per_s`, `cpu`, `processes`, `startup`).
- **Missing:** Persistent SQLite time-series store, rolling baseline profile (mean/p50/p95 for RAM/CPU/faults/startup), hardware identity fingerprint, app memory signature history, and drift comparison (`current` vs `your PC's normal`).
- **Reuse:** Reuse `collector.collect()` and `Snapshot` as the ingestion event.
- **Backend / DB / Deps:** New `core/storage.py` (stdlib `sqlite3`, zero new deps) + `core/twin.py` + `GET /twin/profile`, `GET /twin/drift`.
- **Frontend:** "Your PC Baseline vs Now" badge/sparkline on Scan tab.
- **Effort & Complexity:** ~2.5h | Medium.
- **Risks:** Cold-start baseline (first 1–2 scans have no history -> must show `"Learning baseline (N/5 scans)"`, never fake baselines).
- **Testing:** Unit tests with synthetic multi-day snapshot series verifying p50/p95 and drift flags.
- **Demo value:** High — proves Revive knows *this specific laptop*, unlike generic Task Manager.

### 2. Predictive Performance Doctor
- **Existing status:** **Missing.** `compute_score()` is strictly reactive to the current scan.
- **Files involved:** [core/score.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/score.py), [core/analyzer.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/analyzer.py).
- **Working now:** Linear threshold penalties on current RAM, paging, CPU, startup.
- **Missing:** Time-series sampling buffer (or Twin history), slope/EWMA memory leak & RAM exhaustion forecast ("At +45 MB/min, RAM hits 95% in ~18 min"), startup creep alert, and proactive threshold alerts.
- **Reuse:** `core/score.THRESHOLDS` and `collector` loop.
- **Backend / DB / Deps:** `core/predict.py` reading SQLite snapshot history (`sqlite3`); pure Python linear regression / EWMA (no heavy ML libs needed).
- **Frontend:** Forecast callout banner on Scan tab ("Trend & Risk Forecast").
- **Effort & Complexity:** ~2h | Medium.
- **Risks:** Noisy short-window slopes causing false alarms -> require `>= 3` samples and minimum R² / confidence tag.
- **Testing:** Monotonic leak series vs noisy steady series tests.
- **Demo value:** High with `lab/hog.py` memory ramp.

### 3. Performance Incident Detective
- **Existing status:** **Missing.** No spike, freeze, or slowdown event detection or post-mortem timeline exists.
- **Files involved:** [core/collector.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/collector.py), [core/undo.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/undo.py).
- **Working now:** `data/actions.json` records remediation timestamps.
- **Missing:** Background lightweight watcher (or multi-snapshot diffing) capturing incident records (`ts_start`, `ts_end`, `trigger_metric`, `culprit_process`, `new_startup_diff`, `score_drop`) and timeline API.
- **Reuse:** `core/score.py` + `core/undo.py` timestamps.
- **Backend / DB / Deps:** `incidents` table in SQLite (`core/storage.py`) + `core/detective.py` (`diff_snapshots`, anomaly trigger) + `GET /incidents`.
- **Frontend:** Incident timeline list ("What slowed down my PC earlier?").
- **Effort & Complexity:** ~2.5h | Medium.
- **Risks:** Background polling overhead on 4 GB laptops -> keep passive ring-buffer sample interval >= 5–10s without full `process_iter` every second.
- **Testing:** Inject two snapshots (`healthy` -> `hog` spike) and assert incident record + culprit diff.
- **Demo value:** Medium–High.

### 4. Root Cause Relationship Engine
- **Existing status:** **Missing.** [core/analyzer.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/analyzer.py) scores each PID independently (`top 5` raw processes + `top 3` startup items), so 12 Chrome tabs show up as 5 separate `chrome.exe` rows rather than one root cause linked to its launcher/parent tree.
- **Files involved:** [core/collector.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/collector.py), [core/analyzer.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/analyzer.py), [schemas.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/schemas.py).
- **Working now:** Individual process impact formula and startup item list.
- **Missing:** Collecting `ppid` & `cmdline`/executable grouping in `collector.py`; aggregating process trees by app family (`chrome.exe` group = N processes, X MB total); linking startup entries (e.g. `Teams`, `OneDrive`) to currently running processes; causal chain graph (`Startup -> Parent -> Child Workers -> RAM/Paging Pressure`).
- **Reuse:** Extends `ProcessInfo` (add optional `ppid`, `create_time`, `group_key`) and `analyzer.py`.
- **Backend / DB / Deps:** `core/root_cause.py` building causal chains from `Snapshot`. No external graph library needed (simple dict/list DAG).
- **Frontend:** Expandable grouped causes & causal chain chips on Fix/Scan tabs.
- **Effort & Complexity:** ~2.5h | Medium.
- **Risks:** Grouping protected + non-protected processes together -> **never** group a protected child/parent into an actionable non-protected target; act on individual safe leaf PIDs only.
- **Testing:** Multi-process mock (`chrome.exe` parent + 4 workers + `hkcu-run-OneDrive` -> `OneDrive.exe`) verifying causal link & safety isolation.
- **Demo value:** Very High — immediately differentiates from Task Manager's flat table.

### 5. Context-Aware Performance Advisor
- **Existing status:** **Partially implemented (~5%).** Only `whitelist.is_foreground(pid)` protects the active window ([whitelist.py:44-46](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/whitelist.py#L44-L46)).
- **Files involved:** [core/whitelist.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/whitelist.py), [core/os_windows.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/os_windows.py), [core/analyzer.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/analyzer.py).
- **Working now:** Foreground HWND check on Windows; 2s CPU idle check in `actions.py`.
- **Missing:** Detecting user context: **Battery vs AC power** (`psutil.sensors_battery()`), **Active Call/Meeting** (microphone/camera usage or active `zoom.exe`/`Teams.exe` with CPU/audio), **Focus/Study/Coding mode** (user toggle or detected IDE/browser active), and adjusting action recommendations (e.g., never suggest suspending `Teams.exe` during an active meeting, recommend aggressive background throttling on battery).
- **Reuse:** `whitelist.py` + `psutil.sensors_battery()`.
- **Backend / DB / Deps:** `core/context.py` + `ContextProfile` in `schemas.py`; pass context into `analyzer.py` and `actions.py`.
- **Frontend:** Context pill in header (`On Battery` / `Meeting Guard` / `Study Mode` selector).
- **Effort & Complexity:** ~2h | Medium.
- **Risks:** False detection of calls -> always treat active audio/high-CPU communication apps conservatively (block auto-suspend) and let user override mode cleanly.
- **Testing:** Mocked `sensors_battery()` + active `Teams`/`Zoom` test ensuring `suspend` is suppressed in Meeting context.
- **Demo value:** High — great narrative ("Revive won't pause your Zoom call just because you switched tabs").

### 6. What-If Performance Simulator
- **Existing status:** **Missing.** [core/simulate.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/simulate.py) is a **mock-data scenario backend** (`REVIVE_SIMULATE=1`) with arbitrary hardcoded relief (`reclaimed = rss_mb * 0.65`, `freed = 65`), NOT a live what-if predictor for the user's real scan.
- **Files involved:** [core/score.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/score.py), [core/analyzer.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/analyzer.py), [core/verify.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/verify.py).
- **Working now:** Pure `compute_score(snap)` and `compare(before, after, actions)` can already evaluate any hypothetical `Snapshot`.
- **Missing:** `POST /simulate/whatif` taking `actions: list[ActionRequest]` against the **real current snapshot**, modeling conservative, clearly tagged **estimated** impact ranges (using real `rss_mb` / `cpu_pct` / startup count, clamped and explicitly labelled `"estimated"`), and returning projected score & bottleneck before the user touches anything.
- **Reuse:** 100% reuses `score.compute_score` and `analyzer.analyze`!
- **Backend / DB / Deps:** `core/whatif.py` (separate from mock-mode `core/simulate.py`) + `POST /whatif` endpoint.
- **Frontend:** Checkboxes on Fix tab ("Select fixes to simulate impact: `38 -> ~61 (estimated)`") before clicking Apply.
- **Effort & Complexity:** ~1.5h | Low–Medium.
- **Risks:** Overpromising exact RAM recovery -> present conservative bounds (`estimated`, never presented as measured) and compare against real `/verify` afterward!
- **Testing:** Pure unit tests verifying monotonicity (`score_after >= score_before`), protection checks, and `estimated=True` labeling.
- **Demo value:** Very High — interactive live slider/checkbox impact preview before applying changes.

### 7. Safe Self-Healing Engine
- **Existing status:** **Partially implemented (~45%).** Safe manual execution (`whitelist`, `undo`-before-write, `2s` idle check, `shutdown resume_all`) works.
- **Files involved:** [core/whitelist.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/whitelist.py), [core/undo.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/undo.py), [core/actions.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/actions.py), [app.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/app.py).
- **Working now:** User-confirmed `disable_startup`, `lower_priority`, `suspend`, red-team protections, atomic `actions.json` log.
- **Missing:**
  1. **PID reuse guard:** `undo.py` / `actions.py` do NOT record `pid_create_time` and `proc_name`, risking acting on a recycled PID after reboot.
  2. **Autonomous policy engine:** Opt-in rules (e.g., auto-lower-priority or auto-suspend idle >150 MB background hog when RAM >90% AND context allows), per-target cooldowns (don't re-suspend something the user just undid!), rate limit, and global **Self-Healing Kill Switch**.
  3. **Action batching / transactions:** Applying & rolling back a healing plan as a unit.
- **Reuse:** Reuses `whitelist.can_touch`, `actions.apply`, `actions.undo`, `undo.py`.
- **Backend / DB / Deps:** Add `create_time` check in `actions.py`; new `core/self_heal.py` policy evaluator + `POST /heal/run`, `POST /heal/toggle`.
- **Frontend:** "Auto-Heal Guard" toggle (off by default, opt-in) + Policy Rules & Cooldown status on Fix tab.
- **Effort & Complexity:** ~3h | High.
- **Risks:** **Highest safety risk in the project.** Auto-suspending the wrong app breaks user trust. Must be opt-in, strictly exclude foreground/meeting/protected apps, obey cooldowns after manual undo, and enforce `create_time` match.
- **Testing:** Extensive red-team + cooldown + PID-reuse + kill-switch tests.
- **Demo value:** High (the product subtitle is *"Safe Self-Healing"*).

### 8. Fix Verification and Regression Guardian
- **Existing status:** **Partially implemented (~40%).** [core/verify.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/verify.py) runs a single 5s+8s post-action compare and computes `Deltas`.
- **Files involved:** [core/verify.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/verify.py), [app.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/app.py), [web/app.js](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/web/app.js).
- **Working now:** `compare()`, `run_verify_with_after()`, `VerifyReport` deltas & `estimated` tags.
- **Missing:**
  1. **Regression detection & auto-rollback:** If `after.score < before.score - tolerance` (or CPU/paging worsened after an action), automatically trigger `undo()` for the offending action and flag `regressed: true`.
  2. **Structured before/after metrics on `VerifyReport`:** Currently `web/app.js` uses fragile regex on `explanation.text` (`app.js:478-505`) to reconstruct chart values.
  3. **Multi-window verification:** Checking stability across 2 windows instead of one brief sample.
- **Reuse:** Extends `core/verify.py` and `core/actions.undo()`.
- **Backend / DB / Deps:** Extend `VerifyReport` (or new `VerifyGuardResult`) + `auto_rollback_on_regression()` in `core/verify.py`.
- **Frontend:** "Verified & Protected" vs "Auto-Rolled Back on Regression" badge on Report tab + clean structured chart data (no regex).
- **Effort & Complexity:** ~2h | Medium.
- **Risks:** Natural OS background noise (e.g. Windows Update spike during verify) causing unnecessary rollback -> use configurable regression threshold (e.g., `delta_score <= -5` AND metric worsened on target dimension).
- **Testing:** Mocked regression `after` snapshot proving automatic rollback fires and updates `actions`.
- **Demo value:** Very High — shows Revive doesn't just apply fixes, it *polices* its own fixes.

### 9. Natural Language Computer Doctor
- **Existing status:** **Missing.** Only 5 static templates exist in [core/explain.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/explain.py).
- **Files involved:** [core/explain.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/explain.py).
- **Working now:** Concept, analogy, and 3-sentence lesson per bottleneck.
- **Missing:** Question-answering interface ("Why is my RAM 90%?", "Is it safe to pause Teams?", "What changed since yesterday?") grounded strictly in real telemetry/Twin/Actions data (never hallucinating numbers!) + optional local/API LLM adapter with deterministic offline fallback.
- **Reuse:** Reuses `Analysis`, `Snapshot`, `ActionRecord`, `VerifyReport`, and `explain.py` concepts.
- **Backend / DB / Deps:** `core/nl_doctor.py` implementing a deterministic grounded intent/fact synthesizer first (zero external network needed!) + optional pluggable LLM provider if key configured; `POST /doctor/ask`.
- **Frontend:** Collapsible "Ask Revive" drawer/panel with quick-question chips and cited telemetry pills.
- **Effort & Complexity:** ~2.5h | Medium.
- **Risks:** LLM hallucinations inventing RAM/PID numbers or unsafe advice -> enforce strict deterministic tool/fact grounding and reject network dependency at runtime by default.
- **Testing:** Golden Q&A tests verifying every cited number matches the input `Snapshot`/`Analysis`.
- **Demo value:** High if grounded in real live telemetry.

### 10. Computer Health Passport
- **Existing status:** **Missing.** Only a 5-line clipboard text copy and `@media print` CSS exist on the Report tab (`web/app.js:647-663`).
- **Files involved:** [web/app.js](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/web/app.js), [core/verify.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/verify.py).
- **Working now:** `Copy summary` and `Print / PDF`.
- **Missing:** Self-contained exportable **Computer Health Passport** (`GET /passport/export` -> structured JSON + standalone portable HTML certificate containing hardware specs, baseline Twin summary, current health score, verified improvements, applied/undone audit trail, SHA-256 integrity hash, and privacy-redacted mode for IT support/tutors).
- **Reuse:** Reuses `HealthResponse`, `Snapshot`, `Analysis`, `VerifyReport`, `ActionRecord`.
- **Backend / DB / Deps:** `core/passport.py` (stdlib `hashlib`, `json`, `html` — zero new deps).
- **Frontend:** "Download Health Passport (HTML / JSON)" buttons on Report tab.
- **Effort & Complexity:** ~1.5h | Low.
- **Risks:** Leaking sensitive command lines/usernames in shared passports -> sanitize/redact usernames and raw `cmdline` paths by default.
- **Testing:** Export schema validation, SHA-256 tamper check, PII redaction assertion.
- **Demo value:** High for students/NGOs bringing a machine report to lab admins.

### 11. Performance Experiment Lab
- **Existing status:** **Partially implemented (~35%).** CLI scripts [lab/hog.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/lab/hog.py), [lab/fake_startup.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/lab/fake_startup.py), and [lab/reset.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/lab/reset.py) exist for manual demos and pytest.
- **Files involved:** [lab/hog.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/lab/hog.py), [lab/fake_startup.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/lab/fake_startup.py), [lab/reset.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/lab/reset.py).
- **Working now:** Safe capped memory/CPU hog, harmless `ReviveDemo*` startup generator, full cleanup reset.
- **Missing:** Programmatic/UI Experiment Runner (`POST /lab/run`, `POST /lab/reset`) with presets ("Memory Pressure Test", "Startup Bloat Test", "CPU Contention Test"), automated A/B experiment lifecycle (Baseline -> Inject -> Measure -> Heal -> Verify -> Auto-Reset), and live experiment status.
- **Reuse:** Directly wraps `lab/hog.py`, `lab/fake_startup.py`, `lab/reset.py`!
- **Backend / DB / Deps:** `core/lab_runner.py` (tracking spawned lab subprocesses cleanly) + `routes/lab.py`.
- **Frontend:** Optional "Experiment Lab" drawer/panel (disabled or clearly badged as controlled lab).
- **Effort & Complexity:** ~1.5h | Low.
- **Risks:** Orphaning hog processes if server exits -> register spawned lab PIDs for cleanup inside `lifespan` shutdown alongside `resume_all()`.
- **Testing:** Start/stop preset via API and verify `reset` leaves zero hogs or `ReviveDemo*` entries.
- **Demo value:** Very High — turns live hackathon demo into 1-click reproducible proof!

### 12. Fleet Intelligence
- **Existing status:** **Missing.** Entire app is single-host (`127.0.0.1:8000`) with zero multi-device identity, ingestion API, or fleet aggregation.
- **Files involved:** None (only `schemas.py` models single-host `Snapshot`).
- **Working now:** Single-host JSON snapshots.
- **Missing:** Device ID/enrollment, fleet server/database schema, multi-machine telemetry sync, school/lab fleet dashboard (worst machines, common startup culprits across 30 lab PCs, fleet health distribution), authentication/TLS.
- **Reuse:** `Computer Health Passport` JSON export (F10) can serve as a fleet ingestion unit!
- **Backend / DB / Deps:** Multi-device tables in SQLite + `POST /fleet/ingest` + `GET /fleet/summary`.
- **Frontend:** New Fleet tab/page with aggregated table & distribution chart.
- **Effort & Complexity:** ~4–5h | High (especially auth/privacy/networking).
- **Risks:** Scope explosion in a 12h hackathon; privacy/security exposure if networked without auth.
- **Testing:** Multi-passport fixture aggregation test.
- **Demo value:** Medium (strong story for NGOs/schools, but easy to mock/import 3 exported Passports rather than building distributed networking in 12h).
