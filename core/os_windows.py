"""Windows-specific metrics, startup discovery, and foreground window checks."""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
from typing import Any

import psutil

from schemas import StartupItem

RUN_SUBKEYS = (
    ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Run"),
    ("HKLM", r"Software\Microsoft\Windows\CurrentVersion\Run"),
)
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


def get_paging_stats(
    prev_state: dict[int, int] | None,
    elapsed_s: float,
) -> tuple[dict[int, int], float, float, float]:
    """Sample per-process page faults (soft + hard); swap I/O rates are 0.0 on Windows."""
    current: dict[int, int] = {}
    for proc in psutil.process_iter(["pid"]):
        try:
            mem = proc.memory_info()
            faults = getattr(mem, "num_page_faults", None)
            if faults is not None:
                current[proc.pid] = int(faults)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, OSError):
            continue

    if prev_state is None or elapsed_s <= 0:
        return current, 0.0, 0.0, 0.0

    total_delta = 0
    for pid, cur_faults in current.items():
        prev_faults = prev_state.get(pid)
        if prev_faults is not None and cur_faults >= prev_faults:
            total_delta += cur_faults - prev_faults

    faults_per_s = round(total_delta / elapsed_s, 1)
    return current, 0.0, 0.0, faults_per_s


def get_startup_items() -> list[StartupItem]:
    """Collect startup entries from HKCU/HKLM Run keys and the user's Startup folder."""
    import winreg

    items: list[StartupItem] = []
    hive_map = {
        "HKCU": winreg.HKEY_CURRENT_USER,
        "HKLM": winreg.HKEY_LOCAL_MACHINE,
    }
    for hive_name, subkey in RUN_SUBKEYS:
        hive = hive_map[hive_name]
        try:
            with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ) as key:
                idx = 0
                while True:
                    try:
                        name, _val, _typ = winreg.EnumValue(key, idx)
                        items.append(
                            StartupItem(
                                id=f"{hive_name.lower()}-run-{name}",
                                name=name,
                                source=f"{hive_name}\\Run",
                                protected=is_startup_protected(name),
                            )
                        )
                        idx += 1
                    except OSError:
                        break
        except (FileNotFoundError, PermissionError, OSError):
            continue

    appdata = os.environ.get("APPDATA", "")
    if appdata:
        startup_dir = Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
        try:
            if startup_dir.exists():
                for entry in sorted(startup_dir.iterdir()):
                    if entry.is_file() and entry.name.lower() != "desktop.ini":
                        items.append(
                            StartupItem(
                                id=f"startup-folder-{entry.name}",
                                name=entry.name,
                                source="StartupFolder",
                                protected=is_startup_protected(entry.name),
                            )
                        )
        except OSError:
            pass

    return items


def is_foreground_pid(pid: int) -> bool:
    """Return True if `pid` owns the active Windows foreground window."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return False
        fg_pid = ctypes.c_ulong(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(fg_pid))
        return int(fg_pid.value) == pid
    except Exception:
        return False


def get_process_owner(proc: Any) -> str | None:
    """Return process username safely if needed."""
    try:
        return proc.username()
    except Exception:
        return None
