"""Linux-specific metrics, startup discovery, and foreground checks."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from core.whitelist import STARTUP_PROTECTED_KEYWORDS, is_startup_protected
from schemas import StartupItem

VMSTAT_PATH = Path("/proc/vmstat")
MEMINFO_PATH = Path("/proc/meminfo")


def get_commit_pct() -> float | None:
    """Return Linux virtual memory commit ratio from /proc/meminfo if available."""
    try:
        vals: dict[str, int] = {}
        for line in MEMINFO_PATH.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] in ("Committed_AS:", "CommitLimit:"):
                vals[parts[0].rstrip(":")] = int(parts[1])
        if vals.get("CommitLimit", 0) > 0 and "Committed_AS" in vals:
            return round(100.0 * vals["Committed_AS"] / vals["CommitLimit"], 1)
    except (OSError, ValueError):
        pass
    return None


def _read_vmstat() -> dict[str, int]:
    """Parse pswpin, pswpout, and pgmajfault counters from /proc/vmstat."""
    stats: dict[str, int] = {"pswpin": 0, "pswpout": 0, "pgmajfault": 0}
    try:
        text = VMSTAT_PATH.read_text(encoding="utf-8")
    except OSError:
        return stats
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] in stats:
            try:
                stats[parts[0]] = int(parts[1])
            except ValueError:
                continue
    return stats


def get_paging_details(
    prev_state: dict[str, int] | None,
    elapsed_s: float,
    mem_samples: dict[int, Any] | None = None,
) -> tuple[dict[str, int], float, float, float, float | None, str]:
    """Sample /proc/vmstat deltas with explicit source tagging."""
    if not VMSTAT_PATH.exists():
        return {"pswpin": 0, "pswpout": 0, "pgmajfault": 0}, 0.0, 0.0, 0.0, None, "unavailable"
    current = _read_vmstat()
    if prev_state is None or elapsed_s <= 0:
        return current, 0.0, 0.0, 0.0, None, "linux_vmstat"

    sin_s = round(max(0, current["pswpin"] - prev_state.get("pswpin", current["pswpin"])) / elapsed_s, 1)
    sout_s = round(max(0, current["pswpout"] - prev_state.get("pswpout", current["pswpout"])) / elapsed_s, 1)
    faults_s = round(max(0, current["pgmajfault"] - prev_state.get("pgmajfault", current["pgmajfault"])) / elapsed_s, 1)
    return current, sin_s, sout_s, faults_s, faults_s, "linux_vmstat"


def get_paging_stats(
    prev_state: dict[str, int] | None,
    elapsed_s: float,
    mem_samples: dict[int, Any] | None = None,
) -> tuple[dict[str, int], float, float, float]:
    """Sample /proc/vmstat deltas for swap-in, swap-out, and major page faults."""
    cur, sin_s, sout_s, faults_s, _hard, _src = get_paging_details(prev_state, elapsed_s, mem_samples)
    return cur, sin_s, sout_s, faults_s


def get_startup_items() -> list[StartupItem]:
    """Collect active .desktop startup entries from ~/.config/autostart."""
    items: list[StartupItem] = []
    autostart_dir = Path.home() / ".config" / "autostart"
    if not autostart_dir.exists():
        return items

    for path in sorted(autostart_dir.glob("*.desktop")):
        if path.name.endswith(".revive-disabled"):
            continue
        display_name = path.stem
        try:
            for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("Name="):
                    val = line.split("=", 1)[1].strip()
                    if val:
                        display_name = val
                    break
        except OSError:
            pass
        items.append(
            StartupItem(
                id=f"autostart-{path.name}",
                name=display_name,
                source="~/.config/autostart",
                protected=is_startup_protected(display_name),
            )
        )
    return items


def is_foreground_pid(pid: int) -> bool:
    """Return False on Linux (X11/Wayland foreground check is not used)."""
    return False


def get_process_owner(proc: Any) -> str | None:
    """Return process username safely on Linux."""
    try:
        return proc.username()
    except Exception:
        return None


def get_lower_priority_value() -> int:
    """Return the Linux nice value for background throttling."""
    return 10


def _validate_desktop_name(name: str) -> str:
    if not name or "/" in name or "\\" in name or ".." in name or "\x00" in name or not name.endswith(".desktop"):
        raise ValueError(f"Malformed autostart target '{name}'.")
    return name


def read_startup_entry(target_id: str) -> dict[str, Any]:
    """Read and validate a Linux autostart .desktop entry before disabling it."""
    if not target_id.startswith("autostart-"):
        raise ValueError(f"Unsupported or malformed startup target '{target_id}'.")
    fname = _validate_desktop_name(target_id[len("autostart-"):])
    autostart_dir = Path.home() / ".config" / "autostart"
    fpath = autostart_dir / fname
    if not fpath.is_file():
        raise FileNotFoundError(f"Autostart file '{fname}' was not found.")
    display_name = fpath.stem
    for line in fpath.read_text(encoding="utf-8", errors="ignore").splitlines():
        if line.startswith("Name="):
            val = line.split("=", 1)[1].strip()
            if val:
                display_name = val
            break
    if is_startup_protected(display_name):
        raise PermissionError(f"Startup item '{display_name}' is protected and cannot be disabled.")
    return {
        "kind": "desktop",
        "name": display_name,
        "path": str(fpath),
        "disabled_path": str(fpath) + ".revive-disabled",
        "source": "~/.config/autostart",
    }


def disable_startup_entry(before: dict[str, Any]) -> dict[str, Any]:
    """Rename X.desktop to X.desktop.revive-disabled."""
    src = Path(before["path"])
    dst = Path(before["disabled_path"])
    src.rename(dst)
    return {"disabled": True, "disabled_path": str(dst)}


def restore_startup_entry(before: dict[str, Any]) -> dict[str, Any]:
    """Rename X.desktop.revive-disabled back to X.desktop."""
    src = Path(before["disabled_path"])
    dst = Path(before["path"])
    src.rename(dst)
    return {"restored": True, "path": str(dst)}


_LAST_VMSTAT: dict[str, int] | None = None
_LAST_VMSTAT_TS: float = 0.0


def sample_lightweight_paging() -> tuple[float, float, float | None, str]:
    """Sample /proc/vmstat paging delta without process enumeration."""
    import time

    global _LAST_VMSTAT, _LAST_VMSTAT_TS
    if not VMSTAT_PATH.exists():
        return 0.0, 0.0, None, "unavailable"
    now = time.monotonic()
    cur = _read_vmstat()
    if _LAST_VMSTAT is None or now <= _LAST_VMSTAT_TS:
        _LAST_VMSTAT = cur
        _LAST_VMSTAT_TS = now
        return 0.0, 0.0, 0.0, "linux_vmstat"
    dt = max(0.1, now - _LAST_VMSTAT_TS)
    sin_s = round(max(0, cur["pswpin"] - _LAST_VMSTAT.get("pswpin", cur["pswpin"])) / dt, 1)
    sout_s = round(max(0, cur["pswpout"] - _LAST_VMSTAT.get("pswpout", cur["pswpout"])) / dt, 1)
    hard_s = round(max(0, cur["pgmajfault"] - _LAST_VMSTAT.get("pgmajfault", cur["pgmajfault"])) / dt, 1)
    _LAST_VMSTAT = cur
    _LAST_VMSTAT_TS = now
    return sin_s, sout_s, hard_s, "linux_vmstat"


def get_foreground_app_name() -> str | None:
    """Return None on Linux (no unified foreground window query)."""
    return None


def list_process_windows(pid: int) -> list[dict[str, Any]]:
    """Graceful GUI window lookup is unsupported on headless/generic Linux hosts."""
    return []


def request_graceful_close(
    pid: int,
    timeout_s: float = 6.0,
    expected_ctime: float | None = None,
    expected_name: str | None = None,
) -> dict[str, Any]:
    """Return explicit unsupported response on Linux (WM_CLOSE requires Windows GUI)."""
    return {
        "status": "unsupported",
        "exited": False,
        "windows_closed": 0,
        "message": f"Graceful application closure is not supported on this OS (PID {pid}).",
    }
