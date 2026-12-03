"""Linux-specific metrics, startup discovery, and foreground checks."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from schemas import StartupItem

VMSTAT_PATH = Path("/proc/vmstat")
STARTUP_PROTECTED_KEYWORDS = (
    "security",
    "defender",
    "antivirus",
    "audio",
    "bluetooth",
    "touchpad",
    "driver",
)


def is_startup_protected(name: str) -> bool:
    """Return True if a startup entry name matches protected system/driver keywords."""
    lower = name.lower()
    return any(kw in lower for kw in STARTUP_PROTECTED_KEYWORDS)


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


def get_paging_stats(
    prev_state: dict[str, int] | None,
    elapsed_s: float,
) -> tuple[dict[str, int], float, float, float]:
    """Sample /proc/vmstat deltas for swap-in, swap-out, and major page faults."""
    current = _read_vmstat()
    if prev_state is None or elapsed_s <= 0:
        return current, 0.0, 0.0, 0.0

    sin_s = max(0, current["pswpin"] - prev_state.get("pswpin", current["pswpin"])) / elapsed_s
    sout_s = max(0, current["pswpout"] - prev_state.get("pswpout", current["pswpout"])) / elapsed_s
    faults_s = max(0, current["pgmajfault"] - prev_state.get("pgmajfault", current["pgmajfault"])) / elapsed_s
    return current, round(sin_s, 1), round(sout_s, 1), round(faults_s, 1)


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
