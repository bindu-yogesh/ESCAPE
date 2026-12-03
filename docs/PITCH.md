# Revive — 3-Minute Demo & Pitch Script

**Total time:** 3:00 (2:30 core + 0:30 Q&A / buffer)

---

## 1. Problem (0:00 – 0:10 | 10 s)
> "Millions of students and community labs still rely on 4 GB laptops that feel 'broken'—freezing on every click. Task Manager shows scary numbers without explaining *why* it's slow or what's safe to touch."

## 2. Live Demo (0:10 – 1:40 | 90 s)
*Setup beforehand:* Run `python lab/hog.py --mem-mb 1000 --cpu 1 --seconds 300 --name chrome_sim`, `python lab/hog.py --idle-mem-mb 500 --seconds 300 --name Teams_sim`, and `python run.py` (or `REVIVE_SIMULATE=1 python run.py` for offline fallback).

- **0:10 – 0:35 (Scan Tab):**
  - **Click:** `Scan my PC`.
  - **Point out:** The progress bar polls `/scan/status`, then the SVG health gauge animates to the score (e.g., `38/100` in simulated mode), the `memory-bound` verdict pill, and the plain-language explanation card (*"RAM is your desk and the disk is a filing cabinet"*).
  - **Click:** `Learn how the OS handles this` to show the 3-sentence OS concept lesson, and highlight the read-only Virtual Memory & Pagefile Advice card (*"Revive never modifies your pagefile"*).
- **0:35 – 1:05 (Fix Tab):**
  - **Click:** `Fix` tab.
  - **Point out:** Top 10 Processes table where `MsMpEng.exe`, `explorer.exe`, `svchost.exe`, and `System` carry the `Protected` lock badge with **no action button**.
  - **Click:** `Pause idle app` on `Teams_sim` (or `Teams.exe`).
  - **Point out:** The confirmation modal displays the live dry-run preview from `/actions/preview`.
  - **Click:** `Apply fix`. Watch the toast notification, the updated Action History & Undo panel, and the refreshed analysis score.
- **1:05 – 1:40 (Report Tab & Undo):**
  - **Click:** `Report` tab -> `Verify my fixes`.
  - **Point out:** The Before -> After hero score with `+25 pts` delta badge, the 4 grouped Chart.js bars (Free RAM, Paging, CPU, Startup), and the explicit `measured` vs `estimated` tags.
  - **Click:** `Undo` in **What We Changed** (or Action History) to prove every fix is 100% reversible, and mention `Ctrl+P` / `Copy summary`.

## 3. How It Works (1:40 – 2:10 | 30 s)
> "Under the hood, Revive has three layers: an OS-isolated collector (`os_windows.py` / `os_linux.py`) sampling RAM, page faults or `/proc/vmstat`, CPU, and startup entries; an explainable scoring engine (`score.py` / `analyzer.py`) with transparent thresholds; and a defense-in-depth safety engine (`whitelist.py`, `undo.py`, `actions.py`) that persists the `before` state atomically to `data/actions.json` *before* touching anything and automatically resumes suspended processes on server shutdown."

## 4. Impact (2:10 – 2:30 | 20 s)
> "Instead of throwing away 4 GB laptops or installing ad-heavy 'boosters', students get a transparent diagnostic tool that recovers headroom safely and teaches them how their operating system actually works."

## 5. Buffer (2:30 – 3:00 | 30 s)
- Ready for `Ctrl+P` print preview, `Shift+S` scenario switcher (in simulate mode), or `pytest -q` output.
- After the demo, run `python lab/reset.py` to stop all lab workloads and clean `data/`.
