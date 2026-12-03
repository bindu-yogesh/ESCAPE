"""Deterministic simulated data and in-memory action state for REVIVE_SIMULATE=1."""

from __future__ import annotations

import copy
import time
from typing import Any

from core.analyzer import analyze as _analyze_snapshot
from schemas import (
    ActionRecord,
    ActionRequest,
    Analysis,
    CpuInfo,
    Deltas,
    ProcessInfo,
    RamInfo,
    Snapshot,
    StartupItem,
    SwapInfo,
    VerifyReport,
)

SCENARIOS = ("healthy", "memory_bound", "startup_bloat", "cpu_bound")


def _build_base_snapshot(scenario: str) -> Snapshot:
    """Build a realistic 4 GB Windows laptop snapshot for the given scenario."""
    now = int(time.time())
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown scenario '{scenario}'. Choose from: {', '.join(SCENARIOS)}")

    protected_startup = [
        StartupItem(id="hklm-run-SecurityHealth", name="Windows Defender Security Health", source="HKLM\\Run", protected=True),
        StartupItem(id="hklm-run-RealtekAudio", name="Realtek HD Audio Universal Service", source="HKLM\\Run", protected=True),
    ]

    if scenario == "memory_bound":
        startup = protected_startup + [
            StartupItem(id="hkcu-run-OneDrive", name="OneDrive", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Teams", name="Microsoft Teams", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Spotify", name="Spotify", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Discord", name="Discord", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Steam", name="Steam Client Bootstrapper", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-AdobeARM", name="Adobe Acrobat Updater", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Zoom", name="Zoom Workplace", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-CCleaner", name="CCleaner Smart Clean", source="HKCU\\Run", protected=False),
            StartupItem(id="startup-folder-Dropbox", name="Dropbox.lnk", source="StartupFolder", protected=False),
        ]
        processes = [
            ProcessInfo(pid=4120, name="chrome.exe", rss_mb=1180.0, cpu_pct=14.2, idle=False, protected=False, impact=0.39),
            ProcessInfo(pid=5312, name="Teams.exe", rss_mb=820.0, cpu_pct=0.3, idle=True, protected=False, impact=0.27),
            ProcessInfo(pid=6180, name="Spotify.exe", rss_mb=410.0, cpu_pct=0.2, idle=True, protected=False, impact=0.21),
            ProcessInfo(pid=7044, name="OneDrive.exe", rss_mb=320.0, cpu_pct=3.1, idle=False, protected=False, impact=0.14),
            ProcessInfo(pid=2890, name="MsMpEng.exe", rss_mb=295.0, cpu_pct=2.4, idle=False, protected=True, impact=0.05),
            ProcessInfo(pid=1920, name="explorer.exe", rss_mb=185.0, cpu_pct=1.8, idle=False, protected=True, impact=0.03),
            ProcessInfo(pid=8102, name="Discord.exe", rss_mb=275.0, cpu_pct=0.4, idle=True, protected=False, impact=0.19),
            ProcessInfo(pid=8420, name="Code.exe", rss_mb=260.0, cpu_pct=6.5, idle=False, protected=False, impact=0.12),
            ProcessInfo(pid=720, name="svchost.exe", rss_mb=140.0, cpu_pct=1.1, idle=False, protected=True, impact=0.02),
            ProcessInfo(pid=4, name="System", rss_mb=64.0, cpu_pct=0.9, idle=True, protected=True, impact=0.01),
        ]
        return Snapshot(
            ts=now,
            ram=RamInfo(total_mb=4096, used_pct=92.0, avail_mb=328),
            swap=SwapInfo(used_pct=71.0, sin_per_s=112.0, sout_per_s=240.0),
            faults_per_s=1850.0,
            cpu=CpuInfo(avg_pct=57.0, cores=4),
            processes=processes,
            startup=startup,
        )

    if scenario == "startup_bloat":
        startup = protected_startup + [
            StartupItem(id="hkcu-run-OneDrive", name="OneDrive", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Teams", name="Microsoft Teams", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Spotify", name="Spotify", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Discord", name="Discord", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Steam", name="Steam Client Bootstrapper", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-AdobeARM", name="Adobe Acrobat Updater", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Zoom", name="Zoom Workplace", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Dropbox", name="Dropbox", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-EpicGames", name="Epic Games Launcher", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Slack", name="Slack", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Skype", name="Skype for Desktop", source="HKCU\\Run", protected=False),
            StartupItem(id="startup-folder-AnyDesk", name="AnyDesk.lnk", source="StartupFolder", protected=False),
        ]
        processes = [
            ProcessInfo(pid=4120, name="chrome.exe", rss_mb=620.0, cpu_pct=8.4, idle=False, protected=False, impact=0.18),
            ProcessInfo(pid=5312, name="Teams.exe", rss_mb=440.0, cpu_pct=0.4, idle=True, protected=False, impact=0.22),
            ProcessInfo(pid=6180, name="Spotify.exe", rss_mb=240.0, cpu_pct=0.2, idle=True, protected=False, impact=0.19),
            ProcessInfo(pid=7044, name="OneDrive.exe", rss_mb=210.0, cpu_pct=2.2, idle=False, protected=False, impact=0.09),
            ProcessInfo(pid=2890, name="MsMpEng.exe", rss_mb=245.0, cpu_pct=2.0, idle=False, protected=True, impact=0.04),
            ProcessInfo(pid=1920, name="explorer.exe", rss_mb=170.0, cpu_pct=1.4, idle=False, protected=True, impact=0.03),
            ProcessInfo(pid=720, name="svchost.exe", rss_mb=130.0, cpu_pct=1.0, idle=False, protected=True, impact=0.02),
        ]
        return Snapshot(
            ts=now,
            ram=RamInfo(total_mb=4096, used_pct=71.0, avail_mb=1188),
            swap=SwapInfo(used_pct=22.0, sin_per_s=12.0, sout_per_s=36.0),
            faults_per_s=420.0,
            cpu=CpuInfo(avg_pct=55.0, cores=4),
            processes=processes,
            startup=startup,
        )

    if scenario == "cpu_bound":
        startup = protected_startup + [
            StartupItem(id="hkcu-run-OneDrive", name="OneDrive", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Teams", name="Microsoft Teams", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Spotify", name="Spotify", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Zoom", name="Zoom Workplace", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Steam", name="Steam Client Bootstrapper", source="HKCU\\Run", protected=False),
            StartupItem(id="hkcu-run-Discord", name="Discord", source="HKCU\\Run", protected=False),
        ]
        processes = [
            ProcessInfo(pid=4120, name="chrome.exe", rss_mb=780.0, cpu_pct=62.5, idle=False, protected=False, impact=0.52),
            ProcessInfo(pid=5312, name="Teams.exe", rss_mb=420.0, cpu_pct=19.0, idle=False, protected=False, impact=0.22),
            ProcessInfo(pid=7044, name="OneDrive.exe", rss_mb=210.0, cpu_pct=7.5, idle=False, protected=False, impact=0.10),
            ProcessInfo(pid=6180, name="Spotify.exe", rss_mb=190.0, cpu_pct=0.3, idle=True, protected=False, impact=0.18),
            ProcessInfo(pid=2890, name="MsMpEng.exe", rss_mb=250.0, cpu_pct=3.1, idle=False, protected=True, impact=0.05),
            ProcessInfo(pid=1920, name="explorer.exe", rss_mb=165.0, cpu_pct=1.6, idle=False, protected=True, impact=0.03),
        ]
        return Snapshot(
            ts=now,
            ram=RamInfo(total_mb=4096, used_pct=65.0, avail_mb=1434),
            swap=SwapInfo(used_pct=18.0, sin_per_s=8.0, sout_per_s=24.0),
            faults_per_s=310.0,
            cpu=CpuInfo(avg_pct=94.0, cores=4),
            processes=processes,
            startup=startup,
        )

    # healthy
    startup = protected_startup + [
        StartupItem(id="hkcu-run-OneDrive", name="OneDrive", source="HKCU\\Run", protected=False),
        StartupItem(id="hkcu-run-Spotify", name="Spotify", source="HKCU\\Run", protected=False),
        StartupItem(id="hkcu-run-Zoom", name="Zoom Workplace", source="HKCU\\Run", protected=False),
    ]
    processes = [
        ProcessInfo(pid=4120, name="chrome.exe", rss_mb=510.0, cpu_pct=6.5, idle=False, protected=False, impact=0.14),
        ProcessInfo(pid=7044, name="OneDrive.exe", rss_mb=145.0, cpu_pct=1.2, idle=False, protected=False, impact=0.03),
        ProcessInfo(pid=6180, name="Spotify.exe", rss_mb=120.0, cpu_pct=0.4, idle=True, protected=False, impact=0.02),
        ProcessInfo(pid=2890, name="MsMpEng.exe", rss_mb=215.0, cpu_pct=1.5, idle=False, protected=True, impact=0.04),
        ProcessInfo(pid=1920, name="explorer.exe", rss_mb=160.0, cpu_pct=1.1, idle=False, protected=True, impact=0.03),
    ]
    return Snapshot(
        ts=now,
        ram=RamInfo(total_mb=4096, used_pct=52.0, avail_mb=1966),
        swap=SwapInfo(used_pct=8.0, sin_per_s=0.0, sout_per_s=0.0),
        faults_per_s=80.0,
        cpu=CpuInfo(avg_pct=18.0, cores=4),
        processes=processes,
        startup=startup,
    )


class SimulateState:
    """In-memory simulation session supporting scan, actions, undo, and verify."""

    def __init__(self) -> None:
        self.scenario: str = "memory_bound"
        self.baseline: Snapshot | None = None
        self.current: Snapshot | None = None
        self.actions: list[ActionRecord] = []
        self.counter: int = 0
        self.last_report: VerifyReport | None = None

    def scan(self, scenario: str = "memory_bound") -> Snapshot:
        """Reset simulated baseline to the chosen scenario and return it."""
        self.scenario = scenario if scenario in SCENARIOS else "memory_bound"
        snap = _build_base_snapshot(self.scenario)
        self.baseline = copy.deepcopy(snap)
        self.current = copy.deepcopy(snap)
        self.actions = []
        self.counter = 0
        self.last_report = None
        return snap

    def get_snapshot(self, scenario: str | None = None) -> Snapshot | None:
        """Return current simulated snapshot, or fresh snapshot if scenario is specified."""
        if scenario:
            if scenario not in SCENARIOS:
                raise ValueError(f"Unknown scenario '{scenario}'")
            if self.current is not None and scenario == self.scenario:
                return copy.deepcopy(self.current)
            return _build_base_snapshot(scenario)
        return copy.deepcopy(self.current) if self.current is not None else None

    def get_analysis(self, scenario: str | None = None) -> Analysis | None:
        """Return Analysis for current scan or explicitly requested scenario."""
        snap = self.get_snapshot(scenario)
        if snap is None:
            return None
        return _analyze_snapshot(snap)

    def _find_process(self, pid_str: str) -> ProcessInfo | None:
        if self.current is None:
            return None
        try:
            pid = int(pid_str)
        except ValueError:
            return None
        return next((p for p in self.current.processes if p.pid == pid), None)

    def _find_startup(self, item_id: str) -> StartupItem | None:
        if self.current is None:
            return None
        return next((s for s in self.current.startup if s.id == item_id), None)

    def preview_action(self, req: ActionRequest) -> dict[str, Any]:
        """Generate a human-friendly dry-run preview in simulate mode."""
        if self.current is None:
            self.scan(self.scenario)
        if req.type == "disable_startup":
            item = self._find_startup(req.target)
            if item is None:
                return {"type": req.type, "target": req.target, "can_apply": False, "summary": f"Startup item '{req.target}' was not found.", "reason": "Not found"}
            if item.protected:
                return {"type": req.type, "target": req.target, "can_apply": False, "summary": f"'{item.name}' is system-critical and cannot be disabled.", "reason": "Protected"}
            return {"type": req.type, "target": req.target, "can_apply": True, "summary": f"{item.name} will be removed from automatic startup ({item.source}). You can re-enable it any time.", "reason": "Reversible startup change"}
        if req.type in ("lower_priority", "suspend"):
            proc = self._find_process(req.target)
            if proc is None:
                return {"type": req.type, "target": req.target, "can_apply": False, "summary": f"Process PID {req.target} was not found.", "reason": "Not found"}
            if proc.protected:
                return {"type": req.type, "target": req.target, "can_apply": False, "summary": f"{proc.name} is system-critical and Revive will never touch it.", "reason": "Protected"}
            if req.type == "lower_priority":
                return {"type": req.type, "target": req.target, "can_apply": True, "summary": f"{proc.name} will run at lower priority. It keeps working but yields CPU to what you are using.", "reason": "Reversible priority change"}
            if not proc.idle:
                return {"type": req.type, "target": req.target, "can_apply": False, "summary": f"{proc.name} is currently active ({proc.cpu_pct:.1f}% CPU) and will not be suspended.", "reason": "Not idle"}
            return {"type": req.type, "target": req.target, "can_apply": True, "summary": f"This idle process ({proc.name}) holds {proc.rss_mb:.0f} MB and will be paused. Resume any time.", "reason": "Reversible suspend"}
        return {"type": req.type, "target": req.target, "can_apply": False, "summary": f"Unsupported action '{req.type}'.", "reason": "Invalid action"}

    def apply_action(self, req: ActionRequest) -> ActionRecord:
        """Apply a simulated reversible action and log an ActionRecord."""
        if self.current is None:
            self.scan(self.scenario)
        assert self.current is not None
        self.counter += 1
        aid = f"a{self.counter}"
        ts = int(time.time())

        # Check duplicate active action
        if any(a.status == "applied" and a.type == req.type and a.target == req.target for a in self.actions):
            rec = ActionRecord(id=aid, ts=ts, type=req.type, target=req.target, before={}, after={}, status="failed", message="Action already applied to this target.")
            self.actions.append(rec)
            return rec

        prev = self.preview_action(req)
        if not prev["can_apply"]:
            rec = ActionRecord(id=aid, ts=ts, type=req.type, target=req.target, before={}, after={}, status="failed", message=prev["summary"])
            self.actions.append(rec)
            return rec

        if req.type == "disable_startup":
            item = self._find_startup(req.target)
            assert item is not None
            before = {"item": item.model_dump(), "startup_count": len(self.current.startup)}
            self.current.startup = [s for s in self.current.startup if s.id != req.target]
            # Slight background RAM relief
            freed = 65
            self.current.ram.avail_mb = min(self.current.ram.total_mb, self.current.ram.avail_mb + freed)
            self.current.ram.used_pct = round(max(10.0, 100.0 * (self.current.ram.total_mb - self.current.ram.avail_mb) / self.current.ram.total_mb), 1)
            rec = ActionRecord(
                id=aid,
                ts=ts,
                type=req.type,
                target=req.target,
                before=before,
                after={"disabled": True, "freed_mb": freed},
                status="applied",
                message=f"Disabled startup item {item.name}.",
            )
            self.actions.append(rec)
            return rec

        proc = self._find_process(req.target)
        assert proc is not None
        if req.type == "lower_priority":
            before = {"cpu_pct": proc.cpu_pct, "sys_cpu": self.current.cpu.avg_pct}
            delta_cpu = min(proc.cpu_pct * 0.5, 22.0)
            proc.cpu_pct = round(max(0.5, proc.cpu_pct - delta_cpu), 1)
            self.current.cpu.avg_pct = round(max(8.0, self.current.cpu.avg_pct - delta_cpu * 0.7), 1)
            rec = ActionRecord(
                id=aid,
                ts=ts,
                type=req.type,
                target=req.target,
                before=before,
                after={"priority": "BELOW_NORMAL", "delta_cpu": round(delta_cpu, 1)},
                status="applied",
                message=f"Lowered priority of {proc.name} (PID {proc.pid}).",
            )
            self.actions.append(rec)
            return rec

        # suspend
        before = {"rss_mb": proc.rss_mb, "avail_mb": self.current.ram.avail_mb, "sout_per_s": self.current.swap.sout_per_s, "sin_per_s": self.current.swap.sin_per_s}
        reclaimed = round(proc.rss_mb * 0.65)
        self.current.ram.avail_mb = min(self.current.ram.total_mb, self.current.ram.avail_mb + int(reclaimed))
        self.current.ram.used_pct = round(max(12.0, 100.0 * (self.current.ram.total_mb - self.current.ram.avail_mb) / self.current.ram.total_mb), 1)
        self.current.swap.sout_per_s = round(max(0.0, self.current.swap.sout_per_s * 0.45), 1)
        self.current.swap.sin_per_s = round(max(0.0, self.current.swap.sin_per_s * 0.45), 1)
        proc.cpu_pct = 0.0
        rec = ActionRecord(
            id=aid,
            ts=ts,
            type=req.type,
            target=req.target,
            before=before,
            after={"suspended": True, "reclaimed_mb": reclaimed},
            status="applied",
            message=f"Suspended idle process {proc.name} (PID {proc.pid}).",
        )
        self.actions.append(rec)
        return rec

    def undo_action(self, action_id: str) -> ActionRecord:
        """Undo a previously applied simulated action."""
        rec = next((a for a in self.actions if a.id == action_id), None)
        if rec is None:
            return ActionRecord(id=action_id, ts=int(time.time()), type="unknown", target="", before={}, after={}, status="failed", message=f"Unknown action id '{action_id}'.")
        if rec.status != "applied":
            return ActionRecord(id=rec.id, ts=int(time.time()), type=rec.type, target=rec.target, before=rec.before, after=rec.after, status="failed", message=f"Cannot undo action in status '{rec.status}'.")

        assert self.current is not None
        if rec.type == "disable_startup":
            item_data = rec.before.get("item")
            if item_data:
                self.current.startup.append(StartupItem(**item_data))
            freed = rec.after.get("freed_mb", 0) if isinstance(rec.after, dict) else 0
            self.current.ram.avail_mb = max(64, self.current.ram.avail_mb - int(freed))
            self.current.ram.used_pct = round(min(99.0, 100.0 * (self.current.ram.total_mb - self.current.ram.avail_mb) / self.current.ram.total_mb), 1)
        elif rec.type == "lower_priority":
            proc = self._find_process(rec.target)
            if proc and "cpu_pct" in rec.before:
                proc.cpu_pct = rec.before["cpu_pct"]
            if "sys_cpu" in rec.before:
                self.current.cpu.avg_pct = rec.before["sys_cpu"]
        elif rec.type == "suspend":
            if "avail_mb" in rec.before:
                self.current.ram.avail_mb = rec.before["avail_mb"]
                self.current.ram.used_pct = round(min(99.0, 100.0 * (self.current.ram.total_mb - self.current.ram.avail_mb) / self.current.ram.total_mb), 1)
            if "sout_per_s" in rec.before:
                self.current.swap.sout_per_s = rec.before["sout_per_s"]
            if "sin_per_s" in rec.before:
                self.current.swap.sin_per_s = rec.before["sin_per_s"]

        rec.status = "undone"
        rec.message = f"Undid {rec.type} on {rec.target}."
        return rec

    def verify(self, scenario: str | None = None) -> VerifyReport:
        """Compare baseline and post-action simulated snapshots, or return canonical 38->74 report."""
        applied = [a for a in self.actions if a.status == "applied"]
        if self.baseline is not None and self.current is not None and applied:
            before_snap = self.baseline
            after_snap = self.current
        else:
            # Canonical M1 simulated before/after report where score goes from 38 to 74
            before_snap = _build_base_snapshot(scenario or "memory_bound")
            after_snap = copy.deepcopy(before_snap)
            after_snap.ram.used_pct = 75.0
            after_snap.ram.avail_mb = 1024
            after_snap.swap.sin_per_s = 36.0
            after_snap.swap.sout_per_s = 76.0
            after_snap.cpu.avg_pct = 57.0
            # Leave 6 non-protected + 2 protected startup items (removed 3)
            non_prot = [s for s in after_snap.startup if not s.protected][:6]
            prot = [s for s in after_snap.startup if s.protected]
            after_snap.startup = prot + non_prot
            applied = [
                ActionRecord(
                    id="sim-a1",
                    ts=before_snap.ts + 5,
                    type="suspend",
                    target="5312",
                    before={"rss_mb": 820.0},
                    after={"suspended": True},
                    status="applied",
                    message="Suspended idle Teams.exe (820 MB).",
                ),
                ActionRecord(
                    id="sim-a2",
                    ts=before_snap.ts + 8,
                    type="disable_startup",
                    target="hkcu-run-Spotify",
                    before={"name": "Spotify"},
                    after={"disabled": True},
                    status="applied",
                    message="Disabled Spotify from HKCU\\Run.",
                ),
            ]

        before_an = _analyze_snapshot(before_snap)
        after_an = _analyze_snapshot(after_snap)
        disabled_count = sum(1 for a in applied if a.type == "disable_startup" and a.status == "applied")
        estimated = []
        if disabled_count > 0:
            estimated.append(f"Estimated ~{disabled_count * 2}s boot-time saving ({disabled_count} startup item(s) disabled x 2s/item)")
        report = VerifyReport(
            before=before_an,
            after=after_an,
            deltas=Deltas(
                score=after_an.score - before_an.score,
                avail_mb=after_snap.ram.avail_mb - before_snap.ram.avail_mb,
                swap_io_per_s=round((after_snap.swap.sin_per_s + after_snap.swap.sout_per_s) - (before_snap.swap.sin_per_s + before_snap.swap.sout_per_s), 1),
                cpu_pct=round(after_snap.cpu.avg_pct - before_snap.cpu.avg_pct, 1),
                startup_count=len(after_snap.startup) - len(before_snap.startup),
            ),
            actions=applied,
            estimated=estimated,
        )
        self.last_report = report
        return report


SIM_STATE = SimulateState()
