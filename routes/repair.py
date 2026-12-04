"""API routes for Features 3 (Advisor), 4 (What-If), 5 (Self-Heal), and 6 (Regression Rollback)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from core import context as ctx_mod, root_cause, runtime, self_heal, storage, verify as verifier, whatif
from core.simulate import SIM_STATE
from schemas import (
    AdvisorReport,
    SelfHealPolicy,
    SelfHealRunResult,
    SystemContext,
    WhatIfReport,
    WhatIfRequest,
)

router = APIRouter(tags=["advisor-and-repair"])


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


@router.get("/advisor", response_model=AdvisorReport)
def get_advisor(scenario: str | None = Query(None)) -> AdvisorReport:
    """Return context-aware ranked recommendations for the latest scan."""
    snap, an = runtime.get_active_snapshot_and_analysis(scenario=scenario)
    sim = runtime.is_simulate_mode()
    baseline = SIM_STATE.sim_baseline if sim else storage.load_baseline()
    diag = root_cause.build_diagnosis(snap, an, baseline=baseline)
    ctx = ctx_mod.detect_context(snap, active_mode=SIM_STATE.sim_context_mode if sim else None)
    return ctx_mod.advise(snap, an, diagnosis=diag, baseline=baseline, context=ctx)


@router.post("/whatif", response_model=WhatIfReport)
def simulate_whatif(req: WhatIfRequest, scenario: str | None = Query(None)) -> WhatIfReport:
    """Evaluate hypothetical interventions against the active Snapshot without modifying OS state."""
    snap, _an = runtime.get_active_snapshot_and_analysis(scenario=scenario)
    return whatif.simulate_whatif(snap, req.actions)


@router.get("/heal/policy", response_model=SelfHealPolicy)
def get_heal_policy() -> SelfHealPolicy:
    """Return current opt-in self-healing policy."""
    if runtime.is_simulate_mode():
        return SIM_STATE.sim_policy
    return self_heal.get_policy()


@router.post("/heal/policy", response_model=SelfHealPolicy)
def set_heal_policy(policy: SelfHealPolicy) -> SelfHealPolicy:
    """Update opt-in self-healing and auto-rollback policy."""
    if runtime.is_simulate_mode():
        SIM_STATE.sim_policy = policy
        return SIM_STATE.sim_policy
    return self_heal.update_policy(policy)


@router.post("/heal/run", response_model=SelfHealRunResult)
async def run_self_heal(scenario: str | None = Query(None)) -> SelfHealRunResult:
    """Execute one bounded self-healing cycle if explicitly enabled in policy."""
    snap, an = runtime.get_active_snapshot_and_analysis(scenario=scenario)
    sim = runtime.is_simulate_mode()
    baseline = SIM_STATE.sim_baseline if sim else storage.load_baseline()
    diag = root_cause.build_diagnosis(snap, an, baseline=baseline)
    ctx = ctx_mod.detect_context(snap, active_mode=SIM_STATE.sim_context_mode if sim else None)
    adv = ctx_mod.advise(snap, an, diagnosis=diag, baseline=baseline, context=ctx)
    if sim:
        return SIM_STATE.run_self_heal(adv)
    return await run_in_threadpool(self_heal.run_policy_cycle, snap, adv)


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
