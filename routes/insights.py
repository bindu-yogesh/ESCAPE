"""API routes for Flagship Recovery Engine and Insights (Predict, Detective, Assistant, Learning, Insights)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.concurrency import run_in_threadpool

from core import (
    actions as actions_mod,
    assistant as assistant_mod,
    context as ctx_mod,
    insights as insights_mod,
    learning as learning_mod,
    predict as predict_mod,
    recovery as recovery_mod,
    root_cause,
    runtime,
    storage,
    twin as twin_mod,
    undo as undo_log,
    verify as verifier,
)
from core.simulate import SIM_STATE
from schemas import (
    ActionRequest,
    Analysis,
    AssistantRequest,
    AssistantResponse,
    Baseline,
    ContextSuggestionSet,
    Diagnosis,
    ExplainableInsightsReport,
    LearningCatalog,
    LearningTopic,
    MetricSample,
    RecoveryApproveRequest,
    RecoveryEngineReport,
    RecoveryRecord,
    Snapshot,
    TwinProfile,
)

router = APIRouter(tags=["recovery-and-insights"])


def _gather_context(scenario: str | None = None) -> dict[str, Any]:
    """Collect active telemetry across simulate or live mode without mixing data."""
    sim = runtime.is_simulate_mode()
    snap: Snapshot | None = None
    an: Analysis | None = None
    try:
        snap, an = runtime.get_active_snapshot_and_analysis(scenario=scenario)
    except HTTPException:
        pass

    if sim:
        tw: TwinProfile = SIM_STATE.get_twin_profile()
        samples: list[MetricSample] = list(SIM_STATE.sim_samples)
        baseline: Baseline | None = SIM_STATE.sim_baseline
        incidents = list(SIM_STATE.sim_incidents)
        actions = list(SIM_STATE.actions)
        diagnoses = list(SIM_STATE.sim_diagnoses)
        did = "sim-device"
        active_mode = SIM_STATE.sim_context_mode
    else:
        did = storage.get_device_id()
        tw = twin_mod.get_twin_profile(
            device_id=did,
            sampler_interval_s=runtime.TWIN_SAMPLER.interval_s,
            sampler_running=runtime.TWIN_SAMPLER.running,
        )
        samples = storage.list_samples(did, limit=60)
        baseline = tw.baseline
        incidents = storage.list_incidents(did, limit=25)
        sql_acts = storage.list_action_records(did, limit=50)
        actions = sql_acts if sql_acts else undo_log.list_all()
        diagnoses = storage.list_diagnoses(did, limit=15)
        active_mode = None

    diag: Diagnosis | None = None
    sugs: ContextSuggestionSet | None = None
    if snap is not None and an is not None:
        diag = root_cause.build_diagnosis(snap, an, baseline=baseline)
        ctx = ctx_mod.detect_context(snap, active_mode=active_mode)
        sugs = ctx_mod.evaluate_safe_fixes(snap, an, diagnosis=diag, baseline=baseline, context=ctx)

    return {
        "sim": sim,
        "device_id": did,
        "snap": snap,
        "analysis": an,
        "twin": tw,
        "samples": samples,
        "baseline": baseline,
        "incidents": incidents,
        "actions": actions,
        "diagnoses": diagnoses,
        "diagnosis": diag,
        "sugs": sugs,
        "active_mode": active_mode,
    }


@router.get("/recovery", response_model=RecoveryEngineReport)
def get_recovery_report(scenario: str | None = Query(None)) -> RecoveryEngineReport:
    """Flagship Feature: Baseline comparison, degradation investigation, What-If recommendations, and recovery history."""
    g = _gather_context(scenario=scenario)
    if g["sim"]:
        history = list(SIM_STATE.sim_recoveries)
    else:
        history = [RecoveryRecord(**r) for r in storage.list_recovery_records(g["device_id"], limit=25)]
    return recovery_mod.build_recovery_report(
        device_id=g["device_id"],
        samples=g["samples"],
        baseline=g["baseline"],
        incidents=g["incidents"],
        snap=g["snap"],
        analysis=g["analysis"],
        history=history,
        active_mode=g["active_mode"],
        simulated=g["sim"],
    )


@router.post("/recovery/approve", response_model=RecoveryRecord)
async def approve_recovery_action(req: RecoveryApproveRequest, scenario: str | None = Query(None)) -> RecoveryRecord:
    """Apply an explicitly approved safe recovery action, re-measure telemetry, and store the verified outcome."""
    action_req = ActionRequest(type=req.action_type, target=req.target)
    if runtime.is_simulate_mode():
        act_rec = SIM_STATE.apply_action(action_req, source="manual")
        v_rep = SIM_STATE.verify(scenario=scenario) if act_rec.status == "applied" else None
        record = recovery_mod.record_verified_recovery(
            action_type=req.action_type,
            target=req.target,
            action_status=act_rec.status,
            action_message=act_rec.message,
            incident_summary=req.incident_summary,
            cause_summary=req.cause_summary,
            recommendation_title=req.recommendation_title,
            verify_report=v_rep,
            simulated=True,
        )
        SIM_STATE.sim_recoveries.insert(0, record)
        SIM_STATE.sim_recoveries = SIM_STATE.sim_recoveries[:25]
        return record

    if not runtime.SCAN_RUN_LOCK.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Scan or verification already in progress")

    try:
        with runtime.STATE_LOCK:
            before_snap = (
                runtime.REAL_CURRENT.model_copy(deep=True)
                if runtime.REAL_CURRENT is not None
                else (runtime.REAL_BASELINE.model_copy(deep=True) if runtime.REAL_BASELINE is not None else None)
            )
        if before_snap is None:
            raise HTTPException(status_code=409, detail="No baseline scan yet; run Scan first before approving recovery.")

        act_rec = await run_in_threadpool(actions_mod.apply, action_req)
        v_rep = None
        if act_rec.status == "applied":
            v_rep, after_snap = await run_in_threadpool(verifier.run_verify_with_after, before_snap, 2.0, 4.0)
            await run_in_threadpool(twin_mod.ingest_snapshot, after_snap, v_rep.after, "verify")
            with runtime.STATE_LOCK:
                runtime.REAL_CURRENT = after_snap
                runtime.REAL_REPORT = v_rep

        record = recovery_mod.record_verified_recovery(
            action_type=req.action_type,
            target=req.target,
            action_status=act_rec.status,
            action_message=act_rec.message,
            incident_summary=req.incident_summary,
            cause_summary=req.cause_summary,
            recommendation_title=req.recommendation_title,
            verify_report=v_rep,
            simulated=False,
        )
        storage.save_recovery_record(record.model_dump())
        return record
    finally:
        runtime.SCAN_RUN_LOCK.release()


@router.post("/assistant/ask", response_model=AssistantResponse)
def ask_assistant(req: AssistantRequest, scenario: str | None = Query(None)) -> AssistantResponse:
    """Deterministic local System Health Q&A helper."""
    g = _gather_context(scenario=scenario)
    pred = predict_mod.build_forecast(g["samples"], device_id=g["device_id"], simulated=g["sim"])
    return assistant_mod.answer_question(
        req.question,
        snap=g["snap"],
        analysis=g["analysis"],
        twin=g["twin"],
        diagnosis=g["diagnosis"],
        suggestion_set=g["sugs"],
        predict=pred,
        incidents=g["incidents"],
        simulated=g["sim"],
    )


@router.get("/learning", response_model=LearningCatalog)
def get_learning_catalog(
    q: str = Query("", max_length=120),
    category: str = Query("all"),
) -> LearningCatalog:
    """Searchable Contextual Learning topics linked to active telemetry."""
    g = _gather_context()
    return learning_mod.build_learning_catalog(
        q=q,
        category=category,
        snap=g["snap"],
        analysis=g["analysis"],
        twin=g["twin"],
    )


@router.get("/learning/{topic_id}", response_model=LearningTopic)
def get_learning_topic_detail(topic_id: str) -> LearningTopic:
    """Return a single Contextual Learning topic or 404 if missing."""
    g = _gather_context()
    topic = learning_mod.get_learning_topic(
        topic_id,
        snap=g["snap"],
        analysis=g["analysis"],
        twin=g["twin"],
    )
    if topic is None:
        raise HTTPException(status_code=404, detail=f"Learning topic '{topic_id}' was not found.")
    return topic


@router.get("/insights/audit", response_model=ExplainableInsightsReport)
def get_explainable_insights(scenario: str | None = Query(None)) -> ExplainableInsightsReport:
    """Transparent rule & evidence explanation audit for the latest scan."""
    g = _gather_context(scenario=scenario)
    if g["snap"] is None or g["analysis"] is None:
        raise HTTPException(status_code=409, detail="No scan yet")
    return insights_mod.build_explainable_insights(
        g["snap"],
        g["analysis"],
        diagnosis=g["diagnosis"],
        suggestion_set=g["sugs"],
        baseline=g["baseline"],
        incidents=g["incidents"],
        simulated=g["sim"],
    )
