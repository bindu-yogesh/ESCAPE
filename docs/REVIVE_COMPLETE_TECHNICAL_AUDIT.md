# Revive — Complete Technical Audit

**Audit Date:** 2026-12-04  
**Repository Root:** `c:\Users\bindu m y\OneDrive\Desktop\Escape` (HEAD `7d23f0c`, 42 tracked files)  
**Host Verified On:** Windows 11, Python `3.12.10`, `15828 MB` RAM, `18` logical cores  
**Audit Scope:** Read-only code inspection + independent test & live Windows execution (zero source edits performed).

---

## 1. Executive Summary

Revive has a clean, working MVP foundation (`schemas.py`, `app.py`, `core/`, `lab/`, `web/`, `tests/`) covering live Windows telemetry collection, deterministic 0–100 scoring, strict whitelist-guarded remediation (`disable_startup`, `lower_priority`, `suspend`), atomic JSON undo logging, and before/after verification.

However, independent inspection shows:
1. **No database, no AI/ML, no time-series twin, and no fleet backend exist today.** All explanations are 5 static templates (`core/explain.py`), persistence is two flat JSON files (`data/snapshots.json`, `data/actions.json`), and `core/simulate.py` provides static demo scenarios rather than live "what-if" modeling.
2. **Real-mode Windows execution works**, but live testing revealed critical calibration and concurrency gaps: Windows `num_page_faults` (soft + hard) hit `36321.9/s` on a normal `15.8 GB` laptop (`80.3%` RAM used), saturating the `25`-point paging penalty (`score: 44`), and running `pytest` concurrently with another server writing shared `data/` caused `tests/test_e2e.py` to fail on a shared-state collision before passing cleanly standalone (`30 passed in 42.86s`).
3. **Several reliability/contract cracks must be fixed before 3 developers build 12 features in parallel**, notably PID-reuse risk in `undo`/`resume_all` (no `create_time()` check), regex-based chart reconstruction in `web/app.js`, in-memory-only baseline state in `app.py`, and missing telemetry dimensions (disk I/O, GPU, battery/power, process trees).

---

## 2. Independent Verification Results (Observed)

### 2.1 Automated Test Suite (`pytest -v --tb=short`)
- **Run 1 (concurrent with an independent `run.py` probe on port `8015`):** `29 passed, 1 failed in 19.68s`.
  - Failure: `tests/test_e2e.py::test_e2e_real_mode_scan_fix_verify_undo` at line `122` (`requests.exceptions.JSONDecodeError` on `POST /actions/apply` for `disable_startup`). Cause: shared global `data/` and `HKCU\...\Run` state collision across concurrent runs, compounded by `.json()` being called without checking `resp.status_code`.
- **Run 2 (`pytest tests/test_e2e.py -v -s` standalone):** `1 passed in 29.57s`.
- **Run 3 (Clean full suite `pytest -v --tb=short`, no concurrent server):** `30 passed, 1 warning in 42.86s` (`StarletteDeprecationWarning` on `TestClient`/`httpx`).

### 2.2 Live Windows Real-Mode API Verification (`REVIVE_PORT=8015`, `REVIVE_SIMULATE` unset)
- `GET /health` -> `{'ok': True, 'simulate': False, 'os': 'Windows', 'ram_total_mb': 15828}`
- `POST /scan?duration=3` -> `RAM: {'total_mb': 15828, 'used_pct': 80.3, 'avail_mb': 3117}`, `SWAP: {'used_pct': 2.3, 'sin_per_s': 0.0, 'sout_per_s': 0.0}`, `FAULTS/S: 36321.9`, `CPU: {'avg_pct': 14.6, 'cores': 18}`, `PROCS: 25`, `STARTUP: 14`
- `GET /analysis` -> `score: 44`, `bottleneck: memory-bound`, `subscores: {'memory': 20, 'paging': 25, 'cpu': 0, 'startup': 11}`

---

## 3. Current Architecture Diagram

```text
+-----------------------------------------------------------------------+
|  web/ (Vanilla HTML/CSS/JS + local web/vendor/chart.min.js)           |
|  Tabs: Scan (Gauge, Explanation, Subscores) | Fix (Modal, Undo, Top10)|
|        Report (Hero, 4 Chart.js bars, Print, Copy Summary)            |
+-----------------------------------+-----------------------------------+
                                    | HTTP/JSON (127.0.0.1:8000)
                                    v
+-----------------------------------------------------------------------+
|  app.py (FastAPI + uvicorn + StaticFiles + lifespan resume_all)       |
|  In-memory globals: _REAL_BASELINE, _REAL_CURRENT, _REAL_REPORT       |
|  REVIVE_SIMULATE=1 -> core/simulate.py (SIM_STATE in memory)          |
+-----------------------------------+-----------------------------------+
         |                          |                          |
         v                          v                          v
+-----------------+      +--------------------+      +------------------+
| Collector       |      | Diagnosis          |      | Safety & Actions |
| collector.py    |      | score.py           |      | whitelist.py     |
| os_windows.py   |      | analyzer.py        |      | undo.py          |
| os_linux.py     |      | explain.py         |      | actions.py       |
+--------+--------+      +---------+----------+      +--------+---------+
         |                         |                          |
         |                         v                          |
         |                 verify.py                          |
         |                 (compare / run_verify)             |
         v                                                    v
data/snapshots.json (last 20)                        data/actions.json
```

---

## 4. Subsystem-by-Subsystem Audit (15 Areas)

| # | Area | Status | Evidence & Assessment |
|---|---|---|---|
| 1 | **Backend architecture** | **Fully implemented** (MVP scope) | [app.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/app.py) uses FastAPI `run_in_threadpool` for blocking `collect()`/`verify()`/`actions`, and `lifespan` calls `actions.resume_all()` on shutdown. Global module state (`_REAL_BASELINE`, `_REAL_CURRENT`, `_REAL_REPORT`) is non-persistent across restarts and single-session only. |
| 2 | **Frontend architecture** | **Fully implemented** (MVP scope) | [index.html](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/web/index.html), [style.css](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/web/style.css), [app.js](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/web/app.js) with zero build step and local `chart.min.js`. Accessible tabs, focus-trapped modal, print CSS, theme persistence (`localStorage`), and `Shift+S` simulate switcher. |
| 3 | **Database & persistence** | **Missing (SQLite/DB)** / JSON files only | Only `data/snapshots.json` (max 20 snapshots, overwritten via `os.replace`) and `data/actions.json` (append/update JSON list). No relational queries, indexing, time-series aggregation, or multi-PC schema. |
| 4 | **System metrics collection** | **Partially implemented** | [collector.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/collector.py) captures RAM %, avail MB, swap %, CPU %, top 25 RSS processes, paging faults, and startup items. **Missing:** disk I/O throughput/queue, network, GPU, battery/AC status, process `create_time()`, parent PID (`ppid`), per-process disk/fault counts, and handle/thread counts. |
| 5 | **Windows-specific functionality** | **Partially implemented** | [os_windows.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/os_windows.py) works on live Windows 11 for page faults, `HKCU\Run`, `HKLM\Run` (read + admin check), `StartupFolder`, and `GetForegroundWindow()`. **Limits:** `sin_per_s`/`sout_per_s` hardcoded `0.0`; `num_page_faults` mixes soft + hard faults; no Task Scheduler/Services startup discovery; no `HKLM` live write test. |
| 6 | **Linux compatibility** | **Not independently verifiable** (mock-tested only) | [os_linux.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/os_linux.py) implements `/proc/vmstat`, `~/.config/autostart/*.desktop`, and `nice(10)`, passing unit tests with temp dirs ([test_collector.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/tests/test_collector.py), [test_os_layers.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/tests/test_os_layers.py)), but was never run on a Linux kernel. Misses `systemd --user` units and `/etc/xdg/autostart`. |
| 7 | **Diagnosis engine** | **Partially implemented** | [score.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/score.py) & [analyzer.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/analyzer.py) compute deterministic 4-factor penalties and rank top non-protected causes. No grouping of multi-process apps (`chrome.exe`, `msedge.exe`), no historical context, and Windows soft faults skew `paging` to `-25` on normal hosts. |
| 8 | **Existing AI integration** | **Missing** | Zero LLM, embedding, anomaly detection, or ML code exists. [explain.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/explain.py) returns 5 hardcoded string templates. |
| 9 | **Process management** | **Fully implemented** (2 safe actions) | `lower_priority` and `suspend` (+ `undo` / `resume_all`) work safely on non-protected user processes with 2s idle re-check for `suspend`. **Gap:** Does not verify `create_time()` or process name before `undo()`/`resume_all()` (PID reuse hazard). |
| 10 | **Startup management** | **Partially implemented** | Supports `HKCU\Run`, `HKLM\Run` (admin-gated), `StartupFolder`, and `~/.config/autostart`. Misses Windows Task Scheduler tasks, `RunOnce`, UWP `StartupTask` entries, and Windows services. |
| 11 | **Preview, apply, undo & verify** | **Fully implemented** (single-shot) | Preview dry-run (`POST /actions/preview`), undo-before-write (`actions.py`), atomic log (`undo.py`), and single-shot before/after compare (`verify.py`). No multi-step batch rollback, no sustained regression watch, and no live UI test in real mode. |
| 12 | **Dashboard & visualizations** | **Simulated verified / Real UI unverified** | M7 verified all charts/themes/responsive widths in `REVIVE_SIMULATE=1` with 0 console errors. Real-mode browser UI walkthrough was blocked by subagent quota (`429`) in M8 and has not been independently re-verified in a browser. |
| 13 | **API endpoints** | **Fully implemented** (12 routes) | All 12 routes in [app.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/app.py) match `schemas.py`, though `POST /actions/preview` returns untyped `dict[str, Any]` instead of a Pydantic response model and `POST /scan` lacks a concurrency lock against simultaneous scans. |
| 14 | **Security & privacy** | **Partially implemented** | Strong local whitelist ([whitelist.py](file:///c:/Users/bindu%20m%20y/OneDrive/Desktop/Escape/core/whitelist.py)), path-traversal validation (`_validate_single_name`), and server-side check inside `apply()`. **Gaps:** No localhost auth/CSRF token (any local webpage could `POST /actions/apply` via simple CORS request if `Content-Type` isn't enforced or via form/beacon—Wait: FastAPI requires JSON `ActionRequest`, which triggers CORS preflight, and no CORS middleware is enabled, mitigating browser CSRF, yet local non-browser processes have unauthenticated access), no `create_time()` PID check, and `snapshots.json` stores raw process names/PIDs in plaintext. |
| 15 | **Automated & integration tests** | **Partially reliable** (30/30 standalone, flaky under concurrency) | 30 tests pass standalone (`42.86s`), including red-team safety tests and real-mode `test_e2e.py`. Flaky if two processes touch `data/` or `HKCU\...\Run\ReviveDemo*` simultaneously; no frontend JS unit/Playwright suite in repo; no `HKLM` tests; no live Linux tests. |

---

## 5. Duplication, Architectural Problems & Hardcoded Values (Part 3)

### 5.1 Duplicate Functionality & Overlapping Modules
1. **Duplicate Atomic File Writer:** `app.py:_persist_snapshot()` (lines 52–73) duplicates the `tempfile.mkstemp` + `os.fsync` + `os.replace` pattern in `core/undo.py:_write_unlocked()` (lines 35–47). **Recommendation:** Consolidate into `core/storage.py` (SQLite + shared atomic JSON utility).
2. **Duplicate Startup Protection List:** `STARTUP_PROTECTED_KEYWORDS` is defined twice verbatim in `core/os_windows.py` (lines 17–25) and `core/os_linux.py` (lines 11–19). **Recommendation:** Move once into `core/whitelist.py` and import from there.
3. **Conflicting Simulation Concepts (`core/simulate.py` vs Feature 6):** `core/simulate.py` is currently a mock-server backend (`REVIVE_SIMULATE=1`) with hardcoded relief math (`reclaimed = round(proc.rss_mb * 0.65)` at line 299, `freed = 65` at line 261), which is easily confused with a live **What-If Simulator**. Keep `core/simulate.py` strictly for offline demo/testing, and build live What-If modeling in `core/whatif.py` using `score.compute_score` and explicit `estimated` ranges.
4. **Duplicated Display-Name Lookup:** `resolve_display_name()` is called both in `core/collector.py` and `core/actions.py:_display_name_for_proc()`. Good reuse, though `collector.py` should store `raw_name` and `create_time` on `ProcessInfo` so downstream callers don't re-open processes.

### 5.2 Unnecessary / Fragile Dependencies & Packaging
- All 6 dependencies in `requirements.txt` (`psutil`, `fastapi`, `uvicorn[standard]`, `pydantic`, `pytest`, `requests`) are actively used (zero bloat).
- **Warning observed:** FastAPI `TestClient` emits `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead` (`pytest` output).
- **Missing `DATA_DIR` configurability:** `app.py` (`DATA_DIR = BASE_DIR / "data"`) and `core/undo.py` (`DEFAULT_LOG_PATH = ROOT_DIR / "data" / "actions.json"`) hardcode the repository's `data/` directory, causing cross-process test collisions (observed in `task-365`).

### 5.3 Missing Shared Data Contracts & Inconsistent API Responses
1. **`POST /actions/preview` returns untyped `dict[str, Any]`** (`app.py:192`) instead of a Pydantic `ActionPreview` model.
2. **`VerifyReport` omits explicit before/after raw metric snapshots** (`ram_avail_mb`, `paging_per_s`, `cpu_pct`, `startup_count`), forcing `web/app.js:478-505` to **regex-parse prose** (`explanation.text`) for paging bars and subtract deltas from `state.snapshot`. If `explanation.text` phrasing changes, the charts silently break.
3. **Mode Divergence in `POST /actions/apply`:**
   - Simulate mode mutates `SIM_STATE.current` RAM/CPU/swap (`reclaimed * 0.65`) and changes score immediately.
   - Real mode mutates `_REAL_CURRENT.startup` (removes disabled item) and marks `proc.idle = True` for `suspend`, does *not* update `lower_priority`, and leaves RAM/CPU unchanged until `/verify`.
   - `_REAL_CURRENT` and `_REAL_BASELINE` live in RAM only (`app.py:42-44`): server restart wipes session state (`409 No scan yet`) even though `data/snapshots.json` has saved scans.
4. **Simulated Data Clarity:** In `REVIVE_SIMULATE=1`, `SIM_STATE.verify()` without prior applied actions returns a fabricated canonical `38 -> 74` report (`core/simulate.py:360-394`) with fake `sim-a1`, `sim-a2` actions. Although badged `"Simulated data"` in the UI header, raw `GET /report?scenario=memory_bound` JSON does not carry a `simulated: true` field inside `VerifyReport`.

### 5.4 Hardcoded Values
- `core/score.py:7-14`: `THRESHOLDS` (`memory 60..95 max 35`, `paging 0..400 max 25 faults_divisor 20`, `cpu 50..95 max 20`, `startup 5..20 max 20`, `healthy 80`). On Windows 11, live `faults_per_s` measured `36321.9/s` (`36321.9 / 20 = 1816`), pinning paging penalty at `-25` permanently.
- `core/analyzer.py:16-18,37,58-59`: `0.6`/`0.4` impact weights, `150 MB` idle bonus threshold (`+0.15`), top `5` procs, top `3` startups, `min(0.4, 0.5 / N)`.
- `core/verify.py:36,66-67`: `2s` per disabled startup item boot estimate; `5.0s` settle + `8.0s` collect defaults.
- `app.py:38,106,247-248`: `MAX_SNAPSHOTS = 20`, `duration` default `10.0s`, `settle` default `5.0s`.
- `core/simulate.py:261,299`: `freed = 65` MB per startup item, `0.65` RSS reclaim ratio.

### 5.5 Weak Error Handling, Unsafe Edge Cases & Rollback Gaps
1. **Critical — PID Reuse Hazard on `undo` and `resume_all`:** `core/actions.py:161,196,256-263` stores only `pid` and `name`, NOT `psutil.Process(pid).create_time()`. If a suspended or lowered-priority process dies or the machine reboots and the OS reassigns that PID to a new process, `undo()` or `resume_all()` could modify the wrong process.
2. **No Concurrent Scan Guard:** `app.py:105` allows two simultaneous `POST /scan` calls to run two heavy `psutil` loops concurrently and overwrite `_SCAN_STATUS` / `_REAL_BASELINE`.
3. **StartupFolder Rename Location:** `core/os_windows.py:188,205` renames startup files in-place inside the Windows `Startup` folder to `*.revive-disabled` rather than moving them to `data/disabled_startup/`.
4. **Silent JSON Read Fallback:** `core/undo.py:31-32` and `app.py:59-60` silently return `[]` on `JSONDecodeError`, which could mask a corrupted `actions.json` and cause `new_record()` to reuse `a1`.
5. **`test_e2e.py` Unchecked `.json()` Calls:** Lines 107, 114, 122 call `.json()` without `assert resp.status_code == 200`, obscuring server 500s behind `JSONDecodeError`.

### 5.6 Performance Bottlenecks
- **Windows `psutil` Syscall Overhead:** On this 18-core Windows 11 machine with ~371 processes, a single `memory_info()` pass across all PIDs measured `2.75–3.23 s`, and `psutil.swap_memory()` PDH queries took `0.312 s` per call. Calling `collect(10.0)` takes `~13–22 s` wall-clock under load, and `POST /verify` (`5s` settle + `8s` collect) takes `~18–25 s`.
- **Background Twin Polling Risk:** Adding continuous background sampling by calling `collect()` every few seconds would consume excessive CPU on a 4 GB laptop. Background Twin polling must sample lightweight system-wide counters (`virtual_memory`, `cpu_percent`, `disk_io_counters`) every 5–10s and enumerate per-process `memory_info()` only every 30–60s or on spike triggers.
