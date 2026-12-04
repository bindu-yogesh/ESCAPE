"""Unit and red-team tests for core/actions.py."""

from __future__ import annotations

import os
import platform
import subprocess
import sys
import time

import psutil

from core import actions, undo as undo_log, whitelist
from lab.fake_startup import add_entries, list_entries, remove_entries
from schemas import ActionRequest


def test_lower_priority_and_undo(tmp_path, monkeypatch) -> None:
    """lower_priority changes a child process priority and undo restores the exact old value."""
    monkeypatch.setattr(whitelist, "is_foreground", lambda pid: False)
    log = tmp_path / "actions.json"
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"])
    try:
        p = psutil.Process(proc.pid)
        orig_nice = p.nice()

        prev = actions.preview(ActionRequest(type="lower_priority", target=str(proc.pid)), log_path=log)
        assert prev["can_apply"] is True

        rec = actions.apply(ActionRequest(type="lower_priority", target=str(proc.pid)), log_path=log)
        assert rec.status == "applied"
        expected_nice = psutil.BELOW_NORMAL_PRIORITY_CLASS if platform.system() == "Windows" else 10
        assert p.nice() == expected_nice

        undone = actions.undo(rec.id, log_path=log)
        assert undone.status == "undone"
        assert p.nice() == orig_nice
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_suspend_idle_process_and_resume_all(tmp_path, monkeypatch) -> None:
    """suspend pauses an idle child process and resume_all resumes it."""
    monkeypatch.setattr(whitelist, "is_foreground", lambda pid: False)
    log = tmp_path / "actions.json"
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"])
    try:
        time.sleep(0.5)
        rec = actions.apply(ActionRequest(type="suspend", target=str(proc.pid)), log_path=log, cpu_check_s=0.3)
        assert rec.status == "applied", rec.message
        assert psutil.Process(proc.pid).status() == psutil.STATUS_STOPPED

        resumed = actions.resume_all(log_path=log)
        assert len(resumed) == 1
        assert resumed[0].status == "undone"
        assert psutil.Process(proc.pid).status() != psutil.STATUS_STOPPED
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_suspend_refuses_active_cpu_process(tmp_path, monkeypatch) -> None:
    """suspend refuses a process whose CPU usage is >= 1%."""
    monkeypatch.setattr(whitelist, "is_foreground", lambda pid: False)
    log = tmp_path / "actions.json"
    proc = subprocess.Popen([sys.executable, "-c", "import time; t=time.time()+15\nwhile time.time()<t: pass"])
    try:
        time.sleep(0.3)
        rec = actions.apply(ActionRequest(type="suspend", target=str(proc.pid)), log_path=log, cpu_check_s=0.5)
        assert rec.status == "failed"
        assert "active" in rec.message.lower()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_disable_startup_and_undo_lab_entry(tmp_path) -> None:
    """disable_startup removes a ReviveDemo startup entry and undo restores it."""
    log = tmp_path / "actions.json"
    remove_entries()
    try:
        add_entries(2)
        target = "hkcu-run-ReviveDemo1" if platform.system() == "Windows" else "autostart-revivedemo1.desktop"

        rec = actions.apply(ActionRequest(type="disable_startup", target=target), log_path=log)
        assert rec.status == "applied", rec.message
        assert len(list_entries()) == 1

        undone = actions.undo(rec.id, log_path=log)
        assert undone.status == "undone", undone.message
        assert len(list_entries()) == 2
    finally:
        remove_entries()


def test_red_team_safety_refusals(tmp_path, monkeypatch) -> None:
    """Red-team targets (protected, pid 4, Defender, self, traversal, double apply/undo, unknown) must fail cleanly."""
    monkeypatch.setattr(whitelist, "is_foreground", lambda pid: False)
    log = tmp_path / "actions.json"

    # 1. Protected PID 4
    r_pid4 = actions.apply(ActionRequest(type="suspend", target="4"), log_path=log, cpu_check_s=0.1)
    assert r_pid4.status == "failed"

    # 2. Protected process name (find explorer.exe / MsMpEng.exe / systemd if running, else mock)
    prot_pid = None
    for p in psutil.process_iter(["pid", "name"]):
        if (p.info.get("name") or "").lower() in ("explorer.exe", "msmpeng.exe", "svchost.exe", "systemd"):
            prot_pid = p.info["pid"]
            break
    if prot_pid is not None:
        r_prot = actions.apply(ActionRequest(type="suspend", target=str(prot_pid)), log_path=log, cpu_check_s=0.1)
        assert r_prot.status == "failed"

    # 3. Startup item containing Defender
    def_target = "hkcu-run-WindowsDefender" if platform.system() == "Windows" else "autostart-WindowsDefender.desktop"
    r_def = actions.apply(ActionRequest(type="disable_startup", target=def_target), log_path=log)
    assert r_def.status == "failed"

    # 4. Test runner's own PID
    r_self = actions.apply(ActionRequest(type="suspend", target=str(os.getpid())), log_path=log, cpu_check_s=0.1)
    assert r_self.status == "failed"

    # 5. Path traversal style targets
    for bad in ("../../etc/passwd", r"hkcu-run-..\Security", "autostart-../../evil.desktop", "123;calc", ""):
        r_bad_s = actions.apply(ActionRequest(type="disable_startup", target=bad), log_path=log)
        assert r_bad_s.status == "failed"
        r_bad_p = actions.apply(ActionRequest(type="lower_priority", target=bad), log_path=log)
        assert r_bad_p.status == "failed"

    # 6. Double apply & double undo & unknown ID
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(15)"])
    try:
        r1 = actions.apply(ActionRequest(type="lower_priority", target=str(proc.pid)), log_path=log)
        assert r1.status == "applied"
        r_dup = actions.apply(ActionRequest(type="lower_priority", target=str(proc.pid)), log_path=log)
        assert r_dup.status == "failed"

        u1 = actions.undo(r1.id, log_path=log)
        assert u1.status == "undone"
        u_dup = actions.undo(r1.id, log_path=log)
        assert u_dup.status == "failed"

        u_unk = actions.undo("a9999", log_path=log)
        assert u_unk.status == "failed"
    finally:
        proc.terminate()
        proc.wait(timeout=5)
        assert len(undo_log.list_all(log_path=log)) > 0


def test_pid_reuse_rejected_on_undo_and_resume_all(tmp_path, monkeypatch) -> None:
    """undo and resume_all refuse if a PID was recycled by a process with a different create_time or name."""
    monkeypatch.setattr(whitelist, "is_foreground", lambda pid: False)
    log = tmp_path / "actions.json"
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(15)"])
    try:
        time.sleep(0.6)
        rec = actions.apply(ActionRequest(type="suspend", target=str(proc.pid)), log_path=log, cpu_check_s=0.3)
        assert rec.status == "applied", rec.message
        assert "pid_create_time" in rec.before
        assert "proc_name" in rec.before

        # Tamper recorded create_time to simulate PID recycling by a newer process
        tampered = rec.model_copy(
            update={"before": {**rec.before, "pid_create_time": rec.before["pid_create_time"] - 500.0}}
        )
        undo_log.save(tampered, log_path=log)

        u_rec = actions.undo(rec.id, log_path=log)
        assert u_rec.status == "failed"
        assert "recycled" in u_rec.message.lower()

        resumed = actions.resume_all(log_path=log)
        assert len(resumed) == 1
        assert resumed[0].status == "failed"
        assert "recycled" in resumed[0].message.lower()

        # Restore original create_time and resume cleanly before terminating
        undo_log.save(rec, log_path=log)
        ok_undo = actions.undo(rec.id, log_path=log)
        assert ok_undo.status == "undone"
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_exited_process_and_access_denied_on_undo(tmp_path, monkeypatch) -> None:
    """undo fails gracefully when target process has exited or raises AccessDenied."""
    monkeypatch.setattr(whitelist, "is_foreground", lambda pid: False)
    log = tmp_path / "actions.json"
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(15)"])
    rec = actions.apply(ActionRequest(type="lower_priority", target=str(proc.pid)), log_path=log)
    assert rec.status == "applied"
    proc.terminate()
    proc.wait(timeout=5)

    u_dead = actions.undo(rec.id, log_path=log)
    assert u_dead.status == "failed"
    assert "exited" in u_dead.message.lower() or "no longer" in u_dead.message.lower()

    # Simulate AccessDenied during Process.nice() restore
    proc2 = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(15)"])
    try:
        rec2 = actions.apply(ActionRequest(type="lower_priority", target=str(proc2.pid)), log_path=log)
        assert rec2.status == "applied"

        class _DenyNice(psutil.Process):
            def nice(self, value=None):
                if value is not None:
                    raise psutil.AccessDenied(self.pid)
                return super().nice()

        monkeypatch.setattr(actions.psutil, "Process", _DenyNice)
        u_deny = actions.undo(rec2.id, log_path=log)
        assert u_deny.status == "failed"
        assert "undo failed" in u_deny.message.lower() or "access" in u_deny.message.lower()
    finally:
        proc2.terminate()
        proc2.wait(timeout=5)
