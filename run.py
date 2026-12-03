"""Launcher for the Revive web server and browser UI."""

from __future__ import annotations

import os
import threading
import time
import webbrowser

import uvicorn


def _open_browser(url: str) -> None:
    """Open the dashboard URL after a short startup delay."""
    time.sleep(1.0)
    if os.environ.get("REVIVE_NO_BROWSER", "0") != "1":
        webbrowser.open(url)


def main() -> None:
    """Start uvicorn on 127.0.0.1:8000 and open the browser."""
    host = "127.0.0.1"
    port = int(os.environ.get("REVIVE_PORT", "8000"))
    url = f"http://{host}:{port}"
    threading.Thread(target=_open_browser, args=(url,), daemon=True).start()
    uvicorn.run("app:app", host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
