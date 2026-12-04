# Revive — P0 Test & Verification Results

## 1. Full Automated Test Suite (`pytest -v --tb=short`)
Executed after all Phase 0, P0, Open Innovation (Features 10–15), and Oatstone UI changes (`task-873`):
- **Result:** `52 passed, 1 warning in 75.95s` (`StarletteDeprecationWarning` on `TestClient`/`httpx`).
- **Tests covered:**
  - `tests/test_open_innovation.py` (6): Predictive Doctor (`<4` insufficient, rising pressure + TTT, steady 30m, missing telemetry), Incident Detective (empty history, chronological ordering, before/during/after deltas, disclaimer), System Health Assistant (supported intents, P95, unknown fallback, missing telemetry, bypass refusal), Fleet Intelligence (`simulated=True`, filters, sorts), Contextual Learning (18 topics, search, missing 404, live telemetry binding), Explainable Insights (6 evidence buckets, triggered rules, hypotheses, ranking), Oatstone CSS tokens & horizontal nav parity (`0` `#FFF`/`#000`, `0` AI branding), and live simulate-mode routes (`/predict`, `/incidents/detective`, `/assistant/ask`, `/fleet`, `/learning`, `/insights`).
  - `tests/test_dom_ids.py` (1): **verifies all `getElementById` calls in `web/app.js` match `web/index.html`, all 14 `data-tab` attributes match `panel-*` IDs, and all `data-jump` targets exist cleanly**.
  - Plus all 45 existing core/P0/Phase 0/real-mode tests (`test_actions.py`, `test_analyzer.py`, `test_collector.py`, `test_concurrency.py`, `test_context_advisor.py`, `test_e2e.py`, `test_explain.py`, `test_lab.py`, `test_lab_runner.py`, `test_os_layers.py`, `test_p0_api.py`, `test_passport.py`, `test_root_cause.py`, `test_score.py`, `test_self_heal.py`, `test_simulate.py`, `test_twin.py`, `test_undo.py`, `test_verify.py`, `test_whatif.py`, `test_whitelist.py`).

## 2. Live Windows 11 Telemetry Verification (Phase 0 Real-Mode Check)
Executed `python -c "from core.collector import collect; from core.analyzer import analyze; ..."` directly on Windows 11:
- `PAGING_SRC: pdh_disk_paging`
- `SIN: 85.6` (`Pages Input/sec`), `SOUT: 10.9` (`Pages Output/sec`), `HARD_FAULTS: 6.1` (`Page Reads/sec`), `SOFT+HARD: 84257.4`
- `COMMIT%: 71.7`, `DISK_R/W: 0.25 0.85 MB/s`
- `SCORE: 58 | BOTTLENECK: memory-bound | SUBSCORES: memory=25 paging=6 cpu=0 startup=11`
- `SAMPLE PROC: MemCompression ppid=4 ctime=1795706426.8667805`

## 3. Live Simulated Server Roundtrip & Browser Status (`http://127.0.0.1:8000`, `REVIVE_SIMULATE=1`)
- **Live Server HTTP Verification (`task-848`):** Verified all static assets (`/`, `/style.css`, `/app.js`, `/vendor/chart.min.js` -> `200`), Scan (`38`), Predict (`True`, `8` samples), Detective (`3` incidents), Assistant (`slow_why` + bypass `safety_refusal: True`), Fleet (`6` simulated devices), Learning (`18` topics), Insights (`4` rules), What-If (`38 -> 58`, `estimated: True`), Self-Heal (`enabled: False`, `0` executed), Preview -> Apply -> Verify (`Improved +25`) -> Undo (`undone`), Passport HTML (`200`), and Lab (`running -> completed`).
- **Browser MCP Status (Honest Limitation):** Automated browser subagent runs on the new 14-tab Oatstone UI could not complete (`flash` hit upstream `429 RESOURCE_EXHAUSTED` quota; `flash_lite` reported `chrome_devtools MCP server: Could not find DevToolsActivePort for chrome`). Prior 8-tab layout verification completed with `0` console/HTTP errors prior to Oatstone redesign; interactive Chrome rendering of the 14-tab Oatstone UI can be inspected directly at `http://127.0.0.1:8000` (currently running) or via `--remote-debugging-port=9222`.
