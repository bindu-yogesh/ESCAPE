"""Safe, whitelist-enforced, reversible remediation actions."""

from __future__ import annotations

import platform
import time
from pathlib import Path
from typing import Any

import psutil

from core import undo as undo_log
from core.collector import resolve_display_name
from core.whitelist import can_touch
from schemas import ActionRecord, ActionRequest

if platform.system() == "Windows":
    from core import os_windows as _os_mod
else:
    from core import os_linux as _os_mod


def _parse_pid(target: str) -> int:
    if not target or not target.strip().isdigit():
        raise ValueError(f"Malformed PID target '{target}'.")
    pid = int(target.strip())
    if pid <= 0:
        raise ValueError(f"PID must be positive, got {pid}.")
    return pid


def _display_name_for_proc(proc: psutil.Process) -> str:
    raw = proc.name()
    if "python" in raw.lower():
        try:
            return resolve_display_name(raw, proc.cmdline())
        except (psutil.AccessDenied, psutil.NoSuchProcess):
            pass
    return raw


def _measure_process_cpu(proc: psutil.Process, duration_s: float) -> float:
    cores = psutil.cpu_count(logical=True) or 1
    proc.cpu_percent(interval=None)
    time.sleep(max(0.1, duration_s))
    return round(proc.cpu_percent(interval=None) / cores, 2)


def preview(req: ActionRequest, log_path: Path | None = None) -> dict[str, Any]:
    """Dry-run validation and plain-language summary without changing OS state."""
    if req.type == "disable_startup":
        try:
            before = _os_mod.read_startup_entry(req.target)
        except Exception as exc:
            return {"type": req.type, "target": req.target, "can_apply": False, "summary": str(exc), "reason": "Blocked"}
        return {
            "type": req.type,
            "target": req.target,
            "can_apply": True,
            "summary": f"{before['name']} will be removed from automatic startup ({before['source']}). You can re-enable it any time.",
            "reason": "Reversible startup change",
        }

    if req.type in ("lower_priority", "suspend"):
        try:
            pid = _parse_pid(req.target)
        except ValueError as exc:
            return {"type": req.type, "target": req.target, "can_apply": False, "summary": str(exc), "reason": "Malformed target"}

        ok, reason = can_touch(pid)
        if not ok:
            return {"type": req.type, "target": req.target, "can_apply": False, "summary": reason, "reason": "Protected"}

        try:
            proc = psutil.Process(pid)
            name = _display_name_for_proc(proc)
            rss_mb = proc.memory_info().rss / (1024 * 1024)
        except (psutil.NoSuchProcess, psutil.AccessDenied) as exc:
            return {"type": req.type, "target": req.target, "can_apply": False, "summary": str(exc), "reason": "Unavailable"}

        if req.type == "lower_priority":
            return {
                "type": req.type,
                "target": req.target,
                "can_apply": True,
                "summary": f"{name} will run at lower priority. It keeps working but yields CPU to what you are using.",
                "reason": "Reversible priority change",
            }
        return {
            "type": req.type,
            "target": req.target,
            "can_apply": True,
            "summary": f"This idle process ({name}, {rss_mb:.0f} MB) will be paused if CPU stays under 1%. Resume any time.",
            "reason": "Reversible suspend",
        }

    return {"type": req.type, "target": req.target, "can_apply": False, "summary": f"Unsupported action '{req.type}'.", "reason": "Invalid action"}


def apply(req: ActionRequest, log_path: Path | None = None, cpu_check_s: float = 2.0) -> ActionRecord:
    """Apply a reversible action after checking the whitelist and saving the undo record first."""
    existing = undo_log.list_all(log_path)
    if any(r.status == "applied" and r.type == req.type and r.target == req.target for r in existing):
        rec = undo_log.new_record(
            req.type,
            req.target,
            status="failed",
            message=f"Action '{req.type}' is already applied to '{req.target}'.",
            log_path=log_path,
        )
        return undo_log.save(rec, log_path=log_path)

    if req.type == "disable_startup":
        try:
            before = _os_mod.read_startup_entry(req.target)
        except Exception as exc:
            rec = undo_log.new_record(req.type, req.target, status="failed", message=str(exc), log_path=log_path)
            return undo_log.save(rec, log_path=log_path)

        rec = undo_log.new_record(
            req.type,
            req.target,
            before=before,
            after={},
            status="previewed",
            message=f"Preparing to disable startup item {before['name']}.",
            log_path=log_path,
        )
        undo_log.save(rec, log_path=log_path)

        try:
            after = _os_mod.disable_startup_entry(before)
            rec = rec.model_copy(
                update={
                    "after": after,
                    "status": "applied",
                    "message": f"Disabled startup item {before['name']}.",
                }
            )
        except Exception as exc:
            rec = rec.model_copy(update={"status": "failed", "message": f"Failed to disable startup item: {exc}"})
        return undo_log.save(rec, log_path=log_path)

    if req.type in ("lower_priority", "suspend"):
        try:
            pid = _parse_pid(req.target)
        except ValueError as exc:
            rec = undo_log.new_record(req.type, req.target, status="failed", message=str(exc), log_path=log_path)
            return undo_log.save(rec, log_path=log_path)

        ok, reason = can_touch(pid)
        if not ok:
            rec = undo_log.new_record(req.type, req.target, status="failed", message=reason, log_path=log_path)
            return undo_log.save(rec, log_path=log_path)

        try:
            proc = psutil.Process(pid)
            name = _display_name_for_proc(proc)
            if req.type == "lower_priority":
                old_nice = int(proc.nice())
                before = {"pid": pid, "name": name, "nice": old_nice}
                rec = undo_log.new_record(
                    req.type,
                    req.target,
                    before=before,
                    after={},
                    status="previewed",
                    message=f"Preparing to lower priority of {name} (PID {pid}).",
                    log_path=log_path,
                )
                undo_log.save(rec, log_path=log_path)

                new_nice = _os_mod.get_lower_priority_value()
                proc.nice(new_nice)
                rec = rec.model_copy(
                    update={
                        "after": {"nice": new_nice},
                        "status": "applied",
                        "message": f"Lowered priority of {name} (PID {pid}).",
                    }
                )
                return undo_log.save(rec, log_path=log_path)

            # suspend: re-measure CPU over 2 seconds before suspending
            cpu_pct = _measure_process_cpu(proc, cpu_check_s)
            if cpu_pct >= 1.0:
                rec = undo_log.new_record(
                    req.type,
                    req.target,
                    status="failed",
                    message=f"Refused to suspend {name} (PID {pid}): process is active ({cpu_pct:.1f}% CPU >= 1%).",
                    log_path=log_path,
                )
                return undo_log.save(rec, log_path=log_path)

            before = {"pid": pid, "name": name, "status": proc.status()}
            rec = undo_log.new_record(
                req.type,
                req.target,
                before=before,
                after={},
                status="previewed",
                message=f"Preparing to suspend idle process {name} (PID {pid}).",
                log_path=log_path,
            )
            undo_log.save(rec, log_path=log_path)

            proc.suspend()
            rec = rec.model_copy(
                update={
                    "after": {"suspended": True},
                    "status": "applied",
                    "message": f"Suspended idle process {name} (PID {pid}).",
                }
            )
            return undo_log.save(rec, log_path=log_path)
        except Exception as exc:
            rec = undo_log.new_record(req.type, req.target, status="failed", message=f"Action failed: {exc}", log_path=log_path)
            return undo_log.save(rec, log_path=log_path)

    rec = undo_log.new_record(req.type, req.target, status="failed", message=f"Unsupported action '{req.type}'.", log_path=log_path)
    return undo_log.save(rec, log_path=log_path)


def undo(action_id: str, log_path: Path | None = None) -> ActionRecord:
    """Undo a previously applied action and update the undo log."""
    rec = undo_log.get(action_id, log_path=log_path)
    if rec is None:
        return ActionRecord(
            id=action_id,
            ts=int(time.time()),
            type="unknown",
            target="",
            before={},
            after={},
            status="failed",
            message=f"Unknown action id '{action_id}'.",
        )
    if rec.status != "applied":
        return ActionRecord(
            id=rec.id,
            ts=int(time.time()),
            type=rec.type,
            target=rec.target,
            before=rec.before,
            after=rec.after,
            status="failed",
            message=f"Cannot undo action '{action_id}' with status '{rec.status}'.",
        )

    try:
        if rec.type == "disable_startup":
            after = _os_mod.restore_startup_entry(rec.before)
            msg = f"Restored startup item {rec.before.get('name', rec.target)}."
        elif rec.type == "lower_priority":
            pid = int(rec.before["pid"])
            old_nice = int(rec.before["nice"])
            psutil.Process(pid).nice(old_nice)
            after = {"nice": old_nice, "restored": True}
            msg = f"Restored priority of PID {pid}."
        elif rec.type == "suspend":
            pid = int(rec.before["pid"])
            psutil.Process(pid).resume()
            after = {"resumed": True}
            msg = f"Resumed process PID {pid}."
        else:
            return rec.model_copy(update={"status": "failed", "message": f"Unsupported undo type '{rec.type}'."})
    except Exception as exc:
        return rec.model_copy(update={"status": "failed", "message": f"Undo failed: {exc}"})

    updated = undo_log.mark_undone(action_id, message=msg, after=after, log_path=log_path)
    return updated if updated is not None else rec


def resume_all(log_path: Path | None = None) -> list[ActionRecord]:
    """Resume all processes currently marked as suspended in the undo log."""
    results: list[ActionRecord] = []
    for rec in undo_log.list_all(log_path=log_path):
        if rec.type == "suspend" and rec.status == "applied":
            results.append(undo(rec.id, log_path=log_path))
    return results
