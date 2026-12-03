"""Reset lab state: stop hog processes, resume suspended apps, remove demo startup entries, clear data/."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import psutil

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from lab.fake_startup import remove_entries  # noqa: E402

DATA_DIR = ROOT_DIR / "data"


def stop_hog_processes() -> list[int]:
    """Terminate all running lab/hog.py processes safely."""
    killed: list[int] = []
    protected_pids = {os.getpid(), os.getppid()}
    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            pid = proc.info["pid"]
            if pid in protected_pids:
                continue
            pname = (proc.info.get("name") or "").lower()
            args = proc.info.get("cmdline") or []
            if "python" in pname and any(Path(a).name.lower() == "hog.py" for a in args):
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except psutil.TimeoutExpired:
                    proc.kill()
                killed.append(pid)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    return killed


def resume_suspended_actions() -> list[int]:
    """Resume any processes still suspended according to data/actions.json or core.actions."""
    resumed: list[int] = []
    actions_file = DATA_DIR / "actions.json"
    if not actions_file.exists():
        return resumed
    try:
        records = json.loads(actions_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return resumed

    for rec in records:
        if rec.get("type") == "suspend" and rec.get("status") == "applied":
            try:
                pid = int(rec["target"])
                psutil.Process(pid).resume()
                resumed.append(pid)
            except (ValueError, psutil.NoSuchProcess, psutil.AccessDenied):
                continue
    return resumed


def clear_data_files() -> list[str]:
    """Clear data/actions.json, data/snapshots.json, and data/report.json."""
    cleared: list[str] = []
    for fname in ("actions.json", "snapshots.json", "report.json"):
        path = DATA_DIR / fname
        if path.exists():
            path.unlink()
            cleared.append(fname)
    return cleared


def reset_all() -> dict[str, list[int] | list[str]]:
    """Run all cleanup steps and return a summary dict."""
    resumed = resume_suspended_actions()
    killed = stop_hog_processes()
    try:
        removed_startup = remove_entries()
    except PermissionError:
        removed_startup = []
    cleared_data = clear_data_files()
    return {
        "resumed_pids": resumed,
        "stopped_hogs": killed,
        "removed_startup": removed_startup,
        "cleared_files": cleared_data,
    }


def main() -> int:
    """CLI entrypoint for resetting all Revive lab artifacts."""
    summary = reset_all()
    print("Revive lab reset complete:")
    print(f"  Resumed suspended PIDs: {summary['resumed_pids']}")
    print(f"  Stopped hog.py PIDs:    {summary['stopped_hogs']}")
    print(f"  Removed startup items:  {summary['removed_startup']}")
    print(f"  Cleared data files:     {summary['cleared_files']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
