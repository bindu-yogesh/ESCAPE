"""Append-only atomic JSON undo log with thread locking."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

from schemas import ActionRecord

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_LOG_PATH = ROOT_DIR / "data" / "actions.json"

_LOCK = threading.Lock()


def _resolve_path(log_path: Path | None) -> Path:
    if log_path is not None:
        return log_path
    env_dir = os.environ.get("REVIVE_DATA_DIR")
    if env_dir:
        return Path(env_dir) / "actions.json"
    return DEFAULT_LOG_PATH


def _read_unlocked(path: Path) -> list[ActionRecord]:
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return [ActionRecord(**item) for item in raw]
    except json.JSONDecodeError:
        try:
            corrupt_path = path.with_suffix(".json.corrupt")
            if not corrupt_path.exists():
                corrupt_path.write_bytes(path.read_bytes())
        except OSError:
            pass
        return []
    except (OSError, TypeError, ValueError):
        return []


def _write_unlocked(path: Path, records: list[ActionRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps([rec.model_dump() for rec in records], indent=2)
    fd, tmp_name = tempfile.mkstemp(prefix="actions_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def new_record(
    action_type: str,
    target: str,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | str = "",
    status: str = "previewed",
    message: str = "",
    log_path: Path | None = None,
) -> ActionRecord:
    """Create a new ActionRecord with the next sequential ID (a1, a2, ...)."""
    path = _resolve_path(log_path)
    with _LOCK:
        records = _read_unlocked(path)
        next_id = f"a{len(records) + 1}"
        return ActionRecord(
            id=next_id,
            ts=int(time.time()),
            type=action_type,
            target=target,
            before=before or {},
            after=after,
            status=status,  # type: ignore[arg-type]
            message=message,
        )


def save(record: ActionRecord, log_path: Path | None = None) -> ActionRecord:
    """Atomically append a new record or update an existing record by ID."""
    path = _resolve_path(log_path)
    with _LOCK:
        records = _read_unlocked(path)
        updated = False
        for idx, existing in enumerate(records):
            if existing.id == record.id:
                records[idx] = record
                updated = True
                break
        if not updated:
            records.append(record)
        _write_unlocked(path, records)
    if log_path is None:
        try:
            from core import storage
            storage.save_action_record(record)
        except Exception:
            pass
    return record


def get(action_id: str, log_path: Path | None = None) -> ActionRecord | None:
    """Return an ActionRecord by ID, or None if not found."""
    path = _resolve_path(log_path)
    with _LOCK:
        for rec in _read_unlocked(path):
            if rec.id == action_id:
                return rec
    return None


def list_all(log_path: Path | None = None) -> list[ActionRecord]:
    """Return all recorded ActionRecords in chronological order."""
    path = _resolve_path(log_path)
    with _LOCK:
        return _read_unlocked(path)


def mark_undone(
    action_id: str,
    message: str = "",
    after: dict[str, Any] | str | None = None,
    log_path: Path | None = None,
) -> ActionRecord | None:
    """Mark an existing record as undone atomically."""
    path = _resolve_path(log_path)
    with _LOCK:
        records = _read_unlocked(path)
        for idx, rec in enumerate(records):
            if rec.id == action_id:
                updated = rec.model_copy(
                    update={
                        "status": "undone",
                        "message": message or f"Undid {rec.type} on {rec.target}.",
                        "after": after if after is not None else rec.after,
                    }
                )
                records[idx] = updated
                _write_unlocked(path, records)
                if log_path is None:
                    try:
                        from core import storage
                        storage.save_action_record(updated)
                    except Exception:
                        pass
                return updated
    return None
