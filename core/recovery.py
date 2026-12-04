"""Performance Recovery Engine — usual-performance comparison, investigation, safe fixes & verified recovery."""

from __future__ import annotations

import time
from typing import Any

from core import context as ctx_mod, root_cause, twin as twin_mod
from schemas import (
    Analysis,
    Baseline,
    Diagnosis,
    Incident,
    MetricSample,
    RecoveryEngineReport,
    RecoveryFinding,
    RecoveryRecommendation,
    RecoveryRecord,
    Snapshot,
    VerifyReport,
)


def _classify_degradation(
    samples: list[MetricSample],
    baseline: Baseline | None,
    incidents: list[Incident],
    drift: list[Any],
    analysis: Analysis | None,
) -> str:
    """Distinguish normal workloads from temporary spikes, sustained degradation, or repeated incidents."""
    abnormal_drift = [d for d in drift if getattr(d, "status", "") == "abnormal"]
    elevated_drift = [d for d in drift if getattr(d, "status", "") in ("abnormal", "elevated")]

    if len(incidents) >= 2:
        # Check if multiple distinct high-pressure events occurred over time
        if len(abnormal_drift) >= 1 or (analysis and analysis.score < 70):
            return "repeated_incidents"

    recent = samples[-4:] if len(samples) >= 4 else samples
    if recent and baseline and baseline.ready:
        sustained_ram = sum(1 for s in recent if s.ram_used_pct > max(baseline.ram_used_p95 + 1.0, 82.0))
        sustained_cpu = sum(1 for s in recent if s.cpu_pct > max(baseline.cpu_p95 + 2.0, 75.0))
        if sustained_ram >= 3 or sustained_cpu >= 3:
            return "sustained_degradation"

    if abnormal_drift or (analysis and analysis.score < 60):
        # Single high observation or unrepeated spike vs sustained pattern
        if len(recent) >= 3 and sum(1 for s in recent if s.ram_used_pct >= 84.0 or s.cpu_pct >= 82.0) >= 2:
            return "sustained_degradation"
        return "temporary_spike"

    if elevated_drift and analysis and analysis.score < 80:
        return "temporary_spike"

    return "normal"


def build_recovery_report(
    *,
    device_id: str,
    samples: list[MetricSample],
    baseline: Baseline | None,
    incidents: list[Incident],
    snap: Snapshot | None,
    analysis: Analysis | None,
    history: list[RecoveryRecord],
    active_mode: str | None = None,
    simulated: bool = False,
) -> RecoveryEngineReport:
    """Assemble explainable baseline comparison, investigation, What-If recommendations, and verified history."""
    ready = bool(baseline and baseline.ready)
    cnt = baseline.sample_count if baseline else len(samples)
    baseline_status = (
        f"Personal baseline established across {cnt} samples (typical RAM {baseline.ram_used_p50}%, CPU {baseline.cpu_p50}%)."
        if ready and baseline
        else f"Establishing personal baseline ({cnt}/{twin_mod.MIN_BASELINE_SAMPLES} samples). More history is needed before long-term comparisons solidify."
    )

    drift = twin_mod.compute_drift(samples[-1], baseline) if (samples and baseline) else []
    status = _classify_degradation(samples, baseline, incidents, drift, analysis)

    diag: Diagnosis | None = None
    recommendations: list[RecoveryRecommendation] = []
    findings: list[RecoveryFinding] = []

    if snap is not None and analysis is not None:
        diag = root_cause.build_diagnosis(snap, analysis, baseline=baseline)
        ctx = ctx_mod.detect_context(snap, active_mode=active_mode)
        sug_set = ctx_mod.evaluate_safe_fixes(snap, analysis, diagnosis=diag, baseline=baseline, context=ctx)

        if status != "normal" or analysis.score < 80:
            changed: list[str] = []
            if baseline and baseline.ready:
                if snap.ram.used_pct > baseline.ram_used_p95:
                    changed.append("Available memory is noticeably lower than your computer's usual pattern.")
                if snap.cpu.avg_pct > baseline.cpu_p95:
                    changed.append("Processor activity is running higher than usual.")
            if not changed:
                changed.append("Your computer is currently under elevated memory or processor load.")

            contribs = [f"{g.display_name}" for g in diag.causal_groups[:4] if not g.protected]
            measured_facts = [
                f"{g.display_name} is actively using computer memory and processor time." for g in diag.causal_groups[:3] if not g.protected
            ]
            correlations = [e.evidence for e in diag.edges if e.relation_type in ("correlated", "structural_link")][:3]
            uncertainties = []
            if not ready:
                uncertainties.append("Revive is still learning your computer's usual performance.")
            if snap.paging_source == "unavailable":
                uncertainties.append("Disk-backed memory swap readings are not available on this computer right now.")

            started = incidents[0].ts_start if incidents else snap.ts
            what_happ = (
                "Recent observations show a slowdown compared with how this computer usually runs."
                if status != "normal"
                else "Your computer is experiencing mild pressure right now."
            )
            findings.append(
                RecoveryFinding(
                    id=f"rec-find-{snap.ts}",
                    title=what_happ,
                    classification=status,  # type: ignore[arg-type]
                    started_ts=started,
                    what_happened=what_happ,
                    metrics_changed=changed,
                    contributing_apps=contribs,
                    measured_facts=measured_facts or ["Observed elevated resource demand across running applications."],
                    possible_correlations=correlations,
                    uncertainties=uncertainties or ["Background workload conditions can shift if you open or close apps."],
                    confidence=0.8 if ready else 0.55,
                )
            )
        elif incidents:
            latest = incidents[0]
            findings.append(
                RecoveryFinding(
                    id=f"rec-hist-{latest.ts_start}",
                    title="Recovered from an earlier slowdown",
                    classification="normal",
                    started_ts=latest.ts_start,
                    what_happened=latest.summary,
                    metrics_changed=["Your computer has returned to its usual performance range."],
                    contributing_apps=[latest.culprit] if latest.culprit else [],
                    measured_facts=list(latest.evidence),
                    possible_correlations=[],
                    uncertainties=[],
                    confidence=0.8,
                )
            )

        for rec in sug_set.recommendations:
            if rec.suggested_action not in ("suspend", "lower_priority", "disable_startup"):
                continue
            interruption = (
                "Background downloads, media playback, or syncing inside this app may pause while suspended."
                if rec.suggested_action == "suspend"
                else (
                    "This app will take fewer resources away from foreground windows while finishing work."
                    if rec.suggested_action == "lower_priority"
                    else "This app will no longer launch automatically on startup until you turn it back on."
                )
            )
            recommendations.append(
                RecoveryRecommendation(
                    rec_id=rec.id,
                    action_type=rec.suggested_action,  # type: ignore[arg-type]
                    target=rec.target,
                    title=rec.label,
                    explanation=f"{rec.reason} {rec.expected_benefit}",
                    safety_assessment=rec.reversibility,
                    risk=rec.risk,
                    reversible=True,
                    blocked_by_context=rec.blocked_by_context,
                    context_note=rec.context_note,
                    possible_interruption=interruption,
                )
            )

    # Identify recurring patterns & possible regressions from verified recovery history
    recurring: list[str] = []
    if history:
        reg_cnt = sum(1 for h in history if h.regressed or h.verification_outcome == "Worsened")
        unchanged_cnt = sum(1 for h in history if h.verification_outcome in ("Unchanged", "No Measurable Change"))
        by_target: dict[str, int] = {}
        for h in history:
            by_target[h.target] = by_target.get(h.target, 0) + 1
        repeated_targets = [t for t, c in by_target.items() if c >= 2]
        if repeated_targets:
            recurring.append(f"Repeated recovery actions needed for target(s): {', '.join(repeated_targets[:3])}.")
        if reg_cnt:
            recurring.append(f"{reg_cnt} earlier intervention(s) flagged a possible regression after verification.")
        if unchanged_cnt:
            recurring.append(f"{unchanged_cnt} intervention(s) produced no measurable improvement when re-measured.")

    status_labels = {
        "normal": "Operating within your personal historical baseline",
        "temporary_spike": "Brief resource spike detected (monitoring whether it persists)",
        "sustained_degradation": "Sustained slowdown relative to your personal baseline",
        "repeated_incidents": "Repeated slowdown incidents identified over recent history",
    }
    cond_summary = status_labels.get(status, "Monitoring baseline")

    return RecoveryEngineReport(
        generated_ts=int(time.time()),
        device_id=device_id,
        baseline_ready=ready,
        baseline_status=baseline_status,
        sample_count=cnt,
        degradation_status=status,  # type: ignore[arg-type]
        condition_summary=cond_summary,
        findings=findings,
        recommendations=recommendations,
        recurring_patterns=recurring,
        history=history[:20],
        simulated=simulated,
    )


def record_verified_recovery(
    *,
    action_type: str,
    target: str,
    action_status: str,
    action_message: str,
    incident_summary: str,
    cause_summary: str,
    recommendation_title: str,
    verify_report: VerifyReport | None,
    simulated: bool,
) -> RecoveryRecord:
    """Build a RecoveryRecord strictly from measured before/after Verification results (no fabricated savings)."""
    if verify_report is not None:
        outcome = verify_report.outcome
        if outcome == "Unchanged" or (verify_report.deltas.score == 0 and verify_report.deltas.avail_mb == 0):
            outcome = "No Measurable Change"
        observed = [
            f"Health score: {verify_report.before.score} -> {verify_report.after.score} ({verify_report.deltas.score:+d} pts)",
            f"Available memory change: {verify_report.deltas.avail_mb:+d} MB",
            f"Processor load change: {verify_report.deltas.cpu_pct:+.1f}%",
            f"Startup item count change: {verify_report.deltas.startup_count:+d}",
        ]
        if outcome == "No Measurable Change":
            observed.append("No measurable improvement occurred immediately after this change.")
        s_bef = verify_report.before.score
        s_aft = verify_report.after.score
        d_sc = verify_report.deltas.score
        reg = verify_report.regressed
        notes = list(verify_report.notes)
    else:
        outcome = "Action Failed" if action_status != "applied" else "Unverified"
        observed = [action_message]
        s_bef = None
        s_aft = None
        d_sc = None
        reg = False
        notes = ["Verification scan did not run because the action could not be applied."]

    return RecoveryRecord(
        id=f"recov-{int(time.time() * 1000)}",
        ts=int(time.time()),
        incident_detected=incident_summary,
        cause_investigated=cause_summary or f"Evaluated {action_type} on target {target}",
        recommendation_presented=recommendation_title or f"{action_type} on {target}",
        action_type=action_type,
        target=target,
        action_status=action_status,
        verification_outcome=outcome,
        regressed=reg,
        score_before=s_bef,
        score_after=s_aft,
        delta_score=d_sc,
        observed_changes=observed,
        notes=notes,
        simulated=simulated,
    )
