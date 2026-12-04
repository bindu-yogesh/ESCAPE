"""API contract tests for retained P0/Smart Pulse endpoints in routes/."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app import app
from core.simulate import SIM_STATE
from schemas import HealthPassport, PCCareOverview, SelfHealPolicy, SimpleInsightsReport, SmartPulseStatus, TwinProfile


def test_p0_routes_contracts_in_simulate_mode(tmp_path, monkeypatch) -> None:
    """All retained endpoints validate cleanly and removed Advisor/What-If/Detective routes return 404."""
    monkeypatch.setenv("REVIVE_SIMULATE", "1")
    monkeypatch.setenv("REVIVE_DATA_DIR", str(tmp_path))
    SIM_STATE.scan("memory_bound")
    client = TestClient(app)

    r_twin = client.get("/twin/profile")
    assert r_twin.status_code == 200
    tw = TwinProfile(**r_twin.json())
    assert tw.sampler_interval_s == 5.0

    # Removed standalone features must be gone (404)
    for removed in ("/advisor", "/incidents/detective", "/diagnosis", "/fleet", "/predict"):
        assert client.get(removed).status_code == 404, f"{removed} should be removed"
    assert client.post("/whatif", json={"actions": []}).status_code in (404, 405)
    assert client.post("/twin/sampler?interval_s=15").status_code in (404, 405)

    # Smart Pulse & PC Care contracts
    r_pulse = client.get("/pulse/status?scenario=memory_bound")
    assert r_pulse.status_code == 200
    SmartPulseStatus(**r_pulse.json())

    r_care = client.get("/care?scenario=memory_bound")
    assert r_care.status_code == 200
    PCCareOverview(**r_care.json())

    r_ins = client.get("/insights/simple?scenario=memory_bound")
    assert r_ins.status_code == 200
    SimpleInsightsReport(**r_ins.json())

    r_pol = client.get("/heal/policy")
    assert r_pol.status_code == 200
    assert SelfHealPolicy(**r_pol.json()).enabled is False

    r_pp = client.get("/passport")
    assert r_pp.status_code == 200
    HealthPassport(**r_pp.json())

    r_html = client.get("/passport/export?format=html")
    assert r_html.status_code == 200
    assert "Revive Computer Health Passport" in r_html.text

    r_sample = client.post("/twin/sample")
    assert r_sample.status_code == 200
    r_inc = client.get("/incidents")
    assert r_inc.status_code == 200
    assert len(r_inc.json()) >= 1

    r_ctx = client.post("/context/mode", json={"mode": "study"})
    assert r_ctx.status_code == 200
    assert r_ctx.json()["active_mode"] == "study"

    r_heal_off = client.post("/heal/run")
    assert r_heal_off.status_code == 200
    assert r_heal_off.json()["executed"] == []

    r_exp = client.post("/lab/start", json={"preset": "memory_pressure", "duration_s": 15})
    assert r_exp.status_code == 200
    assert r_exp.json()["state"] == "running"
    r_stop = client.post("/lab/stop")
    assert r_stop.status_code == 200
    assert r_stop.json()["state"] == "completed"
    r_hist = client.get("/lab/history")
    assert r_hist.status_code == 200
    assert len(r_hist.json()) >= 1
