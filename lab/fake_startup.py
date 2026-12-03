"""Create, list, and remove harmless ReviveDemo startup entries."""

from __future__ import annotations

import argparse
import platform
from pathlib import Path

RUN_SUBKEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
PREFIX_WIN = "ReviveDemo"
PREFIX_LINUX = "revivedemo"


def _linux_autostart_dir() -> Path:
    return Path.home() / ".config" / "autostart"


def add_entries(count: int) -> list[str]:
    """Add `count` harmless ReviveDemo startup entries."""
    created: list[str] = []
    system = platform.system()
    if system == "Windows":
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_SUBKEY) as key:
            for i in range(1, count + 1):
                name = f"{PREFIX_WIN}{i}"
                winreg.SetValueEx(key, name, 0, winreg.REG_SZ, "cmd /c echo hi")
                created.append(name)
    else:
        autostart = _linux_autostart_dir()
        autostart.mkdir(parents=True, exist_ok=True)
        for i in range(1, count + 1):
            fname = f"{PREFIX_LINUX}{i}.desktop"
            fpath = autostart / fname
            fpath.write_text(
                f"[Desktop Entry]\nType=Application\nName={PREFIX_WIN}{i}\nExec=sh -c \"echo hi\"\n",
                encoding="utf-8",
            )
            created.append(fname)
    return created


def list_entries() -> list[str]:
    """List existing ReviveDemo startup entries."""
    found: list[str] = []
    system = platform.system()
    if system == "Windows":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_SUBKEY, 0, winreg.KEY_READ) as key:
                idx = 0
                while True:
                    try:
                        name, _val, _typ = winreg.EnumValue(key, idx)
                        if name.startswith(PREFIX_WIN):
                            found.append(name)
                        idx += 1
                    except OSError:
                        break
        except FileNotFoundError:
            pass
    else:
        autostart = _linux_autostart_dir()
        if autostart.exists():
            for p in sorted(autostart.iterdir()):
                if p.name.lower().startswith(PREFIX_LINUX):
                    found.append(p.name)
    return found


def remove_entries() -> list[str]:
    """Remove all ReviveDemo startup entries (and never anything else)."""
    removed: list[str] = []
    system = platform.system()
    if system == "Windows":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_SUBKEY, 0, winreg.KEY_SET_VALUE | winreg.KEY_READ) as key:
                names = list_entries()
                for name in names:
                    if not name.startswith(PREFIX_WIN):
                        continue
                    try:
                        winreg.DeleteValue(key, name)
                        removed.append(name)
                    except OSError:
                        pass
        except FileNotFoundError:
            pass
    else:
        autostart = _linux_autostart_dir()
        if autostart.exists():
            for p in sorted(autostart.iterdir()):
                if p.name.lower().startswith(PREFIX_LINUX):
                    p.unlink(missing_ok=True)
                    removed.append(p.name)
    return removed


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for managing ReviveDemo startup entries."""
    parser = argparse.ArgumentParser(description="Manage harmless ReviveDemo startup entries")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_add = sub.add_parser("add", help="Add ReviveDemo startup entries")
    p_add.add_argument("--count", type=int, default=8, help="Number of entries to add")
    sub.add_parser("list", help="List ReviveDemo startup entries")
    sub.add_parser("remove", help="Remove all ReviveDemo startup entries")

    args = parser.parse_args(argv)
    if args.cmd == "add":
        created = add_entries(args.count)
        print(f"Added {len(created)} entries: {', '.join(created)}")
    elif args.cmd == "list":
        entries = list_entries()
        print(f"Found {len(entries)} entries: {', '.join(entries)}" if entries else "Found 0 entries.")
    elif args.cmd == "remove":
        removed = remove_entries()
        print(f"Removed {len(removed)} entries: {', '.join(removed)}" if removed else "Removed 0 entries.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
