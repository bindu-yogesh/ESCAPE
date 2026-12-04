"""Tests for lab/hog.py, lab/fake_startup.py, and lab/reset.py."""

from __future__ import annotations

import subprocess
import sys
import time

import psutil

from lab.fake_startup import add_entries, list_entries, remove_entries
from lab.reset import reset_all


def test_hog_ram_guard() -> None:
    """hog.py refuses allocations exceeding 70% of total RAM without --force."""
    total_mb = int(psutil.virtual_memory().total / (1024 * 1024))
    too_much = int(total_mb * 0.85)
    res = subprocess.run(
        [sys.executable, "lab/hog.py", "--mem-mb", str(too_much), "--seconds", "5"],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 1
    assert "Refusing to allocate" in res.stderr


def test_hog_allocates_and_reset_stops_it() -> None:
    """hog.py allocates resident RAM and reset_all stops it cleanly."""
    proc = subprocess.Popen(
        [sys.executable, "lab/hog.py", "--idle-mem-mb", "120", "--seconds", "60", "--name", "pytest_hog"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        time.sleep(1.5)
        assert proc.poll() is None
        found_rss = 0.0
        for p in psutil.process_iter(["pid", "cmdline", "memory_info"]):
            cmd = " ".join(p.info.get("cmdline") or [])
            if "hog.py" in cmd and "pytest_hog" in cmd and "--worker" in cmd:
                found_rss = p.info["memory_info"].rss / (1024 * 1024)
        assert found_rss >= 90.0
    finally:
        summary = reset_all()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        assert len(summary["stopped_hogs"]) >= 1


def test_fake_startup_add_list_remove() -> None:
    """fake_startup adds, lists, and removes only its isolated ReviveDemo prefix entries."""
    pfx = "ReviveDemoLabTest_"
    remove_entries(prefix=pfx)
    try:
        created = add_entries(3, prefix=pfx)
        assert len(created) == 3
        listed = list_entries(prefix=pfx)
        assert len(listed) == 3
        removed = remove_entries(prefix=pfx)
        assert len(removed) == 3
        assert list_entries(prefix=pfx) == []
    finally:
        remove_entries(prefix=pfx)
