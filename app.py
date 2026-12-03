"""FastAPI application and static web server for Revive."""

from __future__ import annotations

import os
import platform
import time
from pathlib import Path
from typing import Any

import psutil
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from core.simulate import SIM_STATE
from schemas import (
    ActionRecord,
    ActionRequest,
    Analysis,
    HealthResponse,
    ScanStatus,
    Snapshot,
    VerifyReport,
)

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"

app = FastAPI(title="Revive", description="Explainable performance doctor for low-end PCs", version="0.1.0")


def is_simulate_mode() -> bool:
    """Return True when REVIVE_SIMULATE=1 is active."""
    return os.environ.get("REVIVE_SIMULATE", "0") == "1"


_SCAN_STATUS = ScanStatus(state="idle", progress=0.0, started_ts=None)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Report server health, simulation mode, OS, and total RAM."""
    vm = psutil.virtual_memory()
    return HealthResponse(
        ok=True,
        simulate=is_simulate_mode(),
        os=platform.system(),
        ram_total_mb=int(vm.total // (1024 * 1024)),
    )


@app.post("/scan", response_model=Snapshot)
def scan(
    duration: float = Query(10.0, ge=1.0, le=60.0),
    scenario: str = Query("memory_bound"),
) -> Snapshot:
    """Trigger a system scan (simulated when REVIVE_SIMULATE=1)."""
    global _SCAN_STATUS
    now = int(time.time())
    _SCAN_STATUS = ScanStatus(state="scanning", progress=0.25, started_ts=now)
    if is_simulate_mode():
        try:
            snap = SIM_STATE.scan(scenario=scenario)
        except ValueError as exc:
            _SCAN_STATUS = ScanStatus(state="idle", progress=0.0, started_ts=None)
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        _SCAN_STATUS = ScanStatus(state="done", progress=1.0, started_ts=now)
        return snap
    _SCAN_STATUS = ScanStatus(state="idle", progress=0.0, started_ts=None)
    raise HTTPException(status_code=501, detail="Real mode collector not yet implemented (M3/M6)")


@app.get("/scan/status", response_model=ScanStatus)
def scan_status() -> ScanStatus:
    """Return current scan progress."""
    return _SCAN_STATUS


@app.get("/snapshot", response_model=Snapshot)
def get_snapshot(scenario: str | None = Query(None)) -> Snapshot:
    """Return the latest snapshot, or 409 if no scan has run yet."""
    if is_simulate_mode():
        try:
            snap = SIM_STATE.get_snapshot(scenario=scenario)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if snap is None:
            raise HTTPException(status_code=409, detail="No scan yet")
        return snap
    raise HTTPException(status_code=409, detail="No scan yet")


@app.get("/analysis", response_model=Analysis)
def get_analysis(scenario: str | None = Query(None)) -> Analysis:
    """Return the latest bottleneck analysis, or 409 if no scan has run yet."""
    if is_simulate_mode():
        try:
            analysis = SIM_STATE.get_analysis(scenario=scenario)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if analysis is None:
            raise HTTPException(status_code=409, detail="No scan yet")
        return analysis
    raise HTTPException(status_code=409, detail="No scan yet")


@app.post("/actions/preview")
def preview_action(req: ActionRequest) -> dict[str, Any]:
    """Preview a remediation action without modifying system state."""
    if is_simulate_mode():
        return SIM_STATE.preview_action(req)
    raise HTTPException(status_code=501, detail="Real mode actions not yet implemented (M5/M6)")


@app.post("/actions/apply", response_model=ActionRecord)
def apply_action(req: ActionRequest) -> ActionRecord:
    """Apply a user-confirmed remediation action."""
    if is_simulate_mode():
        return SIM_STATE.apply_action(req)
    raise HTTPException(status_code=501, detail="Real mode actions not yet implemented (M5/M6)")


@app.post("/actions/undo/{action_id}", response_model=ActionRecord)
def undo_action(action_id: str) -> ActionRecord:
    """Undo a previously applied action by ID."""
    if is_simulate_mode():
        return SIM_STATE.undo_action(action_id)
    raise HTTPException(status_code=501, detail="Real mode actions not yet implemented (M5/M6)")


@app.get("/actions", response_model=list[ActionRecord])
def list_actions() -> list[ActionRecord]:
    """Return the full action history log."""
    if is_simulate_mode():
        return list(SIM_STATE.actions)
    return []


@app.post("/verify", response_model=VerifyReport)
def verify(scenario: str | None = Query(None)) -> VerifyReport:
    """Compare baseline snapshot against a fresh post-action snapshot."""
    if is_simulate_mode():
        return SIM_STATE.verify(scenario=scenario)
    raise HTTPException(status_code=501, detail="Real mode verify not yet implemented (M6)")


@app.get("/report", response_model=VerifyReport)
def get_report(scenario: str | None = Query(None)) -> VerifyReport:
    """Return the latest verification report."""
    if is_simulate_mode():
        if SIM_STATE.last_report is not None and scenario is None:
            return SIM_STATE.last_report
        if scenario is not None:
            return SIM_STATE.verify(scenario=scenario)
        raise HTTPException(status_code=409, detail="No report yet")
    raise HTTPException(status_code=409, detail="No report yet")


@app.get("/")
def index() -> FileResponse:
    """Serve the web dashboard entrypoint."""
    return FileResponse(WEB_DIR / "index.html")


if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")
