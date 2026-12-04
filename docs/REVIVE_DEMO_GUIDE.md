# Revive — 5-Minute Live Mentor Demo Guide

**Theme:** Explainable Computer Health Intelligence & Safe Performance Recovery (Open Innovation — Local, Deterministic, Zero AI/Cloud)

---

## 1. Quick Launch (Safe Simulated Mode Recommended for Live Stage Demo)

```powershell
cd "C:\Users\bindu m y\OneDrive\Desktop\Escape"
$env:REVIVE_SIMULATE = "1"
python run.py
```

Open **`http://127.0.0.1:8000`** in any Chromium/Edge browser.
*(Optional: Press **`Shift+S`** to toggle simulated scenarios between High Memory Pressure, Many Startup Apps, Heavy Processor Load, and Healthy System.)*

---

## 2. Structured 5-Minute Walkthrough

### Minute 0:00 – 1:00 | Measure First (`Scan` & `Digital Twin`)
1. On **Scan**, click **Scan my PC**.
   - Highlight the honest condition gauge (`38/100`, `memory-bound`), key resource measurements, and plain-language explanation card.
2. Switch to **Digital Twin**.
   - Show how Revive builds a personal P50/P95 baseline for *this specific computer* instead of generic one-size-fits-all thresholds, tracking real drift and incidents in SQLite.

### Minute 1:00 – 2:30 | Flagship Innovation (`Performance Recovery`)
3. Open **Performance Recovery** (under Monitor).
   - Point out **Condition Class** (`Repeated Slowdowns` / `Sustained Slowdown`), **Why Slowdowns Occurred** (separating measured evidence from correlations and uncertainties), and **User-Approved Recovery Actions** with explicit **Estimated** score ranges (`38 -> ~63`).
4. Click **Approve & Verify Fix** on an idle app (`Teams.exe`).
   - Show immediate before/after re-verification (`Score 38 -> 63 (+25 pts)`, status `Improved`) logged in **Verified Recovery History**.

### Minute 2:30 – 3:30 | Understandability (`Predictive Doctor` & `Health Assistant`)
5. Open **Predictive Doctor**.
   - Show the plain-language default view answering 4 clear questions (*What is happening? Why does it matter? What should I do next? What is the current reading & trend?*), then expand **Technical prediction details** to show `R²`, slope/minute, and `+5m/+15m/+30m` projections.
6. Open **Health Assistant** and click `"Why is my laptop slow?"` — demonstrate fast deterministic answers grounded directly in measured/simulated telemetry.

### Minute 3:30 – 4:30 | Safe Control & Manual Application Closure (`Fix & Self-Heal` & `Verification`)
7. Open **Fix & Self-Heal**.
   - Show the **Opt-In Self-Healing Kill Switch** (disabled by default) and the running process table:
     - System-critical processes display a **Protected** lock badge.
     - User apps offer both reversible controls (*Pause idle app* / *Lower priority*) and manual **Close Application** (graceful `WM_CLOSE`, never force-killed, rejected cleanly in simulation mode, marked irreversible in the confirmation modal).

### Minute 4:30 – 5:00 | Controlled Proof (`Experiment Lab` & `Passport`)
8. Briefly open **Experiment Lab** (bounded self-contained stress presets) and **Passport** (privacy-redacted portable JSON/HTML health history export with zero external links).

---

## 3. Running Live Real-Windows Check (Optional Post-Demo)

```powershell
$env:REVIVE_SIMULATE = "0"
python run.py
```

Live mode reads real Windows PDH/psutil metrics, supports manual graceful **Close Application** (`WM_CLOSE` with `6.0 s` exit wait and background-process distinction), and enforces all safety/whitelist/identity checks.
