"""Feature 13: Fleet Intelligence — strictly local simulated multi-device comparison."""

from __future__ import annotations

import time

from schemas import Analysis, FleetDevice, FleetReport, Snapshot


def _build_simulated_catalog(
    active_snap: Snapshot | None = None,
    active_analysis: Analysis | None = None,
) -> list[FleetDevice]:
    """Return deterministic local simulated profiles; mirrors active sim snapshot as Node 01 when present."""
    if active_snap is not None and active_analysis is not None:
        top_proc = active_snap.processes[0].name if active_snap.processes else "idle"
        disk_io = round((active_snap.disk_read_mb_s or 0.0) + (active_snap.disk_write_mb_s or 0.0), 1)
        paging = round(active_snap.swap.sin_per_s + active_snap.swap.sout_per_s, 1)
        st = "critical" if active_analysis.score < 50 else ("watch" if active_analysis.score < 80 else "healthy")
        alert = (
            f"Active local session flagged {active_analysis.bottleneck} (Score {active_analysis.score}/100)."
            if st != "healthy"
            else None
        )
        primary_node = FleetDevice(
            device_id="sim-node-01",
            hostname="SIM-STUDENT-01 (Active Session)",
            role="4 GB Student Laptop",
            os_name="Windows 11 (Simulated)",
            ram_total_mb=active_snap.ram.total_mb,
            ram_used_pct=active_snap.ram.used_pct,
            cpu_pct=active_snap.cpu.avg_pct,
            disk_io_mb_s=disk_io,
            paging_per_s=paging,
            score=active_analysis.score,
            bottleneck=active_analysis.bottleneck,
            status=st,  # type: ignore[arg-type]
            top_process=top_proc,
            startup_count=len(active_snap.startup),
            score_history=[84, 81, 74, 58, active_analysis.score],
            alert=alert,
            simulated=True,
        )
    else:
        primary_node = FleetDevice(
            device_id="sim-node-01",
            hostname="SIM-STUDENT-01",
            role="4 GB Student Laptop",
            os_name="Windows 11 (Simulated)",
            ram_total_mb=4096,
            ram_used_pct=92.0,
            cpu_pct=57.0,
            disk_io_mb_s=42.5,
            paging_per_s=352.0,
            score=38,
            bottleneck="memory-bound",
            status="critical",
            top_process="chrome.exe (1180 MB)",
            startup_count=11,
            score_history=[82, 76, 65, 49, 38],
            alert="RAM saturation (92%) driving heavy paging (352/s).",
            simulated=True,
        )

    others = [
        FleetDevice(
            device_id="sim-node-02",
            hostname="SIM-LAB-DESK-02",
            role="8 GB Classroom Terminal",
            os_name="Windows 11 (Simulated)",
            ram_total_mb=8192,
            ram_used_pct=71.0,
            cpu_pct=48.0,
            disk_io_mb_s=14.2,
            paging_per_s=44.0,
            score=64,
            bottleneck="startup-bloat",
            status="watch",
            top_process="Teams.exe (440 MB)",
            startup_count=14,
            score_history=[74, 72, 69, 66, 64],
            alert="14 startup items slowing sign-in latency.",
            simulated=True,
        ),
        FleetDevice(
            device_id="sim-node-03",
            hostname="SIM-ENG-NODE-03",
            role="16 GB Build Workstation",
            os_name="Linux 6.8 (Simulated)",
            ram_total_mb=16384,
            ram_used_pct=48.0,
            cpu_pct=93.0,
            disk_io_mb_s=28.0,
            paging_per_s=4.0,
            score=59,
            bottleneck="cpu-bound",
            status="watch",
            top_process="encoder_sim (62% CPU)",
            startup_count=4,
            score_history=[90, 88, 72, 61, 59],
            alert="Sustained CPU contention at 93% across worker threads.",
            simulated=True,
        ),
        FleetDevice(
            device_id="sim-node-04",
            hostname="SIM-LIBRARY-04",
            role="8 GB Public Kiosk",
            os_name="Windows 11 (Simulated)",
            ram_total_mb=8192,
            ram_used_pct=51.0,
            cpu_pct=19.0,
            disk_io_mb_s=3.4,
            paging_per_s=2.0,
            score=91,
            bottleneck="healthy",
            status="healthy",
            top_process="msedge.exe (390 MB)",
            startup_count=3,
            score_history=[89, 90, 92, 91, 91],
            alert=None,
            simulated=True,
        ),
        FleetDevice(
            device_id="sim-node-05",
            hostname="SIM-DESIGN-05",
            role="4 GB Ultrabook",
            os_name="Windows 11 (Simulated)",
            ram_total_mb=4096,
            ram_used_pct=78.0,
            cpu_pct=29.0,
            disk_io_mb_s=118.4,
            paging_per_s=185.0,
            score=47,
            bottleneck="io-bound",
            status="critical",
            top_process="OneDrive.exe (340 MB)",
            startup_count=7,
            score_history=[79, 71, 63, 52, 47],
            alert="Disk I/O throughput spike (118 MB/s) alongside paging thrash.",
            simulated=True,
        ),
        FleetDevice(
            device_id="sim-node-06",
            hostname="SIM-RESEARCH-06",
            role="16 GB Study Laptop",
            os_name="Linux 6.8 (Simulated)",
            ram_total_mb=16384,
            ram_used_pct=42.0,
            cpu_pct=14.0,
            disk_io_mb_s=1.8,
            paging_per_s=0.0,
            score=95,
            bottleneck="healthy",
            status="healthy",
            top_process="code (410 MB)",
            startup_count=2,
            score_history=[93, 94, 95, 94, 95],
            alert=None,
            simulated=True,
        ),
    ]
    return [primary_node] + others


def build_fleet_report(
    *,
    bottleneck: str = "all",
    status: str = "all",
    sort_by: str = "score_asc",
    active_snap: Snapshot | None = None,
    active_analysis: Analysis | None = None,
) -> FleetReport:
    """Assemble sorted/filtered local simulated fleet comparison report."""
    catalog = _build_simulated_catalog(active_snap=active_snap, active_analysis=active_analysis)

    dist = {"healthy": 0, "watch": 0, "critical": 0}
    for d in catalog:
        dist[d.status] = dist.get(d.status, 0) + 1

    alerts = [f"{d.hostname}: {d.alert}" for d in catalog if d.alert]
    avg_score = round(sum(d.score for d in catalog) / len(catalog), 1) if catalog else 0.0

    filtered = list(catalog)
    if bottleneck and bottleneck != "all":
        filtered = [d for d in filtered if d.bottleneck == bottleneck]
    if status and status != "all":
        filtered = [d for d in filtered if d.status == status]

    if sort_by == "score_desc":
        filtered.sort(key=lambda d: (-d.score, d.hostname))
    elif sort_by == "ram_desc":
        filtered.sort(key=lambda d: (-d.ram_used_pct, d.score))
    elif sort_by == "cpu_desc":
        filtered.sort(key=lambda d: (-d.cpu_pct, d.score))
    elif sort_by == "name":
        filtered.sort(key=lambda d: d.hostname)
    else:
        filtered.sort(key=lambda d: (d.score, -d.ram_used_pct))

    return FleetReport(
        generated_ts=int(time.time()),
        total_devices=len(catalog),
        filtered_count=len(filtered),
        health_distribution=dist,
        avg_score=avg_score,
        fleet_alerts=alerts,
        devices=filtered,
        simulated=True,
    )
