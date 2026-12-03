"""Unit tests for core/undo.py."""

from __future__ import annotations

from core import undo


def test_undo_log_lifecycle(tmp_path) -> None:
    """new_record, save, get, list_all, and mark_undone persist atomically."""
    log = tmp_path / "actions.json"
    r1 = undo.new_record("lower_priority", "1234", before={"nice": 32}, status="previewed", log_path=log)
    assert r1.id == "a1"
    undo.save(r1, log_path=log)

    r1_applied = r1.model_copy(update={"status": "applied", "after": {"nice": 16384}})
    undo.save(r1_applied, log_path=log)
    assert len(undo.list_all(log_path=log)) == 1
    assert undo.get("a1", log_path=log).status == "applied"

    r2 = undo.new_record("suspend", "5678", before={"pid": 5678}, status="applied", log_path=log)
    assert r2.id == "a2"
    undo.save(r2, log_path=log)
    assert len(undo.list_all(log_path=log)) == 2

    undone = undo.mark_undone("a1", message="Restored", log_path=log)
    assert undone is not None
    assert undone.status == "undone"
    assert undo.get("a1", log_path=log).status == "undone"
    assert undo.get("missing", log_path=log) is None
