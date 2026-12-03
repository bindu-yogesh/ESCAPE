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
    mem_samples: dict[int, Any] | None = None,
) -> tuple[dict[int, int], float, float, float]:
    """Sample per-process page faults (soft + hard); swap I/O rates are 0.0 on Windows."""
    current: dict[int, int] = {}
    if mem_samples is not None:
        for pid, mem in mem_samples.items():
            faults = getattr(mem, "num_page_faults", None)
            if faults is not None:
                current[pid] = int(faults)
    else:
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


def get_lower_priority_value() -> int:
    """Return the Windows priority class constant for background throttling."""
    return int(psutil.BELOW_NORMAL_PRIORITY_CLASS)


def _validate_single_name(name: str) -> str:
    if not name or "/" in name or "\\" in name or ".." in name or "\x00" in name:
        raise ValueError(f"Malformed startup target name '{name}'.")
    return name


def read_startup_entry(target_id: str) -> dict[str, Any]:
    """Read and validate a Windows startup entry before disabling it."""
    import winreg

    if target_id.startswith("hkcu-run-"):
        name = _validate_single_name(target_id[len("hkcu-run-"):])
        if is_startup_protected(name):
            raise PermissionError(f"Startup item '{name}' is protected and cannot be disabled.")
        subkey = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey, 0, winreg.KEY_READ) as key:
            val, typ = winreg.QueryValueEx(key, name)
        return {"kind": "registry", "hive": "HKCU", "subkey": subkey, "name": name, "value": val, "reg_type": int(typ), "source": "HKCU\\Run"}

    if target_id.startswith("hklm-run-"):
        name = _validate_single_name(target_id[len("hklm-run-"):])
        if is_startup_protected(name):
            raise PermissionError(f"Startup item '{name}' is protected and cannot be disabled.")
        if not ctypes.windll.shell32.IsUserAnAdmin():
            raise PermissionError("Administrator privileges are required to modify HKLM startup items.")
        subkey = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, subkey, 0, winreg.KEY_READ) as key:
            val, typ = winreg.QueryValueEx(key, name)
        return {"kind": "registry", "hive": "HKLM", "subkey": subkey, "name": name, "value": val, "reg_type": int(typ), "source": "HKLM\\Run"}

    if target_id.startswith("startup-folder-"):
        fname = _validate_single_name(target_id[len("startup-folder-"):])
        if is_startup_protected(fname):
            raise PermissionError(f"Startup item '{fname}' is protected and cannot be disabled.")
        appdata = os.environ.get("APPDATA", "")
        startup_dir = Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
        fpath = startup_dir / fname
        if not fpath.is_file():
            raise FileNotFoundError(f"Startup file '{fname}' was not found.")
        return {"kind": "file", "name": fname, "path": str(fpath), "disabled_path": str(fpath) + ".revive-disabled", "source": "StartupFolder"}

    raise ValueError(f"Unsupported or malformed startup target '{target_id}'.")


def disable_startup_entry(before: dict[str, Any]) -> dict[str, Any]:
    """Disable a previously validated Windows startup entry."""
    import winreg

    if before["kind"] == "registry":
        hive = winreg.HKEY_CURRENT_USER if before["hive"] == "HKCU" else winreg.HKEY_LOCAL_MACHINE
        with winreg.OpenKey(hive, before["subkey"], 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, before["name"])
        return {"disabled": True, "hive": before["hive"], "name": before["name"]}

    src = Path(before["path"])
    dst = Path(before["disabled_path"])
    src.rename(dst)
    return {"disabled": True, "disabled_path": str(dst)}


def restore_startup_entry(before: dict[str, Any]) -> dict[str, Any]:
    """Restore a disabled Windows startup entry from its recorded `before` state."""
    import winreg

    if before["kind"] == "registry":
        hive = winreg.HKEY_CURRENT_USER if before["hive"] == "HKCU" else winreg.HKEY_LOCAL_MACHINE
        with winreg.OpenKey(hive, before["subkey"], 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, before["name"], 0, int(before["reg_type"]), before["value"])
        return {"restored": True, "hive": before["hive"], "name": before["name"]}

    src = Path(before["disabled_path"])
    dst = Path(before["path"])
    src.rename(dst)
    return {"restored": True, "path": str(dst)}
