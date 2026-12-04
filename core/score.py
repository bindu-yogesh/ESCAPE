"""Health scoring thresholds, penalty math, and bottleneck classification."""

from __future__ import annotations

from schemas import Snapshot, Subscores

THRESHOLDS: dict[str, dict[str, float]] = {
    "memory": {"lo": 60.0, "hi": 95.0, "max": 35.0},
    "paging": {"lo": 0.0, "hi": 400.0, "max": 25.0, "faults_divisor": 20.0},
    "cpu": {"lo": 50.0, "hi": 95.0, "max": 20.0},
    "startup": {"lo": 5.0, "hi": 20.0, "max": 20.0},
    "healthy": {"min_score": 80.0},
    "io_bound": {"paging_ratio_min": 0.6, "cpu_avg_max": 50.0, "memory_ratio_max": 0.5},
}


def clamp(val: float, lo: float, hi: float) -> float:
    """Clamp numeric value into [lo, hi]."""
    return max(lo, min(hi, val))


def paging_activity(snap: Snapshot) -> float:
    """Return disk-backed paging I/O rate, distinguishing unavailable metrics from zero."""
    if snap.paging_source in ("pdh_disk_paging", "linux_vmstat") or snap.hard_faults_per_s is not None:
        return snap.swap.sin_per_s + snap.swap.sout_per_s
    if snap.paging_source == "unavailable":
        return 0.0
    if snap.swap.sin_per_s > 0 or snap.swap.sout_per_s > 0:
        return snap.swap.sin_per_s + snap.swap.sout_per_s
    return snap.faults_per_s / THRESHOLDS["paging"]["faults_divisor"]


def _penalty(x: float, cfg: dict[str, float]) -> int:
    ratio = clamp((x - cfg["lo"]) / (cfg["hi"] - cfg["lo"]), 0.0, 1.0)
    return int(round(cfg["max"] * ratio))


def compute_score(snap: Snapshot) -> tuple[int, Subscores, str]:
    """Compute 0-100 health score, per-component penalties, and bottleneck label."""
    mem_pen = _penalty(snap.ram.used_pct, THRESHOLDS["memory"])
    paging_pen = _penalty(paging_activity(snap), THRESHOLDS["paging"])
    cpu_pen = _penalty(snap.cpu.avg_pct, THRESHOLDS["cpu"])
    non_protected_startup = sum(1 for item in snap.startup if not item.protected)
    startup_pen = _penalty(float(non_protected_startup), THRESHOLDS["startup"])

    score = int(clamp(100 - (mem_pen + paging_pen + cpu_pen + startup_pen), 0, 100))
    subscores = Subscores(memory=mem_pen, paging=paging_pen, cpu=cpu_pen, startup=startup_pen)

    ratios = {
        "memory": mem_pen / THRESHOLDS["memory"]["max"],
        "paging": paging_pen / THRESHOLDS["paging"]["max"],
        "cpu": cpu_pen / THRESHOLDS["cpu"]["max"],
        "startup": startup_pen / THRESHOLDS["startup"]["max"],
    }

    io_cfg = THRESHOLDS["io_bound"]
    if score >= THRESHOLDS["healthy"]["min_score"]:
        bottleneck = "healthy"
    elif (
        ratios["paging"] > io_cfg["paging_ratio_min"]
        and snap.cpu.avg_pct < io_cfg["cpu_avg_max"]
        and ratios["memory"] < io_cfg["memory_ratio_max"]
    ):
        bottleneck = "io-bound"
    else:
        dominant = max(ratios, key=lambda key: ratios[key])
        if dominant in ("memory", "paging"):
            bottleneck = "memory-bound"
        elif dominant == "cpu":
            bottleneck = "cpu-bound"
        else:
            bottleneck = "startup-bloat"

    return score, subscores, bottleneck
