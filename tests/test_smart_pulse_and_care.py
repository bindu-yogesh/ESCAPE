"""Tests for Smart Pulse companion detection, 5s monitoring, PC Care simplification, and Windows tray/widget."""

from __future__ import annotations

import queue
import sys
import time

from fastapi.testclient import TestClient

from app import app
from core import actions as actions_mod, analyzer, care, context as ctx_mod, desktop_companion, pulse, runtime, storage, twin
from core.simulate import SIM_STATE
from schemas import (
    ActionRecord,
    Baseline,
    CpuInfo,
    MetricSample,
    ProcessInfo,
    RamInfo,
    SelfHealPolicy,
    Snapshot,
    SwapInfo,
    SystemContext,
)


def _sample(ts: int, ram: float, cpu: float, score: int = 85, psrc: str = "pdh_disk_paging") -> MetricSample:
    return MetricSample(
        ts=ts,
        device_id="pulse-dev",
        source="twin_sampler",
        ram_used_pct=ram,
        avail_mb=int(round(8192 * (100.0 - ram) / 100.0)),
        swap_used_pct=15.0,
        sin_per_s=1.0,
        sout_per_s=2.0,
        paging_source=psrc,
        cpu_pct=cpu,
        disk_read_mb_s=None,
        disk_write_mb_s=None,
        score=score,
        bottleneck="healthy" if score >= 80 else "memory-bound",
    )


def _baseline(ready: bool = True, count: int = 8) -> Baseline:
    return Baseline(
        device_id="pulse-dev",
        updated_ts=2000,
        sample_count=count,
        ready=ready,
        ram_used_p50=52.0,
        ram_used_p95=68.0,
        avail_mb_p50=3900.0,
        cpu_p50=15.0,
        cpu_p95=35.0,
        paging_p50=2.0,
        paging_p95=10.0,
        startup_baseline=2,
        top_memory_apps=["chrome.exe"],
    )


def test_smart_pulse_learning_spike_suppression_and_sustained_detection() -> None:
    """Smart Pulse suppresses 1 noisy spike, handles <5 samples calmly, and alerts on 3+ sustained samples."""
    mon = pulse.SmartPulseMonitor()
    base_ready = _baseline(ready=True, count=8)

    # 1. Insufficient historical data (< 5 samples) -> calm learning state, no premature alert
    few = [_sample(1000 + i * 5, 50.0, 15.0, 90) for i in range(3)]
    st_cold = mon.evaluate(samples=few, baseline=_baseline(ready=False, count=3), now_ts=1020)
    assert st_cold.learning_state == "learning"
    assert st_cold.sufficient_history is False
    assert st_cold.active_alert is None
    assert st_cold.predictive_warning is None

    # 2. Single temporary noisy spike after normal samples -> suppressed (no alert!)
    one_spike = [_sample(1000 + i * 5, 52.0, 18.0, 90) for i in range(5)] + [_sample(1030, 91.0, 88.0, 42)]
    st_spike = mon.evaluate(samples=one_spike, baseline=base_ready, now_ts=1035)
    assert st_spike.active_alert is None
    assert st_spike.learning_state == "healthy"

    # 3. Three consecutive high-memory samples -> triggers sustained memory_pressure alert cleanly
    sustained = [_sample(1000 + i * 5, 52.0, 18.0, 90) for i in range(5)] + [
        _sample(1030, 88.0, 22.0, 58),
        _sample(1035, 89.0, 24.0, 56),
        _sample(1040, 90.0, 25.0, 54),
    ]
    st_sus = mon.evaluate(samples=sustained, baseline=base_ready, now_ts=1045)
    assert st_sus.active_alert is not None
    assert st_sus.active_alert.kind == "memory_pressure"
    assert st_sus.learning_state == "unusual"
    first_alert_id = st_sus.active_alert.id

    # 4. Re-evaluating shortly afterward preserves same alert ID (duplicate alert prevention / cooldown)
    st_dup = mon.evaluate(samples=sustained, baseline=base_ready, now_ts=1060)
    assert st_dup.active_alert is not None
    assert st_dup.active_alert.id == first_alert_id

    # 5. Snoozing ("Remind me later") pauses notifications without resolving the underlying condition
    mon.snooze(minutes=30, now_ts=1065)
    st_snz = mon.evaluate(samples=sustained, baseline=base_ready, now_ts=1070)
    assert st_snz.active_alert is not None
    assert st_snz.active_alert.snoozed is True
    assert st_snz.learning_state == "unusual"

    # 6. Clearing sustained condition clears alert cleanly
    recovered = sustained + [_sample(1080, 54.0, 16.0, 88), _sample(1085, 53.0, 15.0, 89), _sample(1090, 52.0, 14.0, 90)]
    st_rec = mon.evaluate(samples=recovered, baseline=base_ready, now_ts=1095)
    assert st_rec.active_alert is None
    assert st_rec.learning_state == "healthy"


def test_fixed_5s_sampler_and_pause_resume_lifecycle(monkeypatch, tmp_path) -> None:
    """Sampling interval is locked at 5.0 seconds and pause/resume controls update real runtime state."""
    monkeypatch.setenv("REVIVE_SIMULATE", "1")
    monkeypatch.setenv("REVIVE_DATA_DIR", str(tmp_path))
    pulse.PULSE_MONITOR.reset_for_tests()
    SIM_STATE.scan("memory_bound")
    client = TestClient(app)

    assert twin.FIXED_SAMPLER_INTERVAL_S == 5.0
    sampler = twin.TwinSampler(interval_s=30.0)
    assert sampler.interval_s == 5.0
    assert sampler.set_interval(60.0) == 5.0

    # Pause & resume via Smart Pulse API
    r_p = client.post("/pulse/monitoring", json={"paused": True})
    assert r_p.status_code == 200
    assert r_p.json()["paused"] is True
    assert r_p.json()["interval_s"] == 5.0
    assert runtime.TWIN_SAMPLER.paused is True

    r_res = client.post("/pulse/monitoring", json={"paused": False})
    assert r_res.status_code == 200
    assert r_res.json()["paused"] is False
    assert runtime.TWIN_SAMPLER.paused is False


def test_pc_care_context_grouping_skip_and_unavailable_handling(monkeypatch, tmp_path) -> None:
    """Verify PC Care context meeting guard, never pausing active high-RAM apps, skip flow, and honest unavailable metrics."""
    monkeypatch.setenv("REVIVE_SIMULATE", "1")
    monkeypatch.setenv("REVIVE_DATA_DIR", str(tmp_path))
    pulse.PULSE_MONITOR.reset_for_tests()
    SIM_STATE.scan("memory_bound")

    # Active high-RAM app (idle=False) must NOT be suggested for pause just because it uses high RAM
    snap = Snapshot(
        ts=int(time.time()),
        ram=RamInfo(total_mb=8192, used_pct=91.0, avail_mb=730),
        swap=SwapInfo(used_pct=30.0, sin_per_s=0.0, sout_per_s=0.0),
        faults_per_s=120.0,
        paging_source="unavailable",
        disk_read_mb_s=None,
        disk_write_mb_s=None,
        cpu=CpuInfo(avg_pct=40.0, cores=4),
        processes=[
            ProcessInfo(pid=100, name="chrome.exe", rss_mb=1200.0, cpu_pct=12.0, idle=False, protected=False, group_key="chrome"),
            ProcessInfo(pid=101, name="chrome.exe", rss_mb=800.0, cpu_pct=6.0, idle=False, protected=False, group_key="chrome"),
            ProcessInfo(pid=200, name="Teams.exe", rss_mb=400.0, cpu_pct=0.2, idle=True, protected=False, group_key="teams"),
            ProcessInfo(pid=4, name="MemCompression", rss_mb=300.0, cpu_pct=1.0, idle=False, protected=True),
        ],
        startup=[],
    )
    an = analyzer.analyze(snap)
    sugs_meeting = ctx_mod.evaluate_safe_fixes(
        snap,
        an,
        context=SystemContext(in_meeting=True, active_mode="meeting", meeting_apps=["Teams.exe"]),
    )
    teams_pause = [r for r in sugs_meeting.recommendations if r.target == "200" and r.suggested_action == "suspend"]
    assert teams_pause and teams_pause[0].blocked_by_context is True

    # Grouping combines Chrome without double counting and explains protected Windows components
    groups = care.build_grouped_apps(snap, simulate=False)
    chrome_grp = next(g for g in groups if g.display_name == "Google Chrome")
    assert chrome_grp.process_count == 2
    assert chrome_grp.combined_memory_mb == 2000.0
    mem_comp = next(g for g in groups if g.display_name == "Windows Memory Compression")
    assert mem_comp.protected is True
    assert "Windows memory-management" in mem_comp.protected_reason

    # Simple insights handles unavailable paging cleanly without fabricating 0
    ins = care.build_simple_insights(
        samples=[_sample(1000 + i * 5, 91.0, 40.0, 50, psrc="unavailable") for i in range(6)],
        baseline=_baseline(ready=True, count=6),
        incidents=[],
        snap=snap,
        analysis=an,
        simulated=False,
    )
    assert any(row["summary"] == "Not available" for row in ins.usual_comparison)

    # HTTP Skip suggestion & Reset Skips workflow
    client = TestClient(app)
    r_care = client.get("/care?scenario=memory_bound")
    assert r_care.status_code == 200
    sugs = r_care.json()["suggestions"]
    assert len(sugs) >= 1
    first = sugs[0]
    assert client.post("/care/skip", json={"action_type": first["action_type"], "target": first["target"]}).status_code == 200
    r_care2 = client.get("/care?scenario=memory_bound")
    assert not any(s["suggestion_id"] == first["suggestion_id"] for s in r_care2.json()["suggestions"])
    assert client.post("/care/reset-skips").status_code == 200


def test_real_windows_tray_icon_and_widget_smoke() -> None:
    """Verify genuine Windows Win32 Shell_NotifyIconW registration, notification, HICON creation, and Tkinter widget."""
    menu = desktop_companion.build_tray_menu_items({"learning_label": "Healthy", "headline": "Your computer is doing well", "paused": False, "widget_visible": True})
    labels = [m["label"] for m in menu if "label" in m]
    assert "Open Revive" in labels
    assert "Hide Smart Pulse" in labels
    assert "Pause Monitoring" in labels
    assert "Exit Revive" in labels

    if sys.platform == "win32":
        hicon = desktop_companion.create_status_hicon("ok")
        assert hicon != 0
        desktop_companion.user32.DestroyIcon(hicon)

        q: queue.Queue[str] = queue.Queue()
        tray = desktop_companion.Win32TrayController("http://127.0.0.1:19999", q)
        tray.start()
        assert tray.ready_event.wait(timeout=3.0)
        try:
            assert tray.hwnd != 0
            assert tray.hicon != 0
            tray.update_status({"status_tone": "warn", "learning_label": "Attention needed"})
            sent = tray.show_desktop_notification("REVIVE SMART PULSE", "Smoke test notification", warning=True)
            if desktop_companion.has_shell_tray():
                assert tray.added is True
                assert sent is True
        finally:
            tray.stop()

        # Verify real Tkinter floating widget creation, alert banner buttons, minimize, hide, and destroy
        widget_app = desktop_companion.SmartPulseDesktopApp(port=19999)
        try:
            widget_app.latest_status = {
                "status_tone": "warn",
                "learning_label": "Attention needed",
                "headline": "Your computer may become slower",
                "summary": "Several apps are busy.",
                "widget_visible": True,
                "active_alert": {
                    "id": "pulse-test-1",
                    "headline": "Your computer may become slower",
                    "message": "Memory pressure sustained.",
                    "recommended_step": "Open PC Care",
                    "snoozed": False,
                    "dismissed": False,
                },
            }
            widget_app._apply_status()
            assert widget_app.review_btn.cget("text") == "Review now"
            assert widget_app.later_btn.cget("text") == "Remind me later"
            widget_app.toggle_minimize()
            widget_app.toggle_minimize()
            widget_app.hide_widget()
        finally:
            widget_app.shutdown_all()
