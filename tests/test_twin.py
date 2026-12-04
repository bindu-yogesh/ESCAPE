"""Tests for Feature 1 (Digital Twin SQLite persistence, baselines, drift, incidents)."""

from __future__ import annotations

import time

from core import storage, twin
from core.analyzer import analyze
from schemas import CpuInfo, ProcessInfo, RamInfo, Snapshot, SwapInfo


def _make_snap(ts: int, ram_pct: float, avail_mb: int, cpu_pct: float) -> Snapshot:
    return Snapshot(
        ts=ts,
        ram=RamInfo(total_mb=4096, used_pct=ram_pct, avail_mb=avail_mb),
        swap=SwapInfo(used_pct=15.0, sin_per_s=2.0, sout_per_s=1.0),
        faults_per_s=100.0,
        hard_faults_per_s=0.5,
        paging_source="pdh_disk_paging",
        cpu=CpuInfo(avg_pct=cpu_pct, cores=4),
        processes=[ProcessInfo(pid=111, name="chrome.exe", rss_mb=350.0, cpu_pct=5.0, idle=False, protected=False)],
        startup=[],
    )


def test_twin_baseline_persistence_and_anomaly(tmp_path, monkeypatch) -> None:
    """SQLite stores samples across reloads, computes p50/p95 once >=5 samples, and flags abnormal spikes."""
    monkeypatch.setenv("REVIVE_DATA_DIR", str(tmp_path))
    storage.init_db()

    base_ts = int(time.time()) - 100
    for i in range(5):
        snap = _make_snap(base_ts + i * 10, ram_pct=55.0 + i, avail_mb=1800 - i * 30, cpu_pct=20.0 + i)
        an = analyze(snap)
        baseline, drift, inc = twin.ingest_snapshot(snap, an, source="scan")
        assert baseline.sample_count == i + 1
        assert inc is None

    reloaded = storage.load_baseline()
    assert reloaded is not None
    assert reloaded.ready is True
    assert 56.0 <= reloaded.ram_used_p50 <= 58.0
    assert reloaded.ram_used_p95 >= reloaded.ram_used_p50

    spike = _make_snap(base_ts + 60, ram_pct=94.0, avail_mb=245, cpu_pct=88.0)
    spike_an = analyze(spike)
    _b2, drift2, inc2 = twin.ingest_snapshot(spike, spike_an, source="scan")
    assert any(d.status == "abnormal" for d in drift2)
    assert inc2 is not None
    assert len(storage.list_incidents()) >= 1


def test_twin_unavailable_paging_distinguished(tmp_path, monkeypatch) -> None:
    """Unavailable metrics produce status='unavailable' instead of pretending 0."""
    monkeypatch.setenv("REVIVE_DATA_DIR", str(tmp_path))
    snap = _make_snap(int(time.time()), 60.0, 1600, 20.0).model_copy(
        update={"swap": SwapInfo(used_pct=0.0, sin_per_s=0.0, sout_per_s=0.0), "hard_faults_per_s": None, "paging_source": "unavailable"}
    )
    _b, drift, _inc = twin.ingest_snapshot(snap, analyze(snap))
    paging_item = next(d for d in drift if d.metric == "paging_per_s")
    assert paging_item.status == "unavailable"
    assert paging_item.current_val is None
