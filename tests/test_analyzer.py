"""Unit tests for core/analyzer.py."""

from __future__ import annotations

from core.analyzer import analyze
from core.simulate import SIM_STATE
from schemas import CpuInfo, ProcessInfo, RamInfo, Snapshot, StartupItem, SwapInfo


def test_protected_items_never_in_causes() -> None:
    """Protected processes and startup items never appear in ranked causes."""
    snap = Snapshot(
        ts=1,
        ram=RamInfo(total_mb=4096, used_pct=92.0, avail_mb=328),
        swap=SwapInfo(used_pct=70.0, sin_per_s=100.0, sout_per_s=200.0),
        faults_per_s=1000.0,
        cpu=CpuInfo(avg_pct=60.0, cores=4),
        processes=[
            ProcessInfo(pid=4, name="System", rss_mb=1500.0, cpu_pct=50.0, idle=False, protected=True),
            ProcessInfo(pid=100, name="MsMpEng.exe", rss_mb=900.0, cpu_pct=0.2, idle=True, protected=True),
            ProcessInfo(pid=200, name="chrome.exe", rss_mb=800.0, cpu_pct=10.0, idle=False, protected=False),
            ProcessInfo(pid=201, name="Teams.exe", rss_mb=400.0, cpu_pct=0.1, idle=True, protected=False),
        ],
        startup=[
            StartupItem(id="prot-1", name="Windows Defender", source="HKLM\\Run", protected=True),
            StartupItem(id="user-1", name="Spotify", source="HKCU\\Run", protected=False),
        ],
    )
    an = analyze(snap)
    cause_ids = {c.id for c in an.causes}
    assert "4" not in cause_ids
    assert "100" not in cause_ids
    assert "prot-1" not in cause_ids
    assert "200" in cause_ids
    assert "201" in cause_ids
    assert "user-1" in cause_ids

    by_id = {c.id: c for c in an.causes}
    assert by_id["200"].suggested_action == "lower_priority"
    assert by_id["201"].suggested_action == "suspend"
    assert by_id["user-1"].suggested_action == "disable_startup"


def test_analyze_writes_process_impact() -> None:
    """analyze() computes and populates process impact scores."""
    snap = SIM_STATE.scan("memory_bound")
    for p in snap.processes:
        p.impact = 0.0
    an = analyze(snap)
    assert an.score == 38
    assert any(p.impact > 0 for p in snap.processes)
