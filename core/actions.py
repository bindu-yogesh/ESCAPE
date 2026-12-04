"""Safe, whitelist-enforced, PID-identity-verified reversible remediation actions."""

from __future__ import annotations

import os
import platform
import time
from pathlib import Path
from typing import Any

import psutil

from core import undo as undo_log
from core.collector import resolve_display_name
from core.whitelist import can_touch, is_protected
from schemas import ActionPreview, ActionRecord, ActionRequest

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


def _capture_identity(proc: psutil.Process) -> dict[str, Any]:
    """Capture PID, OS process name, display name, and creation timestamp."""
    return {
        "pid": int(proc.pid),
        "proc_name": proc.name(),
        "name": _display_name_for_proc(proc),
        "pid_create_time": float(proc.create_time()),
    }


def _verify_identity(proc: psutil.Process, expected_ctime: float, expected_proc_name: str) -> tuple[bool, str]:
    """Verify live process still matches recorded creation time and name."""
    try:
        cur_ctime = float(proc.create_time())
        cur_name = proc.name()
    except psutil.NoSuchProcess:
        return False, f"Process PID {proc.pid} exited before operation completed."
    except (psutil.AccessDenied, psutil.ZombieProcess) as exc:
        return False, f"Cannot verify identity of PID {proc.pid}: {exc}"

    if abs(cur_ctime - expected_ctime) > 1.0:
        return False, f"Refused: PID {proc.pid} was recycled by another process ({cur_name})."
    if expected_proc_name and cur_name.lower() != expected_proc_name.lower():
        return False, f"Refused: PID {proc.pid} name changed from {expected_proc_name} to {cur_name}."
    return True, "OK"


def _validate_recorded_process(rec: ActionRecord) -> tuple[bool, psutil.Process | None, str]:
    """Ensure the recorded PID still refers to the exact same non-protected process."""
    try:
        pid = int(rec.before["pid"])
    except (KeyError, TypeError, ValueError):
        return False, None, f"Action '{rec.id}' is missing recorded PID metadata."

    try:
        proc = psutil.Process(pid)
        cur_name = proc.name()
    except psutil.NoSuchProcess:
        return False, None, f"Process PID {pid} has exited; nothing to restore."
    except (psutil.AccessDenied, psutil.ZombieProcess) as exc:
        return False, None, f"Access denied inspecting PID {pid}: {exc}"

    if "pid_create_time" in rec.before:
        ok, msg = _verify_identity(
            proc,
            float(rec.before["pid_create_time"]),
            str(rec.before.get("proc_name", "")),
        )
        if not ok:
            return False, None, msg

    try:
        exe = proc.exe()
    except (psutil.AccessDenied, psutil.NoSuchProcess):
        exe = None
    if is_protected(cur_name, exe_path=exe, pid=pid):
        return False, None, f"Refused undo: PID {pid} ({cur_name}) is a protected process."

    return True, proc, "OK"


def preview(req: ActionRequest, log_path: Path | None = None) -> dict[str, Any]:
    """Dry-run validation and plain-language summary without changing OS state."""
    if req.type == "disable_startup":
        try:
            before = _os_mod.read_startup_entry(req.target)
        except Exception as exc:
            return ActionPreview(
                type=req.type,
                target=req.target,
                can_apply=False,
                summary=str(exc),
                reason="Blocked",
                risk="low",
                reversible=False,
            ).model_dump()
        return ActionPreview(
            type=req.type,
            target=req.target,
            can_apply=True,
            summary=f"{before['name']} will be removed from automatic startup ({before['source']}). You can re-enable it any time.",
            reason="Reversible startup change",
            risk="low",
            reversible=True,
        ).model_dump()

    if req.type in ("lower_priority", "suspend", "close_application"):
        if req.type == "close_application" and os.environ.get("REVIVE_SIMULATE", "0") == "1":
            return ActionPreview(
                type=req.type,
                target=req.target,
                can_apply=False,
                summary="Close Application is unavailable in simulated mode (live OS window closure is disabled so Revive never pretends an application exited).",
                reason="Simulated mode",
                risk="high",
                reversible=False,
            ).model_dump()

        try:
            pid = _parse_pid(req.target)
        except ValueError as exc:
            return ActionPreview(
                type=req.type,
                target=req.target,
                can_apply=False,
                summary=str(exc),
                reason="Malformed target",
                risk="low",
                reversible=False,
            ).model_dump()

        ok, reason = can_touch(pid)
        if not ok:
            return ActionPreview(
                type=req.type,
                target=req.target,
                can_apply=False,
                summary=reason,
                reason="Protected",
                risk="low",
                reversible=False,
            ).model_dump()

        try:
            proc = psutil.Process(pid)
            name = _display_name_for_proc(proc)
            rss_mb = proc.memory_info().rss / (1024 * 1024)
            cpu_pct = proc.cpu_percent(interval=None)
        except (psutil.NoSuchProcess, psutil.AccessDenied) as exc:
            return ActionPreview(
                type=req.type,
                target=req.target,
                can_apply=False,
                summary=str(exc),
                reason="Unavailable",
                risk="low",
                reversible=False,
            ).model_dump()

        if req.type == "close_application":
            windows = _os_mod.list_process_windows(pid)
            if not windows:
                return ActionPreview(
                    type=req.type,
                    target=req.target,
                    can_apply=False,
                    summary=f"Graceful Close Application is unavailable for {name} (PID {pid}): no visible top-level window found (Revive never kills background processes silently).",
                    reason="No visible window",
                    risk="high",
                    reversible=False,
                ).model_dump()
            return ActionPreview(
                type=req.type,
                target=req.target,
                can_apply=True,
                summary=(
                    f"Close Application: {name} (PID {pid} · Memory {rss_mb:.0f} MB · CPU {cpu_pct:.1f}%) will be asked politely to close its visible window(s). "
                    "Warning: any unsaved work inside this application may be lost. This action is irreversible."
                ),
                reason="Irreversible graceful close",
                risk="high",
                reversible=False,
            ).model_dump()

        if req.type == "lower_priority":
            return ActionPreview(
                type=req.type,
                target=req.target,
                can_apply=True,
                summary=f"{name} will run at lower priority. It keeps working but yields CPU to what you are using.",
                reason="Reversible priority change",
                risk="low",
                reversible=True,
            ).model_dump()
        return ActionPreview(
            type=req.type,
            target=req.target,
            can_apply=True,
            summary=f"This idle process ({name}, {rss_mb:.0f} MB) will be paused if CPU stays under 1%. Resume any time.",
            reason="Reversible suspend",
            risk="medium",
            reversible=True,
        ).model_dump()

    return ActionPreview(
        type=req.type,
        target=req.target,
        can_apply=False,
        summary=f"Unsupported action '{req.type}'.",
        reason="Invalid action",
        risk="low",
        reversible=False,
    ).model_dump()


def apply(
    req: ActionRequest,
    log_path: Path | None = None,
    cpu_check_s: float = 2.0,
    source: str = "manual",
    batch_id: str | None = None,
) -> ActionRecord:
    """Apply a reversible action after checking the whitelist, process identity, and saving undo state first."""
    def _tag(r: ActionRecord) -> ActionRecord:
        return r.model_copy(update={"source": source, "batch_id": batch_id})

    existing = undo_log.list_all(log_path)
    if any(r.status == "applied" and r.type == req.type and r.target == req.target for r in existing):
        rec = _tag(
            undo_log.new_record(
                req.type,
                req.target,
                status="failed",
                message=f"Action '{req.type}' is already applied to '{req.target}'.",
                log_path=log_path,
            )
        )
        return undo_log.save(rec, log_path=log_path)

    if req.type == "disable_startup":
        try:
            before = _os_mod.read_startup_entry(req.target)
        except Exception as exc:
            rec = _tag(undo_log.new_record(req.type, req.target, status="failed", message=str(exc), log_path=log_path))
            return undo_log.save(rec, log_path=log_path)

        rec = _tag(
            undo_log.new_record(
                req.type,
                req.target,
                before=before,
                after={},
                status="previewed",
                message=f"Preparing to disable startup item {before['name']}.",
                log_path=log_path,
            )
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

    if req.type in ("lower_priority", "suspend", "close_application"):
        if req.type == "close_application" and os.environ.get("REVIVE_SIMULATE", "0") == "1":
            rec = _tag(
                undo_log.new_record(
                    req.type,
                    req.target,
                    status="failed",
                    message="Close Application is rejected in simulated mode because real applications are not closed in simulation.",
                    log_path=log_path,
                )
            )
            return undo_log.save(rec, log_path=log_path)

        try:
            pid = _parse_pid(req.target)
        except ValueError as exc:
            rec = _tag(undo_log.new_record(req.type, req.target, status="failed", message=str(exc), log_path=log_path))
            return undo_log.save(rec, log_path=log_path)

        ok, reason = can_touch(pid)
        if not ok:
            rec = _tag(undo_log.new_record(req.type, req.target, status="failed", message=reason, log_path=log_path))
            return undo_log.save(rec, log_path=log_path)

        try:
            proc = psutil.Process(pid)
            identity = _capture_identity(proc)
            name = str(identity["name"])
            if req.type == "close_application":
                before = {**identity, "reversible": False}
                rec = _tag(
                    undo_log.new_record(
                        req.type,
                        req.target,
                        before=before,
                        after={},
                        status="previewed",
                        message=f"Requesting graceful window close for {name} (PID {pid}).",
                        log_path=log_path,
                    )
                )
                undo_log.save(rec, log_path=log_path)

                id_ok, id_msg = _verify_identity(proc, identity["pid_create_time"], identity["proc_name"])
                if not id_ok:
                    rec = rec.model_copy(update={"status": "failed", "message": id_msg})
                    return undo_log.save(rec, log_path=log_path)

                res = _os_mod.request_graceful_close(
                    pid,
                    timeout_s=6.0,
                    expected_ctime=identity["pid_create_time"],
                    expected_name=identity["proc_name"],
                )
                exited = bool(res.get("exited", False))
                rec = rec.model_copy(
                    update={
                        "after": {
                            "outcome": res.get("status", "failed"),
                            "exited": exited,
                            "windows_closed": int(res.get("windows_closed", 0)),
                            "reversible": False,
                        },
                        "status": "applied" if exited else "failed",
                        "message": str(res.get("message", "Graceful close did not complete.")),
                    }
                )
                return undo_log.save(rec, log_path=log_path)

            if req.type == "lower_priority":
                old_nice = int(proc.nice())
                before = {**identity, "nice": old_nice}
                rec = _tag(
                    undo_log.new_record(
                        req.type,
                        req.target,
                        before=before,
                        after={},
                        status="previewed",
                        message=f"Preparing to lower priority of {name} (PID {pid}).",
                        log_path=log_path,
                    )
                )
                undo_log.save(rec, log_path=log_path)

                id_ok, id_msg = _verify_identity(proc, identity["pid_create_time"], identity["proc_name"])
                if not id_ok:
                    rec = rec.model_copy(update={"status": "failed", "message": id_msg})
                    return undo_log.save(rec, log_path=log_path)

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

            cpu_pct = _measure_process_cpu(proc, cpu_check_s)
            if cpu_pct >= 1.0:
                rec = _tag(
                    undo_log.new_record(
                        req.type,
                        req.target,
                        status="failed",
                        message=f"Refused to suspend {name} (PID {pid}): process is active ({cpu_pct:.1f}% CPU >= 1%).",
                        log_path=log_path,
                    )
                )
                return undo_log.save(rec, log_path=log_path)

            ok_after, reason_after = can_touch(pid)
            if not ok_after:
                rec = _tag(undo_log.new_record(req.type, req.target, status="failed", message=reason_after, log_path=log_path))
                return undo_log.save(rec, log_path=log_path)

            before = {**identity, "status": proc.status()}
            rec = _tag(
                undo_log.new_record(
                    req.type,
                    req.target,
                    before=before,
                    after={},
                    status="previewed",
                    message=f"Preparing to suspend idle process {name} (PID {pid}).",
                    log_path=log_path,
                )
            )
            undo_log.save(rec, log_path=log_path)

            id_ok, id_msg = _verify_identity(proc, identity["pid_create_time"], identity["proc_name"])
            if not id_ok:
                rec = rec.model_copy(update={"status": "failed", "message": id_msg})
                return undo_log.save(rec, log_path=log_path)

            proc.suspend()
            rec = rec.model_copy(
                update={
                    "after": {"suspended": True},
                    "status": "applied",
                    "message": f"Suspended idle process {name} (PID {pid}).",
                }
            )
            return undo_log.save(rec, log_path=log_path)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess) as exc:
            rec = _tag(undo_log.new_record(req.type, req.target, status="failed", message=f"Process unavailable: {exc}", log_path=log_path))
            return undo_log.save(rec, log_path=log_path)
        except Exception as exc:
            rec = _tag(undo_log.new_record(req.type, req.target, status="failed", message=f"Action failed: {exc}", log_path=log_path))
            return undo_log.save(rec, log_path=log_path)

    rec = _tag(undo_log.new_record(req.type, req.target, status="failed", message=f"Unsupported action '{req.type}'.", log_path=log_path))
    return undo_log.save(rec, log_path=log_path)


def undo(action_id: str, log_path: Path | None = None) -> ActionRecord:
    """Undo a previously applied action after verifying process identity and update the undo log."""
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
        if rec.type == "close_application":
            return rec.model_copy(
                update={
                    "status": "failed",
                    "message": "Cannot undo 'close_application': closing an application is irreversible.",
                }
            )
        if rec.type == "disable_startup":
            after = _os_mod.restore_startup_entry(rec.before)
            msg = f"Restored startup item {rec.before.get('name', rec.target)}."
        elif rec.type in ("lower_priority", "suspend"):
            ok, proc, reason = _validate_recorded_process(rec)
            if not ok or proc is None:
                return rec.model_copy(update={"status": "failed", "message": reason})
            if rec.type == "lower_priority":
                old_nice = int(rec.before["nice"])
                proc.nice(old_nice)
                after = {"nice": old_nice, "restored": True}
                msg = f"Restored priority of PID {proc.pid}."
            else:
                proc.resume()
                after = {"resumed": True}
                msg = f"Resumed process PID {proc.pid}."
        else:
            return rec.model_copy(update={"status": "failed", "message": f"Unsupported undo type '{rec.type}'."})
    except Exception as exc:
        return rec.model_copy(update={"status": "failed", "message": f"Undo failed: {exc}"})

    updated = undo_log.mark_undone(action_id, message=msg, after=after, log_path=log_path)
    return updated if updated is not None else rec


def verify_action_target_state(rec: ActionRecord) -> dict[str, Any]:
    """Check real OS state before offering restore so stale records never masquerade as active changes."""
    if rec.status != "applied":
        return {
            "can_restore": False,
            "state": rec.status,
            "reason": None,
        }
    if rec.type == "close_application":
        return {
            "can_restore": False,
            "state": "no_longer_reversible",
            "reason": "Closing an application cannot be undone.",
        }
    if rec.type == "disable_startup":
        try:
            _os_mod.read_startup_entry(rec.target)
            # If the startup entry is active in the live registry/autostart folder again, it was already restored.
            return {
                "can_restore": False,
                "state": "no_longer_reversible",
                "reason": "This startup setting already appears to be enabled again.",
            }
        except Exception:
            # Verify backup payload exists so restoration can succeed
            if rec.before.get("kind") == "registry":
                if rec.before.get("value") is not None and rec.before.get("name"):
                    return {"can_restore": True, "state": "applied", "reason": None}
            elif rec.before.get("disabled_path") and Path(str(rec.before["disabled_path"])).exists():
                return {"can_restore": True, "state": "applied", "reason": None}
            return {
                "can_restore": False,
                "state": "unverified",
                "reason": "Current startup backup state could not be verified safely.",
            }

    if rec.type in ("lower_priority", "suspend"):
        try:
            pid = int(rec.before["pid"])
            proc = psutil.Process(pid)
            cur_name = proc.name()
        except psutil.NoSuchProcess:
            return {
                "can_restore": False,
                "state": "no_longer_reversible",
                "reason": "This application is no longer open, so nothing needs restoring.",
            }
        except (KeyError, TypeError, ValueError):
            return {
                "can_restore": False,
                "state": "unverified",
                "reason": "Current application details could not be verified.",
            }
        except (psutil.AccessDenied, psutil.ZombieProcess):
            return {
                "can_restore": False,
                "state": "unverified",
                "reason": "Current state could not be verified because Windows restricted access.",
            }

        if "pid_create_time" in rec.before:
            ok, _msg = _verify_identity(
                proc,
                float(rec.before["pid_create_time"]),
                str(rec.before.get("proc_name", "")),
            )
            if not ok:
                return {
                    "can_restore": False,
                    "state": "no_longer_reversible",
                    "reason": "We could not safely confirm that this is the same application, so restoration is unavailable.",
                }

        if rec.type == "lower_priority":
            try:
                cur_nice = int(proc.nice())
                applied_nice = rec.after.get("nice") if isinstance(rec.after, dict) else None
                if applied_nice is not None and cur_nice != int(applied_nice):
                    return {
                        "can_restore": False,
                        "state": "no_longer_reversible",
                        "reason": "The application's priority has already changed back or was modified elsewhere.",
                    }
            except Exception:
                return {
                    "can_restore": False,
                    "state": "unverified",
                    "reason": "Current state could not be verified.",
                }
        return {"can_restore": True, "state": "applied", "reason": None}

    return {"can_restore": False, "state": "unverified", "reason": "Current state could not be verified."}


def resume_all(log_path: Path | None = None) -> list[ActionRecord]:
    """Resume all processes currently marked as suspended in the undo log, verifying identity."""
    results: list[ActionRecord] = []
    for rec in undo_log.list_all(log_path=log_path):
        if rec.type == "suspend" and rec.status == "applied":
            results.append(undo(rec.id, log_path=log_path))
    return results
