"""Tests for Flagship Performance Recovery Engine and Universal Close Application safety."""

from __future__ import annotations

import os
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import app
from core import actions as actions_mod, os_linux, os_windows, recovery, self_heal
from core.simulate import SIM_STATE
from schemas import (
    ActionRequest,
    Analysis,
    Baseline,
    ContextSuggestionSet,
    Explanation,
    Incident,
    MetricSample,
    Recommendation,
    SelfHealPolicy,
    Subscores,
    SystemContext,
)


def _sample(ts: int, ram: float, cpu: float, score: int = 80) -> MetricSample:
    return MetricSample(
        ts=ts,
        device_id="rec-dev",
        source="twin_sampler",
        ram_used_pct=ram,
        avail_mb=int(round(8192 * (100.0 - ram) / 100.0)),
        swap_used_pct=20.0,
        sin_per_s=2.0,
        sout_per_s=3.0,
        paging_source="pdh_disk_paging",
        cpu_pct=cpu,
        disk_read_mb_s=1.0,
        disk_write_mb_s=0.5,
        score=score,
        bottleneck="healthy" if score >= 80 else "memory-bound",
    )


def _baseline(ready: bool = True, count: int = 8) -> Baseline:
    return Baseline(
        device_id="rec-dev",
        updated_ts=2000,
        sample_count=count,
        ready=ready,
        ram_used_p50=52.0,
        ram_used_p95=64.0,
        avail_mb_p50=3932.0,
        cpu_p50=15.0,
        cpu_p95=30.0,
        paging_p50=2.0,
        paging_p95=8.0,
        startup_baseline=2,
        top_memory_apps=["chrome.exe"],
    )


def test_recovery_degradation_classification_and_cold_baseline() -> None:
    """Verify cold baseline honesty and discrimination between normal, temporary, sustained, and repeated."""
    samples_few = [_sample(1000 + i * 60, 50.0, 15.0, 90) for i in range(3)]
    rep_cold = recovery.build_recovery_report(
        device_id="rec-dev",
        samples=samples_few,
        baseline=_baseline(ready=False, count=3),
        incidents=[],
        snap=None,
        analysis=None,
        history=[],
    )
    assert rep_cold.baseline_ready is False
    assert "3/" in rep_cold.baseline_status
    assert rep_cold.degradation_status == "normal"

    an_bad = Analysis(
        score=55,
        bottleneck="memory-bound",
        subscores=Subscores(memory=25, paging=10, cpu=5, startup=5),
        explanation=Explanation(title="t", text="t", concept="c", analogy="a", lesson="l"),
    )
    b_ready = _baseline(ready=True, count=10)
    sustained_samples = [_sample(1000 + i * 60, 88.0, 22.0, 55) for i in range(4)]
    assert recovery._classify_degradation(sustained_samples, b_ready, [], [], an_bad) == "sustained_degradation"

    spike_samples = [_sample(1000, 52.0, 15.0, 90), _sample(1060, 53.0, 16.0, 88), _sample(1120, 89.0, 45.0, 55)]
    assert recovery._classify_degradation(spike_samples, b_ready, [], [], an_bad) == "temporary_spike"

    incs = [
        Incident(id="i1", ts_start=900, device_id="rec-dev", trigger="ram_used_pct", severity="warning", score_before=85, score_after=60, summary="s1"),
        Incident(id="i2", ts_start=1100, device_id="rec-dev", trigger="ram_used_pct", severity="critical", score_before=85, score_after=50, summary="s2"),
    ]
    assert recovery._classify_degradation(sustained_samples, b_ready, incs, [], an_bad) == "repeated_incidents"


def test_recovery_approve_route_records_history(monkeypatch, tmp_path) -> None:
    """Approving a safe recovery recommendation in simulation records verified audit trail."""
    monkeypatch.setenv("REVIVE_SIMULATE", "1")
    monkeypatch.setenv("REVIVE_DATA_DIR", str(tmp_path))
    SIM_STATE.sim_recoveries.clear()
    SIM_STATE.scan("memory_bound")
    client = TestClient(app)

    r_get = client.get("/recovery?scenario=memory_bound")
    assert r_get.status_code == 200
    body = r_get.json()
    assert len(body["recommendations"]) >= 1
    first = body["recommendations"][0]
    assert first["reversible"] is True

    r_app = client.post(
        "/recovery/approve?scenario=memory_bound",
        json={
            "action_type": first["action_type"],
            "target": first["target"],
            "incident_summary": "High memory pressure test",
            "cause_summary": "Background RAM growth",
            "recommendation_title": first["title"],
        },
    )
    assert r_app.status_code == 200
    rec = r_app.json()
    assert rec["action_status"] == "applied"
    assert rec["simulated"] is True
    assert rec["delta_score"] is not None

    r_get2 = client.get("/recovery?scenario=memory_bound")
    assert len(r_get2.json()["history"]) >= 1


def test_close_application_safety_exclusions_and_simulation(monkeypatch, tmp_path) -> None:
    """Close Application is manual-only (excluded from What-If, Self-Heal, Simulation) and irreversible."""
    monkeypatch.setenv("REVIVE_SIMULATE", "1")
    monkeypatch.setenv("REVIVE_DATA_DIR", str(tmp_path))
    snap = SIM_STATE.scan("memory_bound")
    target_proc = next(p for p in snap.processes if not p.protected)

    # 1. Simulation mode rejects close_application cleanly in preview and apply
    prev_sim = SIM_STATE.preview_action(ActionRequest(type="close_application", target=str(target_proc.pid)))
    assert prev_sim["can_apply"] is False
    assert prev_sim["reversible"] is False
    rec_sim = SIM_STATE.apply_action(ActionRequest(type="close_application", target=str(target_proc.pid)))
    assert rec_sim.status == "failed"
    assert "simulated" in rec_sim.message.lower()

    client = TestClient(app)
    r_prev = client.post("/actions/preview", json={"type": "close_application", "target": str(target_proc.pid)})
    assert r_prev.status_code == 200
    assert r_prev.json()["can_apply"] is False

    # 2. Automatic Care / Self-Heal only allows suspend / lower_priority and never executes close_application
    rec_unchecked = Recommendation.model_construct(
        id="r-close",
        target=str(target_proc.pid),
        label=target_proc.name,
        kind="process",
        reason="Test",
        relevance="Test",
        confidence=0.9,
        risk="high",
        reversibility="irreversible",
        suggested_action="close_application",
        utility_score=0.9,
        expected_benefit="Test",
        blocked_by_context=False,
        context_note=None,
    )
    sugs = ContextSuggestionSet(
        ts=1000,
        no_action_needed=False,
        headline="Test",
        context=SystemContext(),
        recommendations=[rec_unchecked],
    )
    pol = SelfHealPolicy(enabled=True, allow_suspend_idle=True, allow_lower_priority=True, ram_trigger_pct=50.0)
    res = self_heal.run_policy_cycle(snap, sugs, policy=pol, log_path=tmp_path / "undo.json", cpu_check_s=0.1)
    assert res.executed == []
    assert any("approval" in s.lower() or "manual" in s.lower() for s in res.skipped)


def test_close_application_actions_outcomes_and_identity_guards(tmp_path) -> None:
    """Verify real-mode close_application: PID reuse guard, protected/self refusal, exit outcomes, and irreversible undo."""
    log_path = tmp_path / "undo.json"

    class FakeProc:
        def __init__(self, pid: int, name: str, ctime: float, running: bool = True) -> None:
            self.pid = pid
            self._name = name
            self._ctime = ctime
            self._running = running

        def name(self) -> str:
            return self._name

        def exe(self) -> str:
            return r"C:\Apps\Notepad\notepad.exe"

        def ppid(self) -> int:
            return 999999

        def memory_info(self) -> SimpleNamespace:
            return SimpleNamespace(rss=250 * 1024 * 1024)

        def cpu_percent(self, interval: float | None = None) -> float:
            return 2.5

        def create_time(self) -> float:
            return self._ctime

        def is_running(self) -> bool:
            return self._running

    my_pid = os.getpid()
    rec_self = actions_mod.apply(ActionRequest(type="close_application", target=str(my_pid)), log_path=log_path)
    assert rec_self.status == "failed"
    assert "own" in rec_self.message.lower() or "refused" in rec_self.message.lower()

    prev_bad = actions_mod.preview(ActionRequest(type="close_application", target="not-a-pid"))
    assert prev_bad["can_apply"] is False

    fake_app = FakeProc(44444, "notepad.exe", 123456.7)

    with (
        patch.object(actions_mod.psutil, "Process", return_value=fake_app),
        patch.object(actions_mod._os_mod, "list_process_windows", return_value=[{"hwnd": 101, "title": "Untitled - Notepad"}]),
    ):
        prev_ok = actions_mod.preview(ActionRequest(type="close_application", target="44444"))
        assert prev_ok["can_apply"] is True
        assert prev_ok["reversible"] is False
        assert "notepad.exe" in prev_ok["summary"].lower()
        assert "irreversible" in prev_ok["summary"].lower()

    with (
        patch.object(actions_mod.psutil, "Process", return_value=fake_app),
        patch.object(
            actions_mod._os_mod,
            "request_graceful_close",
            return_value={
                "status": "exited",
                "exited": True,
                "windows_closed": 1,
                "remaining_windows": 0,
                "message": "Closed Notepad gracefully and verified process exited.",
            },
        ),
    ):
        rec_exited = actions_mod.apply(ActionRequest(type="close_application", target="44444"), log_path=log_path)
        assert rec_exited.status == "applied"
        assert rec_exited.after["exited"] is True
        assert rec_exited.after["outcome"] == "exited"

        rec_undo = actions_mod.undo(rec_exited.id, log_path=log_path)
        assert rec_undo.status == "failed"
        assert "irreversible" in rec_undo.message.lower()

    fake_app2 = FakeProc(44445, "wordpad.exe", 234567.8)
    with (
        patch.object(actions_mod.psutil, "Process", return_value=fake_app2),
        patch.object(
            actions_mod._os_mod,
            "request_graceful_close",
            return_value={
                "status": "window_closed_background_running",
                "exited": False,
                "windows_closed": 1,
                "remaining_windows": 0,
                "message": "Window closed, but background process is still running (Revive did not force-terminate it).",
            },
        ),
    ):
        rec_bg = actions_mod.apply(ActionRequest(type="close_application", target="44445"), log_path=log_path)
        assert rec_bg.status == "failed"
        assert rec_bg.after["exited"] is False
        assert rec_bg.after["outcome"] == "window_closed_background_running"

    assert os_linux.list_process_windows(1234) == []
    lin_res = os_linux.request_graceful_close(1234)
    assert lin_res["status"] == "unsupported"
    assert lin_res["exited"] is False

    win_bad = os_windows.request_graceful_close(999999999)
    assert win_bad["exited"] is False
