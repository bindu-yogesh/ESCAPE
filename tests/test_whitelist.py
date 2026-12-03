"""Unit tests for core/whitelist.py."""

from __future__ import annotations

import os
import subprocess
import sys

from core import whitelist


def test_critical_pids_and_names_protected() -> None:
    """PIDs 0, 4, self, parent, and OS critical names are always protected."""
    assert whitelist.is_protected("System", pid=4) is True
    assert whitelist.is_protected("Idle", pid=0) is True
    assert whitelist.is_protected("svchost.exe") is True
    assert whitelist.is_protected("MsMpEng.exe") is True
    assert whitelist.is_protected("explorer.exe") is True
    assert whitelist.is_protected("MemCompression") is True
    assert whitelist.is_protected("systemd") is True
    assert whitelist.is_protected("python.exe", pid=os.getpid()) is True
    assert whitelist.is_protected("python.exe", pid=os.getppid()) is True


def test_can_touch_rejects_self_and_pid_4() -> None:
    """can_touch refuses PID 4, self, and negative PIDs."""
    ok4, _ = whitelist.can_touch(4)
    assert ok4 is False
    ok_self, _ = whitelist.can_touch(os.getpid())
    assert ok_self is False
    ok_neg, _ = whitelist.can_touch(-5)
    assert ok_neg is False


def test_can_touch_allows_child_sleep_process(monkeypatch) -> None:
    """can_touch permits acting on a non-foreground child python sleep process."""
    monkeypatch.setattr(whitelist, "is_foreground", lambda pid: False)
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(15)"])
    try:
        ok, reason = whitelist.can_touch(proc.pid)
        assert ok is True, reason
    finally:
        proc.terminate()
        proc.wait(timeout=5)
