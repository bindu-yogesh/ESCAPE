"""Deterministic simulated data and in-memory action state for REVIVE_SIMULATE=1."""

from __future__ import annotations

import copy
import platform
import time
from typing import Any

from core import passport as passport_mod, self_heal as self_heal_mod, twin as twin_mod
from core.analyzer import analyze as _analyze_snapshot
from core.verify import compare as _compare_snapshots
from schemas import (
    ActionRecord,
    ActionRequest,
    Analysis,
    Baseline,
    ContextSuggestionSet,
    CpuInfo,
    Experiment,
    ExperimentRequest,
    HealthPassport,
    Incident,
    MetricSample,
    ProcessInfo,
    RamInfo,
    RecoveryRecord,
    SelfHealPolicy,
    SelfHealRunResult,
    Snapshot,
    StartupItem,
    SwapInfo,
    TwinProfile,
    VerifyReport,
)

SCENARIOS = ("healthy", "memory_bound", "startup_bloat", "cpu_bound")
SIM_DEVICE_ID = "sim-device"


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
            paging_source="simulated_pdh",
            disk_read_mb_s=14.6,
            disk_write_mb_s=21.2,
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
            paging_source="simulated_pdh",
            disk_read_mb_s=6.4,
            disk_write_mb_s=4.8,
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
            paging_source="simulated_pdh",
            disk_read_mb_s=8.2,
            disk_write_mb_s=9.5,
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
        paging_source="simulated_pdh",
        disk_read_mb_s=1.2,
        disk_write_mb_s=1.6,
    )


class SimulateState:
    """In-memory simulation session supporting scan, actions, undo, verify, and all P0 modules."""

    def __init__(self) -> None:
        self.scenario: str = "memory_bound"
        self.baseline: Snapshot | None = None
        self.current: Snapshot | None = None
        self.actions: list[ActionRecord] = []
        self.counter: int = 0
        self.last_report: VerifyReport | None = None
        # Simulated in-memory P0 telemetry & policy stores (never touch real SQLite/OS)
        self.sim_samples: list[MetricSample] = []
        self.sim_baseline: Baseline | None = None
        self.sim_incidents: list[Incident] = []
        self.sim_diagnoses: list[dict[str, Any]] = []
        self.sim_verifications: list[dict[str, Any]] = []
        self.sim_recoveries: list[RecoveryRecord] = []
        self.sim_context_mode: str = "auto"
        self.sim_sampler_running: bool = False
        self.sim_sampler_interval_s: float = 5.0
        self.sim_policy: SelfHealPolicy = SelfHealPolicy()
        self.sim_experiment: Experiment | None = None
        self.sim_exp_history: list[Experiment] = []
        self.sim_exp_counter: int = 0
        self._pre_exp_snap: Snapshot | None = None

    def _seed_twin_history_if_empty(self, anchor_ts: int) -> None:
        """Seed 5 prior simulated healthy samples so baseline & 30m forecasts are ready cleanly."""
        if self.sim_samples:
            return
        offsets = [(-300, 49.0, 15.0), (-240, 50.0, 16.0), (-180, 52.0, 18.0), (-120, 51.0, 17.5), (-60, 54.0, 21.0)]
        for dt, ram_pct, cpu_pct in offsets:
            s_snap = _build_base_snapshot("healthy")
            s_snap.ts = anchor_ts + dt
            s_snap.ram.used_pct = ram_pct
            s_snap.ram.avail_mb = int(round(s_snap.ram.total_mb * (100.0 - ram_pct) / 100.0))
            s_snap.cpu.avg_pct = cpu_pct
            s_an = _analyze_snapshot(s_snap)
            self.sim_samples.append(
                twin_mod.snapshot_to_sample(s_snap, analysis=s_an, source="twin_sampler", device_id=SIM_DEVICE_ID)
            )
        self.sim_baseline = twin_mod.compute_baseline_from_samples(
            SIM_DEVICE_ID, self.sim_samples, top_apps=["chrome.exe", "Teams.exe"]
        )

    def _record_sim_sample(self, snap: Snapshot, analysis: Analysis | None, source: str) -> MetricSample:
        """Record a simulated sample in memory, recompute baseline, and check drift/incidents."""
        self._seed_twin_history_if_empty(snap.ts)
        prev = self.sim_samples[-1] if self.sim_samples else None
        sample = twin_mod.snapshot_to_sample(snap, analysis=analysis, source=source, device_id=SIM_DEVICE_ID)
        self.sim_samples.append(sample)
        if len(self.sim_samples) > 120:
            self.sim_samples = self.sim_samples[-120:]
        top_apps = [p.name for p in snap.processes[:5] if not p.protected] if snap.processes else None
        self.sim_baseline = twin_mod.compute_baseline_from_samples(
            SIM_DEVICE_ID, self.sim_samples, top_apps=top_apps, prev=self.sim_baseline
        )
        drift = twin_mod.compute_drift(sample, self.sim_baseline)
        culprit = analysis.causes[0].label if (analysis and analysis.causes) else ""
        inc = twin_mod.build_incident_from_sample(sample, prev, drift, culprit=culprit)
        if inc is not None:
            self.sim_incidents.insert(0, inc)
            self.sim_incidents = self.sim_incidents[:25]
        return sample

    def scan(self, scenario: str = "memory_bound") -> Snapshot:
        """Reset simulated baseline to the chosen scenario and return it."""
        self.scenario = scenario if scenario in SCENARIOS else "memory_bound"
        snap = _build_base_snapshot(self.scenario)
        self.baseline = copy.deepcopy(snap)
        self.current = copy.deepcopy(snap)
        self.actions = []
        self.counter = 0
        self.last_report = None
        an = _analyze_snapshot(snap)
        self._record_sim_sample(snap, an, source="scan")
        self.sim_diagnoses.insert(0, {
            "ts": snap.ts,
            "score": an.score,
            "bottleneck": an.bottleneck,
            "summary": an.explanation.title,
        })
        self.sim_diagnoses = self.sim_diagnoses[:15]
        return snap

    def sample_twin(self) -> MetricSample:
        """Collect one simulated telemetry sample against current simulated state."""
        snap = copy.deepcopy(self.current) if self.current is not None else _build_base_snapshot(self.scenario)
        snap.ts = int(time.time())
        an = _analyze_snapshot(snap)
        return self._record_sim_sample(snap, an, source="twin_sampler")

    def get_twin_profile(self) -> TwinProfile:
        """Return simulated Digital Twin baseline, drift, and recent samples."""
        if not self.sim_samples:
            self._seed_twin_history_if_empty(int(time.time()))
        assert self.sim_baseline is not None
        drift = twin_mod.compute_drift(self.sim_samples[-1], self.sim_baseline) if self.sim_samples else []
        return TwinProfile(
            baseline=self.sim_baseline,
            drift=drift,
            recent_samples=self.sim_samples[-30:],
            sampler_interval_s=self.sim_sampler_interval_s,
            sampler_running=self.sim_sampler_running,
        )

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
        if req.type == "close_application":
            return {
                "type": req.type,
                "target": req.target,
                "can_apply": False,
                "summary": "Close Application is unavailable in simulated mode (live OS window closure is disabled so Revive never pretends an application exited).",
                "reason": "Simulated mode",
                "risk": "high",
                "reversible": False,
            }
        if req.type == "disable_startup":
            item = self._find_startup(req.target)
            if item is None:
                return {"type": req.type, "target": req.target, "can_apply": False, "summary": f"Startup item '{req.target}' was not found.", "reason": "Not found", "risk": "low", "reversible": False}
            if item.protected:
                return {"type": req.type, "target": req.target, "can_apply": False, "summary": f"'{item.name}' is system-critical and cannot be disabled.", "reason": "Protected", "risk": "low", "reversible": False}
            return {"type": req.type, "target": req.target, "can_apply": True, "summary": f"{item.name} will be removed from automatic startup ({item.source}). You can re-enable it any time.", "reason": "Reversible startup change", "risk": "low", "reversible": True}
        if req.type in ("lower_priority", "suspend"):
            proc = self._find_process(req.target)
            if proc is None:
                return {"type": req.type, "target": req.target, "can_apply": False, "summary": f"Process PID {req.target} was not found.", "reason": "Not found", "risk": "low", "reversible": False}
            if proc.protected:
                return {"type": req.type, "target": req.target, "can_apply": False, "summary": f"{proc.name} is system-critical and Revive will never touch it.", "reason": "Protected", "risk": "low", "reversible": False}
            if req.type == "lower_priority":
                return {"type": req.type, "target": req.target, "can_apply": True, "summary": f"{proc.name} will run at lower priority. It keeps working but yields CPU to what you are using.", "reason": "Reversible priority change", "risk": "low", "reversible": True}
            if not proc.idle:
                return {"type": req.type, "target": req.target, "can_apply": False, "summary": f"{proc.name} is currently active ({proc.cpu_pct:.1f}% CPU) and will not be suspended.", "reason": "Not idle", "risk": "low", "reversible": False}
            return {"type": req.type, "target": req.target, "can_apply": True, "summary": f"This idle process ({proc.name}) holds {proc.rss_mb:.0f} MB and will be paused. Resume any time.", "reason": "Reversible suspend", "risk": "medium", "reversible": True}
        return {"type": req.type, "target": req.target, "can_apply": False, "summary": f"Unsupported action '{req.type}'.", "reason": "Invalid action", "risk": "low", "reversible": False}

    def apply_action(
        self,
        req: ActionRequest,
        source: str = "manual",
        batch_id: str | None = None,
    ) -> ActionRecord:
        """Apply a simulated reversible action and log an ActionRecord."""
        if self.current is None:
            self.scan(self.scenario)
        assert self.current is not None
        self.counter += 1
        aid = f"a{self.counter}"
        ts = int(time.time())

        if req.type == "close_application":
            rec = ActionRecord(
                id=aid,
                ts=ts,
                type=req.type,
                target=req.target,
                before={},
                after={"outcome": "rejected_simulate", "exited": False, "reversible": False},
                status="failed",
                message="Close Application is rejected in simulated mode because no real application windows exist.",
                source=source,  # type: ignore[arg-type]
                batch_id=batch_id,
            )
            self.actions.append(rec)
            return rec

        # Check duplicate active action
        if any(a.status == "applied" and a.type == req.type and a.target == req.target for a in self.actions):
            rec = ActionRecord(id=aid, ts=ts, type=req.type, target=req.target, before={}, after={}, status="failed", message="Action already applied to this target.", source=source, batch_id=batch_id)  # type: ignore[arg-type]
            self.actions.append(rec)
            return rec

        prev = self.preview_action(req)
        if not prev["can_apply"]:
            rec = ActionRecord(id=aid, ts=ts, type=req.type, target=req.target, before={}, after={}, status="failed", message=prev["summary"], source=source, batch_id=batch_id)  # type: ignore[arg-type]
            self.actions.append(rec)
            return rec

        if req.type == "close_application":
            return {
                "type": req.type,
                "target": req.target,
                "can_apply": False,
                "summary": "Close Application is unavailable in simulated mode (live OS window closure is disabled so Revive never pretends an application exited).",
                "reason": "Simulated mode",
                "risk": "high",
                "reversible": False,
            }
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
                source=source,  # type: ignore[arg-type]
                batch_id=batch_id,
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
                source=source,  # type: ignore[arg-type]
                batch_id=batch_id,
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
            source=source,  # type: ignore[arg-type]
            batch_id=batch_id,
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

        report = _compare_snapshots(before_snap, after_snap, applied, simulated=True)
        self.last_report = report
        self._record_sim_sample(after_snap, report.after, source="verify")
        self.sim_verifications.insert(0, {
            "ts": int(time.time()),
            "outcome": report.outcome,
            "regressed": report.regressed,
            "delta_score": report.deltas.score,
        })
        self.sim_verifications = self.sim_verifications[:15]
        return report

    def run_self_heal(self, suggestion_set: ContextSuggestionSet) -> SelfHealRunResult:
        """Execute a simulated bounded Automatic Care cycle reusing shared safety checks."""
        if self.current is None:
            self.scan(self.scenario)
        assert self.current is not None
        return self_heal_mod.run_policy_cycle(
            self.current,
            suggestion_set,
            policy=self.sim_policy,
            preview_fn=self.preview_action,
            apply_fn=self.apply_action,
            history_records=self.actions,
        )

    def build_passport(self, redact: bool = True) -> HealthPassport:
        """Assemble simulated in-memory Health Passport without touching SQLite."""
        if not self.sim_samples:
            self._seed_twin_history_if_empty(int(time.time()))
        actions = [passport_mod._sanitize_action(a) for a in self.actions] if redact else list(self.actions)
        now = int(time.time())
        return HealthPassport(
            passport_id=f"pp-{SIM_DEVICE_ID}-{now}",
            device_id=SIM_DEVICE_ID,
            generated_ts=now,
            host_summary={
                "os": platform.system(),
                "os_release": "Simulated",
                "architecture": platform.machine(),
                "cpu_cores": 4,
                "ram_total_mb": 4096,
                "hostname": "<redacted>" if redact else "simulated-host",
            },
            baseline=self.sim_baseline,
            trends=self.sim_samples[-60:],
            incidents=self.sim_incidents[:25],
            diagnoses=self.sim_diagnoses[:15],
            actions=actions,
            verifications=self.sim_verifications[:15],
            privacy_redacted=redact,
        )

    def start_experiment(self, req: ExperimentRequest) -> Experiment:
        """Run a safe, in-memory simulated bounded workload experiment (no OS processes)."""
        if self.sim_experiment is not None and self.sim_experiment.state == "running":
            raise RuntimeError("An experiment is already running. Stop it before starting another.")
        if self.current is None:
            self.scan("healthy")
        assert self.current is not None
        self._pre_exp_snap = copy.deepcopy(self.current)
        before_sample = self.sample_twin()

        # Apply strictly bounded in-memory synthetic stress for demo purposes
        stressed = copy.deepcopy(self.current)
        stressed.ts = int(time.time())
        if req.preset == "memory_pressure":
            stressed.ram.used_pct = round(min(97.5, max(86.0, stressed.ram.used_pct + 4.5)), 1)
            stressed.ram.avail_mb = int(round(stressed.ram.total_mb * (100.0 - stressed.ram.used_pct) / 100.0))
            stressed.cpu.avg_pct = round(min(96.0, max(35.0, stressed.cpu.avg_pct + 18.0)), 1)
            stressed.swap.sout_per_s = round(max(110.0, stressed.swap.sout_per_s + 45.0), 1)
            stressed.processes.insert(0, ProcessInfo(pid=9901, name="chrome_sim.exe", rss_mb=600.0, cpu_pct=18.0, idle=False, protected=False, impact=0.41))
        elif req.preset == "idle_memory":
            stressed.ram.used_pct = round(min(96.0, max(82.0, stressed.ram.used_pct + 4.0)), 1)
            stressed.ram.avail_mb = int(round(stressed.ram.total_mb * (100.0 - stressed.ram.used_pct) / 100.0))
            stressed.processes.insert(0, ProcessInfo(pid=9902, name="Teams_sim.exe", rss_mb=450.0, cpu_pct=0.2, idle=True, protected=False, impact=0.31))
        elif req.preset == "cpu_contention":
            stressed.cpu.avg_pct = round(min(98.0, max(91.0, stressed.cpu.avg_pct + 22.0)), 1)
            stressed.processes.insert(0, ProcessInfo(pid=9903, name="encoder_sim.exe", rss_mb=150.0, cpu_pct=58.0, idle=False, protected=False, impact=0.49))
        elif req.preset == "startup_bloat":
            cnt = max(1, min(8, req.startup_count or 4))
            for i in range(1, cnt + 1):
                stressed.startup.append(StartupItem(id=f"sim-exp-{i}", name=f"ReviveDemoExp_{i}", source="Simulated", protected=False))
        self.current = stressed
        during_sample = self.sample_twin()

        self.sim_exp_counter += 1
        exp = Experiment(
            id=f"sim-exp-{int(time.time())}-{self.sim_exp_counter}",
            preset=req.preset,
            state="running",
            user_initiated=True,
            started_ts=int(time.time()),
            duration_s=max(5, min(180, req.duration_s)),
            limits={"simulated": True, "mem_mb": req.mem_mb or 450, "cpu_workers": req.cpu_workers or 1},
            pids=[],
            startup_entries=[s.name for s in stressed.startup if s.id.startswith("sim-exp-")],
            before=before_sample,
            during=during_sample,
            message=f"[Simulated] Running bounded '{req.preset}' experiment in memory (zero OS changes).",
        )
        self.sim_experiment = exp
        self.sim_exp_history.insert(0, exp)
        self.sim_exp_history = self.sim_exp_history[:20]
        return exp

    def stop_experiment(self) -> Experiment | None:
        """Stop the simulated experiment and restore pre-experiment state."""
        if self.sim_experiment is None:
            return None
        if self._pre_exp_snap is not None:
            self.current = copy.deepcopy(self._pre_exp_snap)
            self._pre_exp_snap = None
        after_sample = self.sample_twin()
        self.sim_experiment.state = "completed"
        self.sim_experiment.ended_ts = int(time.time())
        self.sim_experiment.after = after_sample
        self.sim_experiment.message = f"[Simulated] Experiment '{self.sim_experiment.preset}' stopped and pre-experiment state restored."
        return self.sim_experiment


SIM_STATE = SimulateState()
