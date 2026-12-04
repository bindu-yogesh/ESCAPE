"""Cross-platform system telemetry collector."""

from __future__ import annotations

import platform
import time
from typing import Any, Callable

import psutil

from core.whitelist import is_protected
from schemas import CpuInfo, ProcessInfo, RamInfo, Snapshot, SwapInfo

if platform.system() == "Windows":
    from core import os_windows as _os_mod
else:
    from core import os_linux as _os_mod


def resolve_display_name(raw_name: str, cmdline: list[str] | None) -> str:
    """Use `--name` value for processes launched from lab/hog.py."""
    if cmdline:
        joined = " ".join(cmdline).lower()
        if "hog.py" in joined:
            for idx, arg in enumerate(cmdline):
                if arg == "--name" and idx + 1 < len(cmdline):
                    return cmdline[idx + 1]
                if arg.startswith("--name="):
                    return arg.split("=", 1)[1]
    return raw_name


def _call_paging(prev_state: Any, dt: float, mem_samples: dict[int, Any]) -> tuple[Any, float, float, float, float | None, str | None]:
    """Use extended get_paging_details unless get_paging_stats was monkeypatched in tests."""
    stats_mod = getattr(_os_mod.get_paging_stats, "__module__", "")
    if stats_mod == _os_mod.__name__ and hasattr(_os_mod, "get_paging_details"):
        return _os_mod.get_paging_details(prev_state, dt, mem_samples=mem_samples)
    try:
        st, sin_s, sout_s, flt_s = _os_mod.get_paging_stats(prev_state, dt, mem_samples=mem_samples)
    except TypeError:
        st, sin_s, sout_s, flt_s = _os_mod.get_paging_stats(prev_state, dt)
    return st, sin_s, sout_s, flt_s, None, None


def collect(
    duration_s: float = 10.0,
    interval_s: float = 1.0,
    progress_cb: Callable[[float], None] | None = None,
) -> Snapshot:
    """Sample RAM, swap/pagefile, hard/soft faults, disk I/O, CPU, processes, and startup items."""
    duration_s = max(0.5, float(duration_s))
    interval_s = max(0.2, min(float(interval_s), duration_s))

    proc_cache: dict[int, psutil.Process] = {}
    proc_cpu_samples: dict[int, list[float]] = {}
    proc_rss: dict[int, float] = {}
    proc_names: dict[int, tuple[str, str]] = {}
    proc_identity: dict[int, tuple[int | None, float | None]] = {}

    start_t = time.monotonic()
    deadline = start_t + duration_s

    psutil.cpu_percent(interval=None)
    try:
        prev_disk = psutil.disk_io_counters()
    except Exception:
        prev_disk = None

    prime_mem: dict[int, Any] = {}
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            pid = proc.pid
            if pid == 0:
                continue
            proc.cpu_percent(interval=None)
            prime_mem[pid] = proc.memory_info()
            proc_cache[pid] = proc
            raw_name = proc.info.get("name") or proc.name()
            display = raw_name
            if "python" in raw_name.lower():
                try:
                    display = resolve_display_name(raw_name, proc.cmdline())
                except (psutil.AccessDenied, psutil.NoSuchProcess):
                    pass
            proc_names[pid] = (display, raw_name)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, OSError):
            continue

    paging_state, _, _, _, _, _ = _call_paging(None, 0.0, prime_mem)
    prev_t = time.monotonic()

    ram_pct_samples: list[float] = []
    avail_mb_samples: list[int] = []
    swap_pct_samples: list[float] = []
    sin_samples: list[float] = []
    sout_samples: list[float] = []
    fault_samples: list[float] = []
    hard_fault_samples: list[float] = []
    paging_sources: list[str] = []
    cpu_samples: list[float] = []
    disk_read_samples: list[float] = []
    disk_write_samples: list[float] = []

    steps = max(1, int(round(duration_s / interval_s)))
    step_dt = duration_s / steps

    for step in range(steps):
        target_t = start_t + (step + 1) * step_dt
        sleep_for = target_t - time.monotonic()
        if sleep_for > 0.05:
            time.sleep(sleep_for)
        elif step == 0:
            time.sleep(min(0.25, interval_s))

        now_t = time.monotonic()
        dt = max(0.05, now_t - prev_t)
        prev_t = now_t

        vm = psutil.virtual_memory()
        try:
            sw_pct = float(psutil.swap_memory().percent)
        except (RuntimeError, OSError):
            sw_pct = 0.0
        ram_pct_samples.append(float(vm.percent))
        avail_mb_samples.append(int(vm.available // (1024 * 1024)))
        swap_pct_samples.append(sw_pct)
        cpu_samples.append(float(psutil.cpu_percent(interval=None)))

        try:
            cur_disk = psutil.disk_io_counters()
            if prev_disk is not None and cur_disk is not None:
                r_mb = max(0, cur_disk.read_bytes - prev_disk.read_bytes) / (1024 * 1024 * dt)
                w_mb = max(0, cur_disk.write_bytes - prev_disk.write_bytes) / (1024 * 1024 * dt)
                disk_read_samples.append(round(r_mb, 2))
                disk_write_samples.append(round(w_mb, 2))
            prev_disk = cur_disk
        except Exception:
            pass

        step_mem: dict[int, Any] = {}
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                pid = proc.pid
                if pid == 0:
                    continue
                cached = proc_cache.get(pid)
                if cached is None:
                    proc.cpu_percent(interval=None)
                    proc_cache[pid] = proc
                    cpu_val = 0.0
                else:
                    cpu_val = float(cached.cpu_percent(interval=None))
                mem = proc.memory_info()
                step_mem[pid] = mem
                rss_mb = mem.rss / (1024 * 1024)
                if pid not in proc_names:
                    raw_name = proc.info.get("name") or proc.name()
                    display = raw_name
                    if "python" in raw_name.lower():
                        try:
                            display = resolve_display_name(raw_name, proc.cmdline())
                        except (psutil.AccessDenied, psutil.NoSuchProcess):
                            pass
                    proc_names[pid] = (display, raw_name)
                proc_rss[pid] = rss_mb
                proc_cpu_samples.setdefault(pid, []).append(cpu_val)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, OSError):
                continue

        paging_state, sin_s, sout_s, faults_s, hard_s, p_src = _call_paging(paging_state, dt, step_mem)
        sin_samples.append(sin_s)
        sout_samples.append(sout_s)
        fault_samples.append(faults_s)
        if hard_s is not None:
            hard_fault_samples.append(hard_s)
        if p_src is not None:
            paging_sources.append(p_src)

        if progress_cb is not None:
            progress_cb(min(0.95, max((step + 1) / steps, (time.monotonic() - start_t) / duration_s)))

        if time.monotonic() >= deadline and len(ram_pct_samples) >= 2:
            break

    vm_final = psutil.virtual_memory()
    total_mb = int(vm_final.total // (1024 * 1024))
    cores = psutil.cpu_count(logical=True) or 1

    ranked_pids = sorted(proc_rss.keys(), key=lambda p: proc_rss[p], reverse=True)[:25]
    top_processes: list[ProcessInfo] = []
    for pid in ranked_pids:
        display, raw_name = proc_names[pid]
        rss_mb = proc_rss[pid]
        samples = proc_cpu_samples.get(pid, [0.0])
        avg_proc_cpu = (sum(samples) / len(samples)) / cores
        avg_proc_cpu = round(min(100.0, max(0.0, avg_proc_cpu)), 1)
        exe_path: str | None = None
        ppid: int | None = None
        ctime: float | None = None
        cached_proc = proc_cache.get(pid)
        if cached_proc is not None:
            try:
                exe_path = cached_proc.exe()
            except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess, OSError):
                exe_path = None
            try:
                ppid = cached_proc.ppid()
            except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess, OSError, AttributeError):
                ppid = None
            try:
                ctime = float(cached_proc.create_time())
            except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess, OSError, AttributeError):
                ctime = None
        proc_identity[pid] = (ppid, ctime)
        top_processes.append(
            ProcessInfo(
                pid=pid,
                name=display,
                rss_mb=round(rss_mb, 1),
                cpu_pct=avg_proc_cpu,
                idle=avg_proc_cpu < 1.0,
                protected=is_protected(raw_name, exe_path=exe_path, pid=pid),
                impact=0.0,
                ppid=ppid,
                create_time=ctime,
                group_key=display.lower(),
            )
        )

    startup_items = _os_mod.get_startup_items()
    commit_pct = _os_mod.get_commit_pct() if hasattr(_os_mod, "get_commit_pct") else None

    if progress_cb is not None:
        progress_cb(1.0)

    paging_source = paging_sources[-1] if paging_sources else None
    hard_faults = round(sum(hard_fault_samples) / len(hard_fault_samples), 1) if hard_fault_samples else None

    return Snapshot(
        ts=int(time.time()),
        ram=RamInfo(
            total_mb=total_mb,
            used_pct=round(sum(ram_pct_samples) / len(ram_pct_samples), 1),
            avail_mb=int(round(sum(avail_mb_samples) / len(avail_mb_samples))),
        ),
        swap=SwapInfo(
            used_pct=round(sum(swap_pct_samples) / len(swap_pct_samples), 1),
            sin_per_s=round(sum(sin_samples) / len(sin_samples), 1),
            sout_per_s=round(sum(sout_samples) / len(sout_samples), 1),
        ),
        faults_per_s=round(sum(fault_samples) / len(fault_samples), 1),
        cpu=CpuInfo(
            avg_pct=round(sum(cpu_samples) / len(cpu_samples), 1),
            cores=cores,
        ),
        processes=top_processes,
        startup=startup_items,
        hard_faults_per_s=hard_faults,
        commit_pct=commit_pct,
        paging_source=paging_source,
        disk_read_mb_s=round(sum(disk_read_samples) / len(disk_read_samples), 2) if disk_read_samples else None,
        disk_write_mb_s=round(sum(disk_write_samples) / len(disk_write_samples), 2) if disk_write_samples else None,
    )
