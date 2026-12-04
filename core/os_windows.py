"""Windows-specific metrics, startup discovery, and foreground window checks."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import threading
from typing import Any

import psutil

from core.whitelist import STARTUP_PROTECTED_KEYWORDS, is_startup_protected
from schemas import StartupItem

RUN_SUBKEYS = (
    ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Run"),
    ("HKLM", r"Software\Microsoft\Windows\CurrentVersion\Run"),
)

_PDH_FMT_DOUBLE = 0x00000200


class _PdhFmtCounterValue(ctypes.Structure):
    _fields_ = [("CStatus", wintypes.DWORD), ("doubleValue", ctypes.c_double)]


class _PerfInfo(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_uint32),
        ("CommitTotal", ctypes.c_size_t),
        ("CommitLimit", ctypes.c_size_t),
        ("CommitPeak", ctypes.c_size_t),
        ("PhysicalTotal", ctypes.c_size_t),
        ("PhysicalAvailable", ctypes.c_size_t),
        ("SystemCache", ctypes.c_size_t),
        ("KernelTotal", ctypes.c_size_t),
        ("KernelPaged", ctypes.c_size_t),
        ("KernelNonpaged", ctypes.c_size_t),
        ("PageSize", ctypes.c_size_t),
        ("HandleCount", ctypes.c_uint32),
        ("ProcessCount", ctypes.c_uint32),
        ("ThreadCount", ctypes.c_uint32),
    ]


class _PdhPagingSampler:
    """In-process Windows PDH sampler for disk-backed paging counters."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._query: wintypes.HANDLE | None = None
        self._c_in = wintypes.HANDLE()
        self._c_out = wintypes.HANDLE()
        self._c_reads = wintypes.HANDLE()
        self._primed = False
        self._failed = False

    def _ensure_init(self) -> bool:
        if self._failed:
            return False
        if self._query is not None:
            return True
        try:
            pdh = ctypes.windll.pdh
            q = wintypes.HANDLE()
            if pdh.PdhOpenQueryW(None, 0, ctypes.byref(q)) != 0:
                self._failed = True
                return False
            if (
                pdh.PdhAddEnglishCounterW(q, r"\Memory\Pages Input/sec", 0, ctypes.byref(self._c_in)) != 0
                or pdh.PdhAddEnglishCounterW(q, r"\Memory\Pages Output/sec", 0, ctypes.byref(self._c_out)) != 0
                or pdh.PdhAddEnglishCounterW(q, r"\Memory\Page Reads/sec", 0, ctypes.byref(self._c_reads)) != 0
            ):
                pdh.PdhCloseQuery(q)
                self._failed = True
                return False
            self._query = q
            return True
        except Exception:
            self._failed = True
            return False

    def prime(self) -> None:
        with self._lock:
            if self._ensure_init() and self._query is not None:
                try:
                    if ctypes.windll.pdh.PdhCollectQueryData(self._query) == 0:
                        self._primed = True
                except Exception:
                    pass

    def sample(self) -> tuple[float, float, float] | None:
        with self._lock:
            if not self._ensure_init() or self._query is None:
                return None
            try:
                pdh = ctypes.windll.pdh
                if pdh.PdhCollectQueryData(self._query) != 0:
                    return None
                if not self._primed:
                    self._primed = True
                    return None
                vals: list[float] = []
                for handle in (self._c_in, self._c_out, self._c_reads):
                    v = _PdhFmtCounterValue()
                    rc = pdh.PdhGetFormattedCounterValue(handle, _PDH_FMT_DOUBLE, None, ctypes.byref(v))
                    if rc != 0 or v.CStatus != 0:
                        return None
                    vals.append(round(max(0.0, float(v.doubleValue)), 1))
                return vals[0], vals[1], vals[2]
            except Exception:
                return None


_PDH_SAMPLER = _PdhPagingSampler()


def get_commit_pct() -> float | None:
    """Return Windows virtual commit charge percentage via GetPerformanceInfo."""
    try:
        pi = _PerfInfo()
        pi.cb = ctypes.sizeof(pi)
        if ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(pi), pi.cb) and pi.CommitLimit > 0:
            return round(100.0 * pi.CommitTotal / pi.CommitLimit, 1)
    except Exception:
        pass
    return None


def get_paging_details(
    prev_state: dict[int, int] | None,
    elapsed_s: float,
    mem_samples: dict[int, Any] | None = None,
) -> tuple[dict[int, int], float, float, float, float | None, str]:
    """Sample disk-backed PDH paging (Pages Input/Output, Page Reads) plus process page faults."""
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
        _PDH_SAMPLER.prime()
        return current, 0.0, 0.0, 0.0, None, "unavailable"

    total_delta = 0
    for pid, cur_faults in current.items():
        prev_faults = prev_state.get(pid)
        if prev_faults is not None and cur_faults >= prev_faults:
            total_delta += cur_faults - prev_faults
    faults_per_s = round(total_delta / elapsed_s, 1)

    pdh_vals = _PDH_SAMPLER.sample()
    if pdh_vals is not None:
        sin_s, sout_s, hard_s = pdh_vals
        return current, sin_s, sout_s, faults_per_s, hard_s, "pdh_disk_paging"
    return current, 0.0, 0.0, faults_per_s, None, "unavailable"


def get_paging_stats(
    prev_state: dict[int, int] | None,
    elapsed_s: float,
    mem_samples: dict[int, Any] | None = None,
) -> tuple[dict[int, int], float, float, float]:
    """Backward-compatible 4-tuple paging sampler."""
    cur, sin_s, sout_s, faults_s, _hard, _src = get_paging_details(prev_state, elapsed_s, mem_samples)
    return cur, sin_s, sout_s, faults_s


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


def sample_lightweight_paging() -> tuple[float, float, float | None, str]:
    """Sample Windows PDH disk paging without iterating processes."""
    pdh_vals = _PDH_SAMPLER.sample()
    if pdh_vals is not None:
        return pdh_vals[0], pdh_vals[1], pdh_vals[2], "pdh_disk_paging"
    return 0.0, 0.0, None, "unavailable"


def get_foreground_app_name() -> str | None:
    """Return process name owning the active Windows foreground window."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        fg_pid = ctypes.c_ulong(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(fg_pid))
        if fg_pid.value:
            return psutil.Process(int(fg_pid.value)).name()
    except Exception:
        pass
    return None


def list_process_windows(pid: int) -> list[dict[str, Any]]:
    """Enumerate visible top-level windows belonging to the specified PID."""
    windows: list[dict[str, Any]] = []
    try:
        user32 = ctypes.windll.user32
        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _enum_cb(hwnd: int, _lparam: int) -> bool:
            if not user32.IsWindowVisible(hwnd):
                return True
            win_pid = ctypes.c_ulong(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(win_pid))
            if int(win_pid.value) != pid:
                return True
            # Require either a window title or non-zero unowned top-level area
            length = user32.GetWindowTextLengthW(hwnd)
            title = ""
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            width = rect.right - rect.left
            height = rect.bottom - rect.top
            if title or (width > 20 and height > 20):
                windows.append({"hwnd": int(hwnd), "title": title or "(Untitled window)"})
            return True

        cb = WNDENUMPROC(_enum_cb)
        user32.EnumWindows(cb, 0)
    except Exception:
        return []
    return windows


def request_graceful_close(
    pid: int,
    timeout_s: float = 6.0,
    expected_ctime: float | None = None,
    expected_name: str | None = None,
) -> dict[str, Any]:
    """Post WM_CLOSE to visible top-level windows and wait cleanly for process exit."""
    import time

    WM_CLOSE = 0x0010
    windows = list_process_windows(pid)
    if not windows:
        return {
            "status": "no_window",
            "exited": False,
            "windows_closed": 0,
            "message": f"Process PID {pid} has no visible closable window; Revive will not terminate background processes silently.",
        }

    # Verify process identity right before sending WM_CLOSE
    try:
        proc = psutil.Process(pid)
        cur_ctime = float(proc.create_time())
        cur_name = proc.name()
        if expected_ctime is not None and abs(cur_ctime - expected_ctime) > 1.0:
            return {
                "status": "failed",
                "exited": False,
                "windows_closed": 0,
                "message": f"Refused: PID {pid} was recycled by another process ({cur_name}).",
            }
        if expected_name and cur_name.lower() != expected_name.lower():
            return {
                "status": "failed",
                "exited": False,
                "windows_closed": 0,
                "message": f"Refused: PID {pid} identity changed to {cur_name}.",
            }
    except psutil.NoSuchProcess:
        return {
            "status": "exited",
            "exited": True,
            "windows_closed": 0,
            "message": f"Process PID {pid} has already exited.",
        }
    except (psutil.AccessDenied, psutil.ZombieProcess) as exc:
        return {
            "status": "failed",
            "exited": False,
            "windows_closed": 0,
            "message": f"Cannot verify PID {pid} before close: {exc}",
        }

    user32 = ctypes.windll.user32
    posted = 0
    for w in windows:
        try:
            if user32.PostMessageW(wintypes.HWND(w["hwnd"]), WM_CLOSE, 0, 0):
                posted += 1
        except Exception:
            continue

    if posted == 0:
        return {
            "status": "failed",
            "exited": False,
            "windows_closed": 0,
            "message": f"Could not deliver close request to windows of PID {pid}.",
        }

    deadline = time.monotonic() + max(0.5, min(8.0, float(timeout_s)))
    while time.monotonic() < deadline:
        try:
            p_check = psutil.Process(pid)
            if not p_check.is_running() or p_check.status() == psutil.STATUS_ZOMBIE:
                return {
                    "status": "exited",
                    "exited": True,
                    "windows_closed": posted,
                    "message": f"Closed window(s) gracefully and verified PID {pid} exited.",
                }
            if expected_ctime is not None and abs(float(p_check.create_time()) - expected_ctime) > 1.0:
                return {
                    "status": "exited",
                    "exited": True,
                    "windows_closed": posted,
                    "message": f"Original PID {pid} exited cleanly.",
                }
        except psutil.NoSuchProcess:
            return {
                "status": "exited",
                "exited": True,
                "windows_closed": posted,
                "message": f"Closed window(s) gracefully and verified PID {pid} exited.",
            }
        except (psutil.AccessDenied, OSError):
            break
        time.sleep(0.2)

    remaining = list_process_windows(pid)
    if not remaining:
        return {
            "status": "window_closed_background_running",
            "exited": False,
            "windows_closed": posted,
            "message": f"Visible window closed, but {cur_name} (PID {pid}) continues running in the background.",
        }
    return {
        "status": "still_open",
        "exited": False,
        "windows_closed": 0,
        "message": f"{cur_name} (PID {pid}) window remained open (unsaved work prompt or slow shutdown).",
    }
