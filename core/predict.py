"""Feature 10: Predictive Doctor — deterministic statistical performance trend forecasting."""

from __future__ import annotations

import math
import time
from typing import Callable

from core.score import THRESHOLDS
from core.twin import _sample_paging_val
from schemas import ForecastHorizon, MetricForecast, MetricSample, PredictReport

MIN_FORECAST_SAMPLES = 4
MIN_LONG_HORIZON_SAMPLES = 6
HORIZONS_MIN = (5, 15, 30)


def _linear_fit(xs_min: list[float], ys: list[float]) -> tuple[float, float, float, float]:
    """Compute OLS linear regression slope (/min), intercept, R^2, and residual std dev."""
    n = len(ys)
    if n < 2:
        return 0.0, (ys[0] if ys else 0.0), 0.0, 0.0

    # If all timestamps collapsed to the same second, space evenly by 1 minute for stability.
    span = max(xs_min) - min(xs_min)
    if span <= 1e-6:
        xs = [float(i) for i in range(n)]
    else:
        xs = xs_min

    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 1e-9:
        return 0.0, my, 0.0, 0.0
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx
    intercept = my - slope * mx

    sst = sum((y - my) ** 2 for y in ys)
    sse = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(xs, ys))
    r_sq = max(0.0, min(1.0, 1.0 - (sse / sst))) if sst > 1e-9 else 0.65
    resid_std = math.sqrt(sse / max(1, n - 2)) if n > 2 else 0.0
    return slope, intercept, r_sq, resid_std


def _forecast_series(
    *,
    metric: str,
    label: str,
    unit: str,
    samples: list[MetricSample],
    extractor: Callable[[MetricSample], float | None],
    warn_th: float,
    crit_th: float,
    clamp_max: float | None = None,
) -> MetricForecast:
    points = [(s.ts, val) for s in samples if (val := extractor(s)) is not None]
    if not points:
        return MetricForecast(
            metric=metric,
            label=label,
            unit=unit,
            current_val=None,
            trend="unavailable",
            confidence=0.0,
            sample_count=0,
            warning_threshold=warn_th,
            critical_threshold=crit_th,
            note=f"{label} counters were unavailable in recent samples.",
        )

    cur_ts, cur_val = points[-1]
    n = len(points)
    if n < MIN_FORECAST_SAMPLES:
        return MetricForecast(
            metric=metric,
            label=label,
            unit=unit,
            current_val=round(cur_val, 1),
            trend="insufficient_data",
            confidence=0.0,
            sample_count=n,
            warning_threshold=warn_th,
            critical_threshold=crit_th,
            note=f"Need at least {MIN_FORECAST_SAMPLES} samples (currently {n}) for short-term trend forecasting.",
        )

    t0 = points[0][0]
    xs_min = [(ts - t0) / 60.0 for ts, _ in points]
    ys = [float(v) for _, v in points]
    slope, intercept, r_sq, resid_std = _linear_fit(xs_min, ys)
    x_now = xs_min[-1]

    # Sample-count and fit-quality bounded confidence [0.20..0.92]
    completeness = min(1.0, n / 10.0)
    conf = round(min(0.92, max(0.20, 0.25 + 0.45 * r_sq + 0.22 * completeness)), 2)

    if slope > 0.15:
        trend = "rising"
    elif slope < -0.15:
        trend = "falling"
    else:
        trend = "steady"

    allowed_horizons = [5, 15] + ([30] if n >= MIN_LONG_HORIZON_SAMPLES else [])
    horizons: list[ForecastHorizon] = []
    # Anchor projections from current observation + fitted slope so short spikes decay smoothly
    damped_slope = slope * (0.85 if n < MIN_LONG_HORIZON_SAMPLES else 1.0)
    for h in allowed_horizons:
        raw_pred = cur_val + damped_slope * float(h)
        margin = max(1.5, resid_std * 1.5 * math.sqrt(1.0 + h / 15.0))
        lo = raw_pred - margin
        hi = raw_pred + margin
        lo = max(0.0, lo)
        raw_pred = max(0.0, raw_pred)
        hi = max(0.0, hi)
        if clamp_max is not None:
            lo = min(clamp_max, lo)
            raw_pred = min(clamp_max, raw_pred)
            hi = min(clamp_max, hi)
        horizons.append(
            ForecastHorizon(
                horizon_min=h,
                predicted=round(raw_pred, 1),
                low=round(lo, 1),
                high=round(hi, 1),
                estimated=True,
            )
        )

    ttt: float | None = None
    threshold_warn: str | None = None
    if cur_val >= crit_th:
        threshold_warn = f"{label} ({cur_val:.1f}{unit}) is already above critical threshold ({crit_th:.0f}{unit})."
    elif cur_val >= warn_th and trend == "rising":
        threshold_warn = f"{label} ({cur_val:.1f}{unit}) exceeds {warn_th:.0f}{unit} and continues rising."

    if damped_slope > 0.05 and cur_val < crit_th and conf >= 0.35:
        raw_ttt = (crit_th - cur_val) / damped_slope
        if 0.5 <= raw_ttt <= 120.0:
            ttt = round(raw_ttt, 1)
            if threshold_warn is None:
                threshold_warn = f"At +{damped_slope:.2f}{unit}/min, {label} may approach {crit_th:.0f}{unit} in ~{ttt:.0f} min (estimate)."

    note = (
        f"Slope {'+' if slope >= 0 else ''}{slope:.2f}{unit}/min across {n} samples (R^2={r_sq:.2f}, confidence={conf:.2f})."
    )
    if n < MIN_LONG_HORIZON_SAMPLES:
        note += f" 30-min horizon omitted until {MIN_LONG_HORIZON_SAMPLES}+ samples exist."

    return MetricForecast(
        metric=metric,
        label=label,
        unit=unit,
        current_val=round(cur_val, 1),
        slope_per_min=round(slope, 3),
        r_squared=round(r_sq, 3),
        trend=trend,  # type: ignore[arg-type]
        confidence=conf,
        sample_count=n,
        warning_threshold=warn_th,
        critical_threshold=crit_th,
        threshold_warning=threshold_warn,
        time_to_threshold_min=ttt,
        horizons=horizons,
        note=note,
    )


def build_forecast(
    samples: list[MetricSample],
    device_id: str = "local",
    simulated: bool = False,
) -> PredictReport:
    """Compute statistical short-term forecasts (5m / 15m / 30m) from Twin samples."""
    ordered = sorted(samples, key=lambda s: s.ts)[-40:]

    ram_f = _forecast_series(
        metric="ram_used_pct",
        label="Memory usage",
        unit="%",
        samples=ordered,
        extractor=lambda s: s.ram_used_pct,
        warn_th=max(80.0, float(THRESHOLDS["memory"]["lo"])),
        crit_th=float(THRESHOLDS["memory"]["hi"]),
        clamp_max=100.0,
    )
    cpu_f = _forecast_series(
        metric="cpu_pct",
        label="Processor usage",
        unit="%",
        samples=ordered,
        extractor=lambda s: s.cpu_pct,
        warn_th=max(75.0, float(THRESHOLDS["cpu"]["lo"])),
        crit_th=float(THRESHOLDS["cpu"]["hi"]),
        clamp_max=100.0,
    )
    paging_f = _forecast_series(
        metric="paging_per_s",
        label="Memory-related disk activity",
        unit="/s",
        samples=ordered,
        extractor=_sample_paging_val,
        warn_th=max(60.0, float(THRESHOLDS["paging"]["lo"])),
        crit_th=float(THRESHOLDS["paging"]["hi"]),
        clamp_max=None,
    )
    disk_f = _forecast_series(
        metric="disk_io_mb_s",
        label="Disk activity",
        unit=" MB/s",
        samples=ordered,
        extractor=lambda s: (
            round((s.disk_read_mb_s or 0.0) + (s.disk_write_mb_s or 0.0), 2)
            if (s.disk_read_mb_s is not None or s.disk_write_mb_s is not None)
            else None
        ),
        warn_th=80.0,
        crit_th=160.0,
        clamp_max=None,
    )

    forecasts = [ram_f, cpu_f, paging_f, disk_f]
    missing = [f.metric for f in forecasts if f.trend == "unavailable"]
    active = [f for f in forecasts if f.trend not in ("unavailable", "insufficient_data")]
    avg_conf = round(sum(f.confidence for f in active) / len(active), 2) if active else 0.0
    pressure_rising = any(
        f.trend == "rising" and (f.threshold_warning is not None or f.time_to_threshold_min is not None)
        for f in active
    )

    sufficient = len(ordered) >= MIN_FORECAST_SAMPLES
    if not sufficient:
        cond_head = "Still collecting baseline history"
        summary_sent = f"Only {len(ordered)} sample(s) recorded so far. At least {MIN_FORECAST_SAMPLES} samples are needed before estimating short-term direction."
        why_matters = "Without enough historical points, Revive avoids guessing whether recent usage is a brief spike or a growing slowdown."
        next_act = "Run a system scan or click Sample now on Digital Twin to gather more measurements."
    elif pressure_rising:
        rising_labels = [f.label.lower() for f in active if f.trend == "rising"]
        cond_head = "Your PC may become slower soon"
        summary_sent = (
            f"Recent trends show {' and '.join(rising_labels) or 'resource pressure'} climbing toward high usage."
        )
        why_matters = "When memory fills up or processor work queues pile up, programs pause while waiting for room and storage spills over."
        next_act = (
            "Review applications using the most memory in Performance Recovery or Advisor & What-If."
            if ram_f.trend == "rising" or (ram_f.current_val or 0) >= 80.0
            else "Review processor-heavy background workloads in Advisor & What-If."
        )
    elif any(f.threshold_warning for f in active):
        cond_head = "Usage is currently high, though not climbing faster"
        summary_sent = "Resource load is elevated compared with comfortable headroom, even though recent samples are relatively flat."
        why_matters = "Sustained high pressure leaves little buffer when you open additional apps or browser tabs."
        next_act = "Open Performance Recovery to see which applications hold the most resources and test a safe reduction."
    else:
        cond_head = "System trends look steady and healthy"
        summary_sent = "Memory usage, processor load, and memory-related disk activity are stable across your recent history."
        why_matters = "Steady headroom keeps interactive clicks and window switching responsive without slow storage paging."
        next_act = "No action needed right now — continue normal work and check back if your PC starts lagging."

    return PredictReport(
        generated_ts=int(time.time()),
        device_id=device_id,
        sample_count=len(ordered),
        sufficient_data=sufficient,
        pressure_rising=pressure_rising,
        overall_confidence=avg_conf,
        condition_headline=cond_head,
        summary_sentence=summary_sent,
        why_it_matters=why_matters,
        recommended_next_action=next_act,
        methodology="Deterministic ordinary least-squares linear trend + 1.5 sigma prediction intervals over Digital Twin samples; long horizons suppressed when history is short.",
        forecasts=forecasts,
        missing_metrics=missing,
        simulated=simulated,
    )
