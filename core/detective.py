"""Feature 11: Incident Detective — deterministic historical incident reconstruction."""

from __future__ import annotations

import time
from typing import Any

from core.twin import _sample_paging_val
from schemas import (
    ActionRecord,
    BeforeDuringAfter,
    DetectiveReport,
    Incident,
    MetricSample,
    ReconstructedIncident,
    TimelineEvent,
)


def _disk_total(s: MetricSample | None) -> float | None:
    if s is None or (s.disk_read_mb_s is None and s.disk_write_mb_s is None):
        return None
    return round((s.disk_read_mb_s or 0.0) + (s.disk_write_mb_s or 0.0), 2)


def _find_window_samples(
    inc: Incident,
    ordered_samples: list[MetricSample],
) -> tuple[MetricSample | None, MetricSample | None, MetricSample | None]:
    before = [s for s in ordered_samples if inc.ts_start - 900 <= s.ts < inc.ts_start]
    during = [s for s in ordered_samples if inc.ts_start - 15 <= s.ts <= (inc.ts_end or inc.ts_start + 90)]
    after = [s for s in ordered_samples if s.ts > (inc.ts_end or inc.ts_start) + 5]

    b_samp = before[-1] if before else None
    # During: pick the peak RAM/score impact sample inside the incident window
    d_samp = max(during, key=lambda s: (s.ram_used_pct, s.cpu_pct)) if during else None
    a_samp = after[0] if after else None
    return b_samp, d_samp, a_samp


def reconstruct_incidents(
    incidents: list[Incident],
    samples: list[MetricSample],
    actions: list[ActionRecord],
    diagnoses: list[dict[str, Any]] | None = None,
    device_id: str = "local",
    simulated: bool = False,
) -> DetectiveReport:
    """Reconstruct chronological incident timelines with before/during/after metrics and evidence confidence."""
    ordered_samples = sorted(samples, key=lambda s: s.ts)
    ordered_incidents = sorted(incidents, key=lambda i: i.ts_start, reverse=True)
    diags = diagnoses or []

    if not ordered_incidents:
        return DetectiveReport(
            generated_ts=int(time.time()),
            device_id=device_id,
            total_incidents=0,
            incidents=[],
            empty_reason="No abnormal slowdown or drift incidents have been recorded yet. Run a scan or monitor over time to capture baselines and spikes.",
            simulated=simulated,
        )

    reconstructed: list[ReconstructedIncident] = []
    for inc in ordered_incidents[:20]:
        b_s, d_s, a_s = _find_window_samples(inc, ordered_samples)
        missing: list[str] = []
        if b_s is None:
            missing.append("No baseline sample immediately before incident start.")
        if d_s is None:
            missing.append("No telemetry sample recorded within incident window.")
        if a_s is None:
            missing.append("No post-incident recovery sample recorded yet.")
        if d_s is not None and d_s.disk_read_mb_s is None and d_s.disk_write_mb_s is None:
            missing.append("Disk throughput counters unavailable during incident.")
        if d_s is not None and _sample_paging_val(d_s) is None:
            missing.append("Disk-backed paging counters unavailable during incident.")

        comparison = BeforeDuringAfter(
            ram_before_pct=b_s.ram_used_pct if b_s else None,
            ram_during_pct=d_s.ram_used_pct if d_s else None,
            ram_after_pct=a_s.ram_used_pct if a_s else None,
            cpu_before_pct=b_s.cpu_pct if b_s else None,
            cpu_during_pct=d_s.cpu_pct if d_s else None,
            cpu_after_pct=a_s.cpu_pct if a_s else None,
            paging_before=_sample_paging_val(b_s) if b_s else None,
            paging_during=_sample_paging_val(d_s) if d_s else None,
            paging_after=_sample_paging_val(a_s) if a_s else None,
            disk_before_mb_s=_disk_total(b_s),
            disk_during_mb_s=_disk_total(d_s),
            disk_after_mb_s=_disk_total(a_s),
            score_before=inc.score_before if inc.score_before is not None else (b_s.score if b_s else None),
            score_during=inc.score_after if inc.score_after is not None else (d_s.score if d_s else None),
            score_after=a_s.score if a_s else None,
        )

        events: list[TimelineEvent] = []
        if b_s is not None:
            events.append(
                TimelineEvent(
                    ts=b_s.ts,
                    phase="before",
                    kind="metric",
                    title="Pre-incident baseline state",
                    detail=f"RAM {b_s.ram_used_pct}%, CPU {b_s.cpu_pct}%, Score {b_s.score if b_s.score is not None else 'N/A'}.",
                    relation_type="measured_fact",
                )
            )

        events.append(
            TimelineEvent(
                ts=inc.ts_start,
                phase="during",
                kind="incident",
                title=f"Incident triggered ({inc.trigger})",
                detail=inc.summary,
                relation_type="measured_fact",
            )
        )

        # Match diagnoses near incident window
        near_diag = next((d for d in diags if abs(int(d.get("ts", 0)) - inc.ts_start) <= 180), None)
        if near_diag is not None:
            events.append(
                TimelineEvent(
                    ts=int(near_diag.get("ts", inc.ts_start)),
                    phase="during",
                    kind="diagnosis",
                    title=f"Bottleneck snapshot ({near_diag.get('bottleneck', 'unknown')})",
                    detail=str(near_diag.get("summary", "")),
                    relation_type="correlated",
                )
            )

        # Match remediation actions within [ts_start - 60, ts_start + 900]
        for act in actions:
            if inc.ts_start - 60 <= act.ts <= inc.ts_start + 900:
                events.append(
                    TimelineEvent(
                        ts=act.ts,
                        phase="after" if act.ts > inc.ts_start else "during",
                        kind="action",
                        title=f"Action {act.status} ({act.type})",
                        detail=act.message,
                        relation_type="measured_fact",
                    )
                )

        if a_s is not None:
            events.append(
                TimelineEvent(
                    ts=a_s.ts,
                    phase="after",
                    kind="metric",
                    title="Post-incident measurement",
                    detail=f"RAM {a_s.ram_used_pct}%, CPU {a_s.cpu_pct}%, Score {a_s.score if a_s.score is not None else 'N/A'}.",
                    relation_type="measured_fact",
                )
            )

        events.sort(key=lambda e: e.ts)
        contribs = [inc.culprit] if inc.culprit else []

        # Evidence confidence depends on presence of all 3 windows + culprit + evidence items
        conf = 0.35
        if b_s is not None:
            conf += 0.2
        if d_s is not None:
            conf += 0.2
        if a_s is not None:
            conf += 0.1
        if inc.culprit:
            conf += 0.1
        conf = round(min(0.95, conf), 2)

        reconstructed.append(
            ReconstructedIncident(
                incident_id=inc.id,
                ts_start=inc.ts_start,
                ts_end=inc.ts_end,
                severity=inc.severity,
                trigger=inc.trigger,
                culprit=inc.culprit,
                summary=inc.summary,
                confidence=conf,
                evidence_summary=list(inc.evidence),
                contributing_processes=contribs,
                comparison=comparison,
                timeline=events,
                missing_data=missing,
            )
        )

    return DetectiveReport(
        generated_ts=int(time.time()),
        device_id=device_id,
        total_incidents=len(reconstructed),
        incidents=reconstructed,
        empty_reason=None,
        simulated=simulated,
    )
