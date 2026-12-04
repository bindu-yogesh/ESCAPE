"""Feature 14: Contextual Learning — 18 interactive performance concepts bound to live telemetry."""

from __future__ import annotations

from schemas import Analysis, LearningCatalog, LearningTopic, Snapshot, TwinProfile

TOPICS_SEED: list[dict[str, object]] = [
    {
        "id": "cpu_utilisation",
        "title": "CPU Utilisation",
        "category": "metrics",
        "what_it_means": "Percentage of processor execution time spent actively running threads rather than idling.",
        "beginner_summary": "Shows how busy the computer's brain is right now; near 100% makes mouse clicks and typing feel choppy.",
        "technical_summary": "Sampled across logical cores via OS scheduler accounting; contention rises steeply once average load crosses 70–90%.",
        "why_it_matters": "High sustained CPU contention starves foreground window threads waiting in run queues.",
        "what_causes_it": "Video/audio encoders, runaway browser tabs, indexing jobs, or unthrottled background updaters.",
        "how_revive_measures_it": "Reads interval CPU deltas with psutil.cpu_percent() and per-process CPU shares.",
        "safe_actions": ["Lower process scheduling priority of noisy background apps.", "Keep active foreground calls/editors untouched."],
        "examples": ["encoder.exe at 62% CPU delays browser scrolling."],
        "related_tabs": ["home", "care", "apps"],
    },
    {
        "id": "ram_utilisation",
        "title": "RAM Utilisation",
        "category": "memory",
        "what_it_means": "Proportion of physical memory modules currently committed to active apps, caches, and OS structures.",
        "beginner_summary": "Your fast workspace desk; when it fills past ~85%, the system starts spilling work onto the slower hard drive.",
        "technical_summary": "Computed from total vs available virtual memory frames; high pressure (>80–92%) reduces page cache headroom and triggers paging.",
        "why_it_matters": "On 4 GB–8 GB machines, hitting 90%+ RAM causes sharp stalls even with low CPU.",
        "what_causes_it": "Multiple browser renderer processes, Electron chat clients left open idle, or memory leaks.",
        "how_revive_measures_it": "Reads total, used percentage, and available MB alongside Windows commit ratio via GetPerformanceInfo.",
        "safe_actions": ["Pause idle non-foreground memory hogs.", "Close unused tabs or trim startup launch clutter."],
        "examples": ["92% RAM (328 MB free / 4096 MB) classifies memory-bound saturation."],
        "related_tabs": ["home", "pulse", "care"],
    },
    {
        "id": "virtual_memory",
        "title": "Virtual Memory",
        "category": "memory",
        "what_it_means": "OS abstraction pairing physical RAM with a storage pagefile/swap space to isolate processes safely.",
        "beginner_summary": "Lets apps share memory safely by giving each program its own private desk map backed by storage overflow.",
        "technical_summary": "MMU page tables translate virtual addresses into physical frames or pagefile slots; Windows commit charge reflects backed virtual allocations.",
        "why_it_matters": "Running out of commit space causes allocation failures, yet moving hot pages to disk kills responsiveness.",
        "what_causes_it": "Operating systems pre-reserve address space for security and multi-app isolation.",
        "how_revive_measures_it": "Inspects Windows GetPerformanceInfo CommitTotal/CommitLimit and read-only pagefile health rules.",
        "safe_actions": ["Leave virtual memory set to System Managed with 5–10 GB free disk space (Revive never edits pagefiles)."],
        "examples": ["Windows reports 72% commit charge during multi-app multitasking."],
        "related_tabs": ["scan", "insights"],
    },
    {
        "id": "paging",
        "title": "Paging & Pagefile Activity",
        "category": "memory",
        "what_it_means": "Actual transfers of memory pages between physical RAM and disk storage (page-ins / page-outs).",
        "beginner_summary": "Walking back and forth between your fast desk and a slow filing cabinet because RAM ran out.",
        "technical_summary": "Hard page faults require storage I/O (Pages Input/Output per sec in Windows PDH or pswpin/pswpout in /proc/vmstat), unlike soft in-memory faults.",
        "why_it_matters": "Even fast NVMe storage is orders of magnitude slower than DRAM access.",
        "what_causes_it": "Total active working sets exceeding available physical RAM frames.",
        "how_revive_measures_it": "Uses native Windows PDH Memory counters or Linux /proc/vmstat, separating real disk paging from soft faults.",
        "safe_actions": ["Free physical RAM by pausing inactive background consumers."],
        "examples": ["High disk-backed page swap rate accompanies low available memory."],
        "related_tabs": ["home", "insights", "history"],
    },
    {
        "id": "disk_activity",
        "title": "Disk Activity",
        "category": "metrics",
        "what_it_means": "Read and write throughput (MB/s) plus queue wait incurred by storage devices.",
        "beginner_summary": "How hard your drive is working reading or writing files and memory overflow.",
        "technical_summary": "Captured via system and per-process disk I/O counters; sustained throughput saturation compounds paging latency.",
        "why_it_matters": "Storage contention blocks every app loading assets or swapping pages simultaneously.",
        "what_causes_it": "Cloud sync clients, system scanners, installers, or heavy pagefile swapping.",
        "how_revive_measures_it": "Records system read/write MB/s and flags missing I/O counters transparently.",
        "safe_actions": ["Check for concurrent downloads/syncs before restarting hardware."],
        "examples": ["io-bound bottlenecks show elevated disk throughput + paging despite moderate CPU."],
        "related_tabs": ["home", "pulse", "insights"],
    },
    {
        "id": "startup_applications",
        "title": "Startup Applications",
        "category": "processes",
        "what_it_means": "Programs registered to launch automatically when you sign into the computer.",
        "beginner_summary": "Apps that turn themselves on every time you boot up, consuming memory before you open anything.",
        "technical_summary": "Stored in Windows HKCU/HKLM Run registry keys, Startup folders, or Linux ~/.config/autostart/*.desktop files.",
        "why_it_matters": "Too many non-essential updaters eat boot time and permanently shrink baseline free RAM.",
        "what_causes_it": "Chat tools, media players, game launchers, and software updaters enabling auto-start by default.",
        "how_revive_measures_it": "Enumerates startup sources read-only and marks security/driver/audio entries strictly protected.",
        "safe_actions": ["Disable optional launchers reversibly (you can restore them anytime in PC Care)."],
        "examples": ["Keeping only essential startup apps helps sign-in feel faster."],
        "related_tabs": ["home", "care", "apps"],
    },
    {
        "id": "process_trees",
        "title": "Process Grouping",
        "category": "processes",
        "what_it_means": "Grouping helper processes launched by the same application.",
        "beginner_summary": "Modern apps like browsers open lots of helper mini-processes that add up to a single footprint.",
        "technical_summary": "Tracked via parent PID and normalized executable group keys without double-counting memory.",
        "why_it_matters": "Inspecting one process row misses that 8 helper processes belong to one application.",
        "what_causes_it": "Multi-process sandboxing for browser tabs, chat clients, and background services.",
        "how_revive_measures_it": "Groups related helper processes under the application name while allowing detail inspection.",
        "safe_actions": ["Review individual helper processes under View Details before taking action."],
        "examples": ["Browser helper processes grouped under Chrome."],
        "related_tabs": ["apps", "care"],
    },
    {
        "id": "resource_contention",
        "title": "Background Competition",
        "category": "processes",
        "what_it_means": "Multiple competing processes demanding the same finite hardware resource (CPU slices, RAM, or disk).",
        "beginner_summary": "A traffic jam inside your PC where apps elbow each other for processor turns or memory space.",
        "technical_summary": "Manifests as queue delays: CPU run-queue saturation or working-set trimming under global memory pressure.",
        "why_it_matters": "One busy background app slows down the window you are actively using.",
        "what_causes_it": "Heavy background tasks running at the same time as your foreground work.",
        "how_revive_measures_it": "Evaluates active load, idle background processes, and foreground protection.",
        "safe_actions": ["Give other apps more attention by lowering background priority or pausing eligible inactive apps."],
        "examples": ["Multiple background workers competing during heavy multitasking."],
        "related_tabs": ["pulse", "care", "apps"],
    },
    {
        "id": "performance_baselines",
        "title": "Usual Performance Patterns",
        "category": "statistics",
        "what_it_means": "A historical profile of what normal performance looks like on your specific computer.",
        "beginner_summary": "Learns what a 'normal Tuesday' looks like for your own laptop instead of judging every PC equally.",
        "technical_summary": "Calculated once >=5 samples accumulate in SQLite at a fixed 5-second observation interval.",
        "why_it_matters": "What looks busy on a compact laptop may be completely normal on a workstation.",
        "what_causes_it": "Regular 5-second background checks and scans across sessions.",
        "how_revive_measures_it": "Persists historical observations locally in SQLite without external cloud sync.",
        "safe_actions": ["Let Smart Pulse observe in the background until learning completes."],
        "examples": ["Spots sustained higher memory demand compared with your usual history."],
        "related_tabs": ["pulse", "insights"],
    },
    {
        "id": "p50",
        "title": "Typical Everyday Level",
        "category": "statistics",
        "what_it_means": "The middle (50th percentile) measurement across your recorded history.",
        "beginner_summary": "Your computer's typical everyday level, unaffected by rare brief spikes.",
        "technical_summary": "Linear-interpolated 0.50 quantile across historical observations stored locally.",
        "why_it_matters": "Much steadier than a raw average when occasional heavy installs skew numbers.",
        "what_causes_it": "Your typical everyday computer workload.",
        "how_revive_measures_it": "Computed deterministically from recent 5-second observations.",
        "safe_actions": ["Compare current behaviour against your usual pattern in Performance Insights."],
        "examples": ["Shows whether your PC is working harder than usual."],
        "related_tabs": ["insights", "pulse"],
    },
    {
        "id": "p95",
        "title": "Usual High-Water Mark",
        "category": "statistics",
        "what_it_means": "The level below which 95% of your historical telemetry samples stay.",
        "beginner_summary": "Your computer's usual upper limit — staying above it for multiple checks means genuine unusual strain.",
        "technical_summary": "Linear-interpolated 0.95 quantile; sustained readings above it signal unusual behaviour.",
        "why_it_matters": "Separates normal brief moments from sustained unusual behaviour.",
        "what_causes_it": "Busy sessions in your real usage history.",
        "how_revive_measures_it": "Computed deterministically from stored historical samples.",
        "safe_actions": ["Open PC Care whenever Smart Pulse warns about sustained strain."],
        "examples": ["Sustained memory pressure above your usual upper range triggers Smart Pulse."],
        "related_tabs": ["pulse", "insights"],
    },
    {
        "id": "performance_drift",
        "title": "Change from Usual Behaviour",
        "category": "statistics",
        "what_it_means": "Measurable departure of live telemetry away from your computer's usual performance pattern.",
        "beginner_summary": "Tells you when your computer is working harder or holding less free memory than it usually does.",
        "technical_summary": "Classified deterministically as normal, elevated, sustained unusual, or unavailable.",
        "why_it_matters": "Catches silent memory growth and background creep before an outright freeze.",
        "what_causes_it": "Cumulative browser bloat, unclosed idle apps, or new startup entries.",
        "how_revive_measures_it": "Evaluated continuously across sustained 5-second checks.",
        "safe_actions": ["Review Suggested Fixes in PC Care for safe non-disruptive relief."],
        "examples": ["Memory pressure staying above your usual pattern across consecutive checks."],
        "related_tabs": ["pulse", "insights", "care"],
    },
    {
        "id": "resource_pressure",
        "title": "Upcoming Slowdown Warnings",
        "category": "statistics",
        "what_it_means": "Upward directional momentum carrying memory or processor load closer to saturation.",
        "beginner_summary": "Not just how things look right now, but whether memory is steadily tightening over recent checks.",
        "technical_summary": "Smart Pulse evaluates sustained directional slopes across consecutive 5-second observations.",
        "why_it_matters": "Spotting steady memory tightening early gives you time to close or pause apps calmly.",
        "what_causes_it": "Multiple busy apps or background tasks accumulating over time.",
        "how_revive_measures_it": "Requires multiple consecutive samples before issuing a predictive warning.",
        "safe_actions": ["Review Suggested Fixes or Applications whenever Smart Pulse flags a warning."],
        "examples": ["Available memory decreasing across recent checks triggers a gentle warning."],
        "related_tabs": ["pulse", "care"],
    },
    {
        "id": "incident_reconstruction",
        "title": "Slowdown Timeline & History",
        "category": "healing",
        "what_it_means": "Comparing system behaviour before and after approved fixes.",
        "beginner_summary": "Shows what happened, what change you approved, and whether your computer actually improved afterward.",
        "technical_summary": "Pairs stored recovery records with before/after verification measurements.",
        "why_it_matters": "Proves whether an action truly helped instead of assuming success.",
        "what_causes_it": "Sustained memory pressure or repeated background load.",
        "how_revive_measures_it": "Re-measures the live system after changes settle.",
        "safe_actions": ["Inspect Recovery History to confirm measurable improvements or restore settings."],
        "examples": ["Computer gained available memory and returned to normal after pausing an idle app."],
        "related_tabs": ["history", "care"],
    },
    {
        "id": "prediction_confidence",
        "title": "Historical Reliability",
        "category": "statistics",
        "what_it_means": "Honest indication of whether enough consistent observations exist to summarize a trend.",
        "beginner_summary": "Revive admits when it doesn't have enough history yet instead of guessing.",
        "technical_summary": "Suppresses predictions until >=4 valid observations exist and marks noisy fits as uncertain.",
        "why_it_matters": "Prevents false alarms from brief noisy moments.",
        "what_causes_it": "Too few historical checks or missing Windows counters.",
        "how_revive_measures_it": "Surfaced calmly in Smart Pulse and Performance Insights.",
        "safe_actions": ["Let Smart Pulse run for 20-30 seconds so enough 5-second checks build up."],
        "examples": ["Insufficient history keeps status at 'Learning your computer' rather than guessing."],
        "related_tabs": ["pulse", "insights"],
    },
    {
        "id": "safe_optimization",
        "title": "Safe Reversible Fixes",
        "category": "healing",
        "what_it_means": "Applying only whitelisted, previewed, reversible changes while blocking protected OS tasks.",
        "beginner_summary": "Never deletes files or touches critical Windows components; pauses or deprioritizes safe apps cleanly.",
        "technical_summary": "Enforces PID identity verification, active-call guards, graceful shutdown resume, and Automatic Care kill switch.",
        "why_it_matters": "Guarantees safety and protects open user work.",
        "what_causes_it": "Strict architectural guardrails in PC Care.",
        "how_revive_measures_it": "Verifies current Windows state before offering restoration.",
        "safe_actions": ["Review every fix summary calmly before clicking Confirm and Apply."],
        "examples": ["Automatic Care stays OFF by default and never closes applications."],
        "related_tabs": ["care", "settings"],
    },
    {
        "id": "verification",
        "title": "Fix Verification",
        "category": "healing",
        "what_it_means": "Independent post-action telemetry re-scan comparing numeric before/after metrics.",
        "beginner_summary": "Double-checking the speedometer after a fix to prove with numbers whether your PC truly improved.",
        "technical_summary": "Verification Guardian captures fresh snapshots after settle intervals and tags directly measured deltas vs estimates.",
        "why_it_matters": "Proves efficacy honestly and spots no-op fixes immediately.",
        "what_causes_it": "Re-running collection & scoring against the stored baseline.",
        "how_revive_measures_it": "Produces explicit `before_metrics` / `after_metrics` and classifies Improved/Unchanged/Worsened/Inconclusive.",
        "safe_actions": ["Run Verification after applying fixes to update your Health Passport."],
        "examples": ["Score 38 -> 63 (+25 pts) verified after suspending idle hog."],
        "related_tabs": ["report", "passport"],
    },
    {
        "id": "regression",
        "title": "Performance Regression & Rollback",
        "category": "healing",
        "what_it_means": "A fix failing to help or measurably worsening score/latency after verification.",
        "beginner_summary": "If a tweak didn't help — or made things slower — Revive warns you and lets you roll it right back.",
        "technical_summary": "Flagged when score drops >=4 pts post-action or outcome classifies Worsened; auto-rollback only runs if explicitly enabled in policy.",
        "why_it_matters": "Protects stability automatically without blind one-way changes.",
        "what_causes_it": "Suspending/throttling workloads that triggered unexpected fallback contention.",
        "how_revive_measures_it": "Regression Guardian checks delta score/RAM/CPU and exposes `/verify/rollback`.",
        "safe_actions": ["Click 'Roll back fixes' if Verification raises a regression warning."],
        "examples": ["Verification displays red regression banner and rollback button when Worsened."],
        "related_tabs": ["report", "fix"],
    },
]


def _live_binding(topic_id: str, snap: Snapshot | None, analysis: Analysis | None, twin: TwinProfile | None) -> tuple[str | None, bool]:
    if snap is None or analysis is None:
        if twin and twin.baseline.sample_count > 0 and topic_id in ("performance_baselines", "p50", "p95", "performance_drift"):
            b = twin.baseline
            return f"Twin baseline has {b.sample_count} samples (RAM P50 {b.ram_used_p50}%, P95 {b.ram_used_p95}%).", False
        return None, False

    bn = analysis.bottleneck
    if topic_id == "ram_utilisation":
        return f"Current RAM: {snap.ram.used_pct:.1f}% ({snap.ram.avail_mb} MB free / {snap.ram.total_mb} MB).", bn == "memory-bound"
    if topic_id == "cpu_utilisation":
        return f"Current CPU: {snap.cpu.avg_pct:.1f}% across {snap.cpu.cores} cores.", bn == "cpu-bound"
    if topic_id == "paging":
        rate = snap.swap.sin_per_s + snap.swap.sout_per_s
        return f"Current paging: {rate:.1f}/s ({snap.paging_source or 'measured'}).", bn in ("memory-bound", "io-bound")
    if topic_id == "startup_applications":
        non_prot = sum(1 for s in snap.startup if not s.protected)
        return f"Current startup items: {len(snap.startup)} total ({non_prot} optional).", bn == "startup-bloat"
    if topic_id == "disk_activity" and snap.disk_read_mb_s is not None:
        return f"Measured disk throughput: R {snap.disk_read_mb_s:.1f} MB/s · W {snap.disk_write_mb_s or 0.0:.1f} MB/s.", bn == "io-bound"
    if topic_id == "p50" and twin and twin.baseline.sample_count > 0:
        return f"Your current medians (P50): RAM {twin.baseline.ram_used_p50}%, CPU {twin.baseline.cpu_p50}%.", False
    if topic_id == "p95" and twin and twin.baseline.sample_count > 0:
        return f"Your current P95 ceilings: RAM {twin.baseline.ram_used_p95}%, CPU {twin.baseline.cpu_p95}%.", False
    if topic_id == "performance_drift" and twin and twin.drift:
        abn = [d.metric for d in twin.drift if d.status in ("abnormal", "elevated")]
        return (f"Active drift flagged on: {', '.join(abn)}." if abn else "Live telemetry matches normal baseline."), bool(abn)
    if topic_id == "safe_optimization":
        return f"Current diagnosis score: {analysis.score}/100 ({analysis.bottleneck}).", analysis.score < 80
    return None, False


def build_learning_catalog(
    *,
    q: str = "",
    category: str = "all",
    snap: Snapshot | None = None,
    analysis: Analysis | None = None,
    twin: TwinProfile | None = None,
) -> LearningCatalog:
    """Return searchable 18-topic learning curriculum linked to live telemetry context."""
    query = q.strip().lower()
    all_topics: list[LearningTopic] = []
    for raw in TOPICS_SEED:
        tid = str(raw["id"])
        live_ctx, relevant = _live_binding(tid, snap, analysis, twin)
        all_topics.append(
            LearningTopic(
                **raw,  # type: ignore[arg-type]
                live_context=live_ctx,
                relevant_now=relevant,
            )
        )

    filtered = list(all_topics)
    if category and category != "all":
        filtered = [t for t in filtered if t.category == category]
    if query:
        filtered = [
            t
            for t in filtered
            if (
                query in t.id.lower()
                or query in t.title.lower()
                or query in t.what_it_means.lower()
                or query in t.beginner_summary.lower()
                or query in t.technical_summary.lower()
            )
        ]

    # Put live-relevant topics first while preserving curriculum order within each group
    filtered.sort(key=lambda t: (0 if t.relevant_now else 1))
    return LearningCatalog(
        total_topics=len(all_topics),
        matched_count=len(filtered),
        query=q,
        topics=filtered,
    )


def get_learning_topic(
    topic_id: str,
    *,
    snap: Snapshot | None = None,
    analysis: Analysis | None = None,
    twin: TwinProfile | None = None,
) -> LearningTopic | None:
    """Look up a single Contextual Learning topic by ID, or None if unknown."""
    for raw in TOPICS_SEED:
        if raw["id"] == topic_id:
            live_ctx, relevant = _live_binding(topic_id, snap, analysis, twin)
            return LearningTopic(**raw, live_context=live_ctx, relevant_now=relevant)  # type: ignore[arg-type]
    return None
