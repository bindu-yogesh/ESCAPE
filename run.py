"""Launcher for the Revive web server, browser UI, and Smart Pulse Windows tray companion."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import webbrowser

import uvicorn


def _open_browser(url: str) -> None:
    """Open the dashboard URL after a short startup delay."""
    time.sleep(1.0)
    if os.environ.get("REVIVE_NO_BROWSER", "0") != "1":
        webbrowser.open(url)


def _spawn_companion(port: int) -> subprocess.Popen[bytes] | None:
    """Launch the single-instance Smart Pulse floating widget and Windows tray companion."""
    if sys.platform != "win32" or os.environ.get("REVIVE_DISABLE_TRAY", "0") == "1":
        return None
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        return subprocess.Popen(
            [sys.executable, "-m", "core.desktop_companion", "--port", str(port)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
        )
    except Exception:
        return None


def main() -> None:
    """Start uvicorn on 127.0.0.1:8000, spawn Smart Pulse companion, and clean up on exit."""
    host = "127.0.0.1"
    port = int(os.environ.get("REVIVE_PORT", "8000"))
    url = f"http://{host}:{port}"
    threading.Thread(target=_open_browser, args=(url,), daemon=True).start()
    companion = _spawn_companion(port)
    try:
        uvicorn.run("app:app", host=host, port=port, log_level="info")
    finally:
        if companion is not None and companion.poll() is None:
            companion.terminate()
            try:
                companion.wait(timeout=3)
            except subprocess.TimeoutExpired:
                companion.kill()


if __name__ == "__main__":
    main()
