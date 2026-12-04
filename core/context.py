"""Internal context detection (battery, foreground window, meeting guard) and safe suggestion builder."""

from __future__ import annotations

import platform

import psutil

from core import storage
from core.whitelist import is_startup_protected
from schemas import (
    Analysis,
    Baseline,
    ContextSuggestionSet,
    Diagnosis,
    Recommendation,
    Snapshot,
    SystemContext,
)

if platform.system() == "Windows":
    from core import os_windows as _os_mod
else:
    from core import os_linux as _os_mod

MEETING_APP_TOKENS = ("zoom", "teams", "webex", "obs64", "obs", "discord", "skype")


def detect_context(snap: Snapshot | None = None, active_mode: str | None = None) -> SystemContext:
    """Detect current power source, foreground window, and active call/meeting presence."""
    on_battery: bool | None = None
    battery_pct: float | None = None
    try:
        bat = psutil.sensors_battery()
        if bat is not None:
            on_battery = not bool(bat.power_plugged)
            battery_pct = round(float(bat.percent), 1)
    except Exception:
        pass

    fg_app = _os_mod.get_foreground_app_name()
    meeting_apps: list[str] = []
    if snap is not None:
        for p in snap.processes:
            lower = p.name.lower()
            if any(tok in lower for tok in MEETING_APP_TOKENS):
                if not p.idle or (fg_app and fg_app.lower() == lower):
                    if p.name not in meeting_apps:
                        meeting_apps.append(p.name)

    persisted_mode = active_mode or storage.get_setting("active_mode", "auto")
    if persisted_mode not in ("auto", "study", "meeting", "battery_saver"):
        persisted_mode = "auto"

    in_meeting = persisted_mode == "meeting" or len(meeting_apps) > 0
    return SystemContext(
        on_battery=on_battery,
        battery_pct=battery_pct,
        in_meeting=in_meeting,
        active_mode=persisted_mode,  # type: ignore[arg-type]
        foreground_app=fg_app,
        meeting_apps=meeting_apps,
    )


def evaluate_safe_fixes(
    snap: Snapshot,
    analysis: Analysis,
    diagnosis: Diagnosis | None = None,
    baseline: Baseline | None = None,
    context: SystemContext | None = None,
) -> ContextSuggestionSet:
    """Produce ranked, context-checked safe fix candidates (strictly internal; never recommends pause from RAM alone)."""
    ctx = context or detect_context(snap)
    abnormal_ram = baseline is not None and baseline.ready and snap.ram.used_pct > baseline.ram_used_p95 + 2.0

    if analysis.score >= 80 and not abnormal_ram:
        return ContextSuggestionSet(
            ts=snap.ts,
            no_action_needed=True,
            headline="Your PC is currently running well — no fixes are needed right now.",
            context=ctx,
            recommendations=[],
        )

    proc_by_pid = {p.pid: p for p in snap.processes}
    startup_by_id = {s.id: s for s in snap.startup}
    recs: list[Recommendation] = []

    for idx, cause in enumerate(analysis.causes):
        if cause.suggested_action == "none":
            continue

        blocked_by_ctx = False
        ctx_note: str | None = None
        utility = cause.impact

        if cause.kind == "process":
            try:
                pid = int(cause.id)
            except ValueError:
                continue
            proc = proc_by_pid.get(pid)
            if proc is None or proc.protected:
                continue

            # Rule: Never recommend pausing an application solely because it uses high memory;
            # pause only when truly inactive AND not in foreground/call.
            if cause.suggested_action == "suspend" and not proc.idle:
                continue

            if ctx.foreground_app and proc.name.lower() == ctx.foreground_app.lower():
                blocked_by_ctx = True
                ctx_note = f"{proc.name} is currently active in front of you, so Revive will not interrupt it."

            is_call_app = any(tok in proc.name.lower() for tok in MEETING_APP_TOKENS)
            if ctx.in_meeting and is_call_app and cause.suggested_action == "suspend":
                blocked_by_ctx = True
                ctx_note = f"{proc.name} appears to be part of an active call or meeting."

            if ctx.on_battery or ctx.active_mode == "battery_saver":
                utility += 0.08
                if not ctx_note:
                    ctx_note = "Prioritized because your laptop is running on battery."

            if baseline and baseline.ready:
                relevance = "Your computer has been working harder or holding less free memory than usual."
            else:
                relevance = "This background app is contributing to your computer's current workload."

            if cause.suggested_action == "suspend":
                expected = "Temporarily pausing may quiet background processor activity. It will not necessarily free memory."
                risk = "medium"
                conf = 0.82 if proc.idle else 0.55
                rev = "Revive can resume the app whenever needed if it is still open."
                clean_reason = f"An eligible {proc.name} background process appears inactive while still occupying system resources."
            else:
                expected = f"Lets foreground apps run smoothly while {proc.name} finishes in the background."
                risk = "low"
                conf = 0.88
                rev = "Revive can restore its normal priority afterward."
                clean_reason = f"{proc.name} is currently taking sustained processor attention."

            if blocked_by_ctx:
                utility = max(0.0, utility - 0.5)

            recs.append(
                Recommendation(
                    id=f"rec-{idx + 1}",
                    kind="process",
                    target=cause.id,
                    label=cause.label,
                    suggested_action=cause.suggested_action,
                    reason=clean_reason,
                    relevance=relevance,
                    expected_benefit=expected,
                    risk=risk,  # type: ignore[arg-type]
                    confidence=round(conf, 2),
                    reversibility=rev,
                    utility_score=round(min(1.0, utility), 3),
                    blocked_by_context=blocked_by_ctx,
                    context_note=ctx_note,
                )
            )

        elif cause.kind == "startup":
            item = startup_by_id.get(cause.id)
            if item is None or item.protected or is_startup_protected(item.name):
                continue
            relevance = "Launches automatically when you sign in to Windows."
            recs.append(
                Recommendation(
                    id=f"rec-{idx + 1}",
                    kind="startup",
                    target=cause.id,
                    label=cause.label,
                    suggested_action="disable_startup",
                    reason=f"{item.name} starts automatically every time Windows boots.",
                    relevance=relevance,
                    expected_benefit="Helps future sign-ins stay lighter by starting only when you open it.",
                    risk="low",
                    confidence=0.85,
                    reversibility="Revive can turn auto-start back on whenever you want.",
                    utility_score=round(min(1.0, utility), 3),
                    blocked_by_context=False,
                    context_note="Safe optional startup item.",
                )
            )

    recs.sort(key=lambda r: (0 if not r.blocked_by_context else 1, -r.utility_score))
    active_count = len([r for r in recs if not r.blocked_by_context])
    headline = (
        f"Found {active_count} safe suggestion(s) worth reviewing."
        if active_count > 0
        else "No new fixes are recommended right now."
    )
    return ContextSuggestionSet(
        ts=snap.ts,
        no_action_needed=active_count == 0,
        headline=headline,
        context=ctx,
        recommendations=recs,
    )


# Backwards-compatible internal alias for existing callers
advise = evaluate_safe_fixes
