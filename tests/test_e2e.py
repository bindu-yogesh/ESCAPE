"""End-to-end integration test running the real FastAPI server against lab targets."""

from __future__ import annotations

import os
import platform
import socket
import subprocess
import sys
import time
from pathlib import Path

import psutil
import requests

from lab.fake_startup import list_entries
from lab.reset import reset_all


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_health(base: str, timeout_s: float = 10.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            r = requests.get(f"{base}/health", timeout=2)
            if r.status_code == 200 and r.json().get("ok"):
                return
        except requests.RequestException:
            pass
        time.sleep(0.25)
    raise RuntimeError(f"Server did not become healthy at {base}")


def test_e2e_real_mode_scan_fix_verify_undo() -> None:
    """Full real-mode E2E flow with lab hogs and ReviveDemo startup entries."""
    reset_all()
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env.pop("REVIVE_SIMULATE", None)
    env["REVIVE_NO_BROWSER"] = "1"
    env["REVIVE_PORT"] = str(port)

    srv: subprocess.Popen[bytes] | None = None
    hog_active: subprocess.Popen[str] | None = None
    hog_idle: subprocess.Popen[str] | None = None

    try:
        srv = subprocess.Popen(
            [sys.executable, "run.py"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        _wait_health(base)

        hog_active = subprocess.Popen(
            [sys.executable, "lab/hog.py", "--mem-mb", "800", "--cpu", "1", "--seconds", "120", "--name", "e2e_active"],
            stdout=subprocess.PIPE,
            text=True,
        )
        hog_idle = subprocess.Popen(
            [sys.executable, "lab/hog.py", "--idle-mem-mb", "300", "--seconds", "120", "--name", "e2e_idle"],
            stdout=subprocess.PIPE,
            text=True,
        )
        active_line = hog_active.stdout.readline().strip()
        idle_line = hog_idle.stdout.readline().strip()
        active_pid = int(active_line.split(":")[-1].strip())
        idle_pid = int(idle_line.split(":")[-1].strip())

        subprocess.run([sys.executable, "lab/fake_startup.py", "add", "--count", "4"], check=True)
        time.sleep(2.0)

        # Verify initial 409 before scan
        assert requests.get(f"{base}/analysis", timeout=5).status_code == 409

        # Scan in real mode
        r_scan = requests.post(f"{base}/scan?duration=4", timeout=45)
        assert r_scan.status_code == 200
        snap = r_scan.json()
        proc_names = {p["name"] for p in snap["processes"]}
        assert "e2e_active" in proc_names or "e2e_idle" in proc_names

        r_an = requests.get(f"{base}/analysis", timeout=5)
        assert r_an.status_code == 200
        an = r_an.json()
        assert an["score"] < 90

        orig_nice = psutil.Process(active_pid).nice()
        startup_target = (
            "hkcu-run-ReviveDemo1"
            if platform.system() == "Windows"
            else "autostart-revivedemo1.desktop"
        )

        # Apply all 3 action types on lab targets only
        a_prio = requests.post(
            f"{base}/actions/apply",
            json={"type": "lower_priority", "target": str(active_pid)},
            timeout=10,
        ).json()
        assert a_prio["status"] == "applied", a_prio

        a_susp = requests.post(
            f"{base}/actions/apply",
            json={"type": "suspend", "target": str(idle_pid)},
            timeout=10,
        ).json()
        assert a_susp["status"] == "applied", a_susp
        assert psutil.Process(idle_pid).status() == psutil.STATUS_STOPPED

        a_boot = requests.post(
            f"{base}/actions/apply",
            json={"type": "disable_startup", "target": startup_target},
            timeout=10,
        ).json()
        assert a_boot["status"] == "applied", a_boot
        assert len(list_entries()) == 3

        # Verify before/after report
        r_ver = requests.post(f"{base}/verify?settle=1&duration=3", timeout=35)
        assert r_ver.status_code == 200
        rep = r_ver.json()
        assert "deltas" in rep
        assert set(rep["deltas"].keys()) == {"score", "avail_mb", "swap_io_per_s", "cpu_pct", "startup_count"}
        assert rep["deltas"]["startup_count"] <= -1
        assert len(rep["actions"]) == 3
        assert any("boot-time saving" in e.lower() for e in rep["estimated"])

        # Undo everything and assert state is restored
        for act in (a_prio, a_susp, a_boot):
            r_undo = requests.post(f"{base}/actions/undo/{act['id']}", timeout=10)
            assert r_undo.status_code == 200
            assert r_undo.json()["status"] == "undone", r_undo.json()

        assert psutil.Process(active_pid).nice() == orig_nice
        assert psutil.Process(idle_pid).status() != psutil.STATUS_STOPPED
        assert len(list_entries()) == 4
    finally:
        for p in (hog_active, hog_idle):
            if p is not None and p.poll() is None:
                p.terminate()
        if srv is not None and srv.poll() is None:
            srv.kill()
            srv.wait(timeout=5)
        reset_all()
