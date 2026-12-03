"""Plain-language bottleneck explanations and OS concept lessons."""

from __future__ import annotations

from core.score import paging_activity
from schemas import Explanation, Snapshot


def build_explanation(snap: Snapshot, bottleneck: str) -> Explanation:
    """Return a plain-language Explanation populated with real snapshot measurements."""
    paging_val = paging_activity(snap)
    non_prot_startup = sum(1 for item in snap.startup if not item.protected)

    if bottleneck == "memory-bound":
        return Explanation(
            title="Your RAM is nearly full, causing heavy paging",
            text=(
                f"RAM is at {snap.ram.used_pct:.0f}% ({snap.ram.avail_mb} MB free) with paging activity at {paging_val:.0f}/s. "
                "Your PC is shuffling data between memory and disk instead of running apps smoothly."
            ),
            concept="Virtual memory and paging",
            analogy="RAM is your desk and the disk is a filing cabinet; when the desk is full the OS keeps walking back and forth to the cabinet.",
            lesson=(
                "Virtual memory gives every app the illusion of plentiful memory by moving inactive pages onto a disk pagefile. "
                "Because storage is orders of magnitude slower than RAM, constant paging makes every click feel frozen. "
                "Pausing idle memory-heavy apps keeps your active work on the desk."
            ),
        )

    if bottleneck == "cpu-bound":
        return Explanation(
            title="Your processor is saturated by active tasks",
            text=(
                f"CPU usage is averaging {snap.cpu.avg_pct:.0f}% across {snap.cpu.cores} cores. "
                "Programs are waiting in line for processor time, causing visible stutter."
            ),
            concept="Process scheduling and priority",
            analogy="CPU cores are checkout lanes at a busy grocery store; when one shopper brings overflowing carts, everyone behind them waits.",
            lesson=(
                "The operating system scheduler divides CPU time into tiny slices and prioritizes which runnable thread goes next. "
                "Lowering the priority of a noisy background process tells the scheduler to serve your active window first. "
                "Background work still finishes safely without losing data."
            ),
        )

    if bottleneck == "startup-bloat":
        return Explanation(
            title="Too many apps launch automatically at startup",
            text=(
                f"Found {non_prot_startup} non-essential startup items alongside {snap.ram.used_pct:.0f}% RAM use. "
                "Background updaters and launchers claim memory before you open your first app."
            ),
            concept="Startup and boot load",
            analogy="Startup apps are like switching on every kitchen appliance every morning before you decide whether to cook.",
            lesson=(
                "Entries in startup folders and Run registry keys launch automatically at login and compete for disk and RAM. "
                "Disabling an unnecessary startup item never uninstalls the app—you can still open it manually whenever needed. "
                "Trimming startup bloat speeds up sign-in and preserves precious baseline memory."
            ),
        )

    if bottleneck == "io-bound":
        return Explanation(
            title="Heavy disk paging is slowing responsiveness",
            text=(
                f"Paging activity is {paging_val:.0f}/s even though CPU usage is only {snap.cpu.avg_pct:.0f}%. "
                "Apps are stalled waiting on storage reads and writes."
            ),
            concept="Disk I/O and thrashing",
            analogy="Even the fastest chef cannot cook quickly if the pantry door only lets one ingredient through at a time.",
            lesson=(
                "When the OS spends more time swapping pages to and from storage than executing instructions, the condition is called thrashing. "
                "CPU usage can look deceptively low because threads are blocked waiting for the disk to respond. "
                "Reducing background memory and disk activity breaks the thrashing loop."
            ),
        )

    return Explanation(
        title="Your system looks healthy and balanced",
        text=(
            f"RAM is at {snap.ram.used_pct:.0f}% ({snap.ram.avail_mb} MB free) and CPU averages {snap.cpu.avg_pct:.0f}%. "
            "No single bottleneck is starving your active apps."
        ),
        concept="Healthy system",
        analogy="Your desk has plenty of clear space, the checkout lanes are moving, and nothing unnecessary is running behind the scenes.",
        lesson=(
            "A healthy system keeps active working sets in physical RAM with minimal paging and low CPU contention. "
            "Keeping your startup list lean helps preserve this headroom over time. "
            "Run a fresh scan whenever the laptop starts feeling sluggish."
        ),
    )
