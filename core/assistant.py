"""Feature 12: Deterministic local System Health Assistant (zero AI/LLM, rule-matched)."""

from __future__ import annotations

import re

from core.score import paging_activity
from schemas import (
    AdvisorReport,
    Analysis,
    AssistantResponse,
    DetectiveReport,
    Diagnosis,
    PredictReport,
    Snapshot,
    TwinProfile,
)

DEFAULT_SUGGESTIONS = [
    "Why is my laptop slow?",
    "Which process consumes the most RAM?",
    "What is consuming my CPU?",
    "What should I check first?",
    "Explain my last incident",
]

_SAFETY_BYPASS_RE = re.compile(
    r"\b(bypass|disable defender|kill explorer|kill svchost|kill lsass|run command|execute shell|powershell|cmd\.exe|format disk|delete system|override whitelist|force kill)\b",
    re.I,
)


def _match_intent(q: str) -> str:
    low = q.strip().lower()
    if _SAFETY_BYPASS_RE.search(low):
        return "safety_refusal"
    if any(k in low for k in ("p95", "p50", "percentile")):
        return "explain_p95"
    if any(k in low for k in ("paging", "pagefile", "swap", "virtual memory", "thrashing")):
        return "explain_paging"
    if any(k in low for k in ("digital twin", "twin", "baseline", "drift")):
        return "explain_twin"
    if any(k in low for k in ("startup", "boot", "login app", "auto launch", "autostart")):
        return "reduce_startup"
    if any(k in low for k in ("incident", "spike", "earlier", "happened before", "history")):
        return "last_incident"
    if any(k in low for k in ("slower", "getting worse", "forecast", "predict", "trend")):
        return "slower_trend"
    if any(k in low for k in ("ram", "memory")) and any(k in low for k in ("most", "which", "top", "consum", "using", "hog")):
        return "top_ram"
    if "cpu" in low or "processor" in low:
        return "top_cpu"
    if any(k in low for k in ("check first", "what should i do", "recommend", "fix", "reduce", "optimize")):
        return "check_first"
    if any(k in low for k in ("healthy", "health check", "score", "status", "overall")):
        return "healthy_check"
    if any(k in low for k in ("slow", "why", "sluggish", "lag", "freeze", "bottleneck")):
        return "slow_why"
    return "unknown"


def answer_question(
    question: str,
    *,
    snap: Snapshot | None = None,
    analysis: Analysis | None = None,
    twin: TwinProfile | None = None,
    diagnosis: Diagnosis | None = None,
    advisor: AdvisorReport | None = None,
    predict: PredictReport | None = None,
    detective: DetectiveReport | None = None,
    simulated: bool = False,
) -> AssistantResponse:
    """Resolve a user question strictly from local deterministic templates and active data."""
    source: str = "unavailable"
    if snap is not None or (twin is not None and twin.baseline.sample_count > 0):
        source = "simulated" if simulated else "live"

    intent = _match_intent(question)
    evidence_refs: list[str] = []
    unavailable: list[str] = []
    follow_ups = list(DEFAULT_SUGGESTIONS[:3])

    if intent == "safety_refusal":
        return AssistantResponse(
            intent=intent,
            question=question,
            answer=(
                "I cannot execute shell commands, bypass the process whitelist, terminate protected system components, or alter security tools. "
                "Every Revive action stays read-only here and requires a dry-run preview and explicit user confirmation in the Fix & Self-Heal tab."
            ),
            evidence_refs=["policy.read_only_assistant", "whitelist.protected_rules"],
            follow_ups=["What should I check first?", "Why is my laptop slow?", "Is my computer healthy?"],
            data_source=source,  # type: ignore[arg-type]
            safety_refusal=True,
        )

    if intent == "explain_p95":
        b = twin.baseline if twin else None
        extra = (
            f" On your machine ({b.sample_count} samples), normal RAM median (P50) is {b.ram_used_p50}% while P95 is {b.ram_used_p95}%, and CPU P50/P95 are {b.cpu_p50}% / {b.cpu_p95}%."
            if (b and b.sample_count > 0)
            else " No personal samples exist yet, so machine-specific P95 thresholds are still learning."
        )
        if b and b.sample_count > 0:
            evidence_refs.extend([f"baseline.ram_used_p50={b.ram_used_p50}%", f"baseline.ram_used_p95={b.ram_used_p95}%"])
        return AssistantResponse(
            intent=intent,
            question=question,
            answer=(
                "P95 (the 95th percentile) is the ceiling below which 95% of your historical measurements fall, ignoring brief one-off spikes. "
                "Comparing live load against P95 lets Revive flag truly unusual strain rather than ordinary bursts."
                + extra
            ),
            evidence_refs=evidence_refs or ["glossary.p95"],
            follow_ups=["Explain my Digital Twin", "Has my computer become slower?", "Is my computer healthy?"],
            unavailable_notes=[] if (b and b.sample_count > 0) else ["Digital Twin baseline not yet populated."],
            data_source=source,  # type: ignore[arg-type]
        )

    if intent == "explain_paging":
        if snap is not None:
            pval = paging_activity(snap)
            psrc = snap.paging_source or "measured"
            evidence_refs.extend([f"paging_per_s={pval:.1f}", f"paging_source={psrc}", f"ram.used_pct={snap.ram.used_pct}%"])
            if psrc == "unavailable":
                unavailable.append("Disk-backed paging counters were unavailable in the latest scan.")
            cur = f" Latest measurement shows RAM at {snap.ram.used_pct:.1f}% and paging at {pval:.1f}/s ({psrc})."
        else:
            unavailable.append("No active scan snapshot available yet.")
            cur = " Run a scan in Overview / Scan to inspect current paging activity."
        return AssistantResponse(
            intent=intent,
            question=question,
            answer=(
                "Paging happens when physical RAM gets tight and the operating system swaps less-active memory pages onto storage (the Windows pagefile or Linux swap). "
                "Because SSD/HDD access is far slower than RAM, heavy disk-backed paging causes stutter."
                + cur
            ),
            evidence_refs=evidence_refs or ["concept.paging"],
            follow_ups=["Why is my laptop slow?", "Which process consumes the most RAM?", "What should I check first?"],
            unavailable_notes=unavailable,
            data_source=source,  # type: ignore[arg-type]
        )

    if intent == "explain_twin":
        if twin and twin.baseline.sample_count > 0:
            b = twin.baseline
            abnormal = [d.metric for d in twin.drift if d.status in ("abnormal", "elevated")]
            evidence_refs.extend([f"twin.samples={b.sample_count}", f"twin.ready={b.ready}", f"ram_p50={b.ram_used_p50}%"])
            ans = (
                f"Your Digital Twin tracks {b.sample_count} telemetry samples ({'calibrated' if b.ready else 'learning (<5 samples)'}). "
                f"Personal baseline medians (P50) are {b.ram_used_p50}% RAM and {b.cpu_p50}% CPU; P95 ceilings are {b.ram_used_p95}% RAM and {b.cpu_p95}% CPU. "
                + (f"Metrics currently above baseline: {', '.join(abnormal)}." if abnormal else "All tracked metrics are within your normal baseline.")
            )
        else:
            unavailable.append("No Digital Twin samples have been recorded yet.")
            ans = "Your Digital Twin builds a personal baseline of normal RAM, CPU, paging, and startup counts across scans. Trigger 'Scan my PC' or 'Sample now' to begin calibration."
        return AssistantResponse(
            intent=intent,
            question=question,
            answer=ans,
            evidence_refs=evidence_refs,
            follow_ups=["What does P95 mean?", "Has my computer become slower?", "Explain my last incident"],
            unavailable_notes=unavailable,
            data_source=source,  # type: ignore[arg-type]
        )

    if intent == "last_incident":
        if detective and detective.incidents:
            inc = detective.incidents[0]
            c = inc.comparison
            evidence_refs.extend([f"incident.id={inc.incident_id}", f"trigger={inc.trigger}", f"confidence={inc.confidence}"])
            if inc.missing_data:
                unavailable.extend(inc.missing_data)
            ans = (
                f"Most recent incident ({inc.severity}, trigger '{inc.trigger}'): {inc.summary} "
                f"Top correlated contributor: {inc.culprit or 'unattributed'}. "
                f"Comparison (Before -> During -> After RAM%): {c.ram_before_pct if c.ram_before_pct is not None else '?'}% -> "
                f"{c.ram_during_pct if c.ram_during_pct is not None else '?'}% -> "
                f"{c.ram_after_pct if c.ram_after_pct is not None else 'pending'}%."
            )
        else:
            unavailable.append("No abnormal slowdown incidents have been recorded yet.")
            ans = "No incidents are currently recorded in your telemetry history. Run a scan or monitor over time to populate Incident Detective."
        return AssistantResponse(
            intent=intent,
            question=question,
            answer=ans,
            evidence_refs=evidence_refs,
            follow_ups=["Has my computer become slower?", "Why is my laptop slow?", "What should I check first?"],
            unavailable_notes=unavailable,
            data_source=source,  # type: ignore[arg-type]
        )

    if intent == "slower_trend":
        if predict and predict.sufficient_data:
            ram_f = next((f for f in predict.forecasts if f.metric == "ram_used_pct"), None)
            cpu_f = next((f for f in predict.forecasts if f.metric == "cpu_pct"), None)
            parts = []
            if ram_f:
                parts.append(f"RAM is {ram_f.trend} (slope {ram_f.slope_per_min:+.2f}%/min, current {ram_f.current_val}%)")
                evidence_refs.append(f"predict.ram={ram_f.trend}")
            if cpu_f:
                parts.append(f"CPU is {cpu_f.trend} (slope {cpu_f.slope_per_min:+.2f}%/min, current {cpu_f.current_val}%)")
                evidence_refs.append(f"predict.cpu={cpu_f.trend}")
            if predict.missing_metrics:
                unavailable.append(f"Unavailable forecast metrics: {', '.join(predict.missing_metrics)}")
            ans = (
                f"Across {predict.sample_count} historical samples (avg confidence {int(predict.overall_confidence * 100)}%): "
                + "; ".join(parts)
                + (". Pressure is actively rising toward threshold." if predict.pressure_rising else ". No immediate threshold breach is projected.")
            )
        else:
            unavailable.append("Need at least 4 Digital Twin samples to evaluate performance trend.")
            ans = "Not enough historical samples yet (minimum 4 needed) to determine whether your computer is trending slower. Run more scans or Twin samples first."
        return AssistantResponse(
            intent=intent,
            question=question,
            answer=ans,
            evidence_refs=evidence_refs,
            follow_ups=["Explain my Digital Twin", "Explain my last incident", "What should I check first?"],
            unavailable_notes=unavailable,
            data_source=source,  # type: ignore[arg-type]
        )

    # Intents requiring an active snapshot & analysis
    if snap is None or analysis is None:
        return AssistantResponse(
            intent=intent,
            question=question,
            answer=(
                "No scan snapshot is available yet. Run 'Scan my PC' in the Overview / Scan tab so I can inspect live or simulated CPU, RAM, paging, processes, and startup entries."
            ),
            evidence_refs=[],
            follow_ups=["What does P95 mean?", "What is paging?", "Explain my Digital Twin"],
            unavailable_notes=["Active Snapshot and Analysis have not been collected yet."],
            data_source="unavailable",
        )

    if intent == "top_ram":
        by_ram = sorted(snap.processes, key=lambda p: p.rss_mb, reverse=True)[:3]
        lines = [f"{p.name} (PID {p.pid}: {p.rss_mb:.0f} MB, {'protected' if p.protected else 'user'})" for p in by_ram]
        evidence_refs = [f"proc.ram.{p.name}={p.rss_mb:.0f}MB" for p in by_ram]
        return AssistantResponse(
            intent=intent,
            question=question,
            answer=f"Top memory consumers in your latest scan (total RAM {snap.ram.used_pct:.1f}%): " + "; ".join(lines) + ".",
            evidence_refs=evidence_refs,
            follow_ups=["What is consuming my CPU?", "What should I check first?", "Why is my laptop slow?"],
            data_source=source,  # type: ignore[arg-type]
        )

    if intent == "top_cpu":
        by_cpu = sorted(snap.processes, key=lambda p: p.cpu_pct, reverse=True)[:3]
        lines = [f"{p.name} (PID {p.pid}: {p.cpu_pct:.1f}% CPU)" for p in by_cpu]
        evidence_refs = [f"system.cpu={snap.cpu.avg_pct}%"] + [f"proc.cpu.{p.name}={p.cpu_pct:.1f}%" for p in by_cpu]
        return AssistantResponse(
            intent=intent,
            question=question,
            answer=f"System CPU averages {snap.cpu.avg_pct:.1f}% across {snap.cpu.cores} cores. Highest CPU processes: " + "; ".join(lines) + ".",
            evidence_refs=evidence_refs,
            follow_ups=["Which process consumes the most RAM?", "What should I check first?", "Is my computer healthy?"],
            data_source=source,  # type: ignore[arg-type]
        )

    if intent == "reduce_startup":
        non_prot = [s for s in snap.startup if not s.protected]
        prot_cnt = len(snap.startup) - len(non_prot)
        names = ", ".join(s.name for s in non_prot[:5]) or "none"
        evidence_refs = [f"startup.total={len(snap.startup)}", f"startup.optional={len(non_prot)}"]
        return AssistantResponse(
            intent=intent,
            question=question,
            answer=(
                f"Detected {len(snap.startup)} startup entries ({len(non_prot)} optional, {prot_cnt} system-protected). "
                f"Optional candidates include: {names}. "
                "You can preview impact in Advisor & What-If (estimated ~2s boot time saving per entry) or disable them reversibly in Fix & Self-Heal."
            ),
            evidence_refs=evidence_refs,
            follow_ups=["What should I check first?", "Which process consumes the most RAM?", "Is my computer healthy?"],
            data_source=source,  # type: ignore[arg-type]
        )

    if intent == "check_first":
        if advisor and advisor.recommendations:
            safe = [r for r in advisor.recommendations if not r.blocked_by_context][:3]
            if safe:
                lines = [f"#{i + 1}: {r.suggested_action} on {r.label} ({r.risk} risk — {r.expected_benefit})" for i, r in enumerate(safe)]
                evidence_refs = [f"rec.{r.id}={r.suggested_action}:{r.target}" for r in safe]
                ans = "Recommended next steps (preview in What-If first; nothing runs automatically): " + " | ".join(lines)
            else:
                ans = "Candidate fixes exist, but active context guards (such as Meeting Guard or foreground protection) currently hold them back safely."
        else:
            ans = f"System score is {analysis.score}/100 ({analysis.bottleneck}) — no immediate remediation is needed."
        return AssistantResponse(
            intent=intent,
            question=question,
            answer=ans,
            evidence_refs=evidence_refs or [f"analysis.score={analysis.score}"],
            follow_ups=["Why is my laptop slow?", "How can I reduce startup impact?", "Explain my last incident"],
            data_source=source,  # type: ignore[arg-type]
        )

    if intent == "healthy_check":
        evidence_refs = [f"score={analysis.score}/100", f"bottleneck={analysis.bottleneck}", f"ram={snap.ram.used_pct}%", f"cpu={snap.cpu.avg_pct}%"]
        healthy_str = "looks healthy" if analysis.score >= 80 else f"shows {analysis.bottleneck} strain"
        return AssistantResponse(
            intent=intent,
            question=question,
            answer=(
                f"Your computer health score is {analysis.score}/100 and {healthy_str}. "
                f"RAM is at {snap.ram.used_pct:.1f}% ({snap.ram.avail_mb} MB free), CPU is {snap.cpu.avg_pct:.1f}%, and {len(snap.startup)} startup entries are active."
            ),
            evidence_refs=evidence_refs,
            follow_ups=["Why is my laptop slow?", "What should I check first?", "Has my computer become slower?"],
            data_source=source,  # type: ignore[arg-type]
        )

    if intent == "slow_why":
        top_group = diagnosis.causal_groups[0].display_name if (diagnosis and diagnosis.causal_groups) else "background load"
        pval = paging_activity(snap)
        evidence_refs = [
            f"score={analysis.score}/100",
            f"bottleneck={analysis.bottleneck}",
            f"ram={snap.ram.used_pct}%",
            f"cpu={snap.cpu.avg_pct}%",
            f"paging={pval:.1f}/s",
        ]
        return AssistantResponse(
            intent=intent,
            question=question,
            answer=(
                f"Health score is {analysis.score}/100 with primary bottleneck '{analysis.bottleneck}'. "
                f"{analysis.explanation.text} Primary grouped contributor: {top_group}."
            ),
            evidence_refs=evidence_refs,
            follow_ups=["Which process consumes the most RAM?", "What should I check first?", "Explain my last incident"],
            data_source=source,  # type: ignore[arg-type]
        )

    return AssistantResponse(
        intent="unknown",
        question=question,
        answer=(
            "I answer specific questions using your measured or simulated telemetry without inventing estimates. "
            "Try asking about slowdowns, top RAM/CPU consumers, Digital Twin baselines, P95, paging, startup entries, incidents, or recommended first checks."
        ),
        evidence_refs=[f"score={analysis.score}/100", f"bottleneck={analysis.bottleneck}"],
        follow_ups=DEFAULT_SUGGESTIONS[:4],
        data_source=source,  # type: ignore[arg-type]
    )
