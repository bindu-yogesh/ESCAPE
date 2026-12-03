# Revive — Judge Q&A (Grounded in Implementation)

1. **How does Revive avoid killing or breaking critical OS processes?**
   `core/whitelist.py` (`is_protected` and `can_touch`) blocks PID `0`, `4`, Revive's own PID and parent PID, the active foreground window (`GetForegroundWindow` via `os_windows.py`), binaries inside `C:\Windows`, root-owned processes on Linux, and explicit critical names (`System`, `MemCompression`, `csrss.exe`, `lsass.exe`, `svchost.exe`, `dwm.exe`, `explorer.exe`, `MsMpEng.exe`, `systemd`, `Xorg`, `gnome-shell`, `plasmashell`). That check runs inside `actions.apply()` on the server, never just in the frontend UI.

2. **What happens if the user tries to suspend an app they are actively using?**
   First, `whitelist.is_foreground(pid)` blocks the current foreground window on Windows. Second, inside `actions.apply()`, `suspend` re-measures the target process's CPU for 2 seconds (`cpu_check_s=2.0`) and refuses with status `failed` if CPU usage is `>= 1.0%`.

3. **What if the Revive server crashes or closes while a process is suspended?**
   `app.py` registers a FastAPI `lifespan` shutdown hook that calls `actions.resume_all()`, reading `data/actions.json` and resuming every process with `type == "suspend"` and `status == "applied"`. In addition, `lab/reset.py` also reads `data/actions.json` and resumes any suspended PIDs.

4. **How do you guarantee an action can always be undone?**
   In `core/actions.py`, `undo_log.save()` writes the `ActionRecord`—including the exact `before` state (original `proc.nice()`, full registry `(value, reg_type)` or `.desktop` file path)—atomically via `tempfile.mkstemp` + `os.replace` to `data/actions.json` *before* executing the OS modification. Double-apply, double-undo, and unknown IDs are rejected cleanly with `status="failed"`.

5. **Does Revive ever modify Windows pagefile or Linux swap settings?**
   No. Revive treats virtual memory configuration as strictly read-only: for `memory-bound` systems, the dashboard displays an informational card advising users to keep Windows on "System managed" pagefile and maintain free disk space, and states explicitly that Revive never changes pagefile settings.

6. **Why does Windows report `0.0` for `sin_per_s` and `sout_per_s`?**
   `psutil` does not expose per-second pagefile read/write counters on Windows. `core/os_windows.py` reports `0.0` honestly and falls back to summing per-process `num_page_faults` deltas (`faults_per_s`), while `core/score.py` divides `faults_per_s` by `THRESHOLDS["paging"]["faults_divisor"]` (`20.0`) only when both `sin_per_s` and `sout_per_s` are `0`.

7. **Are Windows page faults accurate for disk thrashing?**
   On Windows, `num_page_faults` includes both soft faults (resolved in RAM) and hard faults (resolved from disk), so active systems can show thousands of faults/s even without heavy disk thrashing. We document this explicitly as a limitation in `README.md` and `docs/NOTES.md`, and label Windows fault-based paging deltas as `estimated` in `core/verify.py`.

8. **What happens on Linux instead of Windows?**
   `core/os_linux.py` implements the exact same function interface as `core/os_windows.py`: it reads `pswpin`, `pswpout`, and `pgmajfault` from `/proc/vmstat`, discovers startup items from `~/.config/autostart/*.desktop`, disables them by renaming to `.desktop.revive-disabled`, and lowers priority using `nice(10)`.

9. **How is the 0–100 health score calculated? Is it a black box?**
   No—`core/score.py` stores all weights in a single `THRESHOLDS` dictionary: Memory (`60–95%`, max `-35`), Paging (`0–400/s`, max `-25`), CPU (`50–95%`, max `-20`), and non-protected Startup items (`5–20`, max `-20`). Each component loses `max * clamp((x - lo) / (hi - lo), 0, 1)`, and the dominant normalized penalty ratio (`penalty / max`) determines the bottleneck.

10. **What prevents a long scan from freezing the web UI?**
    `POST /scan` and `POST /verify` dispatch `collector.collect()` and `verify.run_verify_with_after()` via FastAPI's `run_in_threadpool`, keeping the async event loop free so `GET /scan/status` can report live progress (`0.0` to `1.0`) to the dashboard progress bar.

11. **Does the dashboard depend on any external CDN or npm build step?**
    No. `web/index.html`, `web/style.css`, and `web/app.js` are plain HTML/CSS/JS served directly by FastAPI, and Chart.js 4.4.7 UMD is vendored locally in `web/vendor/chart.min.js` with a hand-written SVG fallback if absent.

12. **How do you make demos repeatable if the demo laptop isn't naturally slow?**
    `lab/hog.py` allocates resident memory in 4 MB chunks touching every 4 KB page (capped at 70% RAM unless `--force` is passed) with optional CPU worker threads, and `lab/fake_startup.py` creates harmless `ReviveDemo*` entries in `HKCU\...\Run` (or `~/.config/autostart`). `lab/reset.py` cleans all of them in one command.

13. **What prevents Revive from modifying `HKLM` or arbitrary registry keys?**
   `core/os_windows.py` (`read_startup_entry`) only accepts `hkcu-run-*`, `hklm-run-*`, or `startup-folder-*` IDs after rejecting path separators and `..`, checks `is_startup_protected()` keywords (`security`, `defender`, `antivirus`, `audio`, `bluetooth`, `touchpad`, `driver`), and refuses `hklm-run-*` unless `IsUserAnAdmin()` is true.

14. **How do you separate measured numbers from estimates?**
   `core/verify.py` (`compare`) computes exact deltas for score, available RAM, CPU %, and startup count, while placing anything inferred—such as `~2s` boot-time savings per disabled startup item or Windows fault-rate paging estimates—in `VerifyReport.estimated`, which drives `measured` vs `estimated` badges in the Report tab.

15. **How did you test safety edge cases?**
   `tests/test_actions.py` includes red-team tests attempting to suspend PID `4`, system processes (`explorer.exe`/`MsMpEng.exe`/`svchost.exe`), the test runner's own PID, a startup item named `WindowsDefender`, path-traversal targets (`../../etc/passwd`, `..\Security`), double-apply, double-undo, and unknown IDs—verifying every single one fails cleanly without mutating state.
