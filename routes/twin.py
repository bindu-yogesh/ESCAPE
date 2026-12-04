"""API routes for Feature 1 (Digital Twin) and Feature 2 (Root Cause Relationship Engine)."""

from __future__ import annotations

from fastapi import APIRouter, Query

from core import root_cause, runtime, storage, twin
from core.simulate import SIM_STATE
from schemas import Diagnosis, Incident, MetricSample, TwinProfile

router = APIRouter(tags=["twin-and-diagnosis"])


@router.get("/twin/profile", response_model=TwinProfile)
def get_twin_profile() -> TwinProfile:
    """Return personal Digital Twin baseline, drift summary, and recent samples."""
    if runtime.is_simulate_mode():
        return SIM_STATE.get_twin_profile()
    return twin.get_twin_profile(
        sampler_interval_s=runtime.TWIN_SAMPLER.interval_s,
        sampler_running=runtime.TWIN_SAMPLER.running,
    )


@router.post("/twin/sample", response_model=MetricSample)
def trigger_lightweight_sample() -> MetricSample:
    """Collect and store one lightweight system sample immediately."""
    if runtime.is_simulate_mode():
        return SIM_STATE.sample_twin()
    sample, _baseline, _drift = twin.ingest_lightweight_sample()
    return sample


@router.post("/twin/sampler")
def configure_sampler(interval_s: float = Query(..., ge=5.0, le=60.0)) -> dict[str, float | bool]:
    """Configure background lightweight sampling interval (5-60s)."""
    if runtime.is_simulate_mode():
        SIM_STATE.sim_sampler_interval_s = max(5.0, min(60.0, float(interval_s)))
        return {"interval_s": SIM_STATE.sim_sampler_interval_s, "running": SIM_STATE.sim_sampler_running}
    updated = runtime.TWIN_SAMPLER.set_interval(interval_s)
    return {"interval_s": updated, "running": runtime.TWIN_SAMPLER.running}


@router.get("/incidents", response_model=list[Incident])
def list_incidents(limit: int = Query(25, ge=1, le=100)) -> list[Incident]:
    """Return detected abnormal slowdown/drift incidents."""
    if runtime.is_simulate_mode():
        return SIM_STATE.sim_incidents[:limit]
    return storage.list_incidents(limit=limit)


@router.get("/diagnosis", response_model=Diagnosis)
def get_diagnosis(scenario: str | None = Query(None)) -> Diagnosis:
    """Build and return the evidence-based root-cause relationship graph for the latest scan."""
    snap, an = runtime.get_active_snapshot_and_analysis(scenario=scenario)
    baseline = SIM_STATE.sim_baseline if runtime.is_simulate_mode() else storage.load_baseline()
    return root_cause.build_diagnosis(snap, an, baseline=baseline)
