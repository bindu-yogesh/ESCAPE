"""Pydantic data contract models for Revive."""

from __future__ import annotations

from typing import Literal, Union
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


class StartupItem(BaseModel):
    """Discovered OS startup entry."""

    id: str
    name: str
    source: str
    protected: bool


class Snapshot(BaseModel):
    """Point-in-time system health measurement."""

    ts: int
    ram: RamInfo
    swap: SwapInfo
    faults_per_s: float
    cpu: CpuInfo
    processes: list[ProcessInfo] = Field(default_factory=list)
    startup: list[StartupItem] = Field(default_factory=list)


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

    type: Literal["disable_startup", "lower_priority", "suspend"]
    target: str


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


class Deltas(BaseModel):
    """Before-and-after verification deltas."""

    score: int
    avail_mb: int
    swap_io_per_s: float
    cpu_pct: float
    startup_count: int


class VerifyReport(BaseModel):
    """Before-and-after comparison report."""

    before: Analysis
    after: Analysis
    deltas: Deltas
    actions: list[ActionRecord] = Field(default_factory=list)
    estimated: list[str] = Field(default_factory=list)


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
