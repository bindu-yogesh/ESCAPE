"""Feature 6: Independent Fix Verification and Regression Guardian."""

from __future__ import annotations

import time
from pathlib import Path

from core import actions as actions_mod, storage, undo as undo_log
from core.analyzer import analyze
from core.collector import collect
from core.score import THRESHOLDS, paging_activity
from schemas import (
    ActionRecord,
    Deltas,
    MetricSnapshotSummary,
    Snapshot,
    VerifyReport,
)


def _paging_delta(before: Snapshot, after: Snapshot) -> float:
    """Compute paging I/O delta using swap/PDH rates when available, else fault rate / 20."""
    if before.paging_source == "unavailable" or after.paging_source == "unavailable":
        return 0.0
    b_swap = before.swap.sin_per_s + before.swap.sout_per_s
    a_swap = after.swap.sin_per_s + after.swap.sout_per_s
    if b_swap > 0 or a_swap > 0 or before.hard_faults_per_s is not None or after.hard_faults_per_s is not None:
        return round(a_swap - b_swap, 1)
    divisor = THRESHOLDS["paging"]["faults_divisor"]
    return round((after.faults_per_s - before.faults_per_s) / divisor, 1)


def _snapshot_summary(snap: Snapshot, score: int) -> MetricSnapshotSummary:
    disk_io = None
    if snap.disk_read_mb_s is not None or snap.disk_write_mb_s is not None:
        disk_io = round((snap.disk_read_mb_s or 0.0) + (snap.disk_write_mb_s or 0.0), 2)
    return MetricSnapshotSummary(
        score=score,
        ram_used_pct=snap.ram.used_pct,
        avail_mb=snap.ram.avail_mb,
        paging_per_s=round(paging_activity(snap), 1),
        cpu_pct=snap.cpu.avg_pct,
        startup_count=len(snap.startup),
        disk_io_mb_s=disk_io,
    )


def _classify_outcome(
    before: Snapshot,
    after: Snapshot,
    deltas: Deltas,
    sample_duration_s: float,
) -> tuple[str, list[str]]:
    notes: list[str] = []
    if sample_duration_s < 2.0:
        notes.append(f"Sample window ({sample_duration_s:.1f}s < 2.0s) is too brief to separate signal from OS noise.")
        return "Inconclusive", notes
    if before.paging_source == "unavailable" or after.paging_source == "unavailable":
        notes.append("Disk-backed paging telemetry was unavailable during part of verification.")

    # Noise tolerances: score +-2 pts, RAM +-64 MB, CPU +-3.5%
    if deltas.score <= -3 or (deltas.avail_mb <= -150 and deltas.cpu_pct >= 8.0):
        notes.append(
            f"Regression signal: score changed {deltas.score:+d} pts, free RAM {deltas.avail_mb:+d} MB, CPU {deltas.cpu_pct:+.1f}%."
        )
        return "Worsened", notes

    if deltas.score >= 3 or (deltas.avail_mb >= 100 and deltas.score >= 0) or (deltas.startup_count <= -1 and deltas.score >= 0):
        notes.append(
            f"Measured improvement: score {deltas.score:+d} pts, free RAM {deltas.avail_mb:+d} MB, startup {deltas.startup_count:+d}."
        )
        return "Improved", notes

    if abs(deltas.score) <= 2 and abs(deltas.avail_mb) < 80 and abs(deltas.cpu_pct) < 4.0 and deltas.startup_count == 0:
        notes.append("Post-action metrics remained within normal OS background noise.")
        return "Unchanged", notes

    notes.append("Mixed metric deltas across RAM, CPU, and paging; outcome inconclusive.")
    return "Inconclusive", notes


def compare(
    before: Snapshot,
    after: Snapshot,
    actions: list[ActionRecord],
    sample_duration_s: float = 8.0,
    simulated: bool = False,
) -> VerifyReport:
    """Pure comparison between before and after Snapshots with explicit before/after metrics."""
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
        before.paging_source is None
        and after.paging_source is None
        and before.swap.sin_per_s == 0
        and before.swap.sout_per_s == 0
        and after.swap.sin_per_s == 0
        and after.swap.sout_per_s == 0
        and (before.faults_per_s > 0 or after.faults_per_s > 0)
    ):
        estimated.append("Paging activity delta estimated from total page faults / 20 (legacy counters)")

    deltas = Deltas(
        score=after_an.score - before_an.score,
        avail_mb=after.ram.avail_mb - before.ram.avail_mb,
        swap_io_per_s=_paging_delta(before, after),
        cpu_pct=round(after.cpu.avg_pct - before.cpu.avg_pct, 1),
        startup_count=len(after.startup) - len(before.startup),
    )

    outcome, notes = _classify_outcome(before, after, deltas, sample_duration_s)
    regressed = outcome == "Worsened"

    return VerifyReport(
        before=before_an,
        after=after_an,
        deltas=deltas,
        actions=applied_actions,
        estimated=estimated,
        before_metrics=_snapshot_summary(before, before_an.score),
        after_metrics=_snapshot_summary(after, after_an.score),
        outcome=outcome,  # type: ignore[arg-type]
        regressed=regressed,
        rollback_recommended=regressed,
        rolled_back_ids=[],
        notes=notes,
        simulated=simulated,
    )


def rollback_actions(action_ids: list[str], log_path: Path | None = None) -> list[str]:
    """Undo specified action IDs cleanly and return successfully rolled-back IDs."""
    rolled_back: list[str] = []
    for aid in action_ids:
        res = actions_mod.undo(aid, log_path=log_path)
        if res.status == "undone":
            rolled_back.append(aid)
    return rolled_back


def run_verify_with_after(
    before: Snapshot,
    settle_s: float = 5.0,
    collect_s: float = 8.0,
    log_path: Path | None = None,
    persist: bool = True,
) -> tuple[VerifyReport, Snapshot]:
    """Wait briefly for system to settle, re-collect a Snapshot, and guard against regression."""
    if settle_s > 0:
        time.sleep(settle_s)
    after = collect(duration_s=collect_s)
    all_actions = undo_log.list_all(log_path=log_path)
    since_baseline = [a for a in all_actions if a.ts >= before.ts and a.status == "applied"]
    report = compare(before, after, since_baseline, sample_duration_s=collect_s, simulated=False)

    if report.regressed and since_baseline:
        policy = storage.load_self_heal_policy()
        if policy.auto_rollback_on_regression:
            rb_ids = rollback_actions([a.id for a in since_baseline], log_path=log_path)
            report.rolled_back_ids = rb_ids
            if rb_ids:
                report.notes.append(f"Auto-rollback policy triggered for: {', '.join(rb_ids)}.")

    if persist:
        try:
            storage.save_verification(report)
        except Exception:
            pass
    return report, after


def run_verify(
    before: Snapshot,
    settle_s: float = 5.0,
    collect_s: float = 8.0,
    log_path: Path | None = None,
) -> VerifyReport:
    """Wait briefly for system to settle, re-collect a Snapshot, and compute VerifyReport."""
    report, _after = run_verify_with_after(before, settle_s=settle_s, collect_s=collect_s, log_path=log_path)
    return report
