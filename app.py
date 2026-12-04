"""FastAPI application and static web server for Revive."""

from __future__ import annotations

import json
import os
import platform
import tempfile
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import psutil
from fastapi import FastAPI, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from core import (
    actions,
    analyzer,
    collector,
    context as ctx_mod,
    lab_runner,
    root_cause,
    runtime,
    storage,
    twin,
    undo as undo_log,
    verify as verifier,
)
from core.simulate import SIM_STATE
from routes import insights as insights_routes, platform as platform_routes, pulse as pulse_routes, repair as repair_routes, twin as twin_routes
from schemas import (
    ActionPreview,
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
MAX_SNAPSHOTS = 20


def get_data_dir() -> Path:
    """Return active data directory (honoring REVIVE_DATA_DIR for isolation)."""
    return storage.get_data_dir()


def is_simulate_mode() -> bool:
    """Return True when REVIVE_SIMULATE=1 is active."""
    return runtime.is_simulate_mode()


def _persist_snapshot(snap: Snapshot) -> None:
    """Append snapshot to data/snapshots.json, keeping the last 20 atomically."""
    data_dir = get_data_dir()
    snapshots_path = data_dir / "snapshots.json"
    data_dir.mkdir(parents=True, exist_ok=True)
    history: list[dict[str, Any]] = []
    if snapshots_path.exists():
        try:
            history = json.loads(snapshots_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            history = []
    history.append(snap.model_dump())
    history = history[-MAX_SNAPSHOTS:]
    payload = json.dumps(history, indent=2)
    fd, tmp_name = tempfile.mkstemp(prefix="snapshots_", suffix=".tmp", dir=str(data_dir))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, snapshots_path)
    except Exception:
        Path(tmp_name).unlink(missing_ok=True)
        raise


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite, optionally start lightweight Twin sampler, and clean up on shutdown."""
    storage.init_db()
    if not is_simulate_mode() and os.environ.get("REVIVE_DISABLE_SAMPLER", "0") != "1":
        runtime.TWIN_SAMPLER.start()
    yield
    runtime.TWIN_SAMPLER.stop()
    lab_runner.stop_experiment()
    if not is_simulate_mode():
        actions.resume_all()


app = FastAPI(
    title="Revive",
    description="Explainable computer health intelligence and safe self-healing",
    version="0.2.0",
    lifespan=lifespan,
)

app.include_router(twin_routes.router)
app.include_router(repair_routes.router)
app.include_router(platform_routes.router)
app.include_router(insights_routes.router)
app.include_router(pulse_routes.router)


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
    if not runtime.SCAN_RUN_LOCK.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Scan already in progress")

    now = int(time.time())
    try:
        with runtime.STATE_LOCK:
            runtime.SCAN_STATUS = ScanStatus(state="scanning", progress=0.05, started_ts=now)

        if is_simulate_mode():
            try:
                snap = SIM_STATE.scan(scenario=scenario)
            except ValueError as exc:
                with runtime.STATE_LOCK:
                    runtime.SCAN_STATUS = ScanStatus(state="idle", progress=0.0, started_ts=None)
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            with runtime.STATE_LOCK:
                runtime.SCAN_STATUS = ScanStatus(state="done", progress=1.0, started_ts=now)
            return snap

        def _on_progress(frac: float) -> None:
            with runtime.STATE_LOCK:
                runtime.SCAN_STATUS = ScanStatus(state="scanning", progress=round(frac, 2), started_ts=now)

        try:
            snap = await run_in_threadpool(collector.collect, duration, 1.0, _on_progress)
            snap.context = ctx_mod.detect_context(snap)
            an = await run_in_threadpool(analyzer.analyze, snap)
            await run_in_threadpool(_persist_snapshot, snap)
            baseline, _drift, _inc = await run_in_threadpool(twin.ingest_snapshot, snap, an, "scan")
            diag = root_cause.build_diagnosis(snap, an, baseline=baseline)
            await run_in_threadpool(storage.save_diagnosis, diag)

            with runtime.STATE_LOCK:
                runtime.REAL_BASELINE = snap.model_copy(deep=True)
                runtime.REAL_CURRENT = snap.model_copy(deep=True)
                runtime.REAL_REPORT = None
                runtime.SCAN_STATUS = ScanStatus(state="done", progress=1.0, started_ts=now)
            return snap
        except Exception as exc:
            with runtime.STATE_LOCK:
                runtime.SCAN_STATUS = ScanStatus(state="idle", progress=0.0, started_ts=None)
            raise HTTPException(status_code=500, detail=f"Scan failed: {exc}") from exc
    finally:
        runtime.SCAN_RUN_LOCK.release()


@app.get("/scan/status", response_model=ScanStatus)
def scan_status() -> ScanStatus:
    """Return current background scan progress."""
    with runtime.STATE_LOCK:
        return runtime.SCAN_STATUS


@app.get("/snapshot", response_model=Snapshot)
def get_snapshot(scenario: str | None = Query(None)) -> Snapshot:
    """Return the latest snapshot, or 409 if no scan has run yet."""
    snap, _an = runtime.get_active_snapshot_and_analysis(scenario=scenario)
    return snap


@app.get("/analysis", response_model=Analysis)
def get_analysis(scenario: str | None = Query(None)) -> Analysis:
    """Return the latest bottleneck analysis, or 409 if no scan has run yet."""
    _snap, an = runtime.get_active_snapshot_and_analysis(scenario=scenario)
    return an


@app.post("/actions/preview", response_model=ActionPreview)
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
    if rec.type == "close_application":
        # Refresh live process snapshot from the OS so exited processes vanish and running ones stay visible
        try:
            fresh = await run_in_threadpool(collector.collect, 1.0, 1.0)
            fresh.context = ctx_mod.detect_context(fresh)
            with runtime.STATE_LOCK:
                if runtime.REAL_CURRENT is not None:
                    runtime.REAL_CURRENT = fresh
        except Exception:
            pass
        return rec

    if rec.status == "applied":
        with runtime.STATE_LOCK:
            if runtime.REAL_CURRENT is not None:
                if rec.type == "disable_startup":
                    runtime.REAL_CURRENT.startup = [s for s in runtime.REAL_CURRENT.startup if s.id != rec.target]
                elif rec.type == "suspend":
                    for proc in runtime.REAL_CURRENT.processes:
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
        with runtime.STATE_LOCK:
            if runtime.REAL_CURRENT is not None and not any(s.id == rec.target for s in runtime.REAL_CURRENT.startup):
                name = str(rec.before.get("name", rec.target))
                source = str(rec.before.get("source", "HKCU\\Run"))
                runtime.REAL_CURRENT.startup.append(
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
    if is_simulate_mode():
        return SIM_STATE.verify(scenario=scenario)

    if not runtime.SCAN_RUN_LOCK.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Scan or verification already in progress")

    try:
        with runtime.STATE_LOCK:
            if runtime.REAL_BASELINE is None:
                raise HTTPException(status_code=409, detail="No scan yet")
            baseline = runtime.REAL_BASELINE.model_copy(deep=True)

        report, after_snap = await run_in_threadpool(verifier.run_verify_with_after, baseline, settle, duration)
        after_an = report.after
        await run_in_threadpool(twin.ingest_snapshot, after_snap, after_an, "verify")
        with runtime.STATE_LOCK:
            runtime.REAL_CURRENT = after_snap
            runtime.REAL_REPORT = report
        return report
    finally:
        runtime.SCAN_RUN_LOCK.release()


@app.get("/report", response_model=VerifyReport)
def get_report(scenario: str | None = Query(None)) -> VerifyReport:
    """Return the latest verification report."""
    if is_simulate_mode():
        if SIM_STATE.last_report is not None and scenario is None:
            return SIM_STATE.last_report
        if scenario is not None:
            return SIM_STATE.verify(scenario=scenario)
        raise HTTPException(status_code=409, detail="No report yet")

    with runtime.STATE_LOCK:
        if runtime.REAL_REPORT is None:
            raise HTTPException(status_code=409, detail="No report yet")
        return runtime.REAL_REPORT


@app.get("/")
def index() -> FileResponse:
    """Serve the web dashboard entrypoint."""
    return FileResponse(WEB_DIR / "index.html")


if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")
