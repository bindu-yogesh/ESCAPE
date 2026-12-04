"""Tests for Feature 7 (Computer Health Passport & privacy redaction)."""

from __future__ import annotations

import time

from core import passport, storage, twin, undo
from core.analyzer import analyze
from schemas import ActionRecord, CpuInfo, RamInfo, Snapshot, SwapInfo


def test_passport_redacts_paths_and_persists_across_reads(tmp_path, monkeypatch) -> None:
    """build_passport & render_passport_html strip personal usernames/paths and reflect SQLite history."""
    monkeypatch.setenv("REVIVE_DATA_DIR", str(tmp_path))
    storage.init_db()

    snap = Snapshot(
        ts=int(time.time()),
        ram=RamInfo(total_mb=4096, used_pct=70.0, avail_mb=1200),
        swap=SwapInfo(used_pct=10.0, sin_per_s=0.0, sout_per_s=0.0),
        faults_per_s=20.0,
        hard_faults_per_s=0.0,
        paging_source="pdh_disk_paging",
        cpu=CpuInfo(avg_pct=20.0, cores=4),
        processes=[],
        startup=[],
    )
    twin.ingest_snapshot(snap, analyze(snap))
    undo.save(
        ActionRecord(
            id="a1",
            ts=int(time.time()),
            type="disable_startup",
            target="startup-folder-Foo.lnk",
            before={"name": "Foo.lnk", "path": r"C:\Users\alice\AppData\Startup\Foo.lnk"},
            after={"disabled_path": r"C:\Users\alice\AppData\Startup\Foo.lnk.revive-disabled"},
            status="applied",
            message=r"Disabled C:\Users\alice\AppData\Startup\Foo.lnk",
        )
    )

    pp = passport.build_passport(redact=True)
    assert pp.privacy_redacted is True
    assert pp.host_summary["hostname"] == "<redacted>"
    assert len(pp.trends) == 1
    assert len(pp.actions) == 1
    assert "alice" not in pp.actions[0].message.lower()
    assert "disabled_path" not in pp.actions[0].after

    html_out = passport.render_passport_html(pp)
    assert "Revive Computer Health Passport" in html_out
    assert "alice" not in html_out.lower()
