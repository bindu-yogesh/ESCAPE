"""API routes for Features 7 (Computer Health Passport) and 8 (Experiment Lab)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, JSONResponse, Response

from core import lab_runner, passport as passport_mod, runtime, storage
from core.simulate import SIM_STATE
from schemas import Experiment, ExperimentRequest, HealthPassport

router = APIRouter(tags=["passport-and-lab"])


@router.get("/passport", response_model=HealthPassport)
def get_passport(redact: bool = Query(True)) -> HealthPassport:
    """Return persistent Computer Health Passport JSON."""
    if runtime.is_simulate_mode():
        return SIM_STATE.build_passport(redact=redact)
    return passport_mod.build_passport(redact=redact)


@router.get("/passport/export")
def export_passport(
    format: Literal["json", "html"] = Query("json"),
    redact: bool = Query(True),
) -> Response:
    """Download privacy-conscious Computer Health Passport as HTML or JSON."""
    pp = SIM_STATE.build_passport(redact=redact) if runtime.is_simulate_mode() else passport_mod.build_passport(redact=redact)
    if format == "html":
        content = passport_mod.render_passport_html(pp)
        return HTMLResponse(
            content=content,
            headers={"Content-Disposition": f'attachment; filename="revive-passport-{pp.device_id}.html"'},
        )
    return JSONResponse(
        content=pp.model_dump(),
        headers={"Content-Disposition": f'attachment; filename="revive-passport-{pp.device_id}.json"'},
    )


@router.get("/lab/status", response_model=Experiment | None)
def lab_status() -> Experiment | None:
    """Return latest Experiment Lab state and before/during/after metrics."""
    if runtime.is_simulate_mode():
        return SIM_STATE.sim_experiment
    return lab_runner.get_status()


@router.get("/lab/history", response_model=list[Experiment])
def lab_history() -> list[Experiment]:
    """Return past Experiment Lab records."""
    if runtime.is_simulate_mode():
        return list(SIM_STATE.sim_exp_history)
    return storage.list_experiments(limit=20)


@router.post("/lab/start", response_model=Experiment)
async def lab_start(req: ExperimentRequest) -> Experiment:
    """Start a strictly bounded user-initiated workload experiment."""
    try:
        if runtime.is_simulate_mode():
            return SIM_STATE.start_experiment(req)
        return await run_in_threadpool(lab_runner.start_experiment, req)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Experiment failed: {exc}") from exc


@router.post("/lab/stop", response_model=Experiment | None)
async def lab_stop() -> Experiment | None:
    """Stop any running lab experiment and clean up child processes/entries."""
    if runtime.is_simulate_mode():
        return SIM_STATE.stop_experiment()
    return await run_in_threadpool(lab_runner.stop_experiment)
