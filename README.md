# Revive — Explainable PC Performance Doctor

Revive is an explainable performance doctor for aging, memory-constrained PCs (such as 4 GB Windows laptops used by students and small organizations) that diagnoses *why* a machine feels sluggish in plain language tied to core OS concepts, applies user-confirmed and fully reversible fixes guarded by a strict safety whitelist, and re-measures the system to prove what changed.

## Problem & Solution
- **Problem:** Users on low-RAM machines see generic "100% disk" or "slow PC" symptoms and either abandon usable hardware or run risky "PC cleaner" utilities that kill critical services or alter system settings blindly.
- **Solution:** Revive samples live telemetry (memory pressure, page faults / swap I/O, CPU contention, top processes, startup entries), computes a transparent `0–100` health score, classifies the bottleneck (`memory-bound`, `cpu-bound`, `startup-bloat`, `io-bound`, or `healthy`), teaches the underlying OS mechanism (paging, CPU scheduling, startup load), previews every fix in plain language before applying it, records atomic undo state before changing anything, and verifies improvement with a before/after report.

## Architecture
```text
+-------------------------------------------------------------------+
|  web/ (index.html, style.css, app.js, vendor/chart.min.js)        |
|  Scan -> Fix (Preview Modal + Undo) -> Report (Chart.js + Print)  |
+---------------------------------+---------------------------------+
                                  | HTTP + JSON (127.0.0.1:8000)
                                  v
+-------------------------------------------------------------------+
|  app.py (FastAPI + uvicorn, threadpool collection, /health)       |
|  REVIVE_SIMULATE=1 -> core/simulate.py                            |
+---------------------------------+---------------------------------+
                                  |
      +---------------------------+---------------------------+
      v                           v                           v
core/collector.py         core/score.py               core/actions.py
+ os_windows.py           core/analyzer.py            core/whitelist.py
+ os_linux.py             core/explain.py             core/undo.py
      |                           |                           |
      +---------------------------+---------------------------+
                                  v
                          core/verify.py -> data/{snapshots,actions}.json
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
- **Windows page faults include soft faults:** `psutil.Process.memory_info().num_page_faults` counts both soft (in-memory page table) and hard (disk) faults; busy desktop workloads can therefore show high `faults_per_s` even when disk paging is modest.
- **Windows swap I/O rates unavailable:** `psutil` does not expose per-second `sin`/`sout` pagefile rates on Windows, so `sin_per_s` and `sout_per_s` report `0.0` and the paging penalty falls back to `faults_per_s / 20`.
- **Estimated boot savings:** Disabled startup items report an estimated `~2s` boot-time saving per item and are explicitly tagged `estimated` in the verification report.

## Future Work
- ETW / WMI hard-fault-only counter integration on Windows to separate soft faults from real disk page-ins.
- Historical trend view across `data/snapshots.json` scans.
- Optional scheduled background checkups for school computer labs.
