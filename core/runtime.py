"""Shared runtime state container to avoid circular imports between app.py and routers."""

from __future__ import annotations

import os
import threading

from fastapi import HTTPException

from core import analyzer, twin
from core.simulate import SIM_STATE
from schemas import Analysis, ScanStatus, Snapshot, VerifyReport

STATE_LOCK = threading.Lock()
SCAN_RUN_LOCK = threading.Lock()
SCAN_STATUS = ScanStatus(state="idle", progress=0.0, started_ts=None)
REAL_BASELINE: Snapshot | None = None
REAL_CURRENT: Snapshot | None = None
REAL_REPORT: VerifyReport | None = None
TWIN_SAMPLER = twin.TwinSampler()


def is_simulate_mode() -> bool:
    """Return True when REVIVE_SIMULATE=1 is active."""
    return os.environ.get("REVIVE_SIMULATE", "0") == "1"


def get_active_snapshot_and_analysis(scenario: str | None = None) -> tuple[Snapshot, Analysis]:
    """Return latest Snapshot and Analysis (or raise 409 if no scan has run yet)."""
    if is_simulate_mode():
        try:
            snap = SIM_STATE.get_snapshot(scenario=scenario)
            an = SIM_STATE.get_analysis(scenario=scenario)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if snap is None or an is None:
            raise HTTPException(status_code=409, detail="No scan yet")
        return snap, an

    with STATE_LOCK:
        if REAL_CURRENT is None:
            raise HTTPException(status_code=409, detail="No scan yet")
        snap = REAL_CURRENT.model_copy(deep=True)
    return snap, analyzer.analyze(snap)
