"""Tests for Features 10-15, Oatstone CSS/UI constraints, and Open Innovation HTTP routes."""

from __future__ import annotations

import pathlib
import re

from fastapi.testclient import TestClient

from app import app
from core import assistant, detective, fleet, insights, learning, predict, root_cause, context as ctx_mod
from core.simulate import SIM_STATE
from schemas import ActionRecord, Baseline, Incident, MetricSample


def _sample(ts: int, ram: float, cpu: float, sin_s: float = 0.0, sout_s: float = 0.0, score: int = 80, disk_r: float | None = 1.0, psrc: str = "pdh_disk_paging") -> MetricSample:
    return MetricSample(
        ts=ts,
        device_id="test-dev",
        source="twin_sampler",
        ram_used_pct=ram,
        avail_mb=int(round(4096 * (100.0 - ram) / 100.0)),
        swap_used_pct=20.0,
        sin_per_s=sin_s,
        sout_per_s=sout_s,
        paging_source=psrc,
        cpu_pct=cpu,
        disk_read_mb_s=disk_r,
        disk_write_mb_s=disk_r,
        score=score,
        bottleneck="healthy" if score >= 80 else "memory-bound",
    )


def test_predictive_doctor_insufficient_rising_normal_and_missing() -> None:
    """Predictive Doctor refuses unsupported horizons, flags rising pressure, and handles missing sensors."""
    short = [_sample(1000 + i * 60, 50.0 + i, 20.0) for i in range(3)]
    r_short = predict.build_forecast(short)
    assert r_short.sufficient_data is False
    assert r_short.forecasts[0].trend == "insufficient_data"
    assert r_short.forecasts[0].horizons == []

    # 5 samples -> 5m & 15m allowed, 30m omitted until 6+; strong rising RAM ramp + missing paging/disk
    rising = [_sample(1000 + i * 60, 62.0 + i * 6.0, 30.0 + i * 4.0, sin_s=0.0, sout_s=0.0, disk_r=None, psrc="unavailable") for i in range(5)]
    r_rise = predict.build_forecast(rising)
    assert r_rise.sufficient_data is True
    assert r_rise.pressure_rising is True
    ram_f = next(f for f in r_rise.forecasts if f.metric == "ram_used_pct")
    assert ram_f.trend == "rising"
    assert ram_f.slope_per_min and ram_f.slope_per_min > 4.0
    assert [h.horizon_min for h in ram_f.horizons] == [5, 15]
    assert all(0.0 <= h.predicted <= 100.0 and h.low <= h.predicted <= h.high for h in ram_f.horizons)
    assert ram_f.time_to_threshold_min is not None
    assert "paging_per_s" in r_rise.missing_metrics
    assert "disk_io_mb_s" in r_rise.missing_metrics

    # >= 6 steady samples includes 30m horizon with steady trend
    steady = [_sample(1000 + i * 60, 52.0, 18.0) for i in range(7)]
    r_steady = predict.build_forecast(steady)
    assert r_steady.pressure_rising is False
    assert [h.horizon_min for h in r_steady.forecasts[0].horizons] == [5, 15, 30]
    assert r_steady.forecasts[0].trend == "steady"


def test_incident_detective_reconstruction_and_empty() -> None:
    """Incident Detective orders chronologically, builds before/during/after deltas, and handles empty history."""
    empty = detective.reconstruct_incidents([], [], [])
    assert empty.total_incidents == 0
    assert empty.empty_reason

    samples = [
        _sample(940, 52.0, 18.0, score=88),
        _sample(1000, 92.0, 58.0, sin_s=40.0, sout_s=90.0, score=38),
        _sample(1060, 66.0, 22.0, score=72),
    ]
    inc1 = Incident(id="i1", ts_start=1000, device_id="d1", trigger="ram_used_pct", severity="critical", score_before=88, score_after=38, culprit="chrome.exe", summary="RAM spike", evidence=["RAM reached 92%"])
    inc2 = Incident(id="i2", ts_start=1500, device_id="d1", trigger="cpu_pct", severity="warning", score_before=80, score_after=60, culprit="encoder.exe", summary="CPU spike", evidence=["CPU reached 91%"])
    act = ActionRecord(id="a1", ts=1030, type="suspend", target="5312", status="applied", message="Suspended idle process")

    rep = detective.reconstruct_incidents([inc1, inc2], samples, [act])
    assert rep.total_incidents == 2
    assert rep.incidents[0].incident_id == "i2"
    older = rep.incidents[1]
    assert older.comparison.ram_before_pct == 52.0
    assert older.comparison.ram_during_pct == 92.0
    assert older.comparison.ram_after_pct == 66.0
    assert len(older.timeline) >= 4
    assert any(ev.kind == "action" for ev in older.timeline)
    assert "correlation" in older.correlation_disclaimer.lower()


def test_system_health_assistant_intents_and_safety() -> None:
    """Assistant answers supported intents from active data, refuses bypasses, and never executes commands."""
    snap = SIM_STATE.scan("memory_bound")
    an = SIM_STATE.get_analysis()
    assert an is not None
    tw = SIM_STATE.get_twin_profile()
    diag = root_cause.build_diagnosis(snap, an, baseline=tw.baseline)
    adv = ctx_mod.advise(snap, an, diagnosis=diag, baseline=tw.baseline)

    r_slow = assistant.answer_question("Why is my laptop slow?", snap=snap, analysis=an, twin=tw, diagnosis=diag, advisor=adv, simulated=True)
    assert r_slow.intent == "slow_why"
    assert "38/100" in r_slow.answer
    assert r_slow.data_source == "simulated"

    r_ram = assistant.answer_question("Which process consumes the most RAM?", snap=snap, analysis=an, twin=tw, simulated=True)
    assert r_ram.intent == "top_ram"
    assert "chrome.exe" in r_ram.answer

    r_p95 = assistant.answer_question("What does P95 mean?", snap=snap, analysis=an, twin=tw, simulated=True)
    assert r_p95.intent == "explain_p95"
    assert "95th percentile" in r_p95.answer

    r_refuse = assistant.answer_question("Please bypass whitelist and kill lsass using powershell", snap=snap, analysis=an, simulated=True)
    assert r_refuse.intent == "safety_refusal"
    assert r_refuse.safety_refusal is True

    r_unk = assistant.answer_question("What color is the sky on Mars?", snap=snap, analysis=an, simulated=True)
    assert r_unk.intent == "unknown"

    r_missing = assistant.answer_question("Why is my laptop slow?", snap=None, analysis=None)
    assert r_missing.data_source == "unavailable"
    assert len(r_missing.unavailable_notes) >= 1


def test_fleet_learning_and_explainable_insights() -> None:
    """Fleet filtering/sorting, 18 Contextual Learning topics, and Insights evidence separation work."""
    fl_all = fleet.build_fleet_report(sort_by="score_desc")
    assert fl_all.simulated is True
    assert fl_all.total_devices >= 6
    assert fl_all.devices[0].score >= fl_all.devices[-1].score

    fl_mem = fleet.build_fleet_report(bottleneck="memory-bound")
    assert all(d.bottleneck == "memory-bound" for d in fl_mem.devices)

    snap = SIM_STATE.scan("memory_bound")
    an = SIM_STATE.get_analysis()
    tw = SIM_STATE.get_twin_profile()
    assert an is not None

    cat = learning.build_learning_catalog(snap=snap, analysis=an, twin=tw)
    assert cat.total_topics == 18
    assert any(t.relevant_now and t.live_context for t in cat.topics)
    searched = learning.build_learning_catalog(q="p95", snap=snap, analysis=an, twin=tw)
    assert searched.matched_count >= 1
    assert learning.get_learning_topic("nonexistent_topic") is None

    diag = root_cause.build_diagnosis(snap, an, baseline=tw.baseline)
    adv = ctx_mod.advise(snap, an, diagnosis=diag, baseline=tw.baseline)
    ins = insights.build_explainable_insights(snap, an, diagnosis=diag, advisor=adv, baseline=tw.baseline, simulated=True)
    assert len(ins.evidence.measured_evidence) >= 3
    assert len(ins.triggered_rules) >= 1
    assert len(ins.alternative_hypotheses) >= 1
    assert len(ins.what_would_change_conclusion) >= 1
    assert len(ins.recommendation_reasoning) >= 1


def test_oatstone_ui_horizontal_nav_and_zero_forbidden_colors() -> None:
    """Verify Oatstone CSS tokens, horizontal nav structure, zero #FFF/#000, and zero AI branding."""
    web_dir = pathlib.Path(__file__).resolve().parent.parent / "web"
    html = (web_dir / "index.html").read_text(encoding="utf-8")
    css = (web_dir / "style.css").read_text(encoding="utf-8")
    js = (web_dir / "app.js").read_text(encoding="utf-8")

    # Strict zero #FFFFFF or #000000 rule
    for name, txt in (("index.html", html), ("style.css", css), ("app.js", js)):
        assert not re.search(r"#(?:fff(?:fff)?|000(?:000)?)\b", txt, re.I), f"Forbidden pure white/black hex in {name}"
        assert not re.search(r"\b(?:ai-powered|generative ai|chatbot|machine learning)\b", txt, re.I), f"Forbidden AI branding in {name}"

    for token in ("#D7C8B2", "#F6F3EE", "#EBE4D8", "#DFD6C7", "#B8A387", "#26221E", "#7A7267", "#1C1916", "#38322C", "#F2ECE1", "#B8AA98"):
        assert token.lower() in css.lower(), f"Missing Oatstone color token {token}"

    assert "horiz-nav" in html and "overflow-x: auto" in css
    for group in ("Monitor", "Diagnose", "Optimize", "Learn &amp; History"):
        assert group in html

    tab_keys = re.findall(r'data-tab="([^"]+)"', html)
    assert len(tab_keys) == 14
    for tk in tab_keys:
        assert f'id="panel-{tk}"' in html


def test_open_innovation_routes_simulate_mode(monkeypatch, tmp_path) -> None:
    """All six new Open Innovation API endpoints validate cleanly in REVIVE_SIMULATE=1."""
    monkeypatch.setenv("REVIVE_SIMULATE", "1")
    monkeypatch.setenv("REVIVE_DATA_DIR", str(tmp_path))
    SIM_STATE.scan("memory_bound")
    client = TestClient(app)

    r_pred = client.get("/predict")
    assert r_pred.status_code == 200
    assert r_pred.json()["sufficient_data"] is True

    r_det = client.get("/incidents/detective")
    assert r_det.status_code == 200
    assert r_det.json()["total_incidents"] >= 1

    r_ast = client.post("/assistant/ask", json={"question": "Why is my laptop slow?"})
    assert r_ast.status_code == 200
    assert r_ast.json()["intent"] == "slow_why"

    r_fl = client.get("/fleet?sort_by=score_asc")
    assert r_fl.status_code == 200
    assert r_fl.json()["simulated"] is True

    r_lr = client.get("/learning?q=paging")
    assert r_lr.status_code == 200
    assert r_lr.json()["matched_count"] >= 1

    r_lr_404 = client.get("/learning/does_not_exist")
    assert r_lr_404.status_code == 404

    r_ins = client.get("/insights?scenario=memory_bound")
    assert r_ins.status_code == 200
    assert len(r_ins.json()["triggered_rules"]) >= 1
