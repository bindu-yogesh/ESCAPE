"""FastAPI application and static web server for Revive."""

from __future__ import annotations

import json
import os
import platform
import tempfile
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import psutil
from fastapi import FastAPI, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from core import actions, analyzer, collector, undo as undo_log, verify as verifier
from core.simulate import SIM_STATE
from schemas import (
    ActionRecord,
    ActionRequest,
    Analysis,
    HealthResponse,
    ScanStatus,
    Snapshot,
    StartupItem,
    VerifyReport,
)

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"
DATA_DIR = BASE_DIR / "data"
SNAPSHOTS_PATH = DATA_DIR / "snapshots.json"
MAX_SNAPSHOTS = 20

_STATE_LOCK = threading.Lock()
_SCAN_STATUS = ScanStatus(state="idle", progress=0.0, started_ts=None)
_REAL_BASELINE: Snapshot | None = None
_REAL_CURRENT: Snapshot | None = None
_REAL_REPORT: VerifyReport | None = None


def is_simulate_mode() -> bool:
    """Return True when REVIVE_SIMULATE=1 is active."""
    return os.environ.get("REVIVE_SIMULATE", "0") == "1"


def _persist_snapshot(snap: Snapshot) -> None:
    """Append snapshot to data/snapshots.json, keeping the last 20 atomically."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    history: list[dict[str, Any]] = []
    if SNAPSHOTS_PATH.exists():
        try:
            history = json.loads(SNAPSHOTS_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            history = []
    history.append(snap.model_dump())
    history = history[-MAX_SNAPSHOTS:]
    payload = json.dumps(history, indent=2)
    fd, tmp_name = tempfile.mkstemp(prefix="snapshots_", suffix=".tmp", dir=str(DATA_DIR))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, SNAPSHOTS_PATH)
    except Exception:
        Path(tmp_name).unlink(missing_ok=True)
        raise


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Resume any suspended processes cleanly on server shutdown."""
    yield
    if not is_simulate_mode():
        actions.resume_all()


app = FastAPI(
    title="Revive",
    description="Explainable performance doctor for low-end PCs",
    version="0.1.0",
    lifespan=lifespan,
)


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
async def scan(
    duration: float = Query(10.0, ge=0.5, le=60.0),
    scenario: str = Query("memory_bound"),
) -> Snapshot:
    """Run system telemetry collection in a thread pool and store as baseline."""
    global _SCAN_STATUS, _REAL_BASELINE, _REAL_CURRENT, _REAL_REPORT
    now = int(time.time())
    with _STATE_LOCK:
        _SCAN_STATUS = ScanStatus(state="scanning", progress=0.05, started_ts=now)

    if is_simulate_mode():
        try:
            snap = SIM_STATE.scan(scenario=scenario)
        except ValueError as exc:
            with _STATE_LOCK:
                _SCAN_STATUS = ScanStatus(state="idle", progress=0.0, started_ts=None)
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        with _STATE_LOCK:
            _SCAN_STATUS = ScanStatus(state="done", progress=1.0, started_ts=now)
        return snap

    def _on_progress(frac: float) -> None:
        global _SCAN_STATUS
        with _STATE_LOCK:
            _SCAN_STATUS = ScanStatus(state="scanning", progress=round(frac, 2), started_ts=now)

    try:
        snap = await run_in_threadpool(collector.collect, duration, 1.0, _on_progress)
        await run_in_threadpool(analyzer.analyze, snap)
        await run_in_threadpool(_persist_snapshot, snap)
        with _STATE_LOCK:
            _REAL_BASELINE = snap.model_copy(deep=True)
            _REAL_CURRENT = snap.model_copy(deep=True)
            _REAL_REPORT = None
            _SCAN_STATUS = ScanStatus(state="done", progress=1.0, started_ts=now)
        return snap
    except Exception as exc:
        with _STATE_LOCK:
            _SCAN_STATUS = ScanStatus(state="idle", progress=0.0, started_ts=None)
        raise HTTPException(status_code=500, detail=f"Scan failed: {exc}") from exc


@app.get("/scan/status", response_model=ScanStatus)
def scan_status() -> ScanStatus:
    """Return current background scan progress."""
    with _STATE_LOCK:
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

    with _STATE_LOCK:
        if _REAL_CURRENT is None:
            raise HTTPException(status_code=409, detail="No scan yet")
        return _REAL_CURRENT.model_copy(deep=True)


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

    with _STATE_LOCK:
        if _REAL_CURRENT is None:
            raise HTTPException(status_code=409, detail="No scan yet")
        snap = _REAL_CURRENT.model_copy(deep=True)
    return analyzer.analyze(snap)


@app.post("/actions/preview")
async def preview_action(req: ActionRequest) -> dict[str, Any]:
    """Preview a remediation action without modifying system state."""
    if is_simulate_mode():
        return SIM_STATE.preview_action(req)
    return await run_in_threadpool(actions.preview, req)


@app.post("/actions/apply", response_model=ActionRecord)
async def apply_action(req: ActionRequest) -> ActionRecord:
    """Apply a user-confirmed remediation action."""
    if is_simulate_mode():
        return SIM_STATE.apply_action(req)

    rec = await run_in_threadpool(actions.apply, req)
    if rec.status == "applied":
        with _STATE_LOCK:
            if _REAL_CURRENT is not None:
                if rec.type == "disable_startup":
                    _REAL_CURRENT.startup = [s for s in _REAL_CURRENT.startup if s.id != rec.target]
                elif rec.type == "suspend":
                    for proc in _REAL_CURRENT.processes:
                        if str(proc.pid) == rec.target:
                            proc.idle = True
    return rec


@app.post("/actions/undo/{action_id}", response_model=ActionRecord)
async def undo_action(action_id: str) -> ActionRecord:
    """Undo a previously applied action by ID."""
    if is_simulate_mode():
        return SIM_STATE.undo_action(action_id)

    rec = await run_in_threadpool(actions.undo, action_id)
    if rec.status == "undone" and rec.type == "disable_startup":
        with _STATE_LOCK:
            if _REAL_CURRENT is not None and not any(s.id == rec.target for s in _REAL_CURRENT.startup):
                name = str(rec.before.get("name", rec.target))
                source = str(rec.before.get("source", "HKCU\\Run"))
                _REAL_CURRENT.startup.append(
                    StartupItem(id=rec.target, name=name, source=source, protected=False)
                )
    return rec


@app.get("/actions", response_model=list[ActionRecord])
def list_actions() -> list[ActionRecord]:
    """Return the full action history log."""
    if is_simulate_mode():
        return list(SIM_STATE.actions)
    return undo_log.list_all()


@app.post("/verify", response_model=VerifyReport)
async def verify(
    scenario: str | None = Query(None),
    settle: float = Query(5.0, ge=0.0, le=30.0),
    duration: float = Query(8.0, ge=0.5, le=30.0),
) -> VerifyReport:
    """Compare baseline snapshot against a fresh post-action snapshot."""
    global _REAL_REPORT, _REAL_CURRENT
    if is_simulate_mode():
        return SIM_STATE.verify(scenario=scenario)

    with _STATE_LOCK:
        if _REAL_BASELINE is None:
            raise HTTPException(status_code=409, detail="No scan yet")
        baseline = _REAL_BASELINE.model_copy(deep=True)

    report, after_snap = await run_in_threadpool(verifier.run_verify_with_after, baseline, settle, duration)
    with _STATE_LOCK:
        _REAL_CURRENT = after_snap
        _REAL_REPORT = report
    return report


@app.get("/report", response_model=VerifyReport)
def get_report(scenario: str | None = Query(None)) -> VerifyReport:
    """Return the latest verification report."""
    if is_simulate_mode():
        if SIM_STATE.last_report is not None and scenario is None:
            return SIM_STATE.last_report
        if scenario is not None:
            return SIM_STATE.verify(scenario=scenario)
        raise HTTPException(status_code=409, detail="No report yet")

    with _STATE_LOCK:
        if _REAL_REPORT is None:
            raise HTTPException(status_code=409, detail="No report yet")
        return _REAL_REPORT


@app.get("/")
def index() -> FileResponse:
    """Serve the web dashboard entrypoint."""
    return FileResponse(WEB_DIR / "index.html")


if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")
