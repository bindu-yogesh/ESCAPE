"""Unit tests for core/score.py."""

from __future__ import annotations

from core.score import THRESHOLDS, compute_score
from core.simulate import SIM_STATE
from schemas import CpuInfo, RamInfo, Snapshot, StartupItem, SwapInfo


def test_simulate_scenarios_score_and_classify() -> None:
    """All four simulated scenarios classify into their expected bottlenecks and score ranges."""
    mem_snap = SIM_STATE.scan("memory_bound")
    mem_score, _, mem_bn = compute_score(mem_snap)
    assert 25 <= mem_score <= 45
    assert mem_bn == "memory-bound"

    sb_snap = SIM_STATE.scan("startup_bloat")
    sb_score, _, sb_bn = compute_score(sb_snap)
    assert sb_score < THRESHOLDS["healthy"]["min_score"]
    assert sb_bn == "startup-bloat"

    cpu_snap = SIM_STATE.scan("cpu_bound")
    cpu_score, _, cpu_bn = compute_score(cpu_snap)
    assert cpu_score < THRESHOLDS["healthy"]["min_score"]
    assert cpu_bn == "cpu-bound"

    ok_snap = SIM_STATE.scan("healthy")
    ok_score, _, ok_bn = compute_score(ok_snap)
    assert ok_score >= 80
    assert ok_bn == "healthy"


def test_io_bound_classification() -> None:
    """High paging ratio with moderate RAM and low CPU classifies as io-bound."""
    snap = Snapshot(
        ts=1,
        ram=RamInfo(total_mb=4096, used_pct=65.0, avail_mb=1434),
        swap=SwapInfo(used_pct=40.0, sin_per_s=150.0, sout_per_s=220.0),
        faults_per_s=1200.0,
        cpu=CpuInfo(avg_pct=25.0, cores=4),
        processes=[],
        startup=[StartupItem(id="1", name="App", source="HKCU\\Run", protected=False)],
    )
    score, subs, bn = compute_score(snap)
    assert score < 80
    assert subs.paging > 15
    assert bn == "io-bound"


def test_windows_fault_divisor_used_when_swap_rates_zero() -> None:
    """When sin/sout are 0, faults_per_s / 20 drives the paging penalty."""
    snap = Snapshot(
        ts=1,
        ram=RamInfo(total_mb=4096, used_pct=50.0, avail_mb=2048),
        swap=SwapInfo(used_pct=10.0, sin_per_s=0.0, sout_per_s=0.0),
        faults_per_s=4000.0,  # 4000 / 20 = 200 -> 50% of max 25 = 12 or 13
        cpu=CpuInfo(avg_pct=20.0, cores=4),
        processes=[],
        startup=[],
    )
    _, subs, _ = compute_score(snap)
    assert subs.paging in (12, 13)


def test_windows_pdh_distinguishes_soft_faults_from_disk_paging() -> None:
    """PDH disk paging avoids penalizing soft faults while catching real thrashing."""
    normal = Snapshot(
        ts=1,
        ram=RamInfo(total_mb=16000, used_pct=70.0, avail_mb=4800),
        swap=SwapInfo(used_pct=2.0, sin_per_s=2.0, sout_per_s=0.0),
        faults_per_s=30000.0,
        hard_faults_per_s=1.0,
        paging_source="pdh_disk_paging",
        cpu=CpuInfo(avg_pct=15.0, cores=8),
        processes=[],
        startup=[],
    )
    _, norm_subs, _ = compute_score(normal)
    assert norm_subs.paging == 0

    thrashing = normal.model_copy(
        update={
            "swap": SwapInfo(used_pct=80.0, sin_per_s=220.0, sout_per_s=180.0),
            "hard_faults_per_s": 85.0,
        }
    )
    _, thrash_subs, _ = compute_score(thrashing)
    assert thrash_subs.paging == 25

    unavailable = normal.model_copy(
        update={
            "swap": SwapInfo(used_pct=0.0, sin_per_s=0.0, sout_per_s=0.0),
            "hard_faults_per_s": None,
            "paging_source": "unavailable",
        }
    )
    _, unavail_subs, _ = compute_score(unavailable)
    assert unavail_subs.paging == 0
