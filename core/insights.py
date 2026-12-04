"""Feature 15: Explainable Performance Insights — transparent rule & evidence audit."""

from __future__ import annotations

from core.score import THRESHOLDS, paging_activity
from schemas import (
    AdvisorReport,
    Analysis,
    Baseline,
    DetectiveReport,
    Diagnosis,
    EvidenceBucket,
    ExplainableInsightsReport,
    RecommendationReasoning,
    Snapshot,
)


def build_explainable_insights(
    snap: Snapshot,
    analysis: Analysis,
    *,
    diagnosis: Diagnosis | None = None,
    advisor: AdvisorReport | None = None,
    baseline: Baseline | None = None,
    detective: DetectiveReport | None = None,
    simulated: bool = False,
) -> ExplainableInsightsReport:
    """Build deterministic evidence audit explaining why Revive produced a diagnosis and ranking."""
    pval = paging_activity(snap)
    non_prot_startup = sum(1 for s in snap.startup if not s.protected)

    measured: list[str] = [
        f"RAM utilisation: {snap.ram.used_pct:.1f}% ({snap.ram.avail_mb} MB available / {snap.ram.total_mb} MB).",
        f"CPU utilisation: {snap.cpu.avg_pct:.1f}% across {snap.cpu.cores} cores.",
        f"Startup entries discovered: {len(snap.startup)} total ({non_prot_startup} non-protected).",
    ]
    if snap.paging_source != "unavailable":
        measured.append(f"Paging activity: {pval:.1f}/s (source: {snap.paging_source or 'measured'}).")

    historical: list[str] = []
    unavailable: list[str] = []
    if baseline is not None and baseline.ready:
        historical.append(
            f"Digital Twin calibrated ({baseline.sample_count} samples): RAM P50={baseline.ram_used_p50}%, P95={baseline.ram_used_p95}%; CPU P50={baseline.cpu_p50}%, P95={baseline.cpu_p95}%."
        )
    else:
        cnt = baseline.sample_count if baseline else 0
        unavailable.append(f"Personal baseline still learning ({cnt}/5 samples); historical deviation cannot yet be confirmed.")

    if snap.paging_source == "unavailable":
        unavailable.append("Disk-backed paging counters unavailable on host during this scan.")
    if snap.disk_read_mb_s is None and snap.disk_write_mb_s is None:
        unavailable.append("System disk read/write MB/s throughput counters unavailable.")
    else:
        measured.append(f"Disk I/O: read {(snap.disk_read_mb_s or 0.0):.2f} MB/s, write {(snap.disk_write_mb_s or 0.0):.2f} MB/s.")

    structural: list[str] = []
    correlated: list[str] = []
    if diagnosis is not None:
        for edge in diagnosis.edges:
            if edge.relation_type == "structural_link":
                structural.append(edge.evidence)
            elif edge.relation_type == "correlated":
                correlated.append(edge.evidence)
        for msg in diagnosis.incomplete_telemetry:
            if msg not in unavailable:
                unavailable.append(msg)

    estimated: list[str] = []
    if non_prot_startup > 0:
        estimated.append("Startup removal benefit is estimated at ~2s faster sign-in per item (not directly benchmarked at reboot).")
    if advisor and advisor.recommendations:
        for r in advisor.recommendations[:3]:
            if r.suggested_action == "suspend":
                estimated.append(f"{r.label}: {r.expected_benefit}")

    triggered_rules: list[str] = []
    ram_th = THRESHOLDS["memory"]
    cpu_th = THRESHOLDS["cpu"]
    pag_th = THRESHOLDS["paging"]
    st_th = THRESHOLDS["startup"]
    if snap.ram.used_pct > ram_th["lo"]:
        triggered_rules.append(f"RAM {snap.ram.used_pct:.1f}% > warning threshold {ram_th['lo']}% (-{analysis.subscores.memory}/{ram_th['max']} pts).")
    if snap.paging_source != "unavailable" and pval > pag_th["lo"]:
        triggered_rules.append(f"Paging {pval:.1f}/s > threshold {pag_th['lo']}/s (-{analysis.subscores.paging}/{pag_th['max']} pts).")
    if snap.cpu.avg_pct > cpu_th["lo"]:
        triggered_rules.append(f"CPU {snap.cpu.avg_pct:.1f}% > threshold {cpu_th['lo']}% (-{analysis.subscores.cpu}/{cpu_th['max']} pts).")
    if non_prot_startup > st_th["lo"]:
        triggered_rules.append(f"Optional startup count {non_prot_startup} > threshold {st_th['lo']} (-{analysis.subscores.startup}/{st_th['max']} pts).")
    if not triggered_rules:
        triggered_rules.append(f"All subsystems within healthy thresholds (score {analysis.score}/100 >= {THRESHOLDS['healthy']['min_score']}).")

    alternatives: list[str] = []
    if analysis.bottleneck == "memory-bound":
        alternatives.append("Short-term file cache expansion may artificially inflate used RAM temporarily even when standby memory is reclaimable.")
    if analysis.bottleneck == "cpu-bound":
        alternatives.append("A brief background compiler/updater burst could drop on its own without altering process priority.")
    if correlated:
        alternatives.append("Matching startup entries suggest auto-launch association, though users might also have launched those apps manually.")
    if not alternatives:
        alternatives.append("Transient micro-stutters under 1 second between sampling ticks may not appear in 10-second averages.")

    what_changes: list[str] = [
        f"Freeing physical memory below {ram_th['lo']}% RAM would shift score upward and remove memory-bound classification.",
        f"Lowering active CPU below {cpu_th['lo']}% would resolve CPU contention warnings.",
    ]
    if unavailable:
        what_changes.append("Collecting unavailable telemetry counters (or >=5 Twin baseline samples) would raise diagnostic confidence.")

    rec_reasoning: list[RecommendationReasoning] = []
    if advisor:
        for idx, rec in enumerate(advisor.recommendations):
            rules_hit = [rec.relevance]
            if rec.context_note:
                rules_hit.append(rec.context_note)
            why = (
                f"Ranked #{idx + 1} with utility {rec.utility_score:.2f} "
                + ("(demoted because active context guard protects it)." if rec.blocked_by_context else f"({rec.risk} risk, {int(rec.confidence * 100)}% confidence).")
            )
            rec_reasoning.append(
                RecommendationReasoning(
                    rec_id=rec.id,
                    rank=idx + 1,
                    label=rec.label,
                    suggested_action=rec.suggested_action,
                    utility_score=rec.utility_score,
                    confidence=rec.confidence,
                    risk=rec.risk,
                    why_ranked=why,
                    triggered_rules=rules_hit,
                    blocked_by_context=rec.blocked_by_context,
                )
            )

    # Confidence & quality depend strictly on missing sensors + baseline readiness + causal group evidence
    base_conf = 0.90 - (0.12 * min(3, len(unavailable)))
    if diagnosis and diagnosis.causal_groups:
        base_conf = (base_conf + diagnosis.causal_groups[0].confidence) / 2.0
    conf = round(max(0.30, min(0.95, base_conf)), 2)
    quality = "high" if (len(unavailable) == 0 and conf >= 0.78) else ("moderate" if conf >= 0.55 else "limited")

    related_inc = [inc.incident_id for inc in (detective.incidents[:3] if detective else [])]

    return ExplainableInsightsReport(
        ts=snap.ts,
        score=analysis.score,
        bottleneck=analysis.bottleneck,
        headline=(
            f"Why Revive scored {analysis.score}/100 ({analysis.bottleneck}) — "
            f"backed by {len(measured)} measured facts and {len(triggered_rules)} triggered rules."
        ),
        evidence_quality=quality,  # type: ignore[arg-type]
        confidence=conf,
        triggered_rules=triggered_rules,
        evidence=EvidenceBucket(
            measured_evidence=measured,
            historical_comparison=historical,
            structural_relationship=structural,
            statistical_correlation=correlated,
            estimated_outcome=estimated,
            unavailable_information=unavailable,
        ),
        alternative_hypotheses=alternatives,
        what_would_change_conclusion=what_changes,
        recommendation_reasoning=rec_reasoning,
        related_incident_ids=related_inc,
        simulated=simulated,
    )
