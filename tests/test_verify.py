"""Unit tests for core/verify.py."""

from __future__ import annotations

from core.simulate import SIM_STATE
from core.verify import compare
from schemas import ActionRecord


def test_compare_computes_deltas_and_estimated() -> None:
    """compare() computes score/RAM/CPU/startup deltas and labels boot savings as estimated."""
    before = SIM_STATE.scan("memory_bound")
    after = before.model_copy(deep=True)
    after.ram.used_pct = 74.0
    after.ram.avail_mb = 1065
    after.swap.sin_per_s = 20.0
    after.swap.sout_per_s = 40.0
    after.cpu.avg_pct = 42.0
    after.startup = after.startup[:6]

    actions = [
        ActionRecord(
            id="a1",
            ts=before.ts + 1,
            type="disable_startup",
            target="hkcu-run-Spotify",
            before={},
            after={},
            status="applied",
            message="Disabled Spotify",
        ),
        ActionRecord(
            id="a2",
            ts=before.ts + 2,
            type="suspend",
            target="5312",
            before={},
            after={},
            status="undone",
            message="Undid suspend",
        ),
    ]

    rep = compare(before, after, actions)
    assert rep.deltas.score > 0
    assert rep.deltas.avail_mb == 1065 - before.ram.avail_mb
    assert rep.deltas.swap_io_per_s < 0
    assert rep.deltas.cpu_pct == round(42.0 - before.cpu.avg_pct, 1)
    assert rep.deltas.startup_count == len(after.startup) - len(before.startup)
    assert len(rep.actions) == 1
    assert any("boot-time saving" in e.lower() for e in rep.estimated)
