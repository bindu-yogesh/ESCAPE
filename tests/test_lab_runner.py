"""Tests for Feature 8 (Controlled Performance Experiment Lab Runner)."""

from __future__ import annotations

from core import lab_runner, storage
from schemas import ExperimentRequest


def test_lab_runner_bounded_lifecycle_and_cleanup(tmp_path, monkeypatch) -> None:
    """start_experiment enforces bounds, captures before/during/after, and stop_experiment cleans up."""
    monkeypatch.setenv("REVIVE_DATA_DIR", str(tmp_path))
    storage.init_db()

    exp = lab_runner.start_experiment(ExperimentRequest(preset="idle_memory", duration_s=30, mem_mb=120))
    try:
        assert exp.state == "running"
        assert exp.user_initiated is True
        assert exp.before is not None
        assert exp.during is not None
        assert len(exp.pids) >= 1
        assert len(lab_runner.get_experiment_pids()) >= 1
    finally:
        stopped = lab_runner.stop_experiment()
        assert stopped is not None
        assert stopped.state in ("stopped", "completed")
        assert stopped.after is not None
        assert lab_runner.get_experiment_pids() == set()
