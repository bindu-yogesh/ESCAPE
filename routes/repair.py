"""API routes for PC Care settings, Automatic Care, and verification rollback."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from core import context as ctx_mod, root_cause, runtime, self_heal, storage, verify as verifier
from core.simulate import SIM_STATE
from schemas import (
    SelfHealPolicy,
    SelfHealRunResult,
    SystemContext,
)

router = APIRouter(tags=["pc-care-and-repair"])


class ContextModeUpdate(BaseModel):
    """Explicit user override for active context mode."""

    mode: Literal["auto", "study", "meeting", "battery_saver"]


@router.get("/context", response_model=SystemContext)
def get_context(scenario: str | None = Query(None)) -> SystemContext:
    """Return live detected context (battery, foreground, active meeting, mode)."""
    try:
        snap, _ = runtime.get_active_snapshot_and_analysis(scenario=scenario)
    except HTTPException:
        snap = None
    active_mode = SIM_STATE.sim_context_mode if runtime.is_simulate_mode() else None
    return ctx_mod.detect_context(snap, active_mode=active_mode)


@router.post("/context/mode", response_model=SystemContext)
def set_context_mode(body: ContextModeUpdate) -> SystemContext:
    """Persist user-selected context mode."""
    if runtime.is_simulate_mode():
        SIM_STATE.sim_context_mode = body.mode
    else:
        storage.set_setting("active_mode", body.mode)
    try:
        snap, _ = runtime.get_active_snapshot_and_analysis()
    except HTTPException:
        snap = None
    return ctx_mod.detect_context(snap, active_mode=body.mode)


@router.get("/heal/policy", response_model=SelfHealPolicy)
def get_heal_policy() -> SelfHealPolicy:
    """Return current Automatic Care settings."""
    if runtime.is_simulate_mode():
        return SIM_STATE.sim_policy
    return self_heal.get_policy()


@router.post("/heal/policy", response_model=SelfHealPolicy)
def set_heal_policy(policy: SelfHealPolicy) -> SelfHealPolicy:
    """Update Automatic Care permissions."""
    if runtime.is_simulate_mode():
        SIM_STATE.sim_policy = policy
        return SIM_STATE.sim_policy
    return self_heal.update_policy(policy)


@router.post("/heal/run", response_model=SelfHealRunResult)
async def run_self_heal(scenario: str | None = Query(None)) -> SelfHealRunResult:
    """Check for automatic fixes under active safety permissions and limits."""
    snap, an = runtime.get_active_snapshot_and_analysis(scenario=scenario)
    sim = runtime.is_simulate_mode()
    baseline = SIM_STATE.sim_baseline if sim else storage.load_baseline()
    diag = root_cause.build_diagnosis(snap, an, baseline=baseline)
    ctx = ctx_mod.detect_context(snap, active_mode=SIM_STATE.sim_context_mode if sim else None)
    sugs = ctx_mod.evaluate_safe_fixes(snap, an, diagnosis=diag, baseline=baseline, context=ctx)
    if sim:
        return SIM_STATE.run_self_heal(sugs)
    return await run_in_threadpool(self_heal.run_policy_cycle, snap, sugs)


@router.post("/verify/rollback")
async def rollback_latest_verification() -> dict[str, object]:
    """Explicitly roll back applied actions from the latest verification report."""
    if runtime.is_simulate_mode():
        if SIM_STATE.last_report is None:
            raise HTTPException(status_code=409, detail="No report yet")
        undone = [SIM_STATE.undo_action(a.id).id for a in SIM_STATE.last_report.actions if a.status == "applied"]
        return {"rolled_back_ids": undone}

    with runtime.STATE_LOCK:
        rep = runtime.REAL_REPORT
    if rep is None:
        raise HTTPException(status_code=409, detail="No report yet")
    ids = [a.id for a in rep.actions if a.status == "applied"]
    rolled_back = await run_in_threadpool(verifier.rollback_actions, ids)
    with runtime.STATE_LOCK:
        if runtime.REAL_REPORT is not None:
            runtime.REAL_REPORT.rolled_back_ids = rolled_back
    return {"rolled_back_ids": rolled_back}
