"""Smart Pulse — Revive's background PC health companion, sustained condition detector, cooldown & snooze manager."""

from __future__ import annotations

import threading
import time
from typing import Any

from core import predict as predict_mod, root_cause
from schemas import (
    Analysis,
    Baseline,
    MetricSample,
    ProcessInfo,
    SmartPulseAlert,
    SmartPulseStatus,
    Snapshot,
)

# Deterministic sustained thresholds (explicit & explainable; never reacts to 1 noisy spike)
MIN_HISTORY_FOR_USUAL = 5
MIN_HISTORY_FOR_TREND = 4
SUSTAINED_CONSECUTIVE_SAMPLES = 3
ALERT_COOLDOWN_SECONDS = 600
DEFAULT_SNOOZE_MINUTES = 30
SKIP_COOLDOWN_SECONDS = 1800

MEMORY_HIGH_FLOOR_PCT = 84.0
CPU_HIGH_FLOOR_PCT = 80.0
SCORE_STRAINED_FLOOR = 65


class SmartPulseMonitor:
    """Thread-safe deterministic Smart Pulse detector + notification cooldown/snooze controller."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.paused: bool = False
        self.widget_visible: bool = True
        self.tray_last_seen_ts: int = 0
        self.snoozed_until_ts: int | None = None
        self.snoozed_kind: str | None = None
        self.dismissed_kind: str | None = None
        self.dismissed_at_ts: int = 0
        self.last_alert_ts_by_kind: dict[str, int] = {}
        self.active_alert: SmartPulseAlert | None = None
        self.skipped_targets: dict[str, int] = {}
        self._last_condition_key: str | None = None

    def reset_for_tests(self) -> None:
        """Reset all in-memory state cleanly for isolated unit tests."""
        with self._lock:
            self.paused = False
            self.widget_visible = True
            self.tray_last_seen_ts = 0
            self.snoozed_until_ts = None
            self.snoozed_kind = None
            self.dismissed_kind = None
            self.dismissed_at_ts = 0
            self.last_alert_ts_by_kind.clear()
            self.active_alert = None
            self.skipped_targets.clear()
            self._last_condition_key = None

    def mark_tray_heartbeat(self) -> None:
        with self._lock:
            self.tray_last_seen_ts = int(time.time())

    def is_tray_active(self, now_ts: int | None = None) -> bool:
        now = now_ts if now_ts is not None else int(time.time())
        with self._lock:
            return self.tray_last_seen_ts > 0 and (now - self.tray_last_seen_ts) <= 20

    def set_widget_visible(self, visible: bool) -> bool:
        with self._lock:
            self.widget_visible = bool(visible)
            return self.widget_visible

    def set_paused(self, paused: bool) -> bool:
        with self._lock:
            self.paused = bool(paused)
            return self.paused

    def snooze(self, minutes: int = DEFAULT_SNOOZE_MINUTES, now_ts: int | None = None) -> int:
        """Pause repeat popups without marking the underlying issue resolved."""
        now = now_ts if now_ts is not None else int(time.time())
        until = now + max(1, int(minutes)) * 60
        with self._lock:
            self.snoozed_until_ts = until
            if self.active_alert is not None:
                self.snoozed_kind = self.active_alert.kind
                self.active_alert = self.active_alert.model_copy(
                    update={"snoozed": True, "snoozed_until_ts": until}
                )
            return until

    def dismiss_alert(self, now_ts: int | None = None) -> None:
        """Dismiss current notification banner cleanly without hiding active underlying facts."""
        now = now_ts if now_ts is not None else int(time.time())
        with self._lock:
            if self.active_alert is not None:
                self.dismissed_kind = self.active_alert.kind
                self.dismissed_at_ts = now
                self.active_alert = self.active_alert.model_copy(update={"dismissed": True})

    def skip_suggestion(self, action_type: str, target: str, now_ts: int | None = None) -> None:
        """Temporarily hide a skipped PC Care suggestion so Revive stops nagging on it."""
        now = now_ts if now_ts is not None else int(time.time())
        with self._lock:
            self.skipped_targets[f"{action_type}:{target}"] = now + SKIP_COOLDOWN_SECONDS

    def is_suggestion_skipped(self, action_type: str, target: str, now_ts: int | None = None) -> bool:
        now = now_ts if now_ts is not None else int(time.time())
        with self._lock:
            exp = self.skipped_targets.get(f"{action_type}:{target}")
            if exp is None:
                return False
            if now >= exp:
                self.skipped_targets.pop(f"{action_type}:{target}", None)
                return False
            return True

    def clear_skip_all(self) -> None:
        with self._lock:
            self.skipped_targets.clear()

    def _top_contributing_apps(self, snap: Snapshot | None, baseline: Baseline | None, analysis: Analysis | None, kind: str) -> list[str]:
        apps: list[str] = []
        if snap is not None and snap.processes:
            non_prot = [p for p in snap.processes if not p.protected]
            if kind == "cpu_pressure":
                non_prot.sort(key=lambda p: p.cpu_pct, reverse=True)
            else:
                non_prot.sort(key=lambda p: p.rss_mb, reverse=True)
            # Deduplicate friendly app names
            diag = root_cause.build_diagnosis(snap, analysis, baseline=baseline) if analysis else None
            if diag and diag.causal_groups:
                for g in diag.causal_groups:
                    if not g.protected and g.display_name not in apps:
                        apps.append(g.display_name)
                    if len(apps) >= 3:
                        break
            if not apps:
                for p in non_prot:
                    if p.name not in apps:
                        apps.append(p.name)
                    if len(apps) >= 3:
                        break
        elif baseline and baseline.top_memory_apps:
            apps.extend(baseline.top_memory_apps[:3])
        return apps

    def evaluate(
        self,
        *,
        samples: list[MetricSample],
        baseline: Baseline | None,
        snap: Snapshot | None = None,
        analysis: Analysis | None = None,
        monitoring_running: bool = True,
        simulated: bool = False,
        now_ts: int | None = None,
    ) -> SmartPulseStatus:
        """Evaluate sustained system behaviour deterministically without reacting to a single noisy spike."""
        now = now_ts if now_ts is not None else int(time.time())
        ordered = sorted(samples, key=lambda s: s.ts)
        cnt = len(ordered)
        sufficient_history = bool(baseline and baseline.ready and cnt >= MIN_HISTORY_FOR_USUAL)

        # Learning state summary
        if cnt < MIN_HISTORY_FOR_USUAL or not sufficient_history:
            learning_state = "learning"
            learning_label = "Monitoring" if cnt >= 2 else "Learning your computer"
        else:
            learning_state = "healthy"
            learning_label = "Healthy"

        # 1. Predictive check ONLY when sufficient data exists (>=4 samples) & good fit
        pred_warn: str | None = None
        pred_why: str | None = None
        pred_next: str | None = None
        pred_uncertain = False
        if cnt >= MIN_HISTORY_FOR_TREND:
            pred = predict_mod.build_forecast(ordered, device_id=baseline.device_id if baseline else "local", simulated=simulated)
            ram_f = next((f for f in pred.forecasts if f.metric == "ram_used_pct"), None)
            cpu_f = next((f for f in pred.forecasts if f.metric == "cpu_pct"), None)
            if pred.sufficient_data and pred.pressure_rising:
                # Guard against 1-sample tail spikes skewing OLS: require at least 2 recent climbing/elevated samples
                ram_mid = baseline.ram_used_p50 if (baseline and baseline.ready) else 65.0
                cpu_mid = baseline.cpu_p50 if (baseline and baseline.ready) else 45.0
                ram_recent_up = sum(1 for s in ordered[-3:] if s.ram_used_pct >= ram_mid + 8.0) >= 2
                cpu_recent_up = sum(1 for s in ordered[-3:] if s.cpu_pct >= cpu_mid + 12.0) >= 2
                reliable_ram = bool(ram_f and ram_f.trend == "rising" and (ram_f.r_squared or 0.0) >= 0.35 and ram_recent_up)
                reliable_cpu = bool(cpu_f and cpu_f.trend == "rising" and (cpu_f.r_squared or 0.0) >= 0.35 and cpu_recent_up)
                if reliable_ram:
                    pred_warn = "Your computer may become slower if the current memory pressure continues."
                    pred_why = "Available memory has been decreasing across recent observations."
                    pred_next = "Review applications using the most memory."
                elif reliable_cpu:
                    pred_warn = "Your computer may feel sluggish if heavy processor demand continues."
                    pred_why = "Processor activity has been climbing steadily across recent observations."
                    pred_next = "Review background applications in PC Care."
                else:
                    pred_uncertain = True

        # 2. Sustained condition detection (requires >=3 consecutive recent observations)
        recent = ordered[-SUSTAINED_CONSECUTIVE_SAMPLES:] if cnt >= SUSTAINED_CONSECUTIVE_SAMPLES else []
        ram_ceiling = max(MEMORY_HIGH_FLOOR_PCT, (baseline.ram_used_p95 + 2.0) if (baseline and baseline.ready) else MEMORY_HIGH_FLOOR_PCT)
        cpu_ceiling = max(CPU_HIGH_FLOOR_PCT, (baseline.cpu_p95 + 5.0) if (baseline and baseline.ready) else CPU_HIGH_FLOOR_PCT)

        sustained_ram = len(recent) == SUSTAINED_CONSECUTIVE_SAMPLES and all(s.ram_used_pct >= ram_ceiling for s in recent)
        sustained_cpu = len(recent) == SUSTAINED_CONSECUTIVE_SAMPLES and all(s.cpu_pct >= cpu_ceiling for s in recent)
        sustained_score_drop = len(recent) == SUSTAINED_CONSECUTIVE_SAMPLES and all(
            (s.score is not None and s.score < SCORE_STRAINED_FLOOR) for s in recent
        )

        # Also respect immediate severe startup clutter after a user scan, without pretending a runtime slowdown
        startup_heavy = False
        if snap is not None:
            non_prot_startup = [s for s in snap.startup if not s.protected]
            if len(non_prot_startup) > 5 and not sustained_ram and not sustained_cpu and cnt >= MIN_HISTORY_FOR_USUAL:
                startup_heavy = True

        detected_kind: str | None = None
        detected_headline = ""
        detected_msg = ""
        detected_why = ""
        detected_step = ""
        detected_hint = ""
        detected_interruption = ""
        status_tone = "ok"

        if sustained_ram or (sustained_score_drop and snap and snap.ram.used_pct >= MEMORY_HIGH_FLOOR_PCT):
            detected_kind = "memory_pressure"
            detected_headline = "Your computer may become slower"
            detected_msg = "Several applications are competing for memory. Your available memory has remained low across recent checks."
            detected_why = "When free memory runs low over multiple checks, Windows starts shuffling information to storage, making switching apps feel sluggish."
            detected_step = "Review the applications currently using the most memory in PC Care."
            detected_hint = "Pause an eligible inactive background app or adjust background apps safely."
            detected_interruption = "Active work is protected; only optional background steps will be suggested after your review."
            status_tone = "danger" if ordered[-1].ram_used_pct >= 90.0 else "warn"
        elif sustained_cpu or sustained_score_drop:
            detected_kind = "cpu_pressure"
            detected_headline = "Your processor is working harder than usual"
            detected_msg = "Background tasks have kept your processor busy across recent observations."
            detected_why = "When multiple tasks compete for processor attention continuously, open windows respond slower."
            detected_step = "Open PC Care to see which background apps are busy and review safe options."
            detected_hint = "Give foreground apps more attention by lowering background priority cleanly."
            detected_interruption = "You can review exact details first and restore normal priority any time."
            status_tone = "danger" if (ordered and ordered[-1].cpu_pct >= 90.0) else "warn"
        elif pred_warn is not None and cnt >= MIN_HISTORY_FOR_USUAL:
            detected_kind = "predictive_warning"
            detected_headline = "Your computer may become slower soon"
            detected_msg = pred_warn
            detected_why = pred_why or "Recent observations show steady pressure buildup."
            detected_step = pred_next or "Review what is happening in PC Care."
            detected_hint = "Check Suggested Fixes or heavy apps before pressure builds further."
            detected_interruption = "Nothing changes automatically unless you approve a fix."
            status_tone = "warn"
        elif startup_heavy:
            detected_kind = "startup_heavy"
            detected_headline = "Extra apps launch when Windows starts"
            detected_msg = "Several optional applications are set to start automatically when you sign in."
            detected_why = "Auto-starting background launchers can occupy memory even before you use them."
            detected_step = "Review your Startup Applications in PC Care when convenient."
            detected_hint = "Disable optional auto-start items cleanly with one click; reversible any time."
            detected_interruption = "Only affects future sign-ins; you can still open those apps anytime."
            status_tone = "warn"

        with self._lock:
            is_paused = self.paused
            tray_on = self.tray_last_seen_ts > 0 and (now - self.tray_last_seen_ts) <= 20
            widget_vis = self.widget_visible

            # Expired snooze cleanup
            if self.snoozed_until_ts is not None and now >= self.snoozed_until_ts:
                self.snoozed_until_ts = None
                self.snoozed_kind = None

            if detected_kind is None:
                # Underlying issue resolved -> clear active alert cleanly
                self.active_alert = None
                self._last_condition_key = None
                self.dismissed_kind = None
                if is_paused:
                    tone = "paused"
                    hl = "Monitoring is paused"
                    sm = "Resume Smart Pulse whenever you want Revive to watch for sustained slowdowns again."
                elif not sufficient_history:
                    tone = "learning"
                    hl = "Learning your computer"
                    sm = "Revive is still learning your computer's usual performance. More observations are needed before it can identify unusual behaviour reliably."
                else:
                    tone = "ok"
                    hl = "Your computer is doing well"
                    sm = "No sustained slowdown or memory pressure detected right now."
                    learning_state = "healthy"
                    learning_label = "Healthy"

                return SmartPulseStatus(
                    generated_ts=now,
                    monitoring_active=monitoring_running and not is_paused,
                    paused=is_paused,
                    interval_s=5.0,
                    learning_state=learning_state,  # type: ignore[arg-type]
                    learning_label=learning_label,
                    status_tone=tone,  # type: ignore[arg-type]
                    headline=hl,
                    summary=sm,
                    sample_count=cnt,
                    sufficient_history=sufficient_history,
                    active_alert=None,
                    predictive_warning=None,
                    predictive_why=None,
                    predictive_next_step=None,
                    predictive_uncertain=pred_uncertain,
                    widget_visible=widget_vis,
                    tray_active=tray_on,
                    simulated=simulated,
                )

            # Sustained or predictive condition present
            contribs = self._top_contributing_apps(snap, baseline, analysis, detected_kind)
            learning_state = "unusual"
            learning_label = "Action recommended" if status_tone == "danger" else "Attention needed"

            # Cooldown / deduplication check: keep existing alert instance if same unresolved kind within cooldown
            prev_ts = self.last_alert_ts_by_kind.get(detected_kind, 0)
            snoozed_now = (
                self.snoozed_until_ts is not None
                and now < self.snoozed_until_ts
                and (self.snoozed_kind is None or self.snoozed_kind == detected_kind)
            )
            dismissed_now = (
                self.dismissed_kind == detected_kind
                and (now - self.dismissed_at_ts) < ALERT_COOLDOWN_SECONDS
            )

            if self.active_alert is not None and self.active_alert.kind == detected_kind and (now - prev_ts) < ALERT_COOLDOWN_SECONDS:
                alert = self.active_alert.model_copy(
                    update={
                        "contributing_apps": contribs or self.active_alert.contributing_apps,
                        "snoozed": snoozed_now,
                        "snoozed_until_ts": self.snoozed_until_ts if snoozed_now else None,
                        "dismissed": dismissed_now,
                    }
                )
            else:
                self.last_alert_ts_by_kind[detected_kind] = now
                alert = SmartPulseAlert(
                    id=f"pulse-{detected_kind}-{now}",
                    kind=detected_kind,  # type: ignore[arg-type]
                    headline=detected_headline,
                    message=detected_msg,
                    why_it_matters=detected_why,
                    contributing_apps=contribs,
                    recommended_step=detected_step,
                    suggested_fix_summary=detected_hint,
                    possible_interruption=detected_interruption,
                    created_ts=now,
                    snoozed_until_ts=self.snoozed_until_ts if snoozed_now else None,
                    snoozed=snoozed_now,
                    dismissed=dismissed_now,
                )

            self.active_alert = alert
            self._last_condition_key = detected_kind

            if is_paused:
                tone = "paused"
                hl = "Monitoring is paused"
                sm = "Resume Smart Pulse to continue watching background performance."
            else:
                tone = status_tone
                hl = detected_headline
                sm = detected_msg

            return SmartPulseStatus(
                generated_ts=now,
                monitoring_active=monitoring_running and not is_paused,
                paused=is_paused,
                interval_s=5.0,
                learning_state="unusual",
                learning_label=learning_label,
                status_tone=tone,  # type: ignore[arg-type]
                headline=hl,
                summary=sm,
                sample_count=cnt,
                sufficient_history=sufficient_history,
                active_alert=alert,
                predictive_warning=pred_warn,
                predictive_why=pred_why,
                predictive_next_step=pred_next,
                predictive_uncertain=pred_uncertain,
                widget_visible=widget_vis,
                tray_active=tray_on,
                simulated=simulated,
            )


PULSE_MONITOR = SmartPulseMonitor()
