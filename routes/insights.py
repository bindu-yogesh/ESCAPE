"""API routes for Open Innovation Features 10-15 (Predict, Detective, Assistant, Fleet, Learning, Insights)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from core import (
    assistant as assistant_mod,
    context as ctx_mod,
    detective as detective_mod,
    fleet as fleet_mod,
    insights as insights_mod,
    learning as learning_mod,
    predict as predict_mod,
    root_cause,
    runtime,
    storage,
    twin as twin_mod,
    undo as undo_log,
)
from core.simulate import SIM_STATE
from schemas import (
    AdvisorReport,
    Analysis,
    AssistantRequest,
    AssistantResponse,
    Baseline,
    DetectiveReport,
    Diagnosis,
    ExplainableInsightsReport,
    FleetReport,
    LearningCatalog,
    LearningTopic,
    MetricSample,
    PredictReport,
    Snapshot,
    TwinProfile,
)

router = APIRouter(tags=["open-innovation-insights"])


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
    advisor: AdvisorReport | None = None
    if snap is not None and an is not None:
        diag = root_cause.build_diagnosis(snap, an, baseline=baseline)
        ctx = ctx_mod.detect_context(snap, active_mode=active_mode)
        advisor = ctx_mod.advise(snap, an, diagnosis=diag, baseline=baseline, context=ctx)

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
        "advisor": advisor,
    }


@router.get("/predict", response_model=PredictReport)
def get_predictions() -> PredictReport:
    """Feature 10: Return statistical 5/15/30-min resource pressure forecasts."""
    g = _gather_context()
    return predict_mod.build_forecast(
        g["samples"],
        device_id=g["device_id"],
        simulated=g["sim"],
    )


@router.get("/incidents/detective", response_model=DetectiveReport)
def get_incident_detective() -> DetectiveReport:
    """Feature 11: Return chronological before/during/after incident reconstructions."""
    g = _gather_context()
    return detective_mod.reconstruct_incidents(
        g["incidents"],
        g["samples"],
        g["actions"],
        diagnoses=g["diagnoses"],
        device_id=g["device_id"],
        simulated=g["sim"],
    )


@router.post("/assistant/ask", response_model=AssistantResponse)
def ask_assistant(req: AssistantRequest, scenario: str | None = Query(None)) -> AssistantResponse:
    """Feature 12: Deterministic local System Health Assistant."""
    g = _gather_context(scenario=scenario)
    pred = predict_mod.build_forecast(g["samples"], device_id=g["device_id"], simulated=g["sim"])
    det = detective_mod.reconstruct_incidents(
        g["incidents"], g["samples"], g["actions"], diagnoses=g["diagnoses"], device_id=g["device_id"], simulated=g["sim"]
    )
    return assistant_mod.answer_question(
        req.question,
        snap=g["snap"],
        analysis=g["analysis"],
        twin=g["twin"],
        diagnosis=g["diagnosis"],
        advisor=g["advisor"],
        predict=pred,
        detective=det,
        simulated=g["sim"],
    )


@router.get("/fleet", response_model=FleetReport)
def get_fleet(
    bottleneck: str = Query("all"),
    status: str = Query("all"),
    sort_by: str = Query("score_asc"),
) -> FleetReport:
    """Feature 13: Simulated multi-device Fleet Intelligence overview."""
    g = _gather_context()
    return fleet_mod.build_fleet_report(
        bottleneck=bottleneck,
        status=status,
        sort_by=sort_by,
        active_snap=g["snap"],
        active_analysis=g["analysis"],
    )


@router.get("/learning", response_model=LearningCatalog)
def get_learning_catalog(
    q: str = Query("", max_length=120),
    category: str = Query("all"),
) -> LearningCatalog:
    """Feature 14: Searchable Contextual Learning topics linked to active telemetry."""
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


@router.get("/insights", response_model=ExplainableInsightsReport)
def get_explainable_insights(scenario: str | None = Query(None)) -> ExplainableInsightsReport:
    """Feature 15: Transparent rule & evidence explanation audit for the latest scan."""
    g = _gather_context(scenario=scenario)
    if g["snap"] is None or g["analysis"] is None:
        raise HTTPException(status_code=409, detail="No scan yet")
    det = detective_mod.reconstruct_incidents(
        g["incidents"], g["samples"], g["actions"], diagnoses=g["diagnoses"], device_id=g["device_id"], simulated=g["sim"]
    )
    return insights_mod.build_explainable_insights(
        g["snap"],
        g["analysis"],
        diagnosis=g["diagnosis"],
        advisor=g["advisor"],
        baseline=g["baseline"],
        detective=det,
        simulated=g["sim"],
    )
