"""Feature 2: Evidence-based Root Cause Relationship Engine."""

from __future__ import annotations

import re
from collections import defaultdict

from core.score import paging_activity
from schemas import (
    Analysis,
    Baseline,
    CausalGroup,
    Diagnosis,
    EvidenceEdge,
    EvidenceNode,
    ProcessInfo,
    Snapshot,
    StartupItem,
)


def _normalize_app_token(name: str) -> str:
    cleaned = re.sub(r"\.(exe|lnk|desktop)$", "", name.strip().lower())
    cleaned = re.sub(r"[^a-z0-9]+", "", cleaned)
    for prefix in ("microsoft", "adobe"):
        if cleaned.startswith(prefix) and len(cleaned) > len(prefix) + 3:
            cleaned = cleaned[len(prefix):]
    return cleaned


def _match_startup_for_group(group_key: str, startup: list[StartupItem]) -> StartupItem | None:
    g_tok = _normalize_app_token(group_key)
    if len(g_tok) < 3:
        return None
    for item in startup:
        s_tok = _normalize_app_token(item.name)
        if len(s_tok) >= 3 and (s_tok in g_tok or g_tok in s_tok):
            return item
    return None


def build_diagnosis(
    snap: Snapshot,
    analysis: Analysis,
    baseline: Baseline | None = None,
) -> Diagnosis:
    """Build an explainable evidence graph linking metrics, process groups, and startup entries."""
    nodes: list[EvidenceNode] = []
    edges: list[EvidenceEdge] = []
    incomplete: list[str] = []

    if snap.paging_source == "unavailable":
        incomplete.append("Disk-backed paging counters were unavailable; paging pressure could not be verified.")
    if snap.disk_read_mb_s is None:
        incomplete.append("System disk I/O throughput counters were unavailable during this scan.")
    if baseline is None or not baseline.ready:
        cnt = baseline.sample_count if baseline else 0
        incomplete.append(f"Personal baseline still learning ({cnt}/5 samples); drift comparison is preliminary.")

    paging_val = paging_activity(snap)
    symptom_id = f"symptom-{analysis.bottleneck}"
    nodes.append(
        EvidenceNode(
            id=symptom_id,
            kind="symptom",
            label=f"Bottleneck: {analysis.bottleneck} (Score {analysis.score}/100)",
            metrics={
                "ram_used_pct": snap.ram.used_pct,
                "avail_mb": snap.ram.avail_mb,
                "paging_per_s": paging_val,
                "cpu_pct": snap.cpu.avg_pct,
                "startup_count": len(snap.startup),
            },
            protected=False,
        )
    )

    grouped: dict[str, list[ProcessInfo]] = defaultdict(list)
    for proc in snap.processes:
        key = (proc.group_key or proc.name).lower()
        grouped[key].append(proc)

    causal_groups: list[CausalGroup] = []
    total_ram = max(snap.ram.total_mb, 1)

    for gkey, members in grouped.items():
        total_rss = round(sum(p.rss_mb for p in members), 1)
        total_cpu = round(sum(p.cpu_pct for p in members), 1)
        all_prot = all(p.protected for p in members)
        actionable_pids = [p.pid for p in members if not p.protected]
        display_name = members[0].name
        linked_startup = _match_startup_for_group(display_name, snap.startup)

        ram_share = total_rss / total_ram
        cpu_share = total_cpu / 100.0
        confidence = round(min(0.98, 0.35 + ram_share * 0.9 + cpu_share * 0.6 + (0.1 if linked_startup else 0.0)), 2)

        g_node_id = f"group-{gkey}"
        nodes.append(
            EvidenceNode(
                id=g_node_id,
                kind="process_group",
                label=f"{display_name} ({len(members)} proc)" if len(members) > 1 else display_name,
                metrics={"total_rss_mb": total_rss, "total_cpu_pct": total_cpu, "pids": [p.pid for p in members]},
                protected=all_prot,
            )
        )

        # Direct measured telemetry contribution
        ev_parts = [f"Measured {total_rss:.0f} MB RAM ({ram_share * 100:.1f}% of {total_ram} MB) and {total_cpu:.1f}% CPU across {len(members)} process(es) at ts={snap.ts}."]
        edges.append(
            EvidenceEdge(
                source=g_node_id,
                target=symptom_id,
                relation="consumes_resources",
                relation_type="measured_causation",
                confidence=confidence,
                evidence=" ".join(ev_parts),
            )
        )

        if linked_startup is not None:
            s_node_id = f"startup-{linked_startup.id}"
            nodes.append(
                EvidenceNode(
                    id=s_node_id,
                    kind="startup",
                    label=linked_startup.name,
                    metrics={"source": linked_startup.source, "id": linked_startup.id},
                    protected=linked_startup.protected,
                )
            )
            edges.append(
                EvidenceEdge(
                    source=s_node_id,
                    target=g_node_id,
                    relation="likely_auto_launched",
                    relation_type="correlated",
                    confidence=0.68,
                    evidence=(
                        f"Startup entry '{linked_startup.name}' ({linked_startup.source}) matches running app '{display_name}' "
                        "(correlation based on name; app could also have been opened manually)."
                    ),
                )
            )
            chain = f"{linked_startup.source} ({linked_startup.name}) ~> {display_name} ({total_rss:.0f} MB, {total_cpu:.1f}% CPU)"
        else:
            chain = f"{display_name} ({len(members)} proc, {total_rss:.0f} MB, {total_cpu:.1f}% CPU) -> {analysis.bottleneck}"

        # Parent-child structural link inside group if present
        pid_set = {p.pid for p in members}
        for p in members:
            if p.ppid in pid_set and p.ppid != p.pid:
                edges.append(
                    EvidenceEdge(
                        source=f"pid-{p.ppid}",
                        target=f"pid-{p.pid}",
                        relation="parent_of",
                        relation_type="structural_link",
                        confidence=0.95,
                        evidence=f"OS parent PID {p.ppid} spawned child PID {p.pid} ({p.name}).",
                    )
                )
                break

        causal_groups.append(
            CausalGroup(
                group_key=gkey,
                display_name=display_name,
                process_count=len(members),
                total_rss_mb=total_rss,
                total_cpu_pct=total_cpu,
                linked_startup_id=linked_startup.id if linked_startup else None,
                actionable_pids=actionable_pids,
                protected=all_prot,
                confidence=confidence,
                chain_summary=chain,
            )
        )

    causal_groups.sort(key=lambda g: (0 if not g.protected else 1, -(g.total_rss_mb / total_ram + g.total_cpu_pct / 100.0)))
    top_groups = causal_groups[:8]

    non_prot_startup = [s for s in snap.startup if not s.protected]
    if analysis.bottleneck == "startup-bloat" and non_prot_startup:
        s_summary_id = "startup-load"
        nodes.append(
            EvidenceNode(
                id=s_summary_id,
                kind="startup",
                label=f"{len(non_prot_startup)} non-essential startup entries",
                metrics={"count": len(non_prot_startup)},
                protected=False,
            )
        )
        edges.append(
            EvidenceEdge(
                source=s_summary_id,
                target=symptom_id,
                relation="adds_boot_contention",
                relation_type="measured_causation",
                confidence=0.85,
                evidence=f"Observed {len(non_prot_startup)} non-protected startup items exceeding threshold (5).",
            )
        )

    if analysis.bottleneck == "healthy":
        summary = f"No performance bottleneck detected (score {analysis.score}/100; RAM {snap.ram.used_pct}%, CPU {snap.cpu.avg_pct}%)."
    elif top_groups:
        lead = top_groups[0]
        summary = (
            f"Primary driver of {analysis.bottleneck} (score {analysis.score}/100): {lead.display_name} "
            f"using {lead.total_rss_mb:.0f} MB RAM and {lead.total_cpu_pct:.1f}% CPU across {lead.process_count} process(es)."
        )
    else:
        summary = analysis.explanation.text

    return Diagnosis(
        ts=snap.ts,
        score=analysis.score,
        bottleneck=analysis.bottleneck,
        summary=summary,
        nodes=nodes,
        edges=edges,
        causal_groups=top_groups,
        incomplete_telemetry=incomplete,
    )
