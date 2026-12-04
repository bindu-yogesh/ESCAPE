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
    assert rep.before_metrics is not None
    assert rep.after_metrics is not None
    assert rep.outcome == "Improved"
    assert rep.regressed is False


def test_verify_classifications_and_regression_rollback(tmp_path, monkeypatch) -> None:
    """VerifyReport classifies Unchanged, Worsened, Inconclusive and guards auto-rollback behind explicit policy."""
    from core import storage, undo, verify
    from schemas import SelfHealPolicy

    monkeypatch.setenv("REVIVE_DATA_DIR", str(tmp_path))
    storage.init_db()

    before = SIM_STATE.scan("memory_bound")

    # Unchanged within noise band
    rep_same = compare(before, before.model_copy(deep=True), [], sample_duration_s=8.0)
    assert rep_same.outcome == "Unchanged"
    assert rep_same.regressed is False

    # Inconclusive when sample window < 2.0s
    rep_short = compare(before, before.model_copy(deep=True), [], sample_duration_s=0.8)
    assert rep_short.outcome == "Inconclusive"

    # Worsened -> regressed=True & rollback_recommended=True
    worse = before.model_copy(deep=True)
    worse.ram.used_pct = 98.0
    worse.ram.avail_mb = 80
    worse.cpu.avg_pct = 92.0
    rep_worse = compare(before, worse, [], sample_duration_s=8.0)
    assert rep_worse.outcome == "Worsened"
    assert rep_worse.regressed is True
    assert rep_worse.rollback_recommended is True

    # Auto-rollback disabled by default -> run_verify_with_after does NOT roll back
    log = tmp_path / "actions.json"
    rec = ActionRecord(id="a1", ts=before.ts + 1, type="lower_priority", target="99999", before={}, after={}, status="applied", message="x")
    undo.save(rec, log_path=log)
    monkeypatch.setattr(verify, "collect", lambda duration_s=8.0: worse)
    rep_no_rb, _ = verify.run_verify_with_after(before, settle_s=0.0, collect_s=3.0, log_path=log, persist=True)
    assert rep_no_rb.regressed is True
    assert rep_no_rb.rolled_back_ids == []

    # Enable explicit auto_rollback_on_regression policy -> triggers rollback_actions
    storage.save_self_heal_policy(SelfHealPolicy(auto_rollback_on_regression=True))
    monkeypatch.setattr(verify, "rollback_actions", lambda ids, log_path=None: list(ids))
    rep_rb, _ = verify.run_verify_with_after(before, settle_s=0.0, collect_s=3.0, log_path=log, persist=True)
    assert rep_rb.rolled_back_ids == ["a1"]
