"""Feature 3: Context-Aware Performance Advisor."""

from __future__ import annotations

import platform

import psutil

from core import storage
from core.whitelist import is_startup_protected
from schemas import (
    AdvisorReport,
    Analysis,
    Baseline,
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


def advise(
    snap: Snapshot,
    analysis: Analysis,
    diagnosis: Diagnosis | None = None,
    baseline: Baseline | None = None,
    context: SystemContext | None = None,
) -> AdvisorReport:
    """Produce ranked, evidence-based, context-aware performance recommendations."""
    ctx = context or detect_context(snap)
    abnormal_ram = baseline is not None and baseline.ready and snap.ram.used_pct > baseline.ram_used_p95 + 2.0

    if analysis.score >= 80 and not abnormal_ram:
        return AdvisorReport(
            ts=snap.ts,
            no_action_needed=True,
            headline=f"System is healthy ({analysis.score}/100) — no intervention necessary.",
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

            if ctx.foreground_app and proc.name.lower() == ctx.foreground_app.lower():
                blocked_by_ctx = True
                ctx_note = f"Blocked: {proc.name} is your active foreground window."

            is_call_app = any(tok in proc.name.lower() for tok in MEETING_APP_TOKENS)
            if ctx.in_meeting and is_call_app and cause.suggested_action == "suspend":
                blocked_by_ctx = True
                ctx_note = f"Protected by Meeting Guard: {proc.name} may be part of an active call."

            if ctx.on_battery or ctx.active_mode == "battery_saver":
                utility += 0.08
                if not ctx_note:
                    ctx_note = "Prioritized because laptop is on battery power."

            if baseline and baseline.ready:
                relevance = (
                    f"RAM is {snap.ram.used_pct}% vs personal baseline p50 {baseline.ram_used_p50}% "
                    f"(p95 {baseline.ram_used_p95}%)."
                )
            else:
                relevance = f"Contributes directly to current {analysis.bottleneck} diagnosis (score {analysis.score}/100)."

            if cause.suggested_action == "suspend":
                expected = f"May free ~{int(round(proc.rss_mb * 0.5))}–{int(round(proc.rss_mb * 0.8))} MB working set (estimated)."
                risk = "medium"
                conf = 0.82 if proc.idle else 0.55
                rev = "Fully reversible (Process.resume via Undo or shutdown cleanup)."
            else:
                expected = f"Yields CPU scheduling slices from {proc.name} ({proc.cpu_pct:.1f}% CPU) to foreground apps."
                risk = "low"
                conf = 0.88
                rev = "Fully reversible (restores exact original priority value)."

            if blocked_by_ctx:
                utility = max(0.0, utility - 0.5)

            recs.append(
                Recommendation(
                    id=f"rec-{idx + 1}",
                    kind="process",
                    target=cause.id,
                    label=cause.label,
                    suggested_action=cause.suggested_action,
                    reason=cause.reason,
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
            relevance = f"Auto-launches at login ({item.source}); {len(snap.startup)} total startup entries detected."
            recs.append(
                Recommendation(
                    id=f"rec-{idx + 1}",
                    kind="startup",
                    target=cause.id,
                    label=cause.label,
                    suggested_action="disable_startup",
                    reason=cause.reason,
                    relevance=relevance,
                    expected_benefit="Estimated ~2s faster sign-in and lower background RAM after reboot.",
                    risk="low",
                    confidence=0.85,
                    reversibility="Fully reversible (restores exact registry value or .desktop entry).",
                    utility_score=round(min(1.0, utility), 3),
                    blocked_by_context=False,
                    context_note="Safe non-critical startup item.",
                )
            )

    recs.sort(key=lambda r: (0 if not r.blocked_by_context else 1, -r.utility_score))
    headline = (
        f"Found {len([r for r in recs if not r.blocked_by_context])} safe, context-checked recommendation(s) "
        f"for {analysis.bottleneck}."
        if recs
        else "No safe actionable targets found under current context."
    )
    return AdvisorReport(
        ts=snap.ts,
        no_action_needed=len([r for r in recs if not r.blocked_by_context]) == 0,
        headline=headline,
        context=ctx,
        recommendations=recs,
    )
