"""Feature 4: Transparent Live What-If Performance Simulator (never modifies OS or reuses canned scenarios)."""

from __future__ import annotations

import copy

from core.score import compute_score
from core.whitelist import is_startup_protected
from schemas import (
    ActionRequest,
    Snapshot,
    WhatIfAssumption,
    WhatIfReport,
)


def _apply_hypothetical(
    snap: Snapshot,
    requests: list[ActionRequest],
    suspend_ratio: float,
    prio_cpu_ratio: float,
) -> tuple[Snapshot, list[WhatIfAssumption], list[str]]:
    sim = copy.deepcopy(snap)
    assumptions: list[WhatIfAssumption] = []
    blocked: list[str] = []
    seen: set[tuple[str, str]] = set()

    proc_map = {str(p.pid): p for p in sim.processes}
    startup_map = {s.id: s for s in sim.startup}
    total_mb = max(sim.ram.total_mb, 1)

    for req in requests:
        key = (req.type, req.target)
        if key in seen:
            continue
        seen.add(key)

        if req.type == "disable_startup":
            item = startup_map.get(req.target)
            if item is None:
                blocked.append(f"{req.target} (not found)")
                continue
            if item.protected or is_startup_protected(item.name):
                blocked.append(f"{item.name} (protected)")
                continue
            sim.startup = [s for s in sim.startup if s.id != req.target]
            assumptions.append(
                WhatIfAssumption(
                    target=item.name,
                    action_type=req.type,
                    assumption="Reduces active startup count by 1; immediate RAM drop assumed 0 MB until next reboot.",
                    uncertainty="Boot saving estimated ~2s per item; actual post-reboot RAM depends on app auto-updates.",
                )
            )

        elif req.type == "lower_priority":
            proc = proc_map.get(req.target)
            if proc is None:
                blocked.append(f"PID {req.target} (not found)")
                continue
            if proc.protected:
                blocked.append(f"{proc.name} (protected)")
                continue
            cpu_drop = round(proc.cpu_pct * prio_cpu_ratio, 1)
            proc.cpu_pct = round(max(0.0, proc.cpu_pct - cpu_drop), 1)
            sim.cpu.avg_pct = round(max(0.0, sim.cpu.avg_pct - cpu_drop), 1)
            assumptions.append(
                WhatIfAssumption(
                    target=f"{proc.name} (PID {proc.pid})",
                    action_type=req.type,
                    assumption=f"Assumes {int(prio_cpu_ratio * 100)}% reduction in background CPU contention ({cpu_drop:.1f}% CPU) with 0 MB RAM freed.",
                    uncertainty="Range 15%–35% contention reduction depending on foreground CPU demand.",
                )
            )

        elif req.type == "suspend":
            proc = proc_map.get(req.target)
            if proc is None:
                blocked.append(f"PID {req.target} (not found)")
                continue
            if proc.protected:
                blocked.append(f"{proc.name} (protected)")
                continue
            if not proc.idle:
                blocked.append(f"{proc.name} (active CPU {proc.cpu_pct:.1f}% >= 1%)")
                continue
            reclaimed_mb = int(round(proc.rss_mb * suspend_ratio))
            sim.ram.avail_mb = min(total_mb, sim.ram.avail_mb + reclaimed_mb)
            sim.ram.used_pct = round(max(0.0, 100.0 * (total_mb - sim.ram.avail_mb) / total_mb), 1)
            if sim.swap.sin_per_s > 0 or sim.swap.sout_per_s > 0:
                relief_factor = max(0.3, 1.0 - (reclaimed_mb / total_mb) * 2.5)
                sim.swap.sin_per_s = round(sim.swap.sin_per_s * relief_factor, 1)
                sim.swap.sout_per_s = round(sim.swap.sout_per_s * relief_factor, 1)
            sim.cpu.avg_pct = round(max(0.0, sim.cpu.avg_pct - proc.cpu_pct), 1)
            proc.cpu_pct = 0.0
            assumptions.append(
                WhatIfAssumption(
                    target=f"{proc.name} (PID {proc.pid})",
                    action_type=req.type,
                    assumption=f"Assumes {int(suspend_ratio * 100)}% of {proc.rss_mb:.0f} MB RSS (~{reclaimed_mb} MB) becomes reclaimable under OS memory pressure.",
                    uncertainty="Range 50%–80% depending on shared pages and Windows Memory Compression.",
                )
            )

    return sim, assumptions, blocked


def simulate_whatif(snap: Snapshot, requests: list[ActionRequest]) -> WhatIfReport:
    """Evaluate hypothetical actions against the live Snapshot without changing OS state."""
    cur_score, _cur_subs, _cur_bn = compute_score(snap)

    low_snap, _, _ = _apply_hypothetical(snap, requests, suspend_ratio=0.50, prio_cpu_ratio=0.15)
    mid_snap, assumptions, blocked = _apply_hypothetical(snap, requests, suspend_ratio=0.65, prio_cpu_ratio=0.25)
    high_snap, _, _ = _apply_hypothetical(snap, requests, suspend_ratio=0.80, prio_cpu_ratio=0.35)

    low_score, _, _ = compute_score(low_snap)
    mid_score, _, mid_bn = compute_score(mid_snap)
    high_score, _, _ = compute_score(high_snap)

    return WhatIfReport(
        current_score=cur_score,
        projected_score=mid_score,
        score_range_low=min(low_score, mid_score),
        score_range_high=max(high_score, mid_score),
        projected_bottleneck=mid_bn,
        estimated_avail_mb_delta=mid_snap.ram.avail_mb - snap.ram.avail_mb,
        estimated_cpu_pct_delta=round(mid_snap.cpu.avg_pct - snap.cpu.avg_pct, 1),
        estimated_startup_delta=len(mid_snap.startup) - len(snap.startup),
        assumptions=assumptions,
        blocked_targets=blocked,
        estimated=True,
        disclaimer="All What-If figures are transparent heuristic estimates from your live telemetry, not guaranteed outcomes.",
    )
