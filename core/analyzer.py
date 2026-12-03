"""Bottleneck analyzer, cause ranker, and calibration CLI."""

from __future__ import annotations

import argparse

from core.collector import collect
from core.explain import build_explanation
from core.score import clamp, compute_score
from schemas import Analysis, Cause, ProcessInfo, Snapshot


def compute_process_impact(proc: ProcessInfo, total_ram_mb: int) -> float:
    """Compute normalized 0..1 impact score for a process."""
    ram_mb = max(total_ram_mb, 1)
    impact = 0.6 * (proc.rss_mb / ram_mb) + 0.4 * (proc.cpu_pct / 100.0)
    if proc.idle and proc.rss_mb > 150.0:
        impact += 0.15
    return round(clamp(impact, 0.0, 1.0), 3)


def analyze(snap: Snapshot) -> Analysis:
    """Score a Snapshot, update process impacts, rank non-protected causes, and explain."""
    score, subscores, bottleneck = compute_score(snap)

    updated_procs: list[ProcessInfo] = []
    for proc in snap.processes:
        impact = compute_process_impact(proc, snap.ram.total_mb)
        proc.impact = impact
        updated_procs.append(proc.model_copy(update={"impact": impact}))

    causes: list[Cause] = []
    top_non_prot = sorted(
        (p for p in updated_procs if not p.protected),
        key=lambda p: p.impact,
        reverse=True,
    )[:5]
    for proc in top_non_prot:
        if proc.idle:
            action = "suspend"
            reason = f"Uses {proc.rss_mb:.0f} MB while you are not using it ({proc.cpu_pct:.1f}% CPU)."
        else:
            action = "lower_priority"
            reason = f"Uses {proc.rss_mb:.0f} MB RAM and {proc.cpu_pct:.1f}% CPU while running."
        causes.append(
            Cause(
                kind="process",
                id=str(proc.pid),
                label=proc.name,
                impact=proc.impact,
                suggested_action=action,
                reason=reason,
            )
        )

    non_prot_startup = [s for s in snap.startup if not s.protected]
    if non_prot_startup:
        startup_impact = round(min(0.4, 0.5 / len(non_prot_startup)), 3)
        for item in non_prot_startup[:3]:
            causes.append(
                Cause(
                    kind="startup",
                    id=item.id,
                    label=item.name,
                    impact=startup_impact,
                    suggested_action="disable_startup",
                    reason=f"Starts automatically at login from {item.source}, adding boot and background load.",
                )
            )

    causes.sort(key=lambda c: c.impact, reverse=True)
    explanation = build_explanation(snap, bottleneck)

    return Analysis(
        score=score,
        bottleneck=bottleneck,  # type: ignore[arg-type]
        subscores=subscores,
        explanation=explanation,
        causes=causes,
    )


def main(argv: list[str] | None = None) -> int:
    """Calibration CLI: scan the live machine and print penalties and score."""
    parser = argparse.ArgumentParser(description="Revive live score calibration CLI")
    parser.add_argument("--duration", type=float, default=10.0, help="Scan duration in seconds")
    args = parser.parse_args(argv)

    print(f"Scanning system for {args.duration:.0f}s...")
    snap = collect(duration_s=args.duration)
    res = analyze(snap)
    print(f"RAM: {snap.ram.used_pct:.1f}% ({snap.ram.avail_mb} MB free / {snap.ram.total_mb} MB)")
    print(f"Swap: {snap.swap.used_pct:.1f}% (sin={snap.swap.sin_per_s}/s, sout={snap.swap.sout_per_s}/s, faults={snap.faults_per_s}/s)")
    print(f"CPU: {snap.cpu.avg_pct:.1f}% ({snap.cpu.cores} cores)")
    print(f"Startup items: {len(snap.startup)} total ({sum(1 for s in snap.startup if not s.protected)} non-protected)")
    print(
        f"Penalties -> memory: -{res.subscores.memory}, paging: -{res.subscores.paging}, "
        f"cpu: -{res.subscores.cpu}, startup: -{res.subscores.startup}"
    )
    print(f"Score: {res.score}/100  |  Bottleneck: {res.bottleneck}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
