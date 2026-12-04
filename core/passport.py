"""Feature 7: Privacy-Conscious Computer Health Passport Builder & Exporter."""

from __future__ import annotations

import html
import os
import platform
import re
import time
from typing import Any

import psutil

from core import storage, undo as undo_log
from schemas import ActionRecord, HealthPassport

_USER_PATH_RE = re.compile(r"(?i)([A-Z]:\\Users\\|/home/|/Users/)([^\\/]+)")


def _redact_text(text: str) -> str:
    return _USER_PATH_RE.sub(r"\1<redacted>", text)


def _sanitize_action(rec: ActionRecord) -> ActionRecord:
    """Strip personal file paths and raw command strings from exported ActionRecords."""
    clean_before: dict[str, Any] = {}
    for k in ("name", "proc_name", "source", "hive", "nice", "status", "pid"):
        if k in rec.before:
            val = rec.before[k]
            clean_before[k] = _redact_text(str(val)) if isinstance(val, str) else val
    clean_after = rec.after
    if isinstance(rec.after, dict):
        clean_after = {
            k: (_redact_text(str(v)) if isinstance(v, str) else v)
            for k, v in rec.after.items()
            if k not in ("path", "disabled_path", "value")
        }
    return rec.model_copy(
        update={
            "before": clean_before,
            "after": clean_after,
            "message": _redact_text(rec.message),
        }
    )


def build_passport(redact: bool = True) -> HealthPassport:
    """Assemble persistent Computer Health Passport from SQLite history."""
    did = storage.get_device_id()
    baseline = storage.load_baseline(did)
    trends = storage.list_samples(did, limit=60)
    incidents = storage.list_incidents(did, limit=25)
    diagnoses = storage.list_diagnoses(did, limit=15)
    verifications = storage.list_verifications(did, limit=15)

    sql_actions = storage.list_action_records(did, limit=50)
    actions = sql_actions if sql_actions else undo_log.list_all()
    if redact:
        actions = [_sanitize_action(a) for a in actions]

    vm = psutil.virtual_memory()
    host_summary = {
        "os": platform.system(),
        "os_release": platform.release(),
        "architecture": platform.machine(),
        "cpu_cores": psutil.cpu_count(logical=True) or 1,
        "ram_total_mb": int(vm.total // (1024 * 1024)),
        "hostname": "<redacted>" if redact else platform.node(),
    }

    now = int(time.time())
    return HealthPassport(
        passport_id=f"pp-{did}-{now}",
        device_id=did,
        generated_ts=now,
        host_summary=host_summary,
        baseline=baseline,
        trends=trends,
        incidents=incidents,
        diagnoses=[{"ts": d["ts"], "score": d["score"], "bottleneck": d["bottleneck"], "summary": _redact_text(d["summary"]) if redact else d["summary"]} for d in diagnoses],
        actions=actions,
        verifications=[{"ts": v["ts"], "outcome": v["outcome"], "regressed": v["regressed"], "delta_score": v["delta_score"]} for v in verifications],
        privacy_redacted=redact,
    )


def render_passport_html(passport: HealthPassport) -> str:
    """Render a standalone, offline printable HTML Computer Health Passport."""
    esc = html.escape
    b = passport.baseline
    baseline_html = (
        f"<p>Samples: <strong>{b.sample_count}</strong> (Ready: {b.ready}) &bull; "
        f"RAM p50/p95: <strong>{b.ram_used_p50}% / {b.ram_used_p95}%</strong> &bull; "
        f"CPU p50/p95: <strong>{b.cpu_p50}% / {b.cpu_p95}%</strong> &bull; "
        f"Startup baseline: <strong>{b.startup_baseline}</strong></p>"
        if b
        else "<p>No baseline recorded yet.</p>"
    )

    diag_rows = "".join(
        f"<tr><td>{time.strftime('%Y-%m-%d %H:%M', time.localtime(d['ts']))}</td><td>{d['score']}/100</td><td>{esc(str(d['bottleneck']))}</td><td>{esc(str(d['summary']))}</td></tr>"
        for d in passport.diagnoses[:10]
    ) or "<tr><td colspan='4'>No diagnoses recorded yet.</td></tr>"

    act_rows = "".join(
        f"<tr><td>{esc(a.id)}</td><td>{esc(a.type)}</td><td>{esc(a.status)}</td><td>{esc(a.source)}</td><td>{esc(a.message)}</td></tr>"
        for a in passport.actions[-15:]
    ) or "<tr><td colspan='5'>No repair actions recorded.</td></tr>"

    ver_rows = "".join(
        f"<tr><td>{time.strftime('%Y-%m-%d %H:%M', time.localtime(v['ts']))}</td><td>{esc(str(v['outcome']))}</td><td>{v['delta_score']:+d} pts</td><td>{'Yes' if v['regressed'] else 'No'}</td></tr>"
        for v in passport.verifications[:10]
    ) or "<tr><td colspan='4'>No verifications recorded yet.</td></tr>"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>Revive Computer Health Passport — {esc(passport.device_id)}</title>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; color: #16222f; max-width: 900px; margin: 24px auto; padding: 0 16px; line-height: 1.5; }}
  h1 {{ margin-bottom: 4px; color: #0c7b72; }}
  .meta {{ color: #4b5c6e; font-size: 0.9rem; margin-bottom: 20px; }}
  .card {{ border: 1px solid #d4dde7; border-radius: 10px; padding: 14px 18px; margin-bottom: 16px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
  th, td {{ text-align: left; padding: 8px 6px; border-bottom: 1px solid #e2e8f0; }}
  th {{ color: #4b5c6e; font-size: 0.8rem; text-transform: uppercase; }}
</style>
</head>
<body>
  <h1>Revive Computer Health Passport</h1>
  <div class="meta">
    Passport ID: <code>{esc(passport.passport_id)}</code> &bull;
    Device ID: <code>{esc(passport.device_id)}</code> &bull;
    Generated: {esc(time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(passport.generated_ts)))} &bull;
    Privacy redacted: <strong>{'Yes' if passport.privacy_redacted else 'No'}</strong>
  </div>
  <div class="card">
    <h2>Hardware &amp; OS Summary</h2>
    <p>OS: <strong>{esc(str(passport.host_summary.get('os')))} {esc(str(passport.host_summary.get('os_release')))}</strong> &bull;
       CPU Cores: <strong>{passport.host_summary.get('cpu_cores')}</strong> &bull;
       RAM: <strong>{passport.host_summary.get('ram_total_mb')} MB</strong></p>
  </div>
  <div class="card">
    <h2>Personal Digital Twin Baseline</h2>
    {baseline_html}
  </div>
  <div class="card">
    <h2>Recent Diagnoses ({len(passport.diagnoses)})</h2>
    <table><thead><tr><th>Time</th><th>Score</th><th>Bottleneck</th><th>Summary</th></tr></thead><tbody>{diag_rows}</tbody></table>
  </div>
  <div class="card">
    <h2>Repair History ({len(passport.actions)})</h2>
    <table><thead><tr><th>ID</th><th>Action</th><th>Status</th><th>Source</th><th>Message</th></tr></thead><tbody>{act_rows}</tbody></table>
  </div>
  <div class="card">
    <h2>Verification Outcomes ({len(passport.verifications)})</h2>
    <table><thead><tr><th>Time</th><th>Outcome</th><th>Score Delta</th><th>Regression</th></tr></thead><tbody>{ver_rows}</tbody></table>
  </div>
</body>
</html>"""
