"""Unified SQLite persistence layer for Revive Digital Twin, Actions, Verifications, and Passport."""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import platform
import sqlite3
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from schemas import (
    ActionRecord,
    Baseline,
    Diagnosis,
    Experiment,
    Incident,
    MetricSample,
    SelfHealPolicy,
    VerifyReport,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
_DB_LOCK = threading.RLock()


def get_data_dir() -> Path:
    """Return active data directory (honoring REVIVE_DATA_DIR for isolated tests)."""
    env_dir = os.environ.get("REVIVE_DATA_DIR")
    return Path(env_dir) if env_dir else ROOT_DIR / "data"


def get_db_path() -> Path:
    """Return SQLite database file path inside active data directory."""
    return get_data_dir() / "revive.db"


def get_device_id() -> str:
    """Return a stable, privacy-safe 12-character device identifier."""
    raw = f"{platform.node()}|{platform.system()}|{platform.machine()}|{platform.processor()}"
    return hashlib.sha256(raw.encode("utf-8", errors="ignore")).hexdigest()[:12]


@contextlib.contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        _ensure_schema(conn)
        yield conn
    finally:
        conn.close()


def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS samples (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts INTEGER NOT NULL,
            device_id TEXT NOT NULL,
            source TEXT NOT NULL,
            ram_used_pct REAL NOT NULL,
            avail_mb INTEGER NOT NULL,
            swap_used_pct REAL NOT NULL,
            sin_per_s REAL NOT NULL,
            sout_per_s REAL NOT NULL,
            hard_faults_per_s REAL,
            paging_source TEXT,
            cpu_pct REAL NOT NULL,
            disk_read_mb_s REAL,
            disk_write_mb_s REAL,
            score INTEGER,
            bottleneck TEXT,
            startup_count INTEGER
        );
        CREATE INDEX IF NOT EXISTS idx_samples_device_ts ON samples(device_id, ts DESC);

        CREATE TABLE IF NOT EXISTS baselines (
            device_id TEXT PRIMARY KEY,
            updated_ts INTEGER NOT NULL,
            sample_count INTEGER NOT NULL,
            payload_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS incidents (
            id TEXT PRIMARY KEY,
            ts_start INTEGER NOT NULL,
            ts_end INTEGER,
            device_id TEXT NOT NULL,
            trigger TEXT NOT NULL,
            severity TEXT NOT NULL,
            score_before INTEGER,
            score_after INTEGER,
            culprit TEXT NOT NULL,
            summary TEXT NOT NULL,
            payload_json TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_incidents_device_ts ON incidents(device_id, ts_start DESC);

        CREATE TABLE IF NOT EXISTS diagnoses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts INTEGER NOT NULL,
            device_id TEXT NOT NULL,
            score INTEGER NOT NULL,
            bottleneck TEXT NOT NULL,
            summary TEXT NOT NULL,
            payload_json TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_diagnoses_device_ts ON diagnoses(device_id, ts DESC);

        CREATE TABLE IF NOT EXISTS actions (
            id TEXT PRIMARY KEY,
            ts INTEGER NOT NULL,
            device_id TEXT NOT NULL,
            type TEXT NOT NULL,
            target TEXT NOT NULL,
            status TEXT NOT NULL,
            source TEXT NOT NULL,
            batch_id TEXT,
            payload_json TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_actions_ts_target ON actions(ts DESC, target, status);

        CREATE TABLE IF NOT EXISTS verifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts INTEGER NOT NULL,
            device_id TEXT NOT NULL,
            outcome TEXT NOT NULL,
            regressed INTEGER NOT NULL,
            delta_score INTEGER NOT NULL,
            payload_json TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_verifications_device_ts ON verifications(device_id, ts DESC);

        CREATE TABLE IF NOT EXISTS experiments (
            id TEXT PRIMARY KEY,
            started_ts INTEGER NOT NULL,
            ended_ts INTEGER,
            preset TEXT NOT NULL,
            state TEXT NOT NULL,
            payload_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS recoveries (
            id TEXT PRIMARY KEY,
            ts INTEGER NOT NULL,
            device_id TEXT NOT NULL,
            action_type TEXT NOT NULL,
            target TEXT NOT NULL,
            verification_outcome TEXT NOT NULL,
            payload_json TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_recoveries_device_ts ON recoveries(device_id, ts DESC);

        CREATE TABLE IF NOT EXISTS kv_settings (
            key TEXT PRIMARY KEY,
            value_json TEXT NOT NULL
        );
        """
    )
    conn.commit()


def init_db() -> None:
    """Explicitly initialize SQLite schema."""
    with _DB_LOCK:
        with _connect() as conn:
            _ensure_schema(conn)


def save_sample(sample: MetricSample) -> None:
    """Persist a time-series MetricSample row."""
    with _DB_LOCK:
        with _connect() as conn:
            conn.execute(
                """
                INSERT INTO samples (
                    ts, device_id, source, ram_used_pct, avail_mb, swap_used_pct,
                    sin_per_s, sout_per_s, hard_faults_per_s, paging_source,
                    cpu_pct, disk_read_mb_s, disk_write_mb_s, score, bottleneck, startup_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sample.ts,
                    sample.device_id,
                    sample.source,
                    sample.ram_used_pct,
                    sample.avail_mb,
                    sample.swap_used_pct,
                    sample.sin_per_s,
                    sample.sout_per_s,
                    sample.hard_faults_per_s,
                    sample.paging_source,
                    sample.cpu_pct,
                    sample.disk_read_mb_s,
                    sample.disk_write_mb_s,
                    sample.score,
                    sample.bottleneck,
                    sample.startup_count,
                ),
            )
            conn.commit()


def list_samples(device_id: str | None = None, limit: int = 200) -> list[MetricSample]:
    """Return recent MetricSample rows oldest-to-newest for trend calculations."""
    did = device_id or get_device_id()
    with _DB_LOCK:
        with _connect() as conn:
            rows = conn.execute(
                "SELECT * FROM samples WHERE device_id = ? ORDER BY ts DESC, id DESC LIMIT ?",
                (did, limit),
            ).fetchall()
    samples = [
        MetricSample(
            ts=r["ts"],
            device_id=r["device_id"],
            source=r["source"],
            ram_used_pct=r["ram_used_pct"],
            avail_mb=r["avail_mb"],
            swap_used_pct=r["swap_used_pct"],
            sin_per_s=r["sin_per_s"],
            sout_per_s=r["sout_per_s"],
            hard_faults_per_s=r["hard_faults_per_s"],
            paging_source=r["paging_source"],
            cpu_pct=r["cpu_pct"],
            disk_read_mb_s=r["disk_read_mb_s"],
            disk_write_mb_s=r["disk_write_mb_s"],
            score=r["score"],
            bottleneck=r["bottleneck"],
            startup_count=r["startup_count"],
        )
        for r in reversed(rows)
    ]
    return samples


def save_baseline(baseline: Baseline) -> None:
    """Upsert device Baseline into SQLite."""
    with _DB_LOCK:
        with _connect() as conn:
            conn.execute(
                """
                INSERT INTO baselines (device_id, updated_ts, sample_count, payload_json)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(device_id) DO UPDATE SET
                    updated_ts = excluded.updated_ts,
                    sample_count = excluded.sample_count,
                    payload_json = excluded.payload_json
                """,
                (baseline.device_id, baseline.updated_ts, baseline.sample_count, baseline.model_dump_json()),
            )
            conn.commit()


def load_baseline(device_id: str | None = None) -> Baseline | None:
    """Load persisted Baseline for device_id if present."""
    did = device_id or get_device_id()
    with _DB_LOCK:
        with _connect() as conn:
            row = conn.execute("SELECT payload_json FROM baselines WHERE device_id = ?", (did,)).fetchone()
    if row is None:
        return None
    return Baseline.model_validate_json(row["payload_json"])


def save_incident(incident: Incident) -> None:
    """Persist or update an Incident record."""
    with _DB_LOCK:
        with _connect() as conn:
            conn.execute(
                """
                INSERT INTO incidents (id, ts_start, ts_end, device_id, trigger, severity, score_before, score_after, culprit, summary, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    ts_end = excluded.ts_end,
                    score_after = excluded.score_after,
                    payload_json = excluded.payload_json
                """,
                (
                    incident.id,
                    incident.ts_start,
                    incident.ts_end,
                    incident.device_id,
                    incident.trigger,
                    incident.severity,
                    incident.score_before,
                    incident.score_after,
                    incident.culprit,
                    incident.summary,
                    incident.model_dump_json(),
                ),
            )
            conn.commit()


def list_incidents(device_id: str | None = None, limit: int = 50) -> list[Incident]:
    """Return recent Incident records newest-first."""
    did = device_id or get_device_id()
    with _DB_LOCK:
        with _connect() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM incidents WHERE device_id = ? ORDER BY ts_start DESC LIMIT ?",
                (did, limit),
            ).fetchall()
    return [Incident.model_validate_json(r["payload_json"]) for r in rows]


def save_diagnosis(diag: Diagnosis, device_id: str | None = None) -> None:
    """Persist a Diagnosis snapshot summary."""
    did = device_id or get_device_id()
    with _DB_LOCK:
        with _connect() as conn:
            conn.execute(
                "INSERT INTO diagnoses (ts, device_id, score, bottleneck, summary, payload_json) VALUES (?, ?, ?, ?, ?, ?)",
                (diag.ts, did, diag.score, diag.bottleneck, diag.summary, diag.model_dump_json()),
            )
            conn.commit()


def list_diagnoses(device_id: str | None = None, limit: int = 25) -> list[dict[str, Any]]:
    """Return recent persisted diagnoses newest-first."""
    did = device_id or get_device_id()
    with _DB_LOCK:
        with _connect() as conn:
            rows = conn.execute(
                "SELECT ts, score, bottleneck, summary, payload_json FROM diagnoses WHERE device_id = ? ORDER BY ts DESC, id DESC LIMIT ?",
                (did, limit),
            ).fetchall()
    return [
        {
            "ts": r["ts"],
            "score": r["score"],
            "bottleneck": r["bottleneck"],
            "summary": r["summary"],
            "detail": json.loads(r["payload_json"]),
        }
        for r in rows
    ]


def save_action_record(rec: ActionRecord, device_id: str | None = None) -> None:
    """Upsert an ActionRecord into SQLite actions table."""
    did = device_id or get_device_id()
    with _DB_LOCK:
        with _connect() as conn:
            conn.execute(
                """
                INSERT INTO actions (id, ts, device_id, type, target, status, source, batch_id, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    status = excluded.status,
                    payload_json = excluded.payload_json
                """,
                (
                    rec.id,
                    rec.ts,
                    did,
                    rec.type,
                    rec.target,
                    rec.status,
                    rec.source,
                    rec.batch_id,
                    rec.model_dump_json(),
                ),
            )
            conn.commit()


def list_action_records(device_id: str | None = None, limit: int = 100) -> list[ActionRecord]:
    """Return ActionRecords from SQLite chronological order."""
    did = device_id or get_device_id()
    with _DB_LOCK:
        with _connect() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM actions WHERE device_id = ? ORDER BY ts ASC, rowid ASC LIMIT ?",
                (did, limit),
            ).fetchall()
    return [ActionRecord.model_validate_json(r["payload_json"]) for r in rows]


def save_verification(report: VerifyReport, device_id: str | None = None) -> None:
    """Persist a VerifyReport into SQLite."""
    did = device_id or get_device_id()
    ts = int(time.time())
    with _DB_LOCK:
        with _connect() as conn:
            conn.execute(
                "INSERT INTO verifications (ts, device_id, outcome, regressed, delta_score, payload_json) VALUES (?, ?, ?, ?, ?, ?)",
                (ts, did, report.outcome, 1 if report.regressed else 0, report.deltas.score, report.model_dump_json()),
            )
            conn.commit()


def list_verifications(device_id: str | None = None, limit: int = 25) -> list[dict[str, Any]]:
    """Return verification summaries newest-first."""
    did = device_id or get_device_id()
    with _DB_LOCK:
        with _connect() as conn:
            rows = conn.execute(
                "SELECT ts, outcome, regressed, delta_score, payload_json FROM verifications WHERE device_id = ? ORDER BY ts DESC, id DESC LIMIT ?",
                (did, limit),
            ).fetchall()
    return [
        {
            "ts": r["ts"],
            "outcome": r["outcome"],
            "regressed": bool(r["regressed"]),
            "delta_score": r["delta_score"],
            "report": json.loads(r["payload_json"]),
        }
        for r in rows
    ]


def save_experiment(exp: Experiment) -> None:
    """Upsert an Experiment record into SQLite."""
    with _DB_LOCK:
        with _connect() as conn:
            conn.execute(
                """
                INSERT INTO experiments (id, started_ts, ended_ts, preset, state, payload_json)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    ended_ts = excluded.ended_ts,
                    state = excluded.state,
                    payload_json = excluded.payload_json
                """,
                (exp.id, exp.started_ts, exp.ended_ts, exp.preset, exp.state, exp.model_dump_json()),
            )
            conn.commit()


def list_experiments(limit: int = 20) -> list[Experiment]:
    """Return recent Experiment records newest-first."""
    with _DB_LOCK:
        with _connect() as conn:
            rows = conn.execute("SELECT payload_json FROM experiments ORDER BY started_ts DESC LIMIT ?", (limit,)).fetchall()
    return [Experiment.model_validate_json(r["payload_json"]) for r in rows]


def get_setting(key: str, default: Any = None) -> Any:
    """Read JSON setting by key from kv_settings."""
    with _DB_LOCK:
        with _connect() as conn:
            row = conn.execute("SELECT value_json FROM kv_settings WHERE key = ?", (key,)).fetchone()
    if row is None:
        return default
    try:
        return json.loads(row["value_json"])
    except json.JSONDecodeError:
        return default


def set_setting(key: str, value: Any) -> None:
    """Persist JSON setting by key into kv_settings."""
    with _DB_LOCK:
        with _connect() as conn:
            conn.execute(
                """
                INSERT INTO kv_settings (key, value_json) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json
                """,
                (key, json.dumps(value)),
            )
            conn.commit()


def load_self_heal_policy() -> SelfHealPolicy:
    """Load persisted SelfHealPolicy (defaults to disabled opt-in)."""
    raw = get_setting("self_heal_policy")
    if isinstance(raw, dict):
        try:
            return SelfHealPolicy(**raw)
        except Exception:
            pass
    return SelfHealPolicy()


def save_self_heal_policy(policy: SelfHealPolicy) -> SelfHealPolicy:
    """Persist SelfHealPolicy to SQLite."""
    set_setting("self_heal_policy", policy.model_dump())
    return policy


def save_recovery_record(rec_dict: dict[str, Any], device_id: str | None = None) -> None:
    """Persist a verified Performance Recovery record into SQLite."""
    did = device_id or get_device_id()
    with _DB_LOCK:
        with _connect() as conn:
            conn.execute(
                """
                INSERT INTO recoveries (id, ts, device_id, action_type, target, verification_outcome, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    verification_outcome = excluded.verification_outcome,
                    payload_json = excluded.payload_json
                """,
                (
                    str(rec_dict["id"]),
                    int(rec_dict["ts"]),
                    did,
                    str(rec_dict["action_type"]),
                    str(rec_dict["target"]),
                    str(rec_dict["verification_outcome"]),
                    json.dumps(rec_dict),
                ),
            )
            conn.commit()


def list_recovery_records(device_id: str | None = None, limit: int = 25) -> list[dict[str, Any]]:
    """Return persisted recovery activity records newest-first."""
    did = device_id or get_device_id()
    with _DB_LOCK:
        with _connect() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM recoveries WHERE device_id = ? ORDER BY ts DESC, rowid DESC LIMIT ?",
                (did, limit),
            ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        try:
            out.append(json.loads(r["payload_json"]))
        except json.JSONDecodeError:
            continue
    return out
