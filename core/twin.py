"""Feature 1: Personal Computer Digital Twin (persistent baseline, drift, lightweight sampler)."""

from __future__ import annotations

import os
import platform
import threading
import time
from collections import Counter

import psutil

from core import storage
from core.score import THRESHOLDS, compute_score, paging_activity
from schemas import (
    Analysis,
    Baseline,
    CpuInfo,
    DriftItem,
    Incident,
    MetricSample,
    RamInfo,
    Snapshot,
    SwapInfo,
    TwinProfile,
)

if platform.system() == "Windows":
    from core import os_windows as _os_mod
else:
    from core import os_linux as _os_mod

MIN_BASELINE_SAMPLES = 5


def percentile(values: list[float], q: float) -> float:
    """Compute linear-interpolated quantile q in [0, 1] for non-empty values."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(float(ordered[0]), 1)
    pos = max(0.0, min(1.0, q)) * (len(ordered) - 1)
    lo = int(pos)
    hi = min(len(ordered) - 1, lo + 1)
    frac = pos - lo
    return round(float(ordered[lo] * (1.0 - frac) + ordered[hi] * frac), 1)


def snapshot_to_sample(
    snap: Snapshot,
    analysis: Analysis | None = None,
    source: str = "scan",
    device_id: str | None = None,
) -> MetricSample:
    """Convert a full Snapshot into a compact MetricSample."""
    return MetricSample(
        ts=snap.ts,
        device_id=device_id or storage.get_device_id(),
        source=source,  # type: ignore[arg-type]
        ram_used_pct=snap.ram.used_pct,
        avail_mb=snap.ram.avail_mb,
        swap_used_pct=snap.swap.used_pct,
        sin_per_s=snap.swap.sin_per_s,
        sout_per_s=snap.swap.sout_per_s,
        hard_faults_per_s=snap.hard_faults_per_s,
        paging_source=snap.paging_source,
        cpu_pct=snap.cpu.avg_pct,
        disk_read_mb_s=snap.disk_read_mb_s,
        disk_write_mb_s=snap.disk_write_mb_s,
        score=analysis.score if analysis else None,
        bottleneck=analysis.bottleneck if analysis else None,
        startup_count=len(snap.startup),
    )


def sample_lightweight(source: str = "twin_sampler", device_id: str | None = None) -> MetricSample:
    """Collect lightweight system metrics without enumerating all processes."""
    vm = psutil.virtual_memory()
    try:
        sw_pct = float(psutil.swap_memory().percent)
    except (RuntimeError, OSError):
        sw_pct = 0.0
    cpu_pct = float(psutil.cpu_percent(interval=None))
    sin_s, sout_s, hard_s, p_src = _os_mod.sample_lightweight_paging()

    # Estimate lightweight score from system-wide metrics using cached startup count if known
    did = device_id or storage.get_device_id()
    prev_baseline = storage.load_baseline(did)
    startup_cnt = prev_baseline.startup_baseline if prev_baseline else 0
    synth = Snapshot(
        ts=int(time.time()),
        ram=RamInfo(
            total_mb=int(vm.total // (1024 * 1024)),
            used_pct=round(float(vm.percent), 1),
            avail_mb=int(vm.available // (1024 * 1024)),
        ),
        swap=SwapInfo(used_pct=round(sw_pct, 1), sin_per_s=sin_s, sout_per_s=sout_s),
        faults_per_s=0.0,
        cpu=CpuInfo(avg_pct=round(cpu_pct, 1), cores=psutil.cpu_count(logical=True) or 1),
        processes=[],
        startup=[],
        hard_faults_per_s=hard_s,
        paging_source=p_src,
    )
    score, _subs, bottleneck = compute_score(synth)
    # Apply known startup penalty if baseline has startup count
    if startup_cnt > THRESHOLDS["startup"]["lo"]:
        ratio = min(1.0, (startup_cnt - THRESHOLDS["startup"]["lo"]) / (THRESHOLDS["startup"]["hi"] - THRESHOLDS["startup"]["lo"]))
        score = max(0, score - int(round(THRESHOLDS["startup"]["max"] * ratio)))

    return MetricSample(
        ts=synth.ts,
        device_id=did,
        source=source,  # type: ignore[arg-type]
        ram_used_pct=synth.ram.used_pct,
        avail_mb=synth.ram.avail_mb,
        swap_used_pct=synth.swap.used_pct,
        sin_per_s=sin_s,
        sout_per_s=sout_s,
        hard_faults_per_s=hard_s,
        paging_source=p_src,
        cpu_pct=synth.cpu.avg_pct,
        score=score,
        bottleneck=bottleneck,
        startup_count=startup_cnt if prev_baseline else None,
    )


def _sample_paging_val(s: MetricSample) -> float | None:
    if s.paging_source == "unavailable" and s.hard_faults_per_s is None and s.sin_per_s == 0 and s.sout_per_s == 0:
        return None
    return round(s.sin_per_s + s.sout_per_s, 1)


def compute_baseline_from_samples(
    device_id: str,
    samples: list[MetricSample],
    top_apps: list[str] | None = None,
    prev: Baseline | None = None,
) -> Baseline:
    """Compute p50/p95 Baseline statistics from an arbitrary list of MetricSample items."""
    if not samples:
        return Baseline(
            device_id=device_id,
            sample_count=0,
            ready=False,
            ram_used_p50=0.0,
            ram_used_p95=0.0,
            avail_mb_p50=0.0,
            cpu_p50=0.0,
            cpu_p95=0.0,
            paging_p50=0.0,
            paging_p95=0.0,
            startup_baseline=0,
            top_memory_apps=top_apps or [],
            updated_ts=int(time.time()),
        )

    rams = [s.ram_used_pct for s in samples]
    avails = [float(s.avail_mb) for s in samples]
    cpus = [s.cpu_pct for s in samples]
    pagings = [v for s in samples if (v := _sample_paging_val(s)) is not None]
    startups = [s.startup_count for s in samples if s.startup_count is not None]
    merged_apps = top_apps if top_apps is not None else (prev.top_memory_apps if prev else [])
    return Baseline(
        device_id=device_id,
        sample_count=len(samples),
        ready=len(samples) >= MIN_BASELINE_SAMPLES,
        ram_used_p50=percentile(rams, 0.50),
        ram_used_p95=percentile(rams, 0.95),
        avail_mb_p50=percentile(avails, 0.50),
        cpu_p50=percentile(cpus, 0.50),
        cpu_p95=percentile(cpus, 0.95),
        paging_p50=percentile(pagings, 0.50) if pagings else 0.0,
        paging_p95=percentile(pagings, 0.95) if pagings else 0.0,
        startup_baseline=int(round(percentile([float(x) for x in startups], 0.50))) if startups else 0,
        top_memory_apps=merged_apps[:5],
        updated_ts=int(time.time()),
    )


def recompute_baseline(
    device_id: str | None = None,
    top_apps: list[str] | None = None,
) -> Baseline:
    """Compute p50/p95 baseline statistics from stored samples in SQLite."""
    did = device_id or storage.get_device_id()
    samples = storage.list_samples(did, limit=200)
    prev = storage.load_baseline(did)
    base = compute_baseline_from_samples(did, samples, top_apps=top_apps, prev=prev)
    storage.save_baseline(base)
    return base


def compute_drift(sample: MetricSample, baseline: Baseline) -> list[DriftItem]:
    """Compare a current sample against the personal baseline, flagging unavailable metrics."""
    items: list[DriftItem] = []

    def _eval(metric: str, cur: float | None, p50: float, p95: float, abs_anom_floor: float) -> DriftItem:
        if cur is None:
            return DriftItem(metric=metric, baseline_p50=p50, baseline_p95=p95, current_val=None, status="unavailable", note="Metric unavailable on this host.")
        if not baseline.ready:
            return DriftItem(metric=metric, baseline_p50=p50, baseline_p95=p95, current_val=cur, delta_pct=0.0, status="normal", note=f"Learning baseline ({baseline.sample_count}/{MIN_BASELINE_SAMPLES} samples).")
        denom = max(abs(p50), 1.0)
        delta_pct = round(((cur - p50) / denom) * 100.0, 1)
        if cur > max(p95 + 2.0, abs_anom_floor):
            status = "abnormal"
        elif cur > p50 * 1.15 + 3.0:
            status = "elevated"
        else:
            status = "normal"
        return DriftItem(
            metric=metric,
            baseline_p50=p50,
            baseline_p95=p95,
            current_val=cur,
            delta_pct=delta_pct,
            status=status,  # type: ignore[arg-type]
            note=f"Current {cur} vs normal p50 {p50} (p95 {p95}).",
        )

    items.append(_eval("ram_used_pct", sample.ram_used_pct, baseline.ram_used_p50, baseline.ram_used_p95, 88.0))
    items.append(_eval("cpu_pct", sample.cpu_pct, baseline.cpu_p50, baseline.cpu_p95, 80.0))
    paging_cur = _sample_paging_val(sample)
    items.append(_eval("paging_per_s", paging_cur, baseline.paging_p50, baseline.paging_p95, 150.0))
    return items


def build_incident_from_sample(
    sample: MetricSample,
    prev_sample: MetricSample | None,
    drift: list[DriftItem],
    culprit: str = "",
) -> Incident | None:
    """Detect an abnormal slowdown or drift Incident without persisting."""
    abnormal = [d for d in drift if d.status == "abnormal"]
    score_drop = (
        (prev_sample.score - sample.score)
        if (prev_sample and prev_sample.score is not None and sample.score is not None)
        else 0
    )
    if not abnormal and score_drop < 12 and sample.ram_used_pct < 92.0:
        return None

    trigger = abnormal[0].metric if abnormal else ("score_drop" if score_drop >= 12 else "high_ram_pressure")
    severity = "critical" if (sample.ram_used_pct >= 92.0 or (sample.score is not None and sample.score < 45)) else "warning"
    evidence = [d.note for d in abnormal]
    if score_drop >= 12 and prev_sample is not None:
        evidence.append(f"Health score dropped {score_drop} pts ({prev_sample.score} -> {sample.score}).")
    return Incident(
        id=f"inc-{sample.ts}-{sample.source}",
        ts_start=sample.ts,
        device_id=sample.device_id,
        trigger=trigger,
        severity=severity,  # type: ignore[arg-type]
        score_before=prev_sample.score if prev_sample else None,
        score_after=sample.score,
        culprit=culprit,
        summary=f"Abnormal {trigger} detected (RAM {sample.ram_used_pct}%, CPU {sample.cpu_pct}%).",
        evidence=evidence or [f"RAM reached {sample.ram_used_pct}%."],
    )


def _detect_incident(
    sample: MetricSample,
    prev_sample: MetricSample | None,
    baseline: Baseline,
    drift: list[DriftItem],
    culprit: str = "",
) -> Incident | None:
    inc = build_incident_from_sample(sample, prev_sample, drift, culprit=culprit)
    if inc is not None:
        storage.save_incident(inc)
    return inc


def ingest_snapshot(
    snap: Snapshot,
    analysis: Analysis | None = None,
    source: str = "scan",
    device_id: str | None = None,
) -> tuple[Baseline, list[DriftItem], Incident | None]:
    """Record a Snapshot into the Digital Twin, update baseline, and check drift/incidents."""
    did = device_id or storage.get_device_id()
    prior = storage.list_samples(did, limit=1)
    prev_sample = prior[-1] if prior else None

    sample = snapshot_to_sample(snap, analysis=analysis, source=source, device_id=did)
    storage.save_sample(sample)

    app_counts = Counter(p.name for p in snap.processes[:8] if not p.protected)
    top_apps = [name for name, _ in app_counts.most_common(5)] if snap.processes else None
    baseline = recompute_baseline(did, top_apps=top_apps)
    drift = compute_drift(sample, baseline)
    culprit = analysis.causes[0].label if (analysis and analysis.causes) else ""
    incident = _detect_incident(sample, prev_sample, baseline, drift, culprit=culprit)
    return baseline, drift, incident


def ingest_lightweight_sample(device_id: str | None = None) -> tuple[MetricSample, Baseline, list[DriftItem]]:
    """Sample lightweight telemetry, store in SQLite, and evaluate drift."""
    did = device_id or storage.get_device_id()
    prior = storage.list_samples(did, limit=1)
    prev_sample = prior[-1] if prior else None
    sample = sample_lightweight(source="twin_sampler", device_id=did)
    storage.save_sample(sample)
    baseline = recompute_baseline(did)
    drift = compute_drift(sample, baseline)
    _detect_incident(sample, prev_sample, baseline, drift)
    return sample, baseline, drift


def get_twin_profile(device_id: str | None = None, sampler_interval_s: float = 8.0, sampler_running: bool = False) -> TwinProfile:
    """Return persisted Digital Twin baseline, drift against latest sample, and recent samples."""
    did = device_id or storage.get_device_id()
    samples = storage.list_samples(did, limit=60)
    baseline = storage.load_baseline(did) or recompute_baseline(did)
    drift = compute_drift(samples[-1], baseline) if samples else []
    return TwinProfile(
        baseline=baseline,
        drift=drift,
        recent_samples=samples[-30:],
        sampler_interval_s=sampler_interval_s,
        sampler_running=sampler_running,
    )


FIXED_SAMPLER_INTERVAL_S = 5.0


class TwinSampler:
    """Fixed 5-second background lightweight telemetry sampler."""

    def __init__(self, interval_s: float | None = None) -> None:
        # Enforce the exact 5-second monitoring interval regardless of external arguments.
        self.interval_s = FIXED_SAMPLER_INTERVAL_S
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.paused = False

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def set_interval(self, _interval_s: float) -> float:
        self.interval_s = FIXED_SAMPLER_INTERVAL_S
        return self.interval_s

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        self.paused = False

    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()
        psutil.cpu_percent(interval=None)
        if hasattr(_os_mod, "_PDH_SAMPLER"):
            _os_mod._PDH_SAMPLER.prime()
        self._thread = threading.Thread(target=self._loop, name="revive-twin-sampler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def _loop(self) -> None:
        from core.pulse import PULSE_MONITOR

        while not self._stop.wait(FIXED_SAMPLER_INTERVAL_S):
            if self.paused:
                continue
            try:
                sample, baseline, _drift = ingest_lightweight_sample()
                hist = storage.list_samples(sample.device_id, limit=60)
                PULSE_MONITOR.evaluate(
                    samples=hist,
                    baseline=baseline,
                    monitoring_running=not self.paused,
                    simulated=False,
                )
            except Exception:
                continue
