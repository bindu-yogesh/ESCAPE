"""Concurrency tests for overlapping scan and verify requests."""

from __future__ import annotations

import threading
import time

from fastapi.testclient import TestClient

import app as app_mod
from core.simulate import SIM_STATE
from schemas import CpuInfo, RamInfo, Snapshot, SwapInfo


def test_overlapping_scans_return_409(tmp_path, monkeypatch) -> None:
    """Second concurrent POST /scan gets 409 Conflict instead of corrupting state."""
    monkeypatch.setenv("REVIVE_SIMULATE", "0")
    monkeypatch.setenv("REVIVE_DATA_DIR", str(tmp_path))

    entered = threading.Event()
    release = threading.Event()

    def _slow_collect(duration_s=10.0, interval_s=1.0, progress_cb=None):
        entered.set()
        release.wait(timeout=5.0)
        return Snapshot(
            ts=int(time.time()),
            ram=RamInfo(total_mb=4096, used_pct=55.0, avail_mb=1840),
            swap=SwapInfo(used_pct=5.0, sin_per_s=0.0, sout_per_s=0.0),
            faults_per_s=50.0,
            hard_faults_per_s=0.0,
            paging_source="pdh_disk_paging",
            cpu=CpuInfo(avg_pct=15.0, cores=4),
            processes=[],
            startup=[],
        )

    monkeypatch.setattr(app_mod.collector, "collect", _slow_collect)
    client = TestClient(app_mod.app)
    results: list[int] = []

    def _run_first() -> None:
        r = client.post("/scan?duration=1")
        results.append(r.status_code)

    t1 = threading.Thread(target=_run_first)
    t1.start()
    assert entered.wait(timeout=3.0)

    r_conflict = client.post("/scan?duration=1")
    assert r_conflict.status_code == 409
    assert "already in progress" in r_conflict.json()["detail"].lower()

    r_verify_conflict = client.post("/verify?settle=0&duration=1")
    assert r_verify_conflict.status_code == 409

    release.set()
    t1.join(timeout=5.0)
    assert results == [200]

    # Lock is cleanly released after first scan finishes
    monkeypatch.setattr(app_mod.collector, "collect", lambda d, i, cb=None: SIM_STATE.scan("healthy"))
    r_after = client.post("/scan?duration=1")
    assert r_after.status_code == 200
