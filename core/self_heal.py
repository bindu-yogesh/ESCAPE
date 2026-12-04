"""Feature 5: Safe Self-Healing Engine (explicit opt-in policy, cooldowns, kill switch)."""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from core import actions as actions_mod, storage, undo as undo_log
from schemas import (
    ActionRecord,
    ActionRequest,
    ContextSuggestionSet,
    SelfHealPolicy,
    SelfHealRunResult,
    Snapshot,
)


def get_policy() -> SelfHealPolicy:
    """Return persisted SelfHealPolicy (opt-in disabled by default)."""
    return storage.load_self_heal_policy()


def update_policy(policy: SelfHealPolicy) -> SelfHealPolicy:
    """Persist updated SelfHealPolicy."""
    return storage.save_self_heal_policy(policy)


def is_in_cooldown(
    action_type: str,
    target: str,
    cooldown_minutes: int,
    log_path: Path | None = None,
    now_ts: int | None = None,
    records: list[ActionRecord] | None = None,
) -> bool:
    """Return True if a target was recently undone within cooldown_minutes."""
    if cooldown_minutes <= 0:
        return False
    now = now_ts if now_ts is not None else int(time.time())
    cutoff = now - cooldown_minutes * 60
    history = records if records is not None else undo_log.list_all(log_path=log_path)
    for rec in history:
        if rec.type == action_type and rec.target == target and rec.status == "undone" and rec.ts >= cutoff:
            return True
    return False


def run_policy_cycle(
    snap: Snapshot,
    suggestion_set: ContextSuggestionSet,
    policy: SelfHealPolicy | None = None,
    log_path: Path | None = None,
    cpu_check_s: float = 2.0,
    preview_fn: Callable[[ActionRequest], dict[str, Any]] | None = None,
    apply_fn: Callable[..., ActionRecord] | None = None,
    history_records: list[ActionRecord] | None = None,
) -> SelfHealRunResult:
    """Execute one bounded automatic care cycle ONLY if explicitly enabled."""
    pol = policy or get_policy()
    if not pol.enabled:
        return SelfHealRunResult(
            executed=[],
            skipped=["Automatic Care is turned off. You can still review and approve fixes manually."],
            policy=pol,
        )

    pressure_met = snap.ram.used_pct >= pol.ram_trigger_pct or snap.cpu.avg_pct >= pol.cpu_trigger_pct
    if not pressure_met:
        return SelfHealRunResult(
            executed=[],
            skipped=["Your computer is not showing high enough sustained load to need an automatic change."],
            policy=pol,
        )

    executed: list[ActionRecord] = []
    skipped: list[str] = []
    batch_id = f"heal-{int(time.time())}"

    for rec_item in suggestion_set.recommendations:
        if len(executed) >= 2:
            skipped.append(f"{rec_item.label}: You've reached the automatic change limit.")
            continue
        if rec_item.blocked_by_context:
            note_low = (rec_item.context_note or "").lower()
            if "call" in note_low or "meeting" in note_low:
                skipped.append(f"{rec_item.label}: A meeting appears to be in progress.")
            else:
                skipped.append(f"{rec_item.label}: {rec_item.context_note or 'Active app left untouched.'}")
            continue
        if rec_item.suggested_action == "suspend" and not pol.allow_suspend_idle:
            skipped.append(f"{rec_item.label}: Pausing inactive apps is turned off.")
            continue
        if rec_item.suggested_action == "lower_priority" and not pol.allow_lower_priority:
            skipped.append(f"{rec_item.label}: Reducing background priority is turned off.")
            continue
        if rec_item.suggested_action == "disable_startup":
            skipped.append(f"{rec_item.label}: This action needs your approval.")
            continue
        if rec_item.suggested_action == "close_application":
            skipped.append(f"{rec_item.label}: This action needs your approval.")
            continue
        if is_in_cooldown(rec_item.suggested_action, rec_item.target, pol.cooldown_minutes, log_path=log_path, records=history_records):
            skipped.append(f"{rec_item.label}: Waiting in cooldown before trying this app again after a recent change.")
            continue

        req = ActionRequest(type=rec_item.suggested_action, target=rec_item.target)  # type: ignore[arg-type]
        prev = preview_fn(req) if preview_fn is not None else actions_mod.preview(req, log_path=log_path)
        if not prev.get("can_apply"):
            skipped.append(f"{rec_item.label}: {prev.get('summary')}")
            continue

        if apply_fn is not None:
            result = apply_fn(req, source="self_heal", batch_id=batch_id)
        else:
            result = actions_mod.apply(
                req,
                log_path=log_path,
                cpu_check_s=cpu_check_s,
                source="self_heal",
                batch_id=batch_id,
            )
        executed.append(result)

    return SelfHealRunResult(executed=executed, skipped=skipped, policy=pol)
