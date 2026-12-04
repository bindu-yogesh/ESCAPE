"""Tests for Feature 3 (Context-Aware Performance Advisor)."""

from __future__ import annotations

from core.analyzer import analyze
from core.context import advise
from core.simulate import SIM_STATE
from schemas import SystemContext


def test_advisor_meeting_guard_blocks_suspend() -> None:
    """Meeting context prevents suggesting suspend on call applications."""
    snap = SIM_STATE.scan("memory_bound")
    an = analyze(snap)
    ctx = SystemContext(on_battery=True, battery_pct=42.0, in_meeting=True, active_mode="meeting", meeting_apps=["Teams.exe"])
    rep = advise(snap, an, context=ctx)
    assert rep.no_action_needed is False
    teams_recs = [r for r in rep.recommendations if "teams" in r.label.lower() and r.suggested_action == "suspend"]
    assert teams_recs and teams_recs[0].blocked_by_context is True


def test_advisor_no_action_needed_when_healthy() -> None:
    """Healthy system returns no_action_needed=True with clear explanation."""
    snap = SIM_STATE.scan("healthy")
    an = analyze(snap)
    ctx = SystemContext(on_battery=False, in_meeting=False, active_mode="auto")
    rep = advise(snap, an, context=ctx)
    assert rep.no_action_needed is True
    assert rep.recommendations == []
