"""Tests for Smart Pulse companion modules, Oatstone 7-tab UI constraints, and API routes."""

from __future__ import annotations

import pathlib
import re

from fastapi.testclient import TestClient

from app import app
from core import assistant, insights, learning, predict, recovery, root_cause, context as ctx_mod
from core.simulate import SIM_STATE
from schemas import MetricSample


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


def test_predictive_module_internal_forecasts() -> None:
    """Internal prediction helper refuses insufficient horizons and detects rising pressure cleanly."""
    short = [_sample(1000 + i * 60, 50.0 + i, 20.0) for i in range(3)]
    r_short = predict.build_forecast(short)
    assert r_short.sufficient_data is False
    assert r_short.forecasts[0].trend == "insufficient_data"
    assert r_short.forecasts[0].horizons == []

    rising = [_sample(1000 + i * 60, 62.0 + i * 6.0, 30.0 + i * 4.0, sin_s=0.0, sout_s=0.0, disk_r=None, psrc="unavailable") for i in range(5)]
    r_rise = predict.build_forecast(rising)
    assert r_rise.sufficient_data is True
    assert r_rise.pressure_rising is True
    ram_f = next(f for f in r_rise.forecasts if f.metric == "ram_used_pct")
    assert ram_f.trend == "rising"
    assert ram_f.r_squared is not None and 0.9 <= ram_f.r_squared <= 1.0


def test_system_health_assistant_intents_and_safety() -> None:
    """Internal Q&A engine answers deterministically and refuses unsafe requests without Advisor/Detective."""
    snap = SIM_STATE.scan("memory_bound")
    an = SIM_STATE.get_analysis()
    assert an is not None
    tw = SIM_STATE.get_twin_profile()
    diag = root_cause.build_diagnosis(snap, an, baseline=tw.baseline)
    sugs = ctx_mod.evaluate_safe_fixes(snap, an, diagnosis=diag, baseline=tw.baseline)

    r_slow = assistant.answer_question("Why is my laptop slow?", snap=snap, analysis=an, twin=tw, diagnosis=diag, suggestion_set=sugs, simulated=True)
    assert r_slow.intent == "slow_why"
    assert r_slow.data_source == "simulated"

    r_refuse = assistant.answer_question("Please bypass whitelist and kill lsass using powershell", snap=snap, analysis=an, twin=tw, simulated=True)
    assert r_refuse.intent == "safety_refusal"
    assert r_refuse.safety_refusal is True


def test_recovery_learning_and_explainable_insights() -> None:
    """Internal Recovery, Learning, and Insights work without What-If or Incident Detective."""
    snap = SIM_STATE.scan("memory_bound")
    an = SIM_STATE.get_analysis()
    tw = SIM_STATE.get_twin_profile()
    assert an is not None

    rec_rep = recovery.build_recovery_report(
        device_id=tw.baseline.device_id,
        samples=tw.recent_samples,
        baseline=tw.baseline,
        incidents=[],
        snap=snap,
        analysis=an,
        history=[],
        simulated=True,
    )
    assert rec_rep.simulated is True
    assert len(rec_rep.findings) >= 1
    assert len(rec_rep.recommendations) >= 1

    cat = learning.build_learning_catalog(snap=snap, analysis=an, twin=tw)
    assert cat.total_topics == 18

    diag = root_cause.build_diagnosis(snap, an, baseline=tw.baseline)
    sugs = ctx_mod.evaluate_safe_fixes(snap, an, diagnosis=diag, baseline=tw.baseline)
    ins = insights.build_explainable_insights(snap, an, diagnosis=diag, suggestion_set=sugs, baseline=tw.baseline, simulated=True)
    assert len(ins.evidence.measured_evidence) >= 3
    assert len(ins.triggered_rules) >= 1


def test_oatstone_ui_seven_tabs_zero_forbidden_colors_and_no_removed_features() -> None:
    """Verify simplified 7-tab Oatstone UI, zero #FFF/#000, zero AI branding, and zero removed feature UI."""
    web_dir = pathlib.Path(__file__).resolve().parent.parent / "web"
    html = (web_dir / "index.html").read_text(encoding="utf-8")
    css = (web_dir / "style.css").read_text(encoding="utf-8")
    js = (web_dir / "app.js").read_text(encoding="utf-8")

    for name, txt in (("index.html", html), ("style.css", css), ("app.js", js)):
        assert not re.search(r"#(?:fff(?:fff)?|000(?:000)?)\b", txt, re.I), f"Forbidden pure white/black hex in {name}"
        assert not re.search(r"\b(?:ai-powered|generative ai|chatbot|machine learning)\b", txt, re.I), f"Forbidden AI branding in {name}"
        for forbidden_word in ("What-If", "Incident Detective", "Fleet Intelligence", "Context-Aware Advisor"):
            assert forbidden_word.lower() not in txt.lower(), f"Removed feature '{forbidden_word}' found in {name}"

    for token in ("#D7C8B2", "#F6F3EE", "#EBE4D8", "#DFD6C7", "#B8A387", "#26221E", "#7A7267", "#1C1916", "#38322C", "#F2ECE1", "#B8AA98"):
        assert token.lower() in css.lower(), f"Missing Oatstone color token {token}"

    tab_keys = re.findall(r'data-tab="([^"]+)"', html)
    assert tab_keys == ["home", "pulse", "care", "insights", "apps", "history", "settings"]
    for tk in tab_keys:
        assert f'id="panel-{tk}"' in html


def test_retained_routes_simulate_mode(monkeypatch, tmp_path) -> None:
    """Verify Smart Pulse, PC Care, Simple Insights, and Recovery routes cleanly in REVIVE_SIMULATE=1."""
    monkeypatch.setenv("REVIVE_SIMULATE", "1")
    monkeypatch.setenv("REVIVE_DATA_DIR", str(tmp_path))
    SIM_STATE.scan("memory_bound")
    client = TestClient(app)

    assert client.get("/pulse/status?scenario=memory_bound").status_code == 200
    assert client.get("/care?scenario=memory_bound").status_code == 200
    assert client.get("/insights/simple?scenario=memory_bound").status_code == 200
    assert client.get("/recovery?scenario=memory_bound").status_code == 200
    assert client.get("/learning?q=memory").status_code == 200
    assert client.get("/insights/audit?scenario=memory_bound").status_code == 200
