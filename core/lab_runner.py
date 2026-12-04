"""Feature 8: Controlled Performance Experiment Lab Runner."""

from __future__ import annotations

import atexit
import os
import platform
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil

from core import storage, twin
from lab.fake_startup import add_entries, remove_entries
from schemas import Experiment, ExperimentRequest

ROOT_DIR = Path(__file__).resolve().parent.parent
HOG_SCRIPT = ROOT_DIR / "lab" / "hog.py"
EXP_PREFIX_WIN = "ReviveDemoExp_"
EXP_PREFIX_LINUX = "revivedemo_exp_"

_LAB_LOCK = threading.RLock()
_ACTIVE_PROCS: list[subprocess.Popen[bytes]] = []
_ACTIVE_EXP: Experiment | None = None
_EXP_PIDS: set[int] = set()


def _safe_mem_cap_mb(requested_mb: int) -> int:
    total_mb = int(psutil.virtual_memory().total // (1024 * 1024))
    avail_mb = int(psutil.virtual_memory().available // (1024 * 1024))
    # Never allocate more than min(1536 MB, 45% total RAM, 75% available RAM)
    hard_cap = max(64, min(1536, int(total_mb * 0.45), int(avail_mb * 0.75)))
    return max(0, min(requested_mb, hard_cap))


def get_experiment_pids() -> set[int]:
    """Return PIDs spawned by the active controlled experiment."""
    with _LAB_LOCK:
        return set(_EXP_PIDS)


def _discover_child_worker_pids(parent_pids: list[int]) -> list[int]:
    found = set(parent_pids)
    for p in psutil.process_iter(["pid", "ppid", "name", "cmdline"]):
        try:
            if p.info["ppid"] in parent_pids or (
                "python" in (p.info.get("name") or "").lower()
                and any(Path(a).name.lower() == "hog.py" for a in (p.info.get("cmdline") or []))
            ):
                found.add(p.info["pid"])
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return sorted(found)


def start_experiment(req: ExperimentRequest) -> Experiment:
    """Start a strictly bounded, user-initiated lab experiment and capture baseline."""
    global _ACTIVE_EXP
    with _LAB_LOCK:
        if _ACTIVE_EXP is not None and _ACTIVE_EXP.state == "running":
            raise RuntimeError("An experiment is already running. Stop it before starting another.")

        before = twin.sample_lightweight(source="experiment")
        duration = max(5, min(180, req.duration_s))
        cores = psutil.cpu_count(logical=True) or 1
        max_cpus = min(4, max(1, cores // 2))

        mem_mb = 0
        idle_mb = 0
        cpu_workers = 0
        startup_entries: list[str] = []
        label = f"exp_{req.preset}"

        if req.preset == "memory_pressure":
            mem_mb = _safe_mem_cap_mb(req.mem_mb if req.mem_mb is not None else 600)
            cpu_workers = min(max_cpus, req.cpu_workers if req.cpu_workers is not None else 1)
            label = "chrome_sim"
        elif req.preset == "idle_memory":
            idle_mb = _safe_mem_cap_mb(req.mem_mb if req.mem_mb is not None else 450)
            label = "Teams_sim"
        elif req.preset == "cpu_contention":
            mem_mb = _safe_mem_cap_mb(req.mem_mb if req.mem_mb is not None else 150)
            cpu_workers = min(max_cpus, req.cpu_workers if req.cpu_workers is not None else min(2, max_cpus))
            label = "encoder_sim"
        elif req.preset == "startup_bloat":
            pfx = EXP_PREFIX_WIN if platform.system() == "Windows" else EXP_PREFIX_LINUX
            cnt = max(1, min(8, req.startup_count or 4))
            startup_entries = add_entries(cnt, prefix=pfx)

        _ACTIVE_PROCS.clear()
        _EXP_PIDS.clear()
        if mem_mb > 0 or idle_mb > 0 or cpu_workers > 0:
            cmd = [
                sys.executable,
                str(HOG_SCRIPT),
                "--seconds",
                str(duration),
                "--name",
                label,
            ]
            if mem_mb > 0:
                cmd.extend(["--mem-mb", str(mem_mb)])
            if idle_mb > 0:
                cmd.extend(["--idle-mem-mb", str(idle_mb)])
            if cpu_workers > 0:
                cmd.extend(["--cpu", str(cpu_workers)])
            proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            _ACTIVE_PROCS.append(proc)
            time.sleep(1.5)
            all_pids = _discover_child_worker_pids([proc.pid])
            _EXP_PIDS.update(all_pids)

        during = twin.sample_lightweight(source="experiment")
        exp = Experiment(
            id=f"exp-{int(time.time())}",
            preset=req.preset,
            state="running" if (_ACTIVE_PROCS or startup_entries) else "completed",
            user_initiated=True,
            started_ts=before.ts,
            duration_s=duration,
            limits={"mem_mb": mem_mb, "idle_mem_mb": idle_mb, "cpu_workers": cpu_workers, "max_duration_s": 180},
            pids=sorted(_EXP_PIDS),
            startup_entries=startup_entries,
            before=before,
            during=during,
            message=f"User-initiated '{req.preset}' experiment active (bounded & isolated).",
        )
        _ACTIVE_EXP = exp
        storage.save_experiment(exp)
        return exp


def get_status() -> Experiment | None:
    """Return latest experiment status, refreshing `during` or completion state."""
    global _ACTIVE_EXP
    with _LAB_LOCK:
        if _ACTIVE_EXP is None:
            hist = storage.list_experiments(limit=1)
            return hist[0] if hist else None

        if _ACTIVE_EXP.state == "running":
            alive = any(p.poll() is None for p in _ACTIVE_PROCS)
            if _ACTIVE_PROCS and not alive:
                after = twin.sample_lightweight(source="experiment")
                _ACTIVE_EXP = _ACTIVE_EXP.model_copy(
                    update={
                        "state": "completed",
                        "ended_ts": int(time.time()),
                        "after": after,
                        "message": "Experiment finished duration and exited cleanly.",
                    }
                )
                _EXP_PIDS.clear()
                storage.save_experiment(_ACTIVE_EXP)
            else:
                _ACTIVE_EXP = _ACTIVE_EXP.model_copy(update={"during": twin.sample_lightweight(source="experiment")})
        return _ACTIVE_EXP


def stop_experiment() -> Experiment | None:
    """Terminate all active experiment child processes, clean demo startup entries, and capture `after`."""
    global _ACTIVE_EXP
    with _LAB_LOCK:
        for p in _ACTIVE_PROCS:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    p.kill()
        for pid in list(_EXP_PIDS):
            try:
                pr = psutil.Process(pid)
                if pr.pid != os.getpid() and "python" in pr.name().lower():
                    pr.terminate()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        _ACTIVE_PROCS.clear()
        _EXP_PIDS.clear()

        pfx = EXP_PREFIX_WIN if platform.system() == "Windows" else EXP_PREFIX_LINUX
        try:
            remove_entries(prefix=pfx)
        except Exception:
            pass

        if _ACTIVE_EXP is not None:
            after = twin.sample_lightweight(source="experiment")
            _ACTIVE_EXP = _ACTIVE_EXP.model_copy(
                update={
                    "state": "stopped" if _ACTIVE_EXP.state == "running" else _ACTIVE_EXP.state,
                    "ended_ts": int(time.time()),
                    "after": after,
                    "message": "Experiment stopped and cleaned up safely.",
                }
            )
            storage.save_experiment(_ACTIVE_EXP)
        return _ACTIVE_EXP


atexit.register(stop_experiment)
