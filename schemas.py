"""Pydantic data contract models for Revive (v1 + P0 extensions)."""

from __future__ import annotations

from typing import Any, Literal, Union
from pydantic import BaseModel, Field


class RamInfo(BaseModel):
    """RAM usage metrics in megabytes and percentage."""

    total_mb: int
    used_pct: float
    avail_mb: int


class SwapInfo(BaseModel):
    """Swap or pagefile usage and I/O rate metrics."""

    used_pct: float
    sin_per_s: float
    sout_per_s: float


class CpuInfo(BaseModel):
    """CPU utilization summary."""

    avg_pct: float
    cores: int


class ProcessInfo(BaseModel):
    """Measured resource usage and safety metadata for a process."""

    pid: int
    name: str
    rss_mb: float
    cpu_pct: float
    idle: bool
    protected: bool
    impact: float = 0.0
    ppid: int | None = None
    create_time: float | None = None
    group_key: str | None = None
    disk_io_mb_s: float | None = None


class StartupItem(BaseModel):
    """Discovered OS startup entry."""

    id: str
    name: str
    source: str
    protected: bool


class SystemContext(BaseModel):
    """Live device power, foreground, and workload context."""

    on_battery: bool | None = None
    battery_pct: float | None = None
    in_meeting: bool = False
    active_mode: Literal["auto", "study", "meeting", "battery_saver"] = "auto"
    foreground_app: str | None = None
    meeting_apps: list[str] = Field(default_factory=list)


class Snapshot(BaseModel):
    """Point-in-time system health measurement."""

    ts: int
    ram: RamInfo
    swap: SwapInfo
    faults_per_s: float
    cpu: CpuInfo
    processes: list[ProcessInfo] = Field(default_factory=list)
    startup: list[StartupItem] = Field(default_factory=list)
    hard_faults_per_s: float | None = None
    commit_pct: float | None = None
    paging_source: str | None = None
    disk_read_mb_s: float | None = None
    disk_write_mb_s: float | None = None
    context: SystemContext | None = None


class Subscores(BaseModel):
    """Points lost per subsystem component."""

    memory: int
    paging: int
    cpu: int
    startup: int


class Explanation(BaseModel):
    """Plain-language bottleneck explanation and OS lesson."""

    title: str
    text: str
    concept: str
    analogy: str
    lesson: str


class Cause(BaseModel):
    """Ranked actionable contributor to system slowdown."""

    kind: Literal["process", "startup"]
    id: str
    label: str
    impact: float
    suggested_action: Literal["disable_startup", "lower_priority", "suspend", "none"]
    reason: str


class Analysis(BaseModel):
    """Diagnosed system health score, bottleneck, and causes."""

    score: int
    bottleneck: Literal["memory-bound", "cpu-bound", "startup-bloat", "io-bound", "healthy"]
    subscores: Subscores
    explanation: Explanation
    causes: list[Cause] = Field(default_factory=list)


class ActionRequest(BaseModel):
    """User-confirmed remediation request."""

    type: Literal["disable_startup", "lower_priority", "suspend", "close_application"]
    target: str


class ActionPreview(BaseModel):
    """Dry-run validation and impact summary for a proposed action."""

    type: str
    target: str
    can_apply: bool
    summary: str
    reason: str
    risk: Literal["low", "medium", "high"] = "low"
    reversible: bool = True
    context_warning: str | None = None


class ActionRecord(BaseModel):
    """Persistent reversible record of an attempted or applied action."""

    id: str
    ts: int
    type: str
    target: str
    before: dict = Field(default_factory=dict)
    after: Union[dict, str] = Field(default_factory=dict)
    status: Literal["previewed", "applied", "undone", "failed"]
    message: str
    source: Literal["manual", "self_heal", "regression_rollback"] = "manual"
    batch_id: str | None = None


class Deltas(BaseModel):
    """Before-and-after verification deltas."""

    score: int
    avail_mb: int
    swap_io_per_s: float
    cpu_pct: float
    startup_count: int


class MetricSnapshotSummary(BaseModel):
    """Explicit numerical snapshot metrics for before/after verification."""

    score: int
    ram_used_pct: float
    avail_mb: int
    paging_per_s: float
    cpu_pct: float
    startup_count: int
    disk_io_mb_s: float | None = None


class VerifyReport(BaseModel):
    """Before-and-after comparison report."""

    before: Analysis
    after: Analysis
    deltas: Deltas
    actions: list[ActionRecord] = Field(default_factory=list)
    estimated: list[str] = Field(default_factory=list)
    before_metrics: MetricSnapshotSummary | None = None
    after_metrics: MetricSnapshotSummary | None = None
    outcome: Literal["Improved", "Unchanged", "Worsened", "Inconclusive"] = "Improved"
    regressed: bool = False
    rollback_recommended: bool = False
    rolled_back_ids: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    simulated: bool = False


class ScanStatus(BaseModel):
    """Current background scan status."""

    state: Literal["idle", "scanning", "done"]
    progress: float
    started_ts: int | None = None


class HealthResponse(BaseModel):
    """Server health and mode metadata."""

    ok: bool
    simulate: bool
    os: str
    ram_total_mb: int


# --- P0 Feature Contracts ---


class MetricSample(BaseModel):
    """Lightweight time-series sample stored in the Digital Twin."""

    ts: int
    device_id: str
    source: Literal["scan", "twin_sampler", "verify", "experiment"] = "scan"
    ram_used_pct: float
    avail_mb: int
    swap_used_pct: float
    sin_per_s: float
    sout_per_s: float
    hard_faults_per_s: float | None = None
    paging_source: str | None = None
    cpu_pct: float
    disk_read_mb_s: float | None = None
    disk_write_mb_s: float | None = None
    score: int | None = None
    bottleneck: str | None = None
    startup_count: int | None = None


class Baseline(BaseModel):
    """Persistent per-device Digital Twin baseline statistics."""

    device_id: str
    sample_count: int
    ready: bool
    ram_used_p50: float
    ram_used_p95: float
    avail_mb_p50: float
    cpu_p50: float
    cpu_p95: float
    paging_p50: float
    paging_p95: float
    startup_baseline: int
    top_memory_apps: list[str] = Field(default_factory=list)
    updated_ts: int


class DriftItem(BaseModel):
    """Deviation of current telemetry from the personal Digital Twin baseline."""

    metric: str
    baseline_p50: float | None = None
    baseline_p95: float | None = None
    current_val: float | None = None
    delta_pct: float | None = None
    status: Literal["normal", "elevated", "abnormal", "unavailable"] = "normal"
    note: str = ""


class TwinProfile(BaseModel):
    """Digital Twin baseline, drift summary, and recent history."""

    baseline: Baseline
    drift: list[DriftItem] = Field(default_factory=list)
    recent_samples: list[MetricSample] = Field(default_factory=list)
    sampler_interval_s: float = 8.0
    sampler_running: bool = False


class Incident(BaseModel):
    """Detected abnormal system slowdown or drift incident."""

    id: str
    ts_start: int
    ts_end: int | None = None
    device_id: str
    trigger: str
    severity: Literal["info", "warning", "critical"]
    score_before: int | None = None
    score_after: int | None = None
    culprit: str = ""
    summary: str
    evidence: list[str] = Field(default_factory=list)


class EvidenceNode(BaseModel):
    """Node in the root-cause relationship evidence graph."""

    id: str
    kind: Literal["symptom", "process_group", "process", "startup", "context"]
    label: str
    metrics: dict[str, Any] = Field(default_factory=dict)
    protected: bool = False


class EvidenceEdge(BaseModel):
    """Directed relationship edge with confidence and correlation vs causation label."""

    source: str
    target: str
    relation: str
    relation_type: Literal["measured_causation", "structural_link", "correlated"]
    confidence: float
    evidence: str


class CausalGroup(BaseModel):
    """Grouped root-cause contributor (e.g. browser multi-process family + startup item)."""

    group_key: str
    display_name: str
    process_count: int
    total_rss_mb: float
    total_cpu_pct: float
    linked_startup_id: str | None = None
    actionable_pids: list[int] = Field(default_factory=list)
    protected: bool = False
    confidence: float
    chain_summary: str


class Diagnosis(BaseModel):
    """Evidence-backed Root Cause Relationship Engine output."""

    ts: int
    score: int
    bottleneck: str
    summary: str
    nodes: list[EvidenceNode] = Field(default_factory=list)
    edges: list[EvidenceEdge] = Field(default_factory=list)
    causal_groups: list[CausalGroup] = Field(default_factory=list)
    incomplete_telemetry: list[str] = Field(default_factory=list)


class Recommendation(BaseModel):
    """Context-aware ranked performance recommendation."""

    id: str
    kind: Literal["process", "startup", "advisory"]
    target: str
    label: str
    suggested_action: Literal["disable_startup", "lower_priority", "suspend", "none"]
    reason: str
    relevance: str
    expected_benefit: str
    risk: Literal["low", "medium", "high"]
    confidence: float
    reversibility: str
    utility_score: float
    blocked_by_context: bool = False
    context_note: str | None = None


class ContextSuggestionSet(BaseModel):
    """Internal context-checked candidate actions ordered by usefulness and safety."""

    ts: int
    no_action_needed: bool
    headline: str
    context: SystemContext
    recommendations: list[Recommendation] = Field(default_factory=list)


class SelfHealPolicy(BaseModel):
    """Opt-in safe self-healing policy and explicit rollback permission."""

    enabled: bool = False
    auto_rollback_on_regression: bool = False
    allow_suspend_idle: bool = True
    allow_lower_priority: bool = True
    cooldown_minutes: int = 15
    ram_trigger_pct: float = 88.0
    cpu_trigger_pct: float = 85.0


class SelfHealRunResult(BaseModel):
    """Result of an opt-in safe self-healing evaluation cycle."""

    executed: list[ActionRecord] = Field(default_factory=list)
    skipped: list[str] = Field(default_factory=list)
    policy: SelfHealPolicy


class HealthPassport(BaseModel):
    """Persistent, privacy-redacted Computer Health Passport."""

    passport_id: str
    device_id: str
    generated_ts: int
    host_summary: dict[str, Any] = Field(default_factory=dict)
    baseline: Baseline | None = None
    trends: list[MetricSample] = Field(default_factory=list)
    incidents: list[Incident] = Field(default_factory=list)
    diagnoses: list[dict[str, Any]] = Field(default_factory=list)
    actions: list[ActionRecord] = Field(default_factory=list)
    verifications: list[dict[str, Any]] = Field(default_factory=list)
    privacy_redacted: bool = True


class ExperimentRequest(BaseModel):
    """Bounded workload experiment parameters."""

    preset: Literal["memory_pressure", "cpu_contention", "idle_memory", "startup_bloat"]
    duration_s: int = Field(default=60, ge=5, le=180)
    mem_mb: int | None = Field(default=None, ge=0, le=2048)
    cpu_workers: int | None = Field(default=None, ge=0, le=4)
    startup_count: int | None = Field(default=None, ge=1, le=8)


class Experiment(BaseModel):
    """Controlled Experiment Lab execution record and before/during/after metrics."""

    id: str
    preset: str
    state: Literal["idle", "running", "completed", "stopped", "failed"]
    user_initiated: bool = True
    started_ts: int
    ended_ts: int | None = None
    duration_s: int
    limits: dict[str, Any] = Field(default_factory=dict)
    pids: list[int] = Field(default_factory=list)
    startup_entries: list[str] = Field(default_factory=list)
    before: MetricSample | None = None
    during: MetricSample | None = None
    after: MetricSample | None = None
    message: str = ""


# --- Feature 10: Predictive Doctor ---
class ForecastHorizon(BaseModel):
    """Statistical forecast estimate at a fixed horizon (5m / 15m / 30m)."""

    horizon_min: int
    predicted: float
    low: float
    high: float
    estimated: bool = True


class MetricForecast(BaseModel):
    """Short-term resource pressure trend and bounded forecast for one metric."""

    metric: str
    label: str
    unit: str
    current_val: float | None = None
    slope_per_min: float | None = None
    r_squared: float | None = None
    trend: Literal["rising", "falling", "steady", "insufficient_data", "unavailable"] = "insufficient_data"
    confidence: float = 0.0
    sample_count: int = 0
    warning_threshold: float
    critical_threshold: float
    threshold_warning: str | None = None
    time_to_threshold_min: float | None = None
    horizons: list[ForecastHorizon] = Field(default_factory=list)
    note: str = ""


class PredictReport(BaseModel):
    """Deterministic statistical forecasts across key system telemetry."""

    generated_ts: int
    device_id: str
    sample_count: int
    sufficient_data: bool
    pressure_rising: bool = False
    overall_confidence: float = 0.0
    condition_headline: str = "Collecting performance history"
    summary_sentence: str = ""
    why_it_matters: str = ""
    recommended_next_action: str = ""
    methodology: str
    forecasts: list[MetricForecast] = Field(default_factory=list)
    missing_metrics: list[str] = Field(default_factory=list)
    simulated: bool = False


# --- Smart Pulse: Background Companion, Warnings & Tray/Widget ---
class SmartPulseAlert(BaseModel):
    """Active sustained performance warning surfaced to the user in plain language."""

    id: str
    kind: Literal["sustained_slowdown", "memory_pressure", "cpu_pressure", "startup_heavy", "predictive_warning"]
    headline: str
    message: str
    why_it_matters: str
    contributing_apps: list[str] = Field(default_factory=list)
    recommended_step: str
    suggested_fix_summary: str = ""
    possible_interruption: str = ""
    created_ts: int
    snoozed_until_ts: int | None = None
    snoozed: bool = False
    dismissed: bool = False


class SmartPulseStatus(BaseModel):
    """Unified Smart Pulse companion state powering desktop tray, widget, notifications, and web UI."""

    generated_ts: int
    monitoring_active: bool = True
    paused: bool = False
    interval_s: float = 5.0
    learning_state: Literal["learning", "monitoring", "unusual", "healthy"] = "learning"
    learning_label: str = "Learning your computer"
    status_tone: Literal["ok", "warn", "danger", "learning", "paused"] = "learning"
    headline: str
    summary: str
    sample_count: int = 0
    sufficient_history: bool = False
    active_alert: SmartPulseAlert | None = None
    predictive_warning: str | None = None
    predictive_why: str | None = None
    predictive_next_step: str | None = None
    predictive_uncertain: bool = False
    widget_visible: bool = True
    tray_active: bool = False
    simulated: bool = False


# --- PC Care: Simplified Fixes, Running Apps, Changes Made, Safety ---
class AppProcessDetail(BaseModel):
    """Single running process surfaced cleanly for optional user review."""

    pid: int
    name: str
    memory_mb: float
    memory_label: str
    cpu_activity: Literal["Low", "Moderate", "High"]
    idle: bool
    protected: bool
    protected_reason: str = ""
    can_close: bool = False
    can_pause: bool = False
    can_lower_priority: bool = False
    notes: str = ""


class GroupedAppSummary(BaseModel):
    """Application-level grouping without double-counting memory."""

    app_key: str
    display_name: str
    process_count: int
    combined_memory_mb: float
    combined_memory_label: str
    cpu_activity: Literal["Low", "Moderate", "High"]
    grouping_note: str
    protected: bool
    protected_reason: str = ""
    status_summary: str
    processes: list[AppProcessDetail] = Field(default_factory=list)


class PCCareSuggestion(BaseModel):
    """Plain-language fix recommendation card without technical clutter or fabricated score gains."""

    suggestion_id: str
    app_name: str
    title: str
    what_we_noticed: str
    recommended_fix: str
    why_this_may_help: str
    before_you_continue: str
    what_will_happen: str
    interruption_items: list[str] = Field(default_factory=list)
    reversible: bool = True
    reversibility_note: str
    action_type: Literal["suspend", "lower_priority", "disable_startup"]
    target: str
    risk: Literal["low", "medium", "high"] = "low"


class PCCareChangeItem(BaseModel):
    """Verified action history item checked against live Windows/OS state before offering restore."""

    id: str
    ts: int
    app_name: str
    title: str
    description: str
    source_label: str
    status: Literal["applied", "failed", "undone", "no_longer_reversible", "unverified"]
    status_label: str
    status_note: str = ""
    action_type: str
    target: str
    restore_label: str | None = None
    can_restore: bool = False
    restore_unavailable_reason: str | None = None


class PCCareAutomaticStatus(BaseModel):
    """Plain-language summary of Automatic Care rules and permissions."""

    enabled: bool = False
    auto_restore_on_regression: bool = False
    allow_pause_inactive: bool = True
    allow_lower_priority: bool = True
    status_headline: str
    status_description: str
    permissions: list[dict[str, Any]] = Field(default_factory=list)
    safety_promises: list[str] = Field(default_factory=list)


class PCCareOverview(BaseModel):
    """Complete five-section PC Care state for non-technical Windows users."""

    generated_ts: int
    headline: str
    summary: str
    tone: Literal["ok", "warn", "danger"] = "ok"
    automatic_care: PCCareAutomaticStatus
    suggestions: list[PCCareSuggestion] = Field(default_factory=list)
    all_clear_title: str = "No fixes needed right now"
    all_clear_message: str = (
        "Your computer is not currently showing any issues that require a recommended action. "
        "This does not mean every background application should be closed or paused."
    )
    apps: list[GroupedAppSummary] = Field(default_factory=list)
    startup_apps: list[StartupItem] = Field(default_factory=list)
    changes_made: list[PCCareChangeItem] = Field(default_factory=list)
    verification_status: str = ""
    simulated: bool = False


class PerformanceInsightItem(BaseModel):
    """Plain-language historical insight grounded directly in stored observations."""

    title: str
    summary: str
    tone: Literal["ok", "warn", "info"] = "info"
    evidence_basis: str


class SimpleInsightsReport(BaseModel):
    """Plain-language answer to 'How has my computer been performing?' plus Usual Performance state."""

    generated_ts: int
    headline: str
    summary: str
    learning_state: Literal["learning", "monitoring", "unusual", "healthy"]
    learning_label: str
    learning_description: str
    sample_count: int
    usual_comparison: list[dict[str, str]] = Field(default_factory=list)
    insights: list[PerformanceInsightItem] = Field(default_factory=list)
    trend_labels: list[str] = Field(default_factory=list)
    memory_series: list[float] = Field(default_factory=list)
    processor_series: list[float] = Field(default_factory=list)
    simulated: bool = False


# --- Feature 12: Natural Language System Health Assistant ---
class AssistantRequest(BaseModel):
    """Question submitted to the deterministic local System Health Assistant."""

    question: str = Field(..., min_length=1, max_length=500)


class AssistantResponse(BaseModel):
    """Deterministic, rule-matched answer grounded in measured or simulated state."""

    intent: str
    question: str
    answer: str
    evidence_refs: list[str] = Field(default_factory=list)
    follow_ups: list[str] = Field(default_factory=list)
    unavailable_notes: list[str] = Field(default_factory=list)
    data_source: Literal["simulated", "live", "unavailable"] = "unavailable"
    safety_refusal: bool = False
    deterministic_note: str = "Deterministic local intent & template assistant using active system telemetry; zero external calls or command execution."


# --- Feature 13 (Flagship): Performance Recovery Engine ---
class RecoveryFinding(BaseModel):
    """Explainable baseline deviation or recurring performance issue investigation."""

    id: str
    title: str
    classification: Literal["normal", "temporary_spike", "sustained_degradation", "repeated_incidents"]
    started_ts: int | None = None
    what_happened: str
    metrics_changed: list[str] = Field(default_factory=list)
    contributing_apps: list[str] = Field(default_factory=list)
    measured_facts: list[str] = Field(default_factory=list)
    possible_correlations: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    confidence: float = 0.5


class RecoveryRecommendation(BaseModel):
    """Evidence-backed safe recovery candidate without synthetic score projections."""

    rec_id: str
    action_type: Literal["suspend", "lower_priority", "disable_startup"]
    target: str
    title: str
    explanation: str
    safety_assessment: str
    risk: Literal["low", "medium", "high"] = "low"
    reversible: bool = True
    blocked_by_context: bool = False
    context_note: str | None = None
    possible_interruption: str = ""


class RecoveryRecord(BaseModel):
    """Audited end-to-end recovery execution and verified real/simulated outcome."""

    id: str
    ts: int
    incident_detected: str
    cause_investigated: str
    recommendation_presented: str
    action_type: str
    target: str
    action_status: str
    verification_outcome: str
    regressed: bool = False
    score_before: int | None = None
    score_after: int | None = None
    delta_score: int | None = None
    observed_changes: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    simulated: bool = False


class RecoveryApproveRequest(BaseModel):
    """Explicit user approval to execute and verify one recovery recommendation."""

    action_type: Literal["suspend", "lower_priority", "disable_startup"]
    target: str
    incident_summary: str = "Sustained baseline deviation"
    cause_summary: str = ""
    recommendation_title: str = ""


class RecoveryEngineReport(BaseModel):
    """Unified Performance Recovery Engine state, investigations, What-If recommendations, and history."""

    generated_ts: int
    device_id: str
    baseline_ready: bool
    baseline_status: str
    sample_count: int
    degradation_status: Literal["normal", "temporary_spike", "sustained_degradation", "repeated_incidents"] = "normal"
    condition_summary: str
    findings: list[RecoveryFinding] = Field(default_factory=list)
    recommendations: list[RecoveryRecommendation] = Field(default_factory=list)
    recurring_patterns: list[str] = Field(default_factory=list)
    history: list[RecoveryRecord] = Field(default_factory=list)
    simulated: bool = False


# --- Feature 14: Contextual Learning ---
class LearningTopic(BaseModel):
    """Single computer-performance concept with beginner and technical tracks."""

    id: str
    title: str
    category: Literal["metrics", "memory", "processes", "statistics", "healing"]
    what_it_means: str
    beginner_summary: str
    technical_summary: str
    why_it_matters: str
    what_causes_it: str
    how_revive_measures_it: str
    safe_actions: list[str] = Field(default_factory=list)
    examples: list[str] = Field(default_factory=list)
    related_tabs: list[str] = Field(default_factory=list)
    live_context: str | None = None
    relevant_now: bool = False


class LearningCatalog(BaseModel):
    """Searchable Contextual Learning curriculum bound to live telemetry."""

    total_topics: int
    matched_count: int
    query: str = ""
    topics: list[LearningTopic] = Field(default_factory=list)


# --- Feature 15: Explainable Performance Insights ---
class EvidenceBucket(BaseModel):
    """Explicitly categorized evidence items supporting an explanation."""

    measured_evidence: list[str] = Field(default_factory=list)
    historical_comparison: list[str] = Field(default_factory=list)
    structural_relationship: list[str] = Field(default_factory=list)
    statistical_correlation: list[str] = Field(default_factory=list)
    estimated_outcome: list[str] = Field(default_factory=list)
    unavailable_information: list[str] = Field(default_factory=list)


class RecommendationReasoning(BaseModel):
    """Transparent scoring and ranking explanation for a single Advisor recommendation."""

    rec_id: str
    rank: int
    label: str
    suggested_action: str
    utility_score: float
    confidence: float
    risk: str
    why_ranked: str
    triggered_rules: list[str] = Field(default_factory=list)
    blocked_by_context: bool = False


class ExplainableInsightsReport(BaseModel):
    """Transparent evidence audit explaining diagnosis and recommendation rankings."""

    ts: int
    score: int
    bottleneck: str
    headline: str
    evidence_quality: Literal["high", "moderate", "limited"] = "moderate"
    confidence: float
    triggered_rules: list[str] = Field(default_factory=list)
    evidence: EvidenceBucket = Field(default_factory=EvidenceBucket)
    alternative_hypotheses: list[str] = Field(default_factory=list)
    what_would_change_conclusion: list[str] = Field(default_factory=list)
    recommendation_reasoning: list[RecommendationReasoning] = Field(default_factory=list)
    related_incident_ids: list[str] = Field(default_factory=list)
    simulated: bool = False
