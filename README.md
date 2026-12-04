**Demo link**
https://revive-udaya-demo.onrender.com


# Revive — Explainable Computer Health Intelligence & Safe Optimization

Revive is an Open Innovation **Computer Health Intelligence and Performance Optimization Platform** for constrained and everyday PCs. Using deterministic telemetry measurement, statistical baselines, rule-based diagnostics, and strictly safeguarded reversible optimization, Revive explains *why* a machine slows down, forecasts short-term pressure, reconstructs incidents, simulates interventions, and verifies measured before/after improvement — **without external services or AI dependencies**.

## Architecture
```text



+-----------------------------------------------------------------------------+
|  web/ (Oatstone Light & Dark Design System · Horizontal 4-Group Navigation) |
|  MONITOR:   Scan · Digital Twin · Predictive Doctor · Fleet Intelligence    |
|  DIAGNOSE:  Root Cause · Incident Detective · Insights · Health Assistant   |
|  OPTIMIZE:  Advisor & What-If · Fix & Self-Heal · Verification · Lab        |
|  HISTORY:   Contextual Learning (18 Topics) · Computer Health Passport      |
+--------------------------------------+--------------------------------------+
                                       | HTTP + JSON (127.0.0.1:8000)
                                       v
+-----------------------------------------------------------------------------+
|  app.py + routes/{twin,repair,platform,insights}.py (FastAPI + uvicorn)     |
|  REVIVE_SIMULATE=1 -> core/simulate.py (Isolated in-memory demo mode)       |
+--------------------------------------+--------------------------------------+
                                       |
      +--------------------------------+--------------------------------+
      v                                v                                v
core/{collector,os_*}.py      core/{score,twin,predict,       core/{actions,whitelist,
+ PDH paging / disk I/O       detective,root_cause,context,   undo,self_heal,verify,
+ Context / Lab runner        whatif,insights,assistant,      passport}.py
                              fleet,learning}.py
                                       |
                                       v
                        data/revive.db (SQLite) + data/actions.json
```

## Setup (5 Commands)

### Windows (PowerShell)
```powershell
git clone <repo-url> revive
cd revive
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Linux (bash)
```bash
git clone <repo-url> revive
cd revive
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```




## Running Revive
- **Live mode (measures your real PC):**
  ```bash
  python run.py
  ```
  Opens `http://127.0.0.1:8000` automatically.
- **Simulate mode (deterministic 4 GB laptop scenarios, zero OS edits):**
  ```powershell
  $env:REVIVE_SIMULATE="1"; python run.py
  ```
  (Linux: `REVIVE_SIMULATE=1 python run.py`). Press `Shift+S` in the UI to switch scenarios (`memory_bound`, `startup_bloat`, `cpu_bound`, `healthy`).
- **Calibration CLI (10-second live score breakdown):**
  ```bash
  python -m core.analyzer
  ```

## Demo Recipes (`lab/`)
Use the controlled workload scripts in `lab/` instead of real applications during demos and testing:
1. **Memory-bound:**
   ```bash
   python lab/hog.py --mem-mb 1500 --cpu 1 --seconds 300 --name chrome_sim
   python lab/hog.py --idle-mem-mb 600 --seconds 300 --name Teams_sim
   ```
2. **Startup-bloat:**
   ```bash
   python lab/fake_startup.py add --count 8
   ```
3. **CPU-bound:**
   ```bash
   python lab/hog.py --mem-mb 400 --cpu 2 --seconds 300 --name encoder_sim
   ```
4. **Reset everything cleanly:**
   ```bash
   python lab/reset.py
   ```

## How Safety Works
- **Strict Process Whitelist (`core/whitelist.py`):** Never touches PID `0`, `4`, Revive's own PID/parent, the active foreground window (`GetForegroundWindow` on Windows), root-owned processes on Linux, binaries under `C:\Windows`, or critical OS processes (`System`, `MemCompression`, `csrss.exe`, `lsass.exe`, `svchost.exe`, `dwm.exe`, `explorer.exe`, `MsMpEng.exe`, `systemd`, `Xorg`, `gnome-shell`, `plasmashell`).
- **Protected Startup Entries:** Startup items containing `security`, `defender`, `antivirus`, `audio`, `bluetooth`, `touchpad`, or `driver` are marked protected and cannot be disabled. `HKLM\Run` requires admin privileges and is never modified by tests.
- **2-Second Idle Gate for Suspend:** Before calling `Process.suspend()`, Revive re-measures the process's CPU over 2 seconds and refuses if CPU >= 1%.
- **Undo-Before-Write & Shutdown Cleanup:** `core/actions.py` persists the `before` snapshot atomically to `data/actions.json` *before* changing OS state, and `app.py` calls `actions.resume_all()` on server shutdown.
- **Read-Only Pagefile Guidance:** Revive never edits pagefile or swap configuration; it only offers read-only advice.

## Limitations
- **Simulated vs Live Scope:** Default safe demo runs use `REVIVE_SIMULATE=1` (`REVIVE_NO_BROWSER=1` optional) so zero real OS processes, registry entries, or user files are modified. Real-mode telemetry works natively on Windows 11 via PDH disk paging + `GetPerformanceInfo`; Linux (`core/os_linux.py`) paths remain tested via unit tests/mocks rather than a live Linux kernel.
- **Estimated Metrics:** Disabled startup boot-time savings (`~2s`/item), What-If projections, Fleet Intelligence comparison nodes, and Predictive Doctor 5/15/30-minute trend bounds are transparent deterministic estimates rather than physical guarantees.
- **Privilege Boundaries:** Standard user sessions cannot edit `HKLM\Run` entries or protected kernel/OS processes (`is_protected`).


## Implemented Documentation
- `docs/REVIVE_OPEN_INNOVATION_IMPLEMENTATION_REPORT.md` — Complete 15-feature architecture, safety verification, test outputs, and Oatstone UI report.
- `docs/REVIVE_P0_API_REFERENCE.md` — Full HTTP contract across all v1, P0, and Open Innovation endpoints.
- `docs/REVIVE_P0_TEST_RESULTS.md` — Automated pytest (`52 passed`) and live HTTP verification logs.

> Revive makes PC performance easier to understand, monitor, and improve, with transparency and user control at its core.
