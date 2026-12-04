# Revive — Shared API Contracts & Data Schemas

> Define and freeze these additive Pydantic models in `schemas.py` **before** parallel implementation starts. All existing v1 endpoints (`/health`, `/scan`, `/scan/status`, `/snapshot`, `/analysis`, `/actions/*`, `/verify`, `/report`) must remain 100% backward-compatible.

---

## 1. Backward-Compatible Extensions to Existing `schemas.py` Models

### `ProcessInfo` (additive optional fields)
```python
class ProcessInfo(BaseModel):
    pid: int
    name: str
    rss_mb: float
    cpu_pct: float
    idle: bool
    protected: bool
    impact: float = 0.0
    # --- Additive v2 fields (defaulted for backward compatibility) ---
    ppid: int | None = None
    create_time: float | None = None
    group_key: str | None = None      # e.g. "chrome.exe" for worker grouping
    disk_io_mb_s: float | None = None
```

### `Snapshot` (additive optional fields)
```python
class SystemContext(BaseModel):
    on_battery: bool | None = None
    battery_pct: float | None = None
    in_meeting: bool = False
    active_mode: Literal["auto", "study", "meeting", "battery_saver"] = "auto"
    foreground_app: str | None = None

class Snapshot(BaseModel):
    ts: int
    ram: RamInfo
    swap: SwapInfo
    faults_per_s: float
    cpu: CpuInfo
    processes: list[ProcessInfo] = Field(default_factory=list)
    startup: list[StartupItem] = Field(default_factory=list)
    # --- Additive v2 fields ---
    disk_read_mb_s: float | None = None
    disk_write_mb_s: float | None = None
    context: SystemContext | None = None
```

### `ActionRecord` (additive safety & provenance fields)
```python
class ActionRecord(BaseModel):
    id: str
    ts: int
    type: str
    target: str
    before: dict = Field(default_factory=dict)  # Must store pid_create_time & proc_name for PID actions
    after: Union[dict, str] = Field(default_factory=dict)
    status: Literal["previewed", "applied", "undone", "failed"]
    message: str
    # --- Additive v2 fields ---
    source: Literal["manual", "self_heal", "regression_rollback"] = "manual"
    batch_id: str | None = None
```

### `VerifyReport` (fix chart reconstruction bug)
```python
class MetricSnapshotSummary(BaseModel):
    score: int
    ram_used_pct: float
    avail_mb: int
    paging_per_s: float
    cpu_pct: float
    startup_count: int

class VerifyReport(BaseModel):
    before: Analysis
    after: Analysis
    deltas: Deltas
    actions: list[ActionRecord] = Field(default_factory=list)
    estimated: list[str] = Field(default_factory=list)
    # --- Additive v2 fields (eliminates regex parsing in web/app.js) ---
    before_metrics: MetricSnapshotSummary | None = None
    after_metrics: MetricSnapshotSummary | None = None
    regressed: bool = False
    rolled_back_ids: list[str] = Field(default_factory=list)
    simulated: bool = False
```

### `ActionPreview` (replace untyped `dict` on `POST /actions/preview`)
```python
class ActionPreview(BaseModel):
    type: str
    target: str
    can_apply: bool
    summary: str
    reason: str
    context_warning: str | None = None
```

---

## 2. New Shared Contracts per Feature

### Person 1 — Learning & Detection (`routes/twin.py`)
```python
class TwinBaseline(BaseModel):
    machine_id: str
    sample_count: int
    ready: bool                    # True once sample_count >= 5
    ram_used_p50: float
    ram_used_p95: float
    cpu_p50: float
    faults_p50: float
    startup_baseline: int
    top_memory_apps: list[str] = Field(default_factory=list)

class DriftItem(BaseModel):
    metric: str
    baseline_val: float
    current_val: float
    delta_pct: float
    status: Literal["normal", "elevated", "anomaly"]

class ForecastReport(BaseModel):
    horizon_min: int
    ram_slope_mb_per_min: float
    minutes_to_ram_95: float | None = None
    predicted_score: int
    confidence: Literal["low", "medium", "high"]
    warning: str | None = None
    estimated: bool = True

class IncidentRecord(BaseModel):
    id: str
    ts_start: int
    ts_end: int | None = None
    trigger: str                   # e.g. "ram_spike", "score_drop", "paging_burst"
    score_before: int
    score_after: int
    culprit: str
    summary: str

class CausalLink(BaseModel):
    group_key: str
    display_name: str
    process_count: int
    total_rss_mb: float
    total_cpu_pct: float
    startup_id: str | None = None
    actionable_pids: list[int] = Field(default_factory=list)
    protected: bool
    chain_summary: str             # e.g. "HKCU\\Run -> OneDrive.exe (320 MB)"
```
- `GET /twin/profile` -> `{baseline: TwinBaseline, drift: list[DriftItem]}`
- `GET /predict` -> `ForecastReport`
- `GET /incidents` -> `list[IncidentRecord]`
- `GET /analysis/causes` -> `list[CausalLink]`

### Person 2 — Decision & Repair (`routes/repair.py`)
```python
class WhatIfRequest(BaseModel):
    actions: list[ActionRequest]

class WhatIfResponse(BaseModel):
    current_score: int
    projected_score: int
    projected_bottleneck: str
    estimated_freed_mb: int
    estimated_cpu_drop_pct: float
    estimated_startup_drop: int
    blocked_targets: list[str] = Field(default_factory=list)
    estimated: list[str] = Field(default_factory=list)

class SelfHealConfig(BaseModel):
    enabled: bool = False          # Opt-in only; kill switch sets False
    allow_suspend_idle: bool = True
    allow_lower_priority: bool = True
    cooldown_minutes: int = 15
    ram_trigger_pct: float = 88.0

class SelfHealRunResult(BaseModel):
    executed: list[ActionRecord] = Field(default_factory=list)
    skipped_reasons: list[str] = Field(default_factory=list)
```
- `GET /context` / `POST /context/mode` -> `SystemContext`
- `POST /whatif` (body `WhatIfRequest`) -> `WhatIfResponse`
- `GET /heal/policy`, `POST /heal/policy` (body `SelfHealConfig`) -> `SelfHealConfig`
- `POST /heal/run` -> `SelfHealRunResult`

### Person 3 — UX & Platform (`routes/platform.py`)
```python
class DoctorQuestion(BaseModel):
    question: str

class DoctorAnswer(BaseModel):
    answer: str
    citations: list[str] = Field(default_factory=list)
    mode: Literal["deterministic", "llm_grounded"]

class HealthPassport(BaseModel):
    passport_id: str
    generated_ts: int
    host_summary: dict             # OS, cores, RAM MB (PII-redacted by default)
    twin_summary: TwinBaseline | None = None
    latest_score: int
    bottleneck: str
    verified_report: VerifyReport | None = None
    actions_audit: list[ActionRecord] = Field(default_factory=list)
    sha256: str

class LabPresetRequest(BaseModel):
    preset: Literal["memory_bound", "startup_bloat", "cpu_bound"]
    duration_s: int = 180
```
- `POST /doctor/ask` (body `DoctorQuestion`) -> `DoctorAnswer`
- `GET /passport/export?format=json|html&redact=true` -> `HealthPassport` or HTML download
- `POST /lab/start` (body `LabPresetRequest`), `POST /lab/reset`, `GET /lab/status`
- *(P2 if time)* `POST /fleet/import`, `GET /fleet/summary`

---

## 3. SQLite Schema (`core/storage.py` -> `data/revive.db`)

All tables initialized idempotently via `CREATE TABLE IF NOT EXISTS`:
- `snapshots (id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, machine_id TEXT, score INTEGER, bottleneck TEXT, ram_used_pct REAL, avail_mb INTEGER, faults_per_s REAL, cpu_pct REAL, startup_count INTEGER, payload_json TEXT)`
- `actions (id TEXT PRIMARY KEY, ts INTEGER, type TEXT, target TEXT, status TEXT, source TEXT, batch_id TEXT, payload_json TEXT)`
- `incidents (id TEXT PRIMARY KEY, ts_start INTEGER, ts_end INTEGER, trigger TEXT, score_before INTEGER, score_after INTEGER, culprit TEXT, summary TEXT)`
- `settings (key TEXT PRIMARY KEY, value_json TEXT)` (stores `SelfHealConfig`, `active_mode`, cooldown timestamps)
