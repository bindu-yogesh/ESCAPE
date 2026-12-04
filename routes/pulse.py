"""API routes uniting Smart Pulse background companion, PC Care, and Simple Performance Insights."""

from __future__ import annotations

import os
import signal
import threading
import time
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from core import care as care_mod, pulse as pulse_mod, runtime, storage, twin as twin_mod, undo as undo_log
from core.simulate import SIM_STATE
from schemas import (
    Baseline,
    MetricSample,
    PCCareOverview,
    RecoveryRecord,
    SimpleInsightsReport,
    SmartPulseStatus,
    Snapshot,
)

router = APIRouter(tags=["smart-pulse-and-pc-care"])


class SnoozeRequest(BaseModel):
    minutes: int = 30


class MonitoringToggleRequest(BaseModel):
    paused: bool


class WidgetVisibilityRequest(BaseModel):
    visible: bool


class SkipSuggestionRequest(BaseModel):
    action_type: str
    target: str


def _collect_pulse_inputs(scenario: str | None = None) -> dict[str, Any]:
    sim = runtime.is_simulate_mode()
    snap: Snapshot | None = None
    an = None
    try:
        snap, an = runtime.get_active_snapshot_and_analysis(scenario=scenario)
    except HTTPException:
        pass

    if sim:
        samples: list[MetricSample] = list(SIM_STATE.sim_samples)
        baseline: Baseline | None = SIM_STATE.sim_baseline
        incidents = list(SIM_STATE.sim_incidents)
        actions = list(SIM_STATE.actions)
        policy = SIM_STATE.sim_policy
        active_mode = SIM_STATE.sim_context_mode
        latest_verify = SIM_STATE.last_report
        latest_rec = SIM_STATE.sim_recoveries[0] if SIM_STATE.sim_recoveries else None
        monitoring_running = not pulse_mod.PULSE_MONITOR.paused
    else:
        did = storage.get_device_id()
        samples = storage.list_samples(did, limit=60)
        baseline = storage.load_baseline(did) or twin_mod.recompute_baseline(did)
        incidents = storage.list_incidents(did, limit=25)
        actions = undo_log.list_all()
        policy = storage.load_self_heal_policy()
        active_mode = None
        latest_verify = runtime.REAL_REPORT
        recs = [RecoveryRecord(**r) for r in storage.list_recovery_records(did, limit=1)]
        latest_rec = recs[0] if recs else None
        monitoring_running = runtime.TWIN_SAMPLER.running and not runtime.TWIN_SAMPLER.paused

    return {
        "sim": sim,
        "snap": snap,
        "analysis": an,
        "samples": samples,
        "baseline": baseline,
        "incidents": incidents,
        "actions": actions,
        "policy": policy,
        "active_mode": active_mode,
        "latest_verify": latest_verify,
        "latest_recovery": latest_rec,
        "monitoring_running": monitoring_running,
    }


@router.get("/pulse/status", response_model=SmartPulseStatus)
def get_pulse_status(
    scenario: str | None = Query(None),
    from_tray: int = Query(0),
) -> SmartPulseStatus:
    """Return real-time Smart Pulse companion status, alerts, predictive warning, and widget/tray state."""
    if from_tray:
        pulse_mod.PULSE_MONITOR.mark_tray_heartbeat()
    ctx = _collect_pulse_inputs(scenario=scenario)
    return pulse_mod.PULSE_MONITOR.evaluate(
        samples=ctx["samples"],
        baseline=ctx["baseline"],
        snap=ctx["snap"],
        analysis=ctx["analysis"],
        monitoring_running=ctx["monitoring_running"],
        simulated=ctx["sim"],
    )


@router.post("/pulse/snooze")
def snooze_pulse_alert(req: SnoozeRequest) -> dict[str, Any]:
    """Snooze Smart Pulse alerts ('Remind me later') without falsely resolving the underlying issue."""
    until_ts = pulse_mod.PULSE_MONITOR.snooze(minutes=req.minutes)
    return {"snoozed": True, "snoozed_until_ts": until_ts}


@router.post("/pulse/dismiss")
def dismiss_pulse_alert() -> dict[str, Any]:
    """Dismiss the current notification popup cleanly."""
    pulse_mod.PULSE_MONITOR.dismiss_alert()
    return {"dismissed": True}


@router.post("/pulse/monitoring")
def set_pulse_monitoring(req: MonitoringToggleRequest) -> dict[str, Any]:
    """Pause or resume the real 5-second background monitor."""
    paused = pulse_mod.PULSE_MONITOR.set_paused(req.paused)
    if paused:
        runtime.TWIN_SAMPLER.pause()
    else:
        runtime.TWIN_SAMPLER.resume()
        if not runtime.is_simulate_mode() and os.environ.get("REVIVE_DISABLE_SAMPLER", "0") != "1":
            runtime.TWIN_SAMPLER.start()
    return {
        "paused": paused,
        "monitoring_active": not paused,
        "interval_s": twin_mod.FIXED_SAMPLER_INTERVAL_S,
    }


@router.post("/pulse/widget")
def set_pulse_widget_visibility(req: WidgetVisibilityRequest) -> dict[str, Any]:
    """Show or hide the native Windows floating Smart Pulse widget."""
    visible = pulse_mod.PULSE_MONITOR.set_widget_visible(req.visible)
    return {"widget_visible": visible}


@router.get("/care", response_model=PCCareOverview)
def get_pc_care(scenario: str | None = Query(None)) -> PCCareOverview:
    """Return complete 5-section PC Care overview (fixes, apps, live-verified changes, Automatic Care)."""
    ctx = _collect_pulse_inputs(scenario=scenario)
    return care_mod.build_pc_care_overview(
        snap=ctx["snap"],
        analysis=ctx["analysis"],
        baseline=ctx["baseline"],
        policy=ctx["policy"],
        actions=ctx["actions"],
        active_mode=ctx["active_mode"],
        latest_verify=ctx["latest_verify"],
        latest_recovery=ctx["latest_recovery"],
        simulated=ctx["sim"],
    )


@router.post("/care/skip")
def skip_care_suggestion(req: SkipSuggestionRequest) -> dict[str, Any]:
    """Temporarily hide one suggested fix from PC Care until user refreshes/clears skips."""
    pulse_mod.PULSE_MONITOR.skip_suggestion(req.action_type, req.target)
    return {"skipped": True, "action_type": req.action_type, "target": req.target}


@router.post("/care/reset-skips")
def reset_care_skips() -> dict[str, Any]:
    """Restore previously skipped suggestions so they appear in PC Care again."""
    pulse_mod.PULSE_MONITOR.clear_skip_all()
    return {"reset": True}


@router.get("/insights/simple", response_model=SimpleInsightsReport)
def get_simple_insights(scenario: str | None = Query(None)) -> SimpleInsightsReport:
    """Return plain-language Performance Insights and Your PC's Usual Performance state."""
    ctx = _collect_pulse_inputs(scenario=scenario)
    return care_mod.build_simple_insights(
        samples=ctx["samples"],
        baseline=ctx["baseline"],
        incidents=ctx["incidents"],
        snap=ctx["snap"],
        analysis=ctx["analysis"],
        simulated=ctx["sim"],
    )


@router.post("/system/shutdown")
def trigger_clean_shutdown() -> dict[str, Any]:
    """Request clean shutdown of background monitoring and local server (used by Tray 'Exit Revive')."""
    if os.environ.get("REVIVE_ALLOW_SHUTDOWN_SIGNAL", "1") == "1":
        def _stop_later() -> None:
            time.sleep(0.25)
            runtime.TWIN_SAMPLER.stop()
            try:
                os.kill(os.getpid(), signal.SIGTERM)
            except Exception:
                pass

        threading.Thread(target=_stop_later, daemon=True).start()
    return {"shutting_down": True}
