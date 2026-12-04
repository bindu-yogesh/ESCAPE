"""Tests for Feature 4 (Live What-If Performance Simulator)."""

from __future__ import annotations

from core.simulate import SIM_STATE
from core.whatif import simulate_whatif
from schemas import ActionRequest


def test_whatif_estimates_without_mutating_snapshot() -> None:
    """simulate_whatif projects conservative range, blocks protected PIDs, and marks estimated=True."""
    snap = SIM_STATE.scan("memory_bound")
    orig_avail = snap.ram.avail_mb

    rep = simulate_whatif(
        snap,
        [
            ActionRequest(type="suspend", target="5312"),          # Teams.exe idle 820 MB
            ActionRequest(type="lower_priority", target="4120"),   # chrome.exe active
            ActionRequest(type="suspend", target="2890"),          # MsMpEng.exe protected
        ],
    )
    assert snap.ram.avail_mb == orig_avail
    assert rep.estimated is True
    assert rep.projected_score >= rep.current_score
    assert rep.score_range_low <= rep.projected_score <= rep.score_range_high
    assert rep.estimated_avail_mb_delta > 0
    assert any("MsMpEng.exe" in b for b in rep.blocked_targets)
    assert len(rep.assumptions) == 2
