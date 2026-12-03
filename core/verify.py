"""Before/after verification math and post-action re-measurement."""

from __future__ import annotations

import time
from pathlib import Path

from core import undo as undo_log
from core.analyzer import analyze
from core.collector import collect
from core.score import THRESHOLDS
from schemas import ActionRecord, Deltas, Snapshot, VerifyReport


def _paging_delta(before: Snapshot, after: Snapshot) -> float:
    """Compute paging I/O delta using swap rates when available, else fault rate / 20."""
    b_swap = before.swap.sin_per_s + before.swap.sout_per_s
    a_swap = after.swap.sin_per_s + after.swap.sout_per_s
    if b_swap > 0 or a_swap > 0:
        return round(a_swap - b_swap, 1)
    divisor = THRESHOLDS["paging"]["faults_divisor"]
    return round((after.faults_per_s - before.faults_per_s) / divisor, 1)


def compare(before: Snapshot, after: Snapshot, actions: list[ActionRecord]) -> VerifyReport:
    """Pure comparison between before and after Snapshots without sleeping."""
    before_an = analyze(before)
    after_an = analyze(after)

    applied_actions = [a for a in actions if a.status == "applied"]
    disabled_count = sum(1 for a in applied_actions if a.type == "disable_startup")

    estimated: list[str] = []
    if disabled_count > 0:
        estimated.append(
            f"Estimated ~{disabled_count * 2}s boot-time saving ({disabled_count} startup item(s) disabled at ~2s each)"
        )
    if (
        before.swap.sin_per_s == 0
        and before.swap.sout_per_s == 0
        and after.swap.sin_per_s == 0
        and after.swap.sout_per_s == 0
        and (before.faults_per_s > 0 or after.faults_per_s > 0)
    ):
        estimated.append("Paging activity delta estimated from total page faults / 20 (Windows swap rates unavailable)")

    deltas = Deltas(
        score=after_an.score - before_an.score,
        avail_mb=after.ram.avail_mb - before.ram.avail_mb,
        swap_io_per_s=_paging_delta(before, after),
        cpu_pct=round(after.cpu.avg_pct - before.cpu.avg_pct, 1),
        startup_count=len(after.startup) - len(before.startup),
    )

    return VerifyReport(
        before=before_an,
        after=after_an,
        deltas=deltas,
        actions=applied_actions,
        estimated=estimated,
    )


def run_verify_with_after(
    before: Snapshot,
    settle_s: float = 5.0,
    collect_s: float = 8.0,
    log_path: Path | None = None,
) -> tuple[VerifyReport, Snapshot]:
    """Wait briefly for system to settle, re-collect a Snapshot, and return (VerifyReport, after)."""
    if settle_s > 0:
        time.sleep(settle_s)
    after = collect(duration_s=collect_s)
    all_actions = undo_log.list_all(log_path=log_path)
    since_baseline = [a for a in all_actions if a.ts >= before.ts and a.status == "applied"]
    return compare(before, after, since_baseline), after


def run_verify(
    before: Snapshot,
    settle_s: float = 5.0,
    collect_s: float = 8.0,
    log_path: Path | None = None,
) -> VerifyReport:
    """Wait briefly for system to settle, re-collect a Snapshot, and compute VerifyReport."""
    report, _after = run_verify_with_after(before, settle_s=settle_s, collect_s=collect_s, log_path=log_path)
    return report
