"""PC Care — simplified fixes, grouped apps, live-verified changes, Automatic Care summary, and simple insights."""

from __future__ import annotations

import time
from collections import defaultdict

from core import actions as actions_mod, context as ctx_mod, pulse as pulse_mod, root_cause, storage, twin as twin_mod
from schemas import (
    ActionRecord,
    Analysis,
    AppProcessDetail,
    Baseline,
    GroupedAppSummary,
    Incident,
    MetricSample,
    PCCareAutomaticStatus,
    PCCareChangeItem,
    PCCareOverview,
    PCCareSuggestion,
    PerformanceInsightItem,
    ProcessInfo,
    RecoveryRecord,
    SelfHealPolicy,
    SimpleInsightsReport,
    Snapshot,
    VerifyReport,
)

# Plain-language protected descriptions required for key Windows components
_PROTECTED_DESCRIPTIONS: tuple[tuple[tuple[str, ...], str, str], ...] = (
    (
        ("memcompression", "memory compression"),
        "Windows Memory Compression",
        "An important Windows memory-management component. Revive will not modify it.",
    ),
    (
        ("explorer.exe", "explorer"),
        "Windows Explorer",
        "Manages your desktop, taskbar, and open folders. Revive leaves it untouched.",
    ),
    (
        ("msmpeng", "defender", "securityhealth", "nissrv"),
        "Microsoft Defender",
        "Provides built-in security protection for your computer. Revive will never interfere with it.",
    ),
    (
        ("dwm.exe",),
        "Desktop Window Manager",
        "Draws open windows and animations cleanly on screen. Revive keeps it protected.",
    ),
    (
        ("system", "registry", "smss", "csrss", "lsass", "services", "wininit", "winlogon", "svchost"),
        "Windows Core Service",
        "An essential Windows system component. Revive protects it from changes.",
    ),
)

_FRIENDLY_APP_NAMES: dict[str, str] = {
    "chrome.exe": "Google Chrome",
    "msedge.exe": "Microsoft Edge",
    "firefox.exe": "Firefox",
    "teams.exe": "Microsoft Teams",
    "ms-teams.exe": "Microsoft Teams",
    "spotify.exe": "Spotify",
    "discord.exe": "Discord",
    "code.exe": "Visual Studio Code",
    "onedrive.exe": "Microsoft OneDrive",
    "zoom.exe": "Zoom",
    "slack.exe": "Slack",
    "python.exe": "Python Background Task",
    "revive": "Revive Monitor",
}


def friendly_app_name(raw_name: str) -> str:
    """Return a clean human-friendly display name without technical suffixes where clear."""
    low = (raw_name or "").strip().lower()
    for tokens, clean_label, _desc in _PROTECTED_DESCRIPTIONS:
        if any(tok in low for tok in tokens):
            return clean_label
    if low in _FRIENDLY_APP_NAMES:
        return _FRIENDLY_APP_NAMES[low]
    if low.endswith(".exe") and len(raw_name) > 4:
        stem = raw_name[:-4]
        return stem[:1].upper() + stem[1:]
    return raw_name or "Background App"


def explain_protected_component(raw_name: str) -> str:
    """Return a plain-language reason why Windows/Revive keeps an item protected."""
    low = (raw_name or "").strip().lower()
    for tokens, _label, desc in _PROTECTED_DESCRIPTIONS:
        if any(tok in low for tok in tokens):
            return desc
    return "An important system or Revive component. Revive will not modify it."


def _cpu_activity_label(cpu_pct: float | None) -> str:
    if cpu_pct is None:
        return "Low"
    if cpu_pct >= 25.0:
        return "High"
    if cpu_pct >= 5.0:
        return "Moderate"
    return "Low"


def _fmt_mb(mb: float | None) -> str:
    if mb is None:
        return "Not available"
    return f"{int(round(mb)):,} MB"


def build_grouped_apps(snap: Snapshot | None, *, simulate: bool = False) -> list[GroupedAppSummary]:
    """Group processes by app reliably without double-counting memory, keeping details inspectable."""
    if snap is None or not snap.processes:
        return []

    by_key: dict[str, list[ProcessInfo]] = defaultdict(list)
    for proc in snap.processes:
        # Reliable grouping key: protected items keep distinct identity tokens or normalized group_key
        key = (proc.group_key or root_cause._normalize_app_token(proc.name) or proc.name.lower()).lower()
        by_key[key].append(proc)

    groups: list[GroupedAppSummary] = []
    for key, members in by_key.items():
        # Combine non-overlapping process private/working-set RSS sums cleanly (no double-counting same PID)
        seen_pids: set[int] = set()
        unique_members: list[ProcessInfo] = []
        for m in members:
            if m.pid not in seen_pids:
                seen_pids.add(m.pid)
                unique_members.append(m)

        comb_rss = round(sum(p.rss_mb for p in unique_members), 1)
        comb_cpu = round(sum(p.cpu_pct for p in unique_members), 1)
        all_prot = all(p.protected for p in unique_members)
        rep = max(unique_members, key=lambda p: p.rss_mb)
        disp = friendly_app_name(rep.name)
        prot_reason = explain_protected_component(rep.name) if all_prot else ""

        if all_prot:
            note = prot_reason
            status_summary = "Protected"
        elif len(unique_members) > 1:
            note = f"Combined across {len(unique_members)} related {disp} processes so total memory is not hidden."
            status_summary = "Can be reviewed"
        else:
            note = f"One {disp} process currently active."
            status_summary = "Can be reviewed"

        details: list[AppProcessDetail] = []
        for p in sorted(unique_members, key=lambda item: item.rss_mb, reverse=True):
            p_prot_reason = explain_protected_component(p.name) if p.protected else ""
            p_notes = (
                p_prot_reason
                if p.protected
                else ("Currently inactive in the background." if p.idle else "Actively running right now.")
            )
            details.append(
                AppProcessDetail(
                    pid=p.pid,
                    name=friendly_app_name(p.name),
                    memory_mb=round(p.rss_mb, 1),
                    memory_label=_fmt_mb(p.rss_mb),
                    cpu_activity=_cpu_activity_label(p.cpu_pct),  # type: ignore[arg-type]
                    idle=bool(p.idle),
                    protected=bool(p.protected),
                    protected_reason=p_prot_reason,
                    can_close=not p.protected and not simulate,
                    can_pause=not p.protected and bool(p.idle),
                    can_lower_priority=not p.protected and not bool(p.idle),
                    notes=p_notes,
                )
            )

        groups.append(
            GroupedAppSummary(
                app_key=key,
                display_name=disp,
                process_count=len(unique_members),
                combined_memory_mb=comb_rss,
                combined_memory_label=_fmt_mb(comb_rss),
                cpu_activity=_cpu_activity_label(comb_cpu),  # type: ignore[arg-type]
                grouping_note=note,
                protected=all_prot,
                protected_reason=prot_reason,
                status_summary=status_summary,
                processes=details,
            )
        )

    groups.sort(key=lambda g: (0 if not g.protected else 1, -g.combined_memory_mb))
    return groups[:12]


def build_automatic_care_status(policy: SelfHealPolicy) -> PCCareAutomaticStatus:
    """Translate internal policy flags into plain-language Automatic Care status & promises."""
    if policy.enabled:
        headline = "Automatic Care — ON"
        desc = "Revive can automatically apply allowed background fixes within safety limits."
    else:
        headline = "Automatic Care — OFF"
        desc = "Automatic changes are disabled. You can still review and approve individual fixes."

    perms = [
        {
            "key": "allow_suspend_idle",
            "label": "Pause eligible inactive apps",
            "allowed": bool(policy.allow_suspend_idle),
            "status_text": "Allowed when Automatic Care is ON" if policy.allow_suspend_idle else "Not allowed",
        },
        {
            "key": "allow_lower_priority",
            "label": "Reduce background app priority",
            "allowed": bool(policy.allow_lower_priority),
            "status_text": "Allowed when Automatic Care is ON" if policy.allow_lower_priority else "Not allowed",
        },
    ]
    promises = [
        "Important Windows processes are protected.",
        "Revive avoids interrupting detected meetings.",
        "Only a limited number of automatic changes can happen in one cycle.",
        "Supported changes can be restored if verification detects a problem and recovery is enabled.",
        "Startup changes always require manual approval.",
        "Closing applications always requires manual confirmation.",
        "You can turn Automatic Care OFF at any time.",
    ]
    return PCCareAutomaticStatus(
        enabled=bool(policy.enabled),
        auto_restore_on_regression=bool(policy.auto_rollback_on_regression),
        allow_pause_inactive=bool(policy.allow_suspend_idle),
        allow_lower_priority=bool(policy.allow_lower_priority),
        status_headline=headline,
        status_description=desc,
        permissions=perms,
        safety_promises=promises,
    )


def _friendly_restore_label(action_type: str) -> str | None:
    if action_type == "suspend":
        return "Resume App"
    if action_type == "lower_priority":
        return "Restore Previous Priority"
    if action_type == "disable_startup":
        return "Restore Startup Setting"
    return None


def _friendly_change_copy(rec: ActionRecord) -> tuple[str, str, str]:
    """Return (app_name, title, description) without raw internal IDs or jargon."""
    raw_name = str(rec.before.get("name") or rec.before.get("proc_name") or rec.target or "Application")
    app = friendly_app_name(raw_name)
    if rec.type == "disable_startup":
        return app, f"{app}", "Stopped launching automatically when Windows starts."
    if rec.type == "suspend":
        return app, f"{app}", "Background process temporarily paused."
    if rec.type == "lower_priority":
        return app, f"{app}", "Gave other foreground applications more processor attention."
    if rec.type == "close_application":
        return app, f"{app}", "Asked the application window to close safely."
    return app, app, rec.message


def build_changes_made(actions: list[ActionRecord], *, simulate: bool = False) -> list[PCCareChangeItem]:
    """Verify current OS/simulated target state before offering restoration buttons."""
    items: list[PCCareChangeItem] = []
    for rec in reversed(actions[-25:]):
        app, title, desc = _friendly_change_copy(rec)
        src_label = "Automatic Care" if rec.source == "self_heal" else ("Automatic recovery" if rec.source == "regression_rollback" else "Approved manually")

        status = rec.status
        can_restore = False
        reason: str | None = None
        restore_lbl = _friendly_restore_label(rec.type)

        if rec.status == "undone":
            status_label = "Restored"
            status_note = "Restored to its earlier setting."
        elif rec.status == "failed":
            status_label = "Not applied"
            status_note = rec.message or "The action could not be completed safely."
        elif rec.type == "close_application":
            status = "no_longer_reversible"
            status_label = "No longer reversible"
            status_note = "Closing an application cannot be undone."
            restore_lbl = None
        elif simulate:
            status_label = "Applied"
            status_note = f"{src_label} · Verified in preview session"
            can_restore = True
        else:
            check = actions_mod.verify_action_target_state(rec)
            state_key = str(check["state"])
            if state_key == "applied" and check["can_restore"]:
                status = "applied"
                status_label = "Applied"
                status_note = f"{src_label} · Current state verified"
                can_restore = True
            elif state_key == "no_longer_reversible":
                status = "no_longer_reversible"
                status_label = "No longer reversible"
                status_note = str(check["reason"] or "This setting or process has already changed.")
                restore_lbl = None
            else:
                status = "unverified"
                status_label = "Current state could not be verified"
                status_note = str(check["reason"] or "Windows did not allow verifying current state.")
                restore_lbl = None

        items.append(
            PCCareChangeItem(
                id=rec.id,
                ts=rec.ts,
                app_name=app,
                title=title,
                description=desc if rec.status == "applied" else status_note,
                source_label=src_label,
                status=status,  # type: ignore[arg-type]
                status_label=status_label,
                status_note=status_note,
                action_type=rec.type,
                target=rec.target,
                restore_label=restore_lbl,
                can_restore=can_restore,
                restore_unavailable_reason=None if can_restore else status_note,
            )
        )
    return items


def build_pc_care_overview(
    *,
    snap: Snapshot | None,
    analysis: Analysis | None,
    baseline: Baseline | None,
    policy: SelfHealPolicy,
    actions: list[ActionRecord],
    active_mode: str | None = None,
    latest_verify: VerifyReport | None = None,
    latest_recovery: RecoveryRecord | None = None,
    simulated: bool = False,
) -> PCCareOverview:
    """Assemble all 5 ordered sections of PC Care without technical clutter."""
    now = int(time.time())
    auto_status = build_automatic_care_status(policy)
    apps = build_grouped_apps(snap, simulate=simulated)
    changes = build_changes_made(actions, simulate=simulated)

    suggestions: list[PCCareSuggestion] = []
    if snap is not None and analysis is not None:
        diag = root_cause.build_diagnosis(snap, analysis, baseline=baseline)
        ctx = ctx_mod.detect_context(snap, active_mode=active_mode)
        cand = ctx_mod.evaluate_safe_fixes(snap, analysis, diagnosis=diag, baseline=baseline, context=ctx)
        for idx, rec in enumerate(cand.recommendations):
            if rec.blocked_by_context:
                continue
            if rec.suggested_action not in ("suspend", "lower_priority", "disable_startup"):
                continue
            if pulse_mod.PULSE_MONITOR.is_suggestion_skipped(rec.suggested_action, rec.target, now_ts=now):
                continue

            app = friendly_app_name(rec.label)
            if rec.suggested_action == "suspend":
                title = f"{app} — Background activity"
                noticed = f"An eligible {app} background process appears inactive while using system resources."
                rec_fix = "Pause this background process temporarily."
                why_help = "It may reduce background processor activity."
                before_cont = "Pausing may interrupt downloads, media playback or other background tasks. It will not necessarily free memory."
                what_happen = f"{app}'s selected background process will be temporarily paused."
                interruptions = ["Background downloads.", "Media playback.", "Other background activity."]
                rev_note = "Revive can resume the process if it is still available and its identity is verified."
            elif rec.suggested_action == "lower_priority":
                title = f"{app} — Background workload"
                noticed = f"{app} is busy in the background while you may want other windows to stay responsive."
                rec_fix = "Give other applications more attention."
                why_help = "Lets your active windows respond faster without closing the app."
                before_cont = "Background tasks inside this app may finish slightly slower while active windows get priority."
                what_happen = f"{app}'s background priority will be lowered gently."
                interruptions = ["Heavy background tasks inside this app may take a little longer."]
                rev_note = "Revive can restore its original priority at any time."
            else:
                title = f"{app} — Starts at sign-in"
                noticed = f"{app} is configured to open automatically every time Windows starts."
                rec_fix = "Stop automatic startup at sign-in."
                why_help = "Helps Windows feel lighter when you turn on your computer."
                before_cont = "The app will not open automatically next time you restart, though you can still launch it normally."
                what_happen = f"{app} will be removed from automatic Windows startup."
                interruptions = ["You will need to open the app manually if you want to use it after restarting."]
                rev_note = "Revive can restore the startup setting any time."

            suggestions.append(
                PCCareSuggestion(
                    suggestion_id=f"care-{rec.suggested_action}-{rec.target}-{idx}",
                    app_name=app,
                    title=title,
                    what_we_noticed=noticed,
                    recommended_fix=rec_fix,
                    why_this_may_help=why_help,
                    before_you_continue=before_cont,
                    what_will_happen=what_happen,
                    interruption_items=interruptions,
                    reversible=True,
                    reversibility_note=rev_note,
                    action_type=rec.suggested_action,  # type: ignore[arg-type]
                    target=rec.target,
                    risk=rec.risk,
                )
            )

    if snap is None or analysis is None:
        headline = "Ready to check your computer"
        summary = "Click Check for Fixes to inspect your current apps and startup settings safely."
        tone = "ok"
    elif suggestions:
        headline = "Attention needed" if analysis.score < 60 else "Some safe improvements are available"
        summary = "Revive found background activity worth reviewing below. Nothing changes unless you approve."
        tone = "danger" if analysis.score < 50 else "warn"
    elif analysis.score < 80:
        headline = "Your computer is under moderate load"
        summary = "Your active applications are keeping things busy, and no disruptive background fix is needed right now."
        tone = "warn"
    else:
        headline = "Your PC is currently healthy"
        summary = "No new fixes are currently recommended. Revive is monitoring your system."
        tone = "ok"

    ver_status = ""
    if latest_recovery is not None:
        if latest_recovery.verification_outcome == "Improved":
            ver_status = "Verification checked the system after your last change and observed an improvement."
        elif latest_recovery.verification_outcome in ("Unchanged", "No Measurable Change"):
            ver_status = "Revive checked the system after your last change and did not detect a clear improvement yet."
        elif latest_recovery.verification_outcome == "Worsened":
            ver_status = "Revive noticed slower performance after the last change and flagged it for review."
        else:
            ver_status = latest_recovery.verification_outcome
    elif latest_verify is not None:
        if latest_verify.outcome == "Improved":
            ver_status = "After re-checking your computer, available memory or responsiveness improved."
        elif latest_verify.outcome == "Unchanged":
            ver_status = "We did not detect a clear improvement after the recent change."
        elif latest_verify.outcome == "Worsened":
            ver_status = "We noticed a problem after the change. Consider restoring it safely below."
        else:
            ver_status = "The result could not be verified reliably right now."

    return PCCareOverview(
        generated_ts=now,
        headline=headline,
        summary=summary,
        tone=tone,  # type: ignore[arg-type]
        automatic_care=auto_status,
        suggestions=suggestions,
        apps=apps,
        startup_apps=list(snap.startup) if snap else [],
        changes_made=changes,
        verification_status=ver_status,
        simulated=simulated,
    )


def build_simple_insights(
    *,
    samples: list[MetricSample],
    baseline: Baseline | None,
    incidents: list[Incident],
    snap: Snapshot | None,
    analysis: Analysis | None,
    simulated: bool = False,
) -> SimpleInsightsReport:
    """Plain-language answer to 'How has my computer been performing?' and 'Your PC's Usual Performance'."""
    now = int(time.time())
    ordered = sorted(samples, key=lambda s: s.ts)
    cnt = len(ordered)
    ready = bool(baseline and baseline.ready and cnt >= twin_mod.MIN_BASELINE_SAMPLES)

    if cnt == 0:
        learning_state = "learning"
        learning_label = "Learning your computer"
        learning_desc = "Revive is still learning your computer's usual performance. More observations are needed before it can identify unusual behaviour reliably."
    elif not ready:
        learning_state = "learning"
        learning_label = "Understanding its usual performance"
        learning_desc = "Revive is still collecting 5-second observations to learn what normal looks like on your computer."
    else:
        latest = ordered[-1]
        unusual = (
            latest.ram_used_pct > max(84.0, baseline.ram_used_p95 + 2.0)
            or latest.cpu_pct > max(80.0, baseline.cpu_p95 + 5.0)
            or (analysis is not None and analysis.score < 65)
        )
        if unusual:
            learning_state = "unusual"
            learning_label = "Unusual behaviour detected"
            learning_desc = "Your computer is currently working harder or holding less free memory than its usual pattern."
        else:
            learning_state = "healthy"
            learning_label = "Monitoring your computer"
            learning_desc = "Your computer matches its usual performance pattern cleanly."

    # Plain-language comparison rows without P50 / P95 / % clutter
    comparison: list[dict[str, str]] = []
    if ready and baseline and ordered:
        cur = ordered[-1]
        mem_status = (
            "Lower free memory than usual"
            if cur.ram_used_pct > max(82.0, baseline.ram_used_p95)
            else "Matches your usual pattern"
        )
        cpu_status = (
            "Working harder than usual"
            if cur.cpu_pct > max(75.0, baseline.cpu_p95 + 4.0)
            else "Calm and normal"
        )
        comparison.append({"area": "Available Memory", "summary": mem_status})
        comparison.append({"area": "Processor Effort", "summary": cpu_status})
        if cur.paging_source == "unavailable":
            comparison.append({"area": "Storage Memory Overflow", "summary": "Not available"})
        else:
            pag_val = (cur.sin_per_s or 0.0) + (cur.sout_per_s or 0.0)
            comparison.append(
                {
                    "area": "Storage Memory Overflow",
                    "summary": "Heavy spillover onto drive" if pag_val > max(40.0, baseline.paging_p95 * 1.2) else "Minimal / Normal",
                }
            )
    else:
        comparison.append({"area": "Usual Pattern", "summary": "Still learning from 5-second checks"})

    insights_list: list[PerformanceInsightItem] = []
    if cnt < twin_mod.MIN_BASELINE_SAMPLES:
        insights_list.append(
            PerformanceInsightItem(
                title="Still learning what is normal for your PC",
                summary="Revive needs a short sequence of 5-second background checks before deciding whether your computer is slower than usual.",
                tone="info",
                evidence_basis="Collected fewer than 5 background observations so far.",
            )
        )
    else:
        recent = ordered[-4:]
        high_ram_cnt = sum(1 for s in recent if s.ram_used_pct >= 84.0)
        high_cpu_cnt = sum(1 for s in recent if s.cpu_pct >= 80.0)
        if len(recent) >= 3 and ordered[-1].ram_used_pct - ordered[0].ram_used_pct >= 8.0:
            insights_list.append(
                PerformanceInsightItem(
                    title="Available memory has been decreasing",
                    summary="Open apps have steadily used more memory over recent checks. Reviewing memory-heavy apps in PC Care can help.",
                    tone="warn",
                    evidence_basis="Observed downward trend in available memory across consecutive 5-second samples.",
                )
            )
        if high_ram_cnt >= 3 or high_cpu_cnt >= 3:
            insights_list.append(
                PerformanceInsightItem(
                    title="Your computer has been working harder than usual",
                    summary="Recent observations show sustained pressure rather than just a one-second spike.",
                    tone="warn",
                    evidence_basis="Sustained elevated readings across consecutive 5-second observations.",
                )
            )
        if len(incidents) >= 2:
            insights_list.append(
                PerformanceInsightItem(
                    title="A performance issue has occurred repeatedly",
                    summary="Similar slowdown moments appeared multiple times in your history.",
                    tone="warn",
                    evidence_basis="Multiple slowdown events recorded in your local history.",
                )
            )
        if not insights_list:
            insights_list.append(
                PerformanceInsightItem(
                    title="Your computer has been running normally",
                    summary="Recent observations stay within your usual everyday range and no unusual activity was detected.",
                    tone="ok",
                    evidence_basis="Latest observations align with stored historical range.",
                )
            )

    if len(insights_list) == 1 and insights_list[0].tone != "ok":
        pass
    elif not incidents and all(i.tone == "ok" for i in insights_list):
        insights_list.append(
            PerformanceInsightItem(
                title="No unusual activity has been detected",
                summary="Revive has not recorded repeated slowdown events on this computer.",
                tone="ok",
                evidence_basis="Zero slowdown events triggered across recent history.",
            )
        )

    headline = insights_list[0].title
    summary = insights_list[0].summary
    labels = [time.strftime("%H:%M:%S", time.localtime(s.ts)) for s in ordered[-16:]]
    mem_series = [round(s.ram_used_pct, 1) for s in ordered[-16:]]
    cpu_series = [round(s.cpu_pct, 1) for s in ordered[-16:]]

    return SimpleInsightsReport(
        generated_ts=now,
        headline=headline,
        summary=summary,
        learning_state=learning_state,  # type: ignore[arg-type]
        learning_label=learning_label,
        learning_description=learning_desc,
        sample_count=cnt,
        usual_comparison=comparison,
        insights=insights_list,
        trend_labels=labels,
        memory_series=mem_series,
        processor_series=cpu_series,
        simulated=simulated,
    )
