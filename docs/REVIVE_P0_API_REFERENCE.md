# Revive — P0 API Reference

All v1 endpoints remain backward-compatible (`REVIVE_SIMULATE=1` serves simulated mode; unset serves live telemetry).

## Existing v1 Endpoints (Enhanced)
- `GET /health` -> `{"ok": true, "simulate": false, "os": "Windows", "ram_total_mb": 15828}`
- `POST /scan?duration=10` -> `Snapshot` (returns `409 {"detail": "Scan already in progress"}` if overlapping; ingests sample into SQLite Twin and saves Diagnosis).
- `GET /scan/status` -> `{"state": "idle|scanning|done", "progress": 0..1, "started_ts": int|null}`
- `GET /snapshot`, `GET /analysis` -> `Snapshot` / `Analysis` (`409` if no scan yet).
- `POST /actions/preview` -> `ActionPreview` (`{"type", "target", "can_apply", "summary", "reason", "risk", "reversible"}`).
- `POST /actions/apply` -> `ActionRecord` (captures `pid_create_time`, checks whitelist & 2s idle check).
- `POST /actions/undo/{action_id}` -> `ActionRecord` (verifies `pid_create_time` & `proc_name`).
- `GET /actions` -> `list[ActionRecord]`.
- `POST /verify` -> `VerifyReport` (explicit `before_metrics` & `after_metrics`, `outcome`, `regressed`, `rollback_recommended`).
- `GET /report` -> latest `VerifyReport`.

## New P0 Endpoints

### Feature 1 & 2 (`routes/twin.py`)
- `GET /twin/profile` -> `TwinProfile`
  ```json
  {
    "baseline": {
      "device_id": "a1b2c3d4e5f6",
      "sample_count": 5,
      "ready": true,
      "ram_used_p50": 57.0,
      "ram_used_p95": 58.8,
      "avail_mb_p50": 1740.0,
      "cpu_p50": 22.0,
      "cpu_p95": 23.8,
      "paging_p50": 3.0,
      "paging_p95": 3.0,
      "startup_baseline": 0,
      "top_memory_apps": ["chrome.exe"],
      "updated_ts": 1796350000
    },
    "drift": [{"metric": "ram_used_pct", "baseline_p50": 57.0, "current_val": 92.0, "status": "abnormal"}],
    "recent_samples": [],
    "sampler_interval_s": 8.0,
    "sampler_running": true
  }
  ```
- `POST /twin/sample` -> `MetricSample` (triggers one immediate lightweight system sample).
- `POST /twin/sampler?interval_s=8` -> `{"interval_s": 8.0, "running": true}` (`5.0 <= interval_s <= 60.0`).
- `GET /incidents?limit=25` -> `list[Incident]`.
- `GET /diagnosis` -> `Diagnosis` (`nodes`, `edges` with `relation_type`, `causal_groups`, `incomplete_telemetry`).

### Features 3, 4, 5, 6 (`routes/repair.py`)
- `GET /context` -> `SystemContext` (`on_battery`, `battery_pct`, `in_meeting`, `active_mode`, `foreground_app`, `meeting_apps`).
- `POST /context/mode` body `{"mode": "auto|study|meeting|battery_saver"}` -> `SystemContext`.
- `GET /advisor` -> `AdvisorReport` (`no_action_needed`, `headline`, `context`, `recommendations`).
- `POST /whatif` body `{"actions": [{"type": "suspend", "target": "5312"}]}` -> `WhatIfReport`
  ```json
  {
    "current_score": 38,
    "projected_score": 58,
    "score_range_low": 54,
    "score_range_high": 63,
    "projected_bottleneck": "memory-bound",
    "estimated_avail_mb_delta": 533,
    "estimated_cpu_pct_delta": -0.3,
    "estimated_startup_delta": 0,
    "assumptions": [{"target": "Teams.exe (PID 5312)", "action_type": "suspend", "assumption": "...", "uncertainty": "Range 50%–80%..."}],
    "blocked_targets": [],
    "estimated": true,
    "disclaimer": "All What-If figures are transparent heuristic estimates from your live telemetry, not guaranteed outcomes."
  }
  ```
- `GET /heal/policy`, `POST /heal/policy` -> `SelfHealPolicy` (`enabled: false` by default).
- `POST /heal/run` -> `SelfHealRunResult`.
- `POST /verify/rollback` -> `{"rolled_back_ids": [...]}`.

### Features 7 & 8 (`routes/platform.py`)
- `GET /passport?redact=true` -> `HealthPassport`.
- `GET /passport/export?format=json|html&redact=true` -> Downloadable JSON or standalone HTML Health Passport.
- `GET /lab/status`, `GET /lab/history`, `POST /lab/start` (`ExperimentRequest`), `POST /lab/stop`.

## Open Innovation Endpoints (`routes/insights.py`)
- **Feature 10 — Predictive Doctor:** `GET /predict` -> `PredictReport` (`sample_count`, `sufficient_data`, `pressure_rising`, `overall_confidence`, `methodology`, `forecasts` with 5m/15m/30m estimates, `missing_metrics`).
- **Feature 11 — Incident Detective:** `GET /incidents/detective` -> `DetectiveReport` (`total_incidents`, chronologically reconstructed `BeforeDuringAfter` comparisons, `timeline` events tagged `measured_fact`/`correlated`/`structural_link`, `missing_data`, `correlation_disclaimer`).
- **Feature 12 — System Health Assistant:** `POST /assistant/ask` body `{"question": "..."}` -> `AssistantResponse` (`intent`, `answer`, `evidence_refs`, `follow_ups`, `unavailable_notes`, `data_source`, `safety_refusal`, `deterministic_note`). Zero external calls, zero AI/LLM, zero command execution.
- **Feature 13 — Fleet Intelligence:** `GET /fleet?bottleneck=all&status=all&sort_by=score_asc` -> `FleetReport` (`total_devices`, `filtered_count`, `health_distribution`, `avg_score`, `fleet_alerts`, `devices` strictly tagged `simulated: true`).
- **Feature 14 — Contextual Learning:**
  - `GET /learning?q=&category=all` -> `LearningCatalog` (18 topics dynamically bound to active telemetry via `live_context` & `relevant_now`).
  - `GET /learning/{topic_id}` -> `LearningTopic` (`404` if missing).
- **Feature 15 — Explainable Performance Insights:** `GET /insights?scenario=` -> `ExplainableInsightsReport` (`409` if no scan yet; `triggered_rules`, 6-category `EvidenceBucket`, `alternative_hypotheses`, `what_would_change_conclusion`, `recommendation_reasoning`).

## Environment Variables
- `REVIVE_SIMULATE=1` — Run in simulated 4 GB laptop mode.
- `REVIVE_PORT=8000` — Override HTTP port.
- `REVIVE_NO_BROWSER=1` — Suppress auto-opening browser on startup.
- `REVIVE_DATA_DIR=<path>` — Isolate SQLite (`revive.db`), `actions.json`, and `snapshots.json`.
- `REVIVE_STARTUP_PREFIX=ReviveDemo...` — Safe demo startup prefix override for isolated tests.
- `REVIVE_TWIN_INTERVAL_S=8.0` — Initial lightweight Digital Twin sampling interval (`5–60`s).
- `REVIVE_DISABLE_SAMPLER=1` — Disable background `TwinSampler` thread if desired.
