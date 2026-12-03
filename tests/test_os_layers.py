"""Unit tests for OS-specific helper modules core/os_windows.py and core/os_linux.py."""

from __future__ import annotations

import platform
from pathlib import Path

from core import os_linux, os_windows


def test_os_modules_expose_identical_api() -> None:
    """Both os_windows and os_linux expose the exact same public helper names."""
    expected = (
        "is_startup_protected",
        "get_paging_stats",
        "get_startup_items",
        "is_foreground_pid",
        "get_process_owner",
        "get_lower_priority_value",
        "read_startup_entry",
        "disable_startup_entry",
        "restore_startup_entry",
    )
    for fn in expected:
        assert callable(getattr(os_windows, fn))
        assert callable(getattr(os_linux, fn))


def test_linux_autostart_disable_and_restore(tmp_path, monkeypatch) -> None:
    """os_linux disables and restores a .desktop entry by renaming cleanly."""
    autostart = tmp_path / ".config" / "autostart"
    autostart.mkdir(parents=True)
    desktop = autostart / "revivedemo1.desktop"
    desktop.write_text("[Desktop Entry]\nType=Application\nName=ReviveDemo1\nExec=echo hi\n", encoding="utf-8")

    monkeypatch.setattr(Path, "home", staticmethod(lambda: tmp_path))

    items = os_linux.get_startup_items()
    assert len(items) == 1
    assert items[0].id == "autostart-revivedemo1.desktop"
    assert items[0].protected is False

    before = os_linux.read_startup_entry("autostart-revivedemo1.desktop")
    os_linux.disable_startup_entry(before)
    assert not desktop.exists()
    assert (autostart / "revivedemo1.desktop.revive-disabled").exists()
    assert os_linux.get_startup_items() == []

    os_linux.restore_startup_entry(before)
    assert desktop.exists()
    assert len(os_linux.get_startup_items()) == 1


def test_windows_validation_rejects_traversal() -> None:
    """os_windows startup validation rejects path traversal and non-Run prefixes."""
    for bad in ("hkcu-run-..\\evil", "hkcu-run-a/b", "unknown-prefix-demo", ""):
        try:
            os_windows.read_startup_entry(bad)
            assert False, f"Expected ValueError for {bad!r}"
        except ValueError:
            pass
    assert os_windows.get_lower_priority_value() > 0 or platform.system() != "Windows"
