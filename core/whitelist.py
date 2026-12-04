"""Safety whitelist protecting OS-critical processes, self, and foreground apps."""

from __future__ import annotations

import os
import platform
from pathlib import Path

import psutil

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
    """Return True if a startup entry should never be touched."""
    lower = name.lower()
    return any(kw in lower for kw in STARTUP_PROTECTED_KEYWORDS)


if platform.system() == "Windows":
    from core import os_windows as _os_mod
else:
    from core import os_linux as _os_mod

PROTECTED_NAMES = frozenset(
    name.lower()
    for name in (
        "System",
        "System Idle Process",
        "MemCompression",
        "Registry",
        "smss.exe",
        "csrss.exe",
        "wininit.exe",
        "winlogon.exe",
        "services.exe",
        "lsass.exe",
        "svchost.exe",
        "dwm.exe",
        "explorer.exe",
        "MsMpEng.exe",
        "systemd",
        "init",
        "Xorg",
        "gnome-shell",
        "plasmashell",
    )
)

PROTECTED_PIDS = frozenset((0, 4))


def is_foreground(pid: int) -> bool:
    """Return True if `pid` currently owns the foreground window."""
    return _os_mod.is_foreground_pid(pid)


def is_protected(name: str, exe_path: str | None = None, pid: int | None = None) -> bool:
    """Return True if the process is system-critical, self, root-owned, or foreground."""
    if pid is not None:
        if pid in PROTECTED_PIDS or pid == os.getpid() or pid == os.getppid():
            return True
        if is_foreground(pid):
            return True

    if name and name.strip().lower() in PROTECTED_NAMES:
        return True

    if exe_path and platform.system() == "Windows":
        windir = os.environ.get("WINDIR", r"C:\Windows")
        try:
            exe_norm = str(Path(exe_path)).lower()
            win_norm = str(Path(windir)).lower().rstrip("\\") + "\\"
            if exe_norm.startswith(win_norm) or exe_norm == win_norm.rstrip("\\"):
                return True
        except Exception:
            pass

    if pid is not None:
        try:
            proc = psutil.Process(pid)
            if platform.system() != "Windows":
                try:
                    if proc.username() == "root":
                        return True
                except (psutil.AccessDenied, psutil.NoSuchProcess):
                    return True
            if exe_path is None:
                try:
                    p_exe = proc.exe()
                    if p_exe and platform.system() == "Windows":
                        windir = os.environ.get("WINDIR", r"C:\Windows")
                        if str(Path(p_exe)).lower().startswith(str(Path(windir)).lower().rstrip("\\") + "\\"):
                            return True
                except (psutil.AccessDenied, psutil.NoSuchProcess):
                    pass
        except (psutil.NoSuchProcess, psutil.ZombieProcess):
            return False
        except psutil.AccessDenied:
            return True

    return False


def can_touch(pid: int) -> tuple[bool, str]:
    """Validate whether Revive is permitted to act on `pid`."""
    if pid <= 0 or pid in PROTECTED_PIDS:
        return False, "System-critical kernel PID cannot be modified."
    if pid == os.getpid() or pid == os.getppid():
        return False, "Revive cannot modify its own server or parent process."
    if is_foreground(pid):
        return False, "Foreground application is protected while you are using it."

    try:
        proc = psutil.Process(pid)
        pname = proc.name()
        try:
            pexe = proc.exe()
        except (psutil.AccessDenied, psutil.NoSuchProcess):
            pexe = None
    except psutil.NoSuchProcess:
        return False, f"Process PID {pid} no longer exists."
    except psutil.AccessDenied:
        return False, f"Access denied inspecting PID {pid}."

    if is_protected(pname, exe_path=pexe, pid=pid):
        return False, f"{pname} is system-critical and protected by Revive."
    return True, "OK"
