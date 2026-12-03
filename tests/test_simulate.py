"""Tests for core/simulate.py and M1 API endpoints."""

from __future__ import annotations

import os
from fastapi.testclient import TestClient

from app import app
from core.simulate import SCENARIOS, SIM_STATE
from schemas import Analysis, Snapshot, VerifyReport


def test_scenarios_valid_models() -> None:
    """Every simulated scenario produces valid Snapshot and Analysis models."""
    for name in SCENARIOS:
        snap = SIM_STATE.scan(name)
        assert isinstance(snap, Snapshot)
        an = SIM_STATE.get_analysis(name)
        assert isinstance(an, Analysis)
        assert 0 <= an.score <= 100


def test_memory_bound_scenario_numbers() -> None:
    """Memory-bound scenario matches specified values and score 38."""
    snap = SIM_STATE.scan("memory_bound")
    assert snap.ram.used_pct == 92.0
    assert snap.swap.used_pct == 71.0
    assert snap.swap.sout_per_s == 240.0
    an = SIM_STATE.get_analysis()
    assert an is not None
    assert an.score == 38
    assert an.bottleneck == "memory-bound"


def test_api_simulate_endpoints(monkeypatch) -> None:
    """API endpoints return valid contracts in simulate mode."""
    monkeypatch.setenv("REVIVE_SIMULATE", "1")
    SIM_STATE.current = None
    SIM_STATE.baseline = None
    client = TestClient(app)

    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["simulate"] is True

    # Before scan, bare GET /analysis returns 409
    assert client.get("/analysis").status_code == 409

    # Explicit scenario works directly
    r_an = client.get("/analysis?scenario=memory_bound")
    assert r_an.status_code == 200
    data = r_an.json()
    assert data["score"] == 38
    assert data["bottleneck"] == "memory-bound"

    # Full scan -> apply -> verify -> undo flow
    assert client.post("/scan?scenario=memory_bound").status_code == 200
    r_prev = client.post("/actions/preview", json={"type": "suspend", "target": "5312"})
    assert r_prev.status_code == 200
    assert r_prev.json()["can_apply"] is True

    r_app = client.post("/actions/apply", json={"type": "suspend", "target": "5312"})
    assert r_app.status_code == 200
    aid = r_app.json()["id"]
    assert r_app.json()["status"] == "applied"

    r_ver = client.post("/verify")
    assert r_ver.status_code == 200
    rep = VerifyReport(**r_ver.json())
    assert rep.deltas.score > 0

    r_undo = client.post(f"/actions/undo/{aid}")
    assert r_undo.status_code == 200
    assert r_undo.json()["status"] == "undone"

    r_rep = client.get("/report?scenario=memory_bound")
    assert r_rep.status_code == 200
    rep_canon = VerifyReport(**r_rep.json())
    assert rep_canon.before.score == 38
    assert rep_canon.after.score == 74
