"""API contract tests for all new P0 endpoints in routes/."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app import app
from core.simulate import SIM_STATE
from schemas import AdvisorReport, Diagnosis, HealthPassport, SelfHealPolicy, TwinProfile, WhatIfReport


def test_p0_routes_contracts_in_simulate_mode(tmp_path, monkeypatch) -> None:
    """All P0 endpoints validate cleanly against Pydantic contracts."""
    monkeypatch.setenv("REVIVE_SIMULATE", "1")
    monkeypatch.setenv("REVIVE_DATA_DIR", str(tmp_path))
    SIM_STATE.scan("memory_bound")
    client = TestClient(app)

    r_twin = client.get("/twin/profile")
    assert r_twin.status_code == 200
    TwinProfile(**r_twin.json())

    r_diag = client.get("/diagnosis?scenario=memory_bound")
    assert r_diag.status_code == 200
    Diagnosis(**r_diag.json())

    r_adv = client.get("/advisor?scenario=memory_bound")
    assert r_adv.status_code == 200
    AdvisorReport(**r_adv.json())

    r_wi = client.post("/whatif?scenario=memory_bound", json={"actions": [{"type": "suspend", "target": "5312"}]})
    assert r_wi.status_code == 200
    wi = WhatIfReport(**r_wi.json())
    assert wi.estimated is True
    assert wi.projected_score >= wi.current_score

    r_pol = client.get("/heal/policy")
    assert r_pol.status_code == 200
    assert SelfHealPolicy(**r_pol.json()).enabled is False

    r_pp = client.get("/passport")
    assert r_pp.status_code == 200
    HealthPassport(**r_pp.json())

    r_html = client.get("/passport/export?format=html")
    assert r_html.status_code == 200
    assert "Revive Computer Health Passport" in r_html.text

    # Simulated Twin sample + incidents + context mode
    r_sample = client.post("/twin/sample")
    assert r_sample.status_code == 200
    r_inc = client.get("/incidents")
    assert r_inc.status_code == 200
    assert len(r_inc.json()) >= 1

    r_ctx = client.post("/context/mode", json={"mode": "study"})
    assert r_ctx.status_code == 200
    assert r_ctx.json()["active_mode"] == "study"

    # Self-healing remains disabled by default; enabling executes bounded safe action
    r_heal_off = client.post("/heal/run")
    assert r_heal_off.status_code == 200
    assert r_heal_off.json()["executed"] == []

    # Simulated Experiment Lab safe start/status/stop/history cycle
    r_exp = client.post("/lab/start", json={"preset": "memory_pressure", "duration_s": 15})
    assert r_exp.status_code == 200
    assert r_exp.json()["state"] == "running"
    r_stop = client.post("/lab/stop")
    assert r_stop.status_code == 200
    assert r_stop.json()["state"] == "completed"
    r_hist = client.get("/lab/history")
    assert r_hist.status_code == 200
    assert len(r_hist.json()) >= 1
