"""API routes for Feature 1 (Digital Twin) and Feature 2 (Root Cause Relationship Engine)."""

from __future__ import annotations

from fastapi import APIRouter, Query

from core import runtime, storage, twin
from core.simulate import SIM_STATE
from schemas import Incident, MetricSample, TwinProfile

router = APIRouter(tags=["usual-performance"])


@router.get("/twin/profile", response_model=TwinProfile)
def get_twin_profile() -> TwinProfile:
    """Return Your PC's Usual Performance baseline, recent change status, and 5-second history."""
    if runtime.is_simulate_mode():
        return SIM_STATE.get_twin_profile()
    return twin.get_twin_profile(
        sampler_interval_s=twin.FIXED_SAMPLER_INTERVAL_S,
        sampler_running=runtime.TWIN_SAMPLER.running,
    )


@router.post("/twin/sample", response_model=MetricSample)
def trigger_lightweight_sample() -> MetricSample:
    """Collect and store one lightweight 5-second system sample immediately."""
    if runtime.is_simulate_mode():
        return SIM_STATE.sample_twin()
    sample, _baseline, _drift = twin.ingest_lightweight_sample()
    return sample


@router.get("/incidents", response_model=list[Incident])
def list_incidents(limit: int = Query(25, ge=1, le=100)) -> list[Incident]:
    """Return detected unusual slowdown events."""
    if runtime.is_simulate_mode():
        return SIM_STATE.sim_incidents[:limit]
    return storage.list_incidents(limit=limit)
