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
        "related_tabs": ["scan", "advisor", "fix"],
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
        "related_tabs": ["scan", "twin", "whatif"],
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
        "safe_actions": ["Free physical RAM by suspending idle background consumers."],
        "examples": ["PDH measures 352 pages/s input+output during 92% memory exhaustion."],
        "related_tabs": ["scan", "rca", "report"],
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
        "related_tabs": ["scan", "predict", "detective"],
    },
    {
        "id": "startup_applications",
        "title": "Startup Applications",
        "category": "processes",
        "what_it_means": "Programs registered to launch automatically when you sign into the computer.",
        "beginner_summary": "Apps that turn themselves on every time you boot up, consuming RAM before you open anything.",
        "technical_summary": "Stored in Windows HKCU/HKLM Run registry keys, Startup folders, or Linux ~/.config/autostart/*.desktop files.",
        "why_it_matters": "Too many non-essential updaters eat boot time and permanently shrink baseline free RAM.",
        "what_causes_it": "Chat tools, media players, game launchers, and software updaters enabling auto-start by default.",
        "how_revive_measures_it": "Enumerates startup sources read-only and marks security/driver/audio entries strictly protected.",
        "safe_actions": ["Disable optional launchers reversibly (you can re-enable them any time in Action History)."],
        "examples": ["Disabling 2 optional launchers leaves ~4s faster login estimate."],
        "related_tabs": ["scan", "advisor", "fix"],
    },
    {
        "id": "process_trees",
        "title": "Process Trees",
        "category": "processes",
        "what_it_means": "Parent-child process hierarchy where one app launches multiple helper workers (`ppid -> pid`).",
        "beginner_summary": "Modern apps like browsers open lots of helper mini-processes that add up to a single big footprint.",
        "technical_summary": "Tracked via parent PID (`ppid`) and normalized executable group keys in the Root Cause engine.",
        "why_it_matters": "Inspecting one process row misses that 8 chrome helper processes share one cause.",
        "what_causes_it": "Multi-process sandboxing for browser tabs, Electron frames, and background services.",
        "how_revive_measures_it": "Root Cause Engine groups workers by family (`group_key`) and links `ppid` structural edges.",
        "safe_actions": ["Target idle app groups rather than single critical runtime workers."],
        "examples": ["chrome.exe + 6 renderer processes aggregated under one group card."],
        "related_tabs": ["rca", "insights"],
    },
    {
        "id": "resource_contention",
        "title": "Resource Contention",
        "category": "processes",
        "what_it_means": "Multiple competing processes demanding the same finite hardware resource (CPU slices, RAM, or disk).",
        "beginner_summary": "A traffic jam inside your PC where apps elbow each other for CPU turns or memory space.",
        "technical_summary": "Manifests as queue delays: CPU run-queue saturation or working-set trimming under global memory pressure.",
        "why_it_matters": "One background hog degrades interactive latency for every other app.",
        "what_causes_it": "Unbounded background tasks running concurrently with interactive foreground work.",
        "how_revive_measures_it": "Ranks per-process impact from RSS share, CPU load, and idle status.",
        "safe_actions": ["Lower priority on CPU-heavy background tasks or pause verified idle memory hogs."],
        "examples": ["57% CPU plus 92% RAM contention drops responsiveness below score 40."],
        "related_tabs": ["rca", "advisor", "fix"],
    },
    {
        "id": "performance_baselines",
        "title": "Performance Baselines",
        "category": "statistics",
        "what_it_means": "A statistical profile of what normal telemetry looks like on your specific hardware.",
        "beginner_summary": "Learns what a 'normal Tuesday' looks like for your own laptop instead of judging every PC equally.",
        "technical_summary": "Calculated in Digital Twin once >=5 samples accumulate in SQLite using median (P50) and 95th percentile (P95) quantiles.",
        "why_it_matters": "An 80% RAM reading on a 4 GB laptop means something very different from a sudden jump from 45% to 88%.",
        "what_causes_it": "Repeated lightweight background samples and scans over sessions.",
        "how_revive_measures_it": "Persists historical samples per device ID in `revive.db` (or in-memory during simulation).",
        "safe_actions": ["Click 'Sample now' a few times until baseline status reads Calibrated (5+ samples)."],
        "examples": ["RAM P50 52% vs live 92% flags clear personal drift."],
        "related_tabs": ["twin", "predict"],
    },
    {
        "id": "p50",
        "title": "P50 (Median)",
        "category": "statistics",
        "what_it_means": "The middle (50th percentile) measurement: half of your recorded samples sit below it and half above.",
        "beginner_summary": "Your computer's typical everyday level, unaffected by rare weird spikes.",
        "technical_summary": "Linear-interpolated 0.50 quantile across historical samples stored in the Digital Twin.",
        "why_it_matters": "Much more robust than a simple average when occasional heavy compiles or scans skew totals.",
        "what_causes_it": "Your typical steady-state workload footprint.",
        "how_revive_measures_it": "Computed deterministically by `core/twin.percentile(..., 0.50)`.",
        "safe_actions": ["Compare live RAM/CPU against P50 to spot creeping baseline bloat."],
        "examples": ["RAM P50 = 52% means 52% is your usual middle load."],
        "related_tabs": ["twin", "assistant"],
    },
    {
        "id": "p95",
        "title": "P95 (95th Percentile)",
        "category": "statistics",
        "what_it_means": "The value below which 95% of your historical telemetry samples stay.",
        "beginner_summary": "Your laptop's normal high-water mark — crossing past P95 means things are unusually stressed.",
        "technical_summary": "Linear-interpolated 0.95 quantile; drift above `P95 + 2%` triggers abnormal slowdown classification.",
        "why_it_matters": "Separates normal busy moments from genuine performance anomalies.",
        "what_causes_it": "Heavy peak sessions in your real usage history.",
        "how_revive_measures_it": "Computed deterministically by `core/twin.percentile(..., 0.95)`.",
        "safe_actions": ["Investigate Root Cause or Incident Detective whenever sustained readings stay above P95."],
        "examples": ["Crossing RAM P95 triggers a personal drift warning."],
        "related_tabs": ["twin", "detective", "assistant"],
    },
    {
        "id": "performance_drift",
        "title": "Performance Drift",
        "category": "statistics",
        "what_it_means": "Measurable departure of live telemetry away from your calibrated P50/P95 personal baseline.",
        "beginner_summary": "Tells you when your computer is running hotter or heavier than it usually does for you.",
        "technical_summary": "Classified deterministically as `normal`, `elevated` (> P50*1.15 + 3), `abnormal` (> max(P95+2, floor)), or `unavailable`.",
        "why_it_matters": "Catches silent memory growth and background creep before an outright freeze.",
        "what_causes_it": "Cumulative browser bloat, unclosed idle apps, or new startup entries.",
        "how_revive_measures_it": "`compute_drift()` evaluates every live sample against stored `Baseline`.",
        "safe_actions": ["Open Advisor & What-If to evaluate non-disruptive relief."],
        "examples": ["RAM +76.9% above personal P50 marks drift as abnormal."],
        "related_tabs": ["twin", "predict", "insights"],
    },
    {
        "id": "resource_pressure",
        "title": "Resource Pressure & Forecasting",
        "category": "statistics",
        "what_it_means": "Upward directional momentum carrying CPU, RAM, or paging closer to hardware saturation.",
        "beginner_summary": "Not just where metrics sit now, but how fast they are climbing toward the red zone.",
        "technical_summary": "Predictive Doctor fits ordinary least-squares trend slopes (unit/min) and 1.5 sigma bands across recent Twin points.",
        "why_it_matters": "Spotting a steady +1.5%/min leak gives you time to act cleanly before swapping stalls.",
        "what_causes_it": "Leaking tabs, unbounded caches, or ramping batch workloads.",
        "how_revive_measures_it": "`core/predict.py` requires >=4 samples for 5m/15m estimates and >=6 for 30m.",
        "safe_actions": ["Inspect Predictive Doctor confidence and horizon ranges before acting."],
        "examples": ["RAM rising from 52% toward 92% projects imminent threshold pressure."],
        "related_tabs": ["predict", "twin"],
    },
    {
        "id": "incident_reconstruction",
        "title": "Incident Reconstruction",
        "category": "healing",
        "what_it_means": "Stitching together telemetry snapshots, causes, and actions before, during, and after a slowdown.",
        "beginner_summary": "A flight-recorder timeline showing what happened right before your PC lagged and whether fixes helped.",
        "technical_summary": "Incident Detective correlates `incidents`, `samples`, `diagnoses`, and `actions` chronologically while tagging missing telemetry.",
        "why_it_matters": "Prevents guessing after a transient spike has already passed.",
        "what_causes_it": "Sudden RAM exhaustion, paging bursts, or score drops >=12 pts.",
        "how_revive_measures_it": "`core/detective.py` separates measured facts from correlations explicitly.",
        "safe_actions": ["Review missing-data notes before attributing root cause to a single process."],
        "examples": ["Before RAM 54% -> During RAM 92% -> After RAM 66% after Undo/Suspend."],
        "related_tabs": ["detective", "passport"],
    },
    {
        "id": "prediction_confidence",
        "title": "Prediction & Evidence Confidence",
        "category": "statistics",
        "what_it_means": "Transparent score indicating how well sample count and linear fit support an estimate.",
        "beginner_summary": "How sure the math actually is — low confidence means Revive admits there isn't enough history yet.",
        "technical_summary": "Weighted function of R^2 fit and sample completeness clamped cleanly inside [0.20, 0.92]; zeroed if <4 samples.",
        "why_it_matters": "Prevents fake certainty on tiny noisy windows.",
        "what_causes_it": "Short history spans, erratic bursts, or missing disk/paging sensors drop confidence.",
        "how_revive_measures_it": "Surfaced visibly in Predictive Doctor and Explainable Insights.",
        "safe_actions": ["Collect more samples if confidence is low before relying on time-to-threshold estimates."],
        "examples": ["Under 4 samples returns `insufficient_data` instead of guessing."],
        "related_tabs": ["predict", "insights"],
    },
    {
        "id": "safe_optimization",
        "title": "Safe Reversible Optimization",
        "category": "healing",
        "what_it_means": "Applying only whitelisted, previewed, reversible changes while blocking protected OS tasks.",
        "beginner_summary": "Never deletes files or kills Windows services; pauses or deprioritizes safe apps with one-click Undo.",
        "technical_summary": "Enforces PID `create_time` + `proc_name` verification, 2s <1% CPU idle gate before suspend, shutdown resume_all, and opt-in Self-Heal kill switch.",
        "why_it_matters": "Guarantees safety and zero data loss even if a user changes their mind.",
        "what_causes_it": "Strict architectural guardrails in `core/whitelist.py` and `core/actions.py`.",
        "how_revive_measures_it": "Logs atomic `before` snapshots before writing any OS state change.",
        "safe_actions": ["Always inspect the confirmation modal before clicking Apply fix."],
        "examples": ["Self-healing ships Disabled by Default and excludes startup deletion from automation."],
        "related_tabs": ["advisor", "fix"],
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
