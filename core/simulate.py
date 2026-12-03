"""Deterministic simulated data and in-memory action state for REVIVE_SIMULATE=1."""

from __future__ import annotations

import copy
import time
from typing import Any

from schemas import (
    ActionRecord,
    ActionRequest,
    Analysis,
    Cause,
    CpuInfo,
    Deltas,
    Explanation,
    ProcessInfo,
    RamInfo,
    Snapshot,
    StartupItem,
    Subscores,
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


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def _analyze_snapshot(snap: Snapshot) -> Analysis:
    """Compute Analysis from a Snapshot using the Revive scoring contract."""
    mem_pen = round(35 * _clamp((snap.ram.used_pct - 60) / (95 - 60), 0.0, 1.0))
    paging_x = (
        snap.swap.sin_per_s + snap.swap.sout_per_s
        if (snap.swap.sin_per_s > 0 or snap.swap.sout_per_s > 0)
        else snap.faults_per_s / 20.0
    )
    paging_pen = round(25 * _clamp((paging_x - 0) / (400 - 0), 0.0, 1.0))
    cpu_pen = round(20 * _clamp((snap.cpu.avg_pct - 50) / (95 - 50), 0.0, 1.0))
    non_prot_startup = [s for s in snap.startup if not s.protected]
    startup_pen = round(20 * _clamp((len(non_prot_startup) - 5) / (20 - 5), 0.0, 1.0))

    score = int(_clamp(100 - (mem_pen + paging_pen + cpu_pen + startup_pen), 0, 100))

    ratios = {
        "memory": mem_pen / 35.0,
        "paging": paging_pen / 25.0,
        "cpu": cpu_pen / 20.0,
        "startup": startup_pen / 20.0,
    }
    if score >= 80:
        bottleneck = "healthy"
    elif ratios["paging"] > 0.6 and snap.cpu.avg_pct < 50 and ratios["memory"] < 0.5:
        bottleneck = "io-bound"
    else:
        top_key = max(ratios, key=lambda k: ratios[k])
        if top_key in ("memory", "paging"):
            bottleneck = "memory-bound"
        elif top_key == "cpu":
            bottleneck = "cpu-bound"
        else:
            bottleneck = "startup-bloat"

    total_ram = max(snap.ram.total_mb, 1)
    updated_procs: list[ProcessInfo] = []
    for p in snap.processes:
        impact = 0.6 * (p.rss_mb / total_ram) + 0.4 * (p.cpu_pct / 100.0)
        if p.idle and p.rss_mb > 150:
            impact += 0.15
        impact = round(_clamp(impact, 0.0, 1.0), 3)
        updated_procs.append(p.model_copy(update={"impact": impact}))

    causes: list[Cause] = []
    non_prot_procs = sorted([p for p in updated_procs if not p.protected], key=lambda x: x.impact, reverse=True)[:5]
    for p in non_prot_procs:
        action = "suspend" if p.idle else "lower_priority"
        reason = (
            f"Uses {p.rss_mb:.0f} MB while idle ({p.cpu_pct:.1f}% CPU)."
            if p.idle
            else f"Uses {p.rss_mb:.0f} MB RAM and {p.cpu_pct:.1f}% CPU."
        )
        causes.append(
            Cause(
                kind="process",
                id=str(p.pid),
                label=p.name,
                impact=p.impact,
                suggested_action=action,
                reason=reason,
            )
        )

    if non_prot_startup:
        s_impact = round(min(0.4, 0.5 / len(non_prot_startup)), 3)
        for s in non_prot_startup[:3]:
            causes.append(
                Cause(
                    kind="startup",
                    id=s.id,
                    label=s.name,
                    impact=s_impact,
                    suggested_action="disable_startup",
                    reason=f"Launches automatically at login from {s.source}, adding boot and background memory load.",
                )
            )
    causes.sort(key=lambda c: c.impact, reverse=True)

    explanations = {
        "memory-bound": Explanation(
            title="Your RAM is nearly full, causing heavy paging",
            text=f"RAM is at {snap.ram.used_pct:.0f}% ({snap.ram.avail_mb} MB free) and swap activity is {paging_x:.0f}/s. The system spends time shuffling pages between RAM and disk instead of running your apps.",
            concept="Virtual memory and paging",
            analogy="RAM is your desk and the disk is a filing cabinet; when the desk is full the OS keeps walking back and forth to the cabinet.",
            lesson="Virtual memory lets apps use more memory than physical RAM by moving inactive pages to a pagefile on disk. Because storage is thousands of times slower than RAM, constant paging makes every click feel frozen. Freeing or pausing idle memory-heavy apps lets active programs stay on the desk.",
        ),
        "cpu-bound": Explanation(
            title="Your processor is saturated by active tasks",
            text=f"CPU usage is averaging {snap.cpu.avg_pct:.0f}% across {snap.cpu.cores} cores. Apps are waiting in line for CPU time, making the interface stutter.",
            concept="Process scheduling and priority",
            analogy="The CPU cores are checkout lanes at a busy store; when one shopper brings three overflowing carts, everyone behind them waits.",
            lesson="The OS scheduler shares CPU cores across competing threads using time slices and priority levels. Lowering the priority of a noisy background task tells the scheduler to run your foreground window first. The background task still finishes without losing work.",
        ),
        "startup-bloat": Explanation(
            title="Too many apps launch automatically at startup",
            text=f"Found {len(non_prot_startup)} non-essential startup items waiting to run at sign-in alongside {snap.ram.used_pct:.0f}% RAM use. Background updaters and chat apps claim memory before you open your first window.",
            concept="Startup and boot load",
            analogy="Startup apps are like turning on every kitchen appliance before you even decide to cook breakfast.",
            lesson="Every program registered in startup keys launches as soon as you log in and contends for disk, CPU, and RAM. Disabling unneeded startup items does not uninstall those apps—you can still open them manually anytime. Fewer automatic launches shorten boot time and keep baseline RAM free.",
        ),
        "io-bound": Explanation(
            title="Heavy disk paging is slowing responsiveness",
            text=f"Paging activity is {paging_x:.0f}/s even though CPU is only {snap.cpu.avg_pct:.0f}%. The system is stalled waiting on storage reads and writes.",
            concept="Disk I/O and thrashing",
            analogy="A fast chef cannot cook any faster if the pantry door only lets one ingredient through at a time.",
            lesson="When the OS spends more time moving pages to and from disk than executing instructions, the condition is called thrashing. Even low CPU utilization feels sluggish because threads block waiting on disk I/O. Reducing memory pressure stops the thrashing loop.",
        ),
        "healthy": Explanation(
            title="Your system looks healthy and balanced",
            text=f"RAM is at {snap.ram.used_pct:.0f}% ({snap.ram.avail_mb} MB free) and CPU is {snap.cpu.avg_pct:.0f}%. No single bottleneck is starving your active apps.",
            concept="Healthy system",
            analogy="Your desk has plenty of room, the checkout lanes are clear, and nothing unnecessary is running in the background.",
            lesson="A healthy system keeps working sets inside physical RAM with minimal swap I/O and low idle CPU contention. Keeping startup lists lean preserves this headroom as you install new software. Re-scan whenever the machine starts feeling sluggish.",
        ),
    }

    return Analysis(
        score=score,
        bottleneck=bottleneck,  # type: ignore[arg-type]
        subscores=Subscores(memory=mem_pen, paging=paging_pen, cpu=cpu_pen, startup=startup_pen),
        explanation=explanations[bottleneck],
        causes=causes,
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
