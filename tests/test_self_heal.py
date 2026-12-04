"""Tests for Feature 5 (Safe Self-Healing Engine policy, kill switch, and cooldowns)."""

from __future__ import annotations

import subprocess
import sys
import time

from core import actions, self_heal, storage, whitelist
from core.analyzer import analyze
from core.context import evaluate_safe_fixes
from schemas import ActionRequest, CpuInfo, ProcessInfo, RamInfo, SelfHealPolicy, Snapshot, SwapInfo


def test_self_heal_disabled_by_default_and_cooldown(tmp_path, monkeypatch) -> None:
    """Self-heal executes nothing when disabled and skips targets in undo cooldown."""
    monkeypatch.setenv("REVIVE_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(whitelist, "is_foreground", lambda pid: False)
    storage.init_db()
    log = tmp_path / "actions.json"

    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"])
    try:
        time.sleep(0.6)
        snap = Snapshot(
            ts=int(time.time()),
            ram=RamInfo(total_mb=4096, used_pct=92.0, avail_mb=320),
            swap=SwapInfo(used_pct=40.0, sin_per_s=0.0, sout_per_s=0.0),
            faults_per_s=50.0,
            hard_faults_per_s=0.0,
            paging_source="pdh_disk_paging",
            cpu=CpuInfo(avg_pct=25.0, cores=4),
            processes=[ProcessInfo(pid=proc.pid, name="python.exe", rss_mb=400.0, cpu_pct=0.0, idle=True, protected=False)],
            startup=[],
        )
        an = analyze(snap)
        sugs = evaluate_safe_fixes(snap, an)

        # Disabled by default -> executes nothing
        res_off = self_heal.run_policy_cycle(snap, sugs, log_path=log, cpu_check_s=0.2)
        assert res_off.executed == []

        # Manually apply then undo -> triggers cooldown
        rec = actions.apply(ActionRequest(type="suspend", target=str(proc.pid)), log_path=log, cpu_check_s=0.2)
        assert rec.status == "applied"
        actions.undo(rec.id, log_path=log)

        pol_on = SelfHealPolicy(enabled=True, cooldown_minutes=15, ram_trigger_pct=85.0)
        res_cool = self_heal.run_policy_cycle(snap, sugs, policy=pol_on, log_path=log, cpu_check_s=0.2)
        assert res_cool.executed == []
        assert any("cooldown" in s.lower() for s in res_cool.skipped)
    finally:
        proc.terminate()
        proc.wait(timeout=5)
