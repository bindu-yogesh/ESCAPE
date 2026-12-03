"""Unit tests for core/collector.py, os_windows.py, and os_linux.py with mocked psutil."""

from __future__ import annotations

from types import SimpleNamespace

import psutil

from core import collector, os_linux, os_windows
from schemas import StartupItem


class _FakeProc:
    def __init__(self, pid: int, name: str, rss_mb: float, cpu_vals: list[float], faults_seq: list[int], cmdline=None, exe=None):
        self.pid = pid
        self.info = {"pid": pid, "name": name}
        self._name = name
        self._rss_bytes = int(rss_mb * 1024 * 1024)
        self._cpu_vals = list(cpu_vals)
        self._faults_seq = list(faults_seq)
        self._cmdline = cmdline or [name]
        self._exe = exe

    def name(self) -> str:
        return self._name

    def cmdline(self) -> list[str]:
        return self._cmdline

    def exe(self) -> str | None:
        return self._exe

    def cpu_percent(self, interval=None) -> float:
        return self._cpu_vals.pop(0) if self._cpu_vals else 0.0

    def memory_info(self):
        faults = self._faults_seq.pop(0) if len(self._faults_seq) > 1 else self._faults_seq[0]
        return SimpleNamespace(rss=self._rss_bytes, num_page_faults=faults)


def test_resolve_display_name_hog() -> None:
    """hog.py processes use the --name argument as display name."""
    cmd = ["python.exe", "lab/hog.py", "--worker", "--mem-mb", "500", "--name", "chrome_sim"]
    assert collector.resolve_display_name("python.exe", cmd) == "chrome_sim"
    assert collector.resolve_display_name("chrome.exe", ["chrome.exe"]) == "chrome.exe"


def test_collect_with_mocked_psutil(monkeypatch) -> None:
    """collect() averages metrics cleanly and isolates AccessDenied errors."""
    vm = SimpleNamespace(total=4096 * 1024 * 1024, percent=82.0, available=737 * 1024 * 1024)
    sw = SimpleNamespace(percent=45.0)

    p1 = _FakeProc(1001, "python.exe", 600.0, [0.0, 20.0, 40.0], [100, 200, 300], cmdline=["python", "lab/hog.py", "--name", "chrome_sim"])
    p2 = _FakeProc(1002, "svchost.exe", 150.0, [0.0, 0.4, 0.6], [50, 50, 50], exe=r"C:\Windows\System32\svchost.exe")

    class _BadProc:
        pid = 9999
        info = {"pid": 9999, "name": "bad.exe"}

        def cpu_percent(self, interval=None):
            raise psutil.AccessDenied(9999)

    monkeypatch.setattr(psutil, "virtual_memory", lambda: vm)
    monkeypatch.setattr(psutil, "swap_memory", lambda: sw)
    monkeypatch.setattr(psutil, "cpu_count", lambda logical=True: 2)
    cpu_iter = iter([0.0, 30.0, 50.0])
    monkeypatch.setattr(psutil, "cpu_percent", lambda interval=None: next(cpu_iter, 40.0))
    monkeypatch.setattr(psutil, "process_iter", lambda attrs=None: [p1, p2, _BadProc()])
    monkeypatch.setattr(collector, "is_protected", lambda name, exe_path=None, pid=None: name.lower() == "svchost.exe")
    monkeypatch.setattr(collector._os_mod, "get_paging_stats", lambda prev, dt: ({}, 0.0, 0.0, 120.0))
    monkeypatch.setattr(
        collector._os_mod,
        "get_startup_items",
        lambda: [StartupItem(id="hkcu-run-Demo", name="Demo", source="HKCU\\Run", protected=False)],
    )

    snap = collector.collect(duration_s=0.6, interval_s=0.3)
    assert snap.ram.total_mb == 4096
    assert snap.ram.used_pct == 82.0
    assert snap.cpu.avg_pct == 40.0
    assert snap.faults_per_s == 120.0
    assert len(snap.processes) == 2
    assert snap.processes[0].name == "chrome_sim"
    assert snap.processes[0].protected is False
    assert snap.processes[1].name == "svchost.exe"
    assert snap.processes[1].protected is True


def test_linux_vmstat_parser(tmp_path, monkeypatch) -> None:
    """os_linux.get_paging_stats computes swap and major fault rates from /proc/vmstat."""
    vmstat = tmp_path / "vmstat"
    vmstat.write_text("pswpin 100\npswpout 200\npgmajfault 50\n", encoding="utf-8")
    monkeypatch.setattr(os_linux, "VMSTAT_PATH", vmstat)

    st1, sin1, sout1, flt1 = os_linux.get_paging_stats(None, 0.0)
    assert (sin1, sout1, flt1) == (0.0, 0.0, 0.0)

    vmstat.write_text("pswpin 120\npswpout 260\npgmajfault 90\n", encoding="utf-8")
    _st2, sin2, sout2, flt2 = os_linux.get_paging_stats(st1, 2.0)
    assert (sin2, sout2, flt2) == (10.0, 30.0, 20.0)


def test_startup_protected_keywords() -> None:
    """Startup items with security/audio/driver keywords are marked protected."""
    assert os_windows.is_startup_protected("Windows Defender") is True
    assert os_windows.is_startup_protected("Realtek HD Audio") is True
    assert os_windows.is_startup_protected("Spotify") is False
