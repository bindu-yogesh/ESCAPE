"""Tests for Feature 2 (Root Cause Relationship Engine)."""

from __future__ import annotations

from core.analyzer import analyze
from core.root_cause import build_diagnosis
from schemas import CpuInfo, ProcessInfo, RamInfo, Snapshot, StartupItem, SwapInfo


def test_root_cause_evidence_graph_and_incomplete_telemetry() -> None:
    """build_diagnosis groups multi-process apps, marks correlations distinctly, and surfaces incomplete metrics."""
    snap = Snapshot(
        ts=1000,
        ram=RamInfo(total_mb=4096, used_pct=90.0, avail_mb=410),
        swap=SwapInfo(used_pct=40.0, sin_per_s=0.0, sout_per_s=0.0),
        faults_per_s=500.0,
        hard_faults_per_s=None,
        paging_source="unavailable",
        disk_read_mb_s=None,
        cpu=CpuInfo(avg_pct=45.0, cores=4),
        processes=[
            ProcessInfo(pid=100, name="chrome.exe", rss_mb=500.0, cpu_pct=8.0, idle=False, protected=False, ppid=1),
            ProcessInfo(pid=101, name="chrome.exe", rss_mb=350.0, cpu_pct=4.0, idle=False, protected=False, ppid=100),
            ProcessInfo(pid=200, name="OneDrive.exe", rss_mb=250.0, cpu_pct=1.5, idle=False, protected=False, ppid=1),
            ProcessInfo(pid=4, name="System", rss_mb=120.0, cpu_pct=1.0, idle=True, protected=True, ppid=0),
        ],
        startup=[
            StartupItem(id="hkcu-run-OneDrive", name="OneDrive", source="HKCU\\Run", protected=False),
        ],
    )
    an = analyze(snap)
    diag = build_diagnosis(snap, an, baseline=None)

    assert len(diag.incomplete_telemetry) >= 2
    assert any(g.group_key == "chrome.exe" and g.process_count == 2 and g.total_rss_mb == 850.0 for g in diag.causal_groups)
    onedrive = next(g for g in diag.causal_groups if g.group_key == "onedrive.exe")
    assert onedrive.linked_startup_id == "hkcu-run-OneDrive"

    rel_types = {e.relation_type for e in diag.edges}
    assert "measured_causation" in rel_types
    assert "correlated" in rel_types
    assert "structural_link" in rel_types
