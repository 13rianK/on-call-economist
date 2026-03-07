#!/usr/bin/env python3
"""
Time Series Analysis Engine
============================
Statistical analysis tools for macroeconomic data loaded from fred_fetch.py output.

Four analysis modes:
  correlation  -- Rolling 12-month Pearson correlation matrix between N series
  trend        -- HP-filter trend/cycle decomposition (lambda=129600 for monthly)
  acceleration -- Second derivative (rate-of-change of growth rate) to detect inflection points
  volatility   -- Rolling standard deviation with historical percentile rank

Usage:
    python ts_analysis.py --data /tmp/fred_data.json --analysis correlation \
        --series UNRATE CPIAUCSL --output /tmp/corr.json

    python ts_analysis.py --data /tmp/fred_data.json --analysis trend \
        --series CPIAUCSL --output /tmp/trend.json

    python ts_analysis.py --data /tmp/fred_data.json --analysis acceleration \
        --series PAYEMS --output /tmp/accel.json

    python ts_analysis.py --data /tmp/fred_data.json --analysis volatility \
        --series UNRATE --output /tmp/vol.json

Optional chart output (saves a PNG alongside the JSON):
    python ts_analysis.py --data /tmp/fred_data.json --analysis trend \
        --series CPIAUCSL --output /tmp/trend.json --chart /tmp/trend.png

Dependencies: numpy, scipy, pandas, matplotlib (auto-installed on first run)
"""

import argparse
import json
import os
import sys
from datetime import datetime

# ── Auto-install dependencies ─────────────────────────────────────────────────

def _install(pkg):
    import subprocess
    print(f"Installing {pkg}...", file=sys.stderr)
    subprocess.check_call(
        [sys.executable, "-m", "pip", "install", pkg, "--break-system-packages", "-q"],
        stderr=subprocess.DEVNULL,
    )

try:
    import numpy as np
except ImportError:
    _install("numpy")
    import numpy as np

try:
    import pandas as pd
except ImportError:
    _install("pandas")
    import pandas as pd

try:
    from scipy import signal as sci_signal
except ImportError:
    _install("scipy")
    from scipy import signal as sci_signal

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    _install("matplotlib")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    MATPLOTLIB_AVAILABLE = True

# ── Constants ─────────────────────────────────────────────────────────────────

# HP filter smoothing parameter — 129600 is Ravn & Uhlig (2002) standard for monthly data
# 1600 for quarterly, 6.25 for annual
HP_LAMBDA_MONTHLY = 129600
HP_LAMBDA_QUARTERLY = 1600

COLORS = ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd", "#8c564b", "#e377c2"]

STYLE_DEFAULTS = {
    "figure.figsize": (12, 6),
    "figure.dpi": 150,
    "figure.facecolor": "white",
    "axes.facecolor": "#fafafa",
    "axes.grid": True,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "grid.alpha": 0.3,
    "grid.linestyle": "--",
    "font.size": 11,
    "axes.titlesize": 14,
    "axes.labelsize": 12,
    "legend.fontsize": 10,
    "lines.linewidth": 2,
}

# ── Data Loading ──────────────────────────────────────────────────────────────

def load_fred_data(data_path: str) -> dict:
    """Load JSON from fred_fetch.py output."""
    with open(data_path) as f:
        return json.load(f)


def series_to_series(series_dict: dict, freq: str = "MS") -> pd.Series:
    """
    Convert a FRED series dict → pandas Series indexed by date.

    freq: 'MS' (month-start) for monthly, 'QS' for quarterly.
    Values are resampled to the target frequency (last observation of period).
    """
    obs = series_dict.get("observations", [])
    if not obs:
        return pd.Series(dtype=float)

    df = pd.DataFrame(obs)
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["value"]).set_index("date")["value"]
    df = df.sort_index()
    # Resample to ensure regular frequency — take last observation in each period
    df = df.resample(freq).last().dropna()
    return df


def align_series(data: dict, series_ids: list, freq: str = "MS") -> pd.DataFrame:
    """
    Load and align multiple FRED series into a single DataFrame on the same date index.
    Only keeps dates where ALL series have data (inner join).
    """
    frames = {}
    for sid in series_ids:
        if sid not in data.get("series", {}):
            print(f"Warning: {sid} not found in data", file=sys.stderr)
            continue
        s = series_to_series(data["series"][sid], freq=freq)
        if not s.empty:
            frames[sid] = s

    if not frames:
        return pd.DataFrame()

    df = pd.DataFrame(frames)
    df = df.dropna()
    return df

# ── HP Filter ─────────────────────────────────────────────────────────────────

def hp_filter(series: pd.Series, lam: float = HP_LAMBDA_MONTHLY) -> tuple:
    """
    Hodrick-Prescott filter.

    Returns (trend, cycle) as pandas Series with same index as input.

    The HP filter minimizes:
        sum((y_t - tau_t)^2) + lambda * sum((tau_{t+1} - 2*tau_t + tau_{t-1})^2)

    A higher lambda → smoother trend (more of the variation is assigned to the
    cycle component). The standard values are 1600 (quarterly), 129600 (monthly).

    Implementation uses scipy.signal.lfilter on the normal equations for efficiency.
    """
    y = series.values.astype(float)
    T = len(y)
    if T < 8:
        raise ValueError(f"Too few observations ({T}) for HP filter — need at least 8.")

    # Build the penalty matrix D^T D where D is the second-difference operator
    # Using scipy's sparse-compatible approach via banded matrix inversion
    # This implements the Danthine & Girardin (1989) closed-form solution
    eye = np.eye(T)
    # Second difference matrix
    D = np.zeros((T - 2, T))
    for i in range(T - 2):
        D[i, i] = 1
        D[i, i + 1] = -2
        D[i, i + 2] = 1

    A = eye + lam * D.T @ D
    trend = np.linalg.solve(A, y)
    cycle = y - trend

    trend_s = pd.Series(trend, index=series.index, name="trend")
    cycle_s = pd.Series(cycle, index=series.index, name="cycle")
    return trend_s, cycle_s


def classify_cycle_position(cycle: pd.Series, window: int = 36) -> dict:
    """
    Classify where the most recent observation sits in the cycle:
    - Current cycle value vs historical distribution
    - Direction (rising / falling based on last 3 observations)
    - Percentile rank
    """
    if cycle.empty:
        return {"position": "unknown", "percentile": None, "direction": "unknown"}

    recent = cycle.iloc[-window:]
    current = cycle.iloc[-1]
    pct = float((recent < current).mean() * 100)

    # Direction: slope of last 3 data points
    if len(cycle) >= 3:
        last3 = cycle.iloc[-3:]
        slope = np.polyfit(range(3), last3.values, 1)[0]
        direction = "rising" if slope > 0.001 else ("falling" if slope < -0.001 else "flat")
    else:
        direction = "unknown"

    if pct >= 75:
        position = "above_trend_high"
    elif pct >= 55:
        position = "above_trend"
    elif pct >= 45:
        position = "near_trend"
    elif pct >= 25:
        position = "below_trend"
    else:
        position = "below_trend_deep"

    return {
        "position": position,
        "percentile_in_recent_window": round(pct, 1),
        "direction": direction,
        "current_cycle_value": round(float(current), 4),
    }

# ── Correlation Analysis ──────────────────────────────────────────────────────

def rolling_correlation(df: pd.DataFrame, window: int = 12) -> dict:
    """
    Compute rolling Pearson correlations between all pairs in df.

    Returns:
    - current_matrix: correlation matrix at the latest date
    - rolling_history: dict of (series_a, series_b) → time series of rolling corr
    - summary: plain-language interpretation of current correlations
    """
    if df.shape[1] < 2:
        return {"error": "Need at least 2 series for correlation analysis"}

    pairs = []
    rolling_corrs = {}
    for i in range(df.shape[1]):
        for j in range(i + 1, df.shape[1]):
            a, b = df.columns[i], df.columns[j]
            key = f"{a}_vs_{b}"
            rc = df[a].rolling(window).corr(df[b])
            rolling_corrs[key] = rc.dropna().to_dict()
            pairs.append((a, b, float(rc.iloc[-1]) if not rc.dropna().empty else None))

    # Current full correlation matrix
    current_corr = df.tail(window).corr().round(3)

    # Build summary
    summaries = []
    for a, b, corr in pairs:
        if corr is None:
            continue
        strength = "strong" if abs(corr) >= 0.7 else ("moderate" if abs(corr) >= 0.4 else "weak")
        direction = "positive" if corr > 0 else "negative"
        summaries.append({
            "pair": f"{a} vs {b}",
            "current_correlation": round(corr, 3),
            "strength": strength,
            "direction": direction,
            "interpretation": f"{strength} {direction} correlation ({corr:+.2f})",
        })

    return {
        "analysis_type": "correlation",
        "window_months": window,
        "series_analyzed": list(df.columns),
        "current_correlation_matrix": current_corr.to_dict(),
        "pair_summaries": summaries,
        "rolling_history": {
            k: {str(d): round(v, 4) for d, v in series.items()}
            for k, series in rolling_corrs.items()
        },
        "as_of": str(df.index[-1].date()),
        "n_observations": len(df),
    }


def chart_correlation(result: dict, output_path: str):
    """Heatmap of the current correlation matrix."""
    plt.rcParams.update(STYLE_DEFAULTS)

    matrix = result["current_correlation_matrix"]
    series = result["series_analyzed"]
    n = len(series)

    data_arr = np.array([[matrix[a][b] for b in series] for a in series])

    fig, ax = plt.subplots(figsize=(max(6, n * 1.5), max(5, n * 1.5)))

    # Use a diverging colormap centered at 0
    im = ax.imshow(data_arr, cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
    plt.colorbar(im, ax=ax, shrink=0.8)

    ax.set_xticks(range(n))
    ax.set_yticks(range(n))
    ax.set_xticklabels(series, rotation=45, ha="right")
    ax.set_yticklabels(series)

    # Annotate each cell
    for i in range(n):
        for j in range(n):
            val = data_arr[i, j]
            color = "white" if abs(val) > 0.6 else "black"
            ax.text(j, i, f"{val:.2f}", ha="center", va="center",
                    fontsize=10, fontweight="bold", color=color)

    ax.set_title(
        f"Rolling {result['window_months']}-Month Correlation Matrix\n"
        f"(as of {result['as_of']})",
        fontweight="bold", pad=12
    )
    ax.text(
        0.99, -0.15,
        f"Source: FRED | {datetime.now().strftime('%b %d, %Y')}",
        transform=ax.transAxes, fontsize=8, color="gray", ha="right",
    )

    plt.tight_layout()
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)
    print(f"Correlation heatmap saved: {output_path}")

# ── Trend Decomposition ───────────────────────────────────────────────────────

def trend_analysis(series: pd.Series, series_id: str,
                   title: str = "", lam: float = HP_LAMBDA_MONTHLY) -> dict:
    """
    HP-filter decomposition of a single series.

    Returns: trend, cycle, cycle position classification, and interpretation.
    """
    if len(series) < 24:
        return {"error": f"Too few observations ({len(series)}) — need at least 24 for meaningful decomposition"}

    trend, cycle = hp_filter(series, lam=lam)
    position = classify_cycle_position(cycle)

    # Current values
    current_raw = float(series.iloc[-1])
    current_trend = float(trend.iloc[-1])
    current_cycle = float(cycle.iloc[-1])

    # Gap as % of trend
    gap_pct = (current_cycle / current_trend * 100) if current_trend != 0 else 0.0

    # Recent trend slope (last 12 months)
    if len(trend) >= 12:
        recent_trend = trend.iloc[-12:]
        trend_slope = float(np.polyfit(range(12), recent_trend.values, 1)[0])
        trend_direction = "up" if trend_slope > 0.001 else ("down" if trend_slope < -0.001 else "flat")
    else:
        trend_slope = 0.0
        trend_direction = "unknown"

    # Interpretation
    interpretation = _interpret_trend(series_id, position, gap_pct, trend_direction, current_raw, current_trend)

    return {
        "analysis_type": "trend_decomposition",
        "series_id": series_id,
        "hp_lambda": lam,
        "current_raw_value": round(current_raw, 4),
        "current_trend_value": round(current_trend, 4),
        "current_cycle_value": round(current_cycle, 4),
        "cycle_as_pct_of_trend": round(gap_pct, 2),
        "cycle_position": position,
        "trend_direction": trend_direction,
        "trend_slope_per_month": round(trend_slope, 6),
        "interpretation": interpretation,
        "as_of": str(series.index[-1].date()),
        "n_observations": len(series),
        "trend_series": {str(d.date()): round(v, 4) for d, v in trend.items()},
        "cycle_series": {str(d.date()): round(v, 4) for d, v in cycle.items()},
        "raw_series": {str(d.date()): round(v, 4) for d, v in series.items()},
    }


def _interpret_trend(series_id: str, position: dict, gap_pct: float,
                     trend_direction: str, current: float, trend_val: float) -> str:
    """Generate a plain-language interpretation of the trend decomposition."""
    pos = position["position"]
    direction = position["direction"]
    pct = position.get("percentile_in_recent_window", 50)

    pos_text = {
        "above_trend_high": "well above its long-run trend",
        "above_trend": "modestly above its long-run trend",
        "near_trend": "near its long-run trend",
        "below_trend": "modestly below its long-run trend",
        "below_trend_deep": "well below its long-run trend",
    }.get(pos, "near trend")

    cycle_text = f"The current reading ({current:.2f}) is {pos_text} (trend: {trend_val:.2f}, gap: {gap_pct:+.1f}%)."
    direction_text = f"The cyclical component is {direction}"
    if direction == "rising":
        direction_text += ", suggesting improving conditions relative to trend."
    elif direction == "falling":
        direction_text += ", suggesting worsening conditions relative to trend."
    else:
        direction_text += "."

    structural_text = f"The structural trend is moving {trend_direction}."

    # Classify: is this structural or cyclical?
    if abs(gap_pct) < 1.0:
        nature = "This appears primarily structural — the current level is close to trend, so most of the variation is baked into the long-run trajectory."
    elif abs(gap_pct) >= 3.0:
        nature = "This appears primarily cyclical — the large gap between actual and trend suggests a significant cyclical deviation that may revert over time."
    else:
        nature = "This has both structural and cyclical components — a moderate gap from trend, with the structural trend itself showing meaningful drift."

    return " ".join([cycle_text, direction_text, structural_text, nature])


def chart_trend(result: dict, output_path: str, title: str = ""):
    """Three-panel trend decomposition chart."""
    plt.rcParams.update(STYLE_DEFAULTS)

    if "error" in result:
        print(f"Cannot chart: {result['error']}", file=sys.stderr)
        return

    raw_s = pd.Series(result["raw_series"])
    raw_s.index = pd.to_datetime(raw_s.index)
    trend_s = pd.Series(result["trend_series"])
    trend_s.index = pd.to_datetime(trend_s.index)
    cycle_s = pd.Series(result["cycle_series"])
    cycle_s.index = pd.to_datetime(cycle_s.index)

    fig, axes = plt.subplots(2, 1, figsize=(12, 9), gridspec_kw={"height_ratios": [2, 1]})

    # Top panel: raw + trend
    ax1 = axes[0]
    ax1.plot(raw_s.index, raw_s.values, color=COLORS[0], label="Actual", linewidth=1.5, alpha=0.7)
    ax1.plot(trend_s.index, trend_s.values, color=COLORS[1], label="HP Trend", linewidth=2.5)
    ax1.set_title(title or f"Trend Decomposition: {result['series_id']}", fontweight="bold")
    ax1.legend(loc="best", framealpha=0.9)
    _format_date_axis(ax1, len(raw_s))
    ax1.set_ylabel("Level")

    # Annotate current vs trend
    ax1.annotate(
        f"Current: {result['current_raw_value']:.2f}\nTrend: {result['current_trend_value']:.2f}",
        xy=(raw_s.index[-1], result["current_raw_value"]),
        xytext=(-80, -30), textcoords="offset points",
        fontsize=9, color=COLORS[0],
        arrowprops=dict(arrowstyle="->", color=COLORS[0], lw=1),
    )

    # Bottom panel: cycle component
    ax2 = axes[1]
    cycle_vals = cycle_s.values
    ax2.fill_between(cycle_s.index, cycle_vals, 0,
                     where=(cycle_vals >= 0), color=COLORS[2], alpha=0.5, label="Above trend")
    ax2.fill_between(cycle_s.index, cycle_vals, 0,
                     where=(cycle_vals < 0), color=COLORS[1], alpha=0.5, label="Below trend")
    ax2.plot(cycle_s.index, cycle_vals, color="black", linewidth=1.2, alpha=0.8)
    ax2.axhline(0, color="black", linewidth=1.0, linestyle="--")
    ax2.set_ylabel("Cyclical Component")
    ax2.legend(loc="best", framealpha=0.9, fontsize=9)
    _format_date_axis(ax2, len(cycle_s))

    # Annotate cycle position
    pos_labels = {
        "above_trend_high": "↑↑ Well Above Trend",
        "above_trend": "↑ Above Trend",
        "near_trend": "→ Near Trend",
        "below_trend": "↓ Below Trend",
        "below_trend_deep": "↓↓ Well Below Trend",
    }
    pos = result["cycle_position"]["position"]
    ax2.text(
        0.02, 0.92,
        pos_labels.get(pos, pos),
        transform=ax2.transAxes, fontsize=10, fontweight="bold",
        color=COLORS[2] if "above" in pos else (COLORS[1] if "below" in pos else "gray"),
        va="top",
    )

    fig.text(
        0.99, 0.01,
        f"Source: FRED ({result['series_id']}) | HP λ={result['hp_lambda']:,} | {datetime.now().strftime('%b %d, %Y')}",
        fontsize=8, color="gray", ha="right",
    )

    plt.tight_layout()
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)
    print(f"Trend decomposition chart saved: {output_path}")

# ── Acceleration Analysis ─────────────────────────────────────────────────────

def acceleration_analysis(series: pd.Series, series_id: str,
                           diff_periods: int = 1,
                           smooth_window: int = 3) -> dict:
    """
    Compute the 'acceleration' of a series — the second derivative (rate of change of the rate of change).

    This answers: "Is this getting better/worse faster or slower?"

    Process:
      1. Compute first difference (velocity): month-over-month change
      2. Compute second difference (acceleration): change in velocity
      3. Apply light smoothing to reduce noise
      4. Classify: accelerating positive / decelerating / accelerating negative
    """
    if len(series) < 12:
        return {"error": "Too few observations — need at least 12"}

    # First derivative (velocity): level change
    velocity = series.diff(diff_periods)

    # For percentage context, also compute pct change velocity
    pct_velocity = series.pct_change(diff_periods) * 100

    # Second derivative (acceleration): change in velocity
    acceleration = velocity.diff(diff_periods)
    acceleration_smooth = acceleration.rolling(smooth_window, center=True).mean()

    # Current signals
    current_velocity = float(velocity.dropna().iloc[-1])
    current_accel = float(acceleration_smooth.dropna().iloc[-1]) if not acceleration_smooth.dropna().empty else 0.0
    current_pct_vel = float(pct_velocity.dropna().iloc[-1])

    # Classification
    accel_classification = _classify_acceleration(current_velocity, current_accel)

    # Recent trend in acceleration (last 6 months)
    recent_accel = acceleration_smooth.dropna().iloc[-6:] if len(acceleration_smooth.dropna()) >= 6 else acceleration_smooth.dropna()
    if len(recent_accel) >= 3:
        accel_trend_slope = float(np.polyfit(range(len(recent_accel)), recent_accel.values, 1)[0])
    else:
        accel_trend_slope = 0.0

    interpretation = _interpret_acceleration(series_id, current_velocity, current_accel,
                                              current_pct_vel, accel_classification, accel_trend_slope)

    return {
        "analysis_type": "acceleration",
        "series_id": series_id,
        "diff_periods": diff_periods,
        "smoothing_window": smooth_window,
        "current_velocity": round(current_velocity, 4),
        "current_velocity_pct": round(current_pct_vel, 4),
        "current_acceleration": round(current_accel, 4),
        "acceleration_classification": accel_classification,
        "interpretation": interpretation,
        "as_of": str(series.index[-1].date()),
        "n_observations": len(series),
        "velocity_series": {
            str(d.date()): round(v, 4)
            for d, v in velocity.dropna().items()
        },
        "acceleration_smooth_series": {
            str(d.date()): round(v, 4)
            for d, v in acceleration_smooth.dropna().items()
        },
        "raw_series": {
            str(d.date()): round(v, 4)
            for d, v in series.items()
        },
    }


def _classify_acceleration(velocity: float, acceleration: float) -> str:
    """
    Four quadrant classification:
      positive_accelerating: velocity > 0 AND acceleration > 0  (improving, gaining speed)
      positive_decelerating: velocity > 0 AND acceleration < 0  (improving, but slowing)
      negative_decelerating: velocity < 0 AND acceleration > 0  (worsening, but slowing)
      negative_accelerating: velocity < 0 AND acceleration < 0  (worsening, gaining speed)
    """
    threshold = 0.001  # Treat values within ±threshold of 0 as neutral
    if velocity >= threshold and acceleration >= threshold:
        return "positive_accelerating"
    elif velocity >= threshold and acceleration <= -threshold:
        return "positive_decelerating"
    elif velocity <= -threshold and acceleration >= threshold:
        return "negative_decelerating"
    elif velocity <= -threshold and acceleration <= -threshold:
        return "negative_accelerating"
    elif abs(velocity) <= threshold:
        return "near_zero_velocity"
    else:
        return "indeterminate"


def _interpret_acceleration(series_id: str, velocity: float, acceleration: float,
                              pct_velocity: float, classification: str, trend_slope: float) -> str:
    """Plain-language interpretation of acceleration analysis."""
    labels = {
        "positive_accelerating": f"{series_id} is improving and the rate of improvement is increasing — a bullish signal.",
        "positive_decelerating": f"{series_id} is still improving but momentum is fading — growth is slowing.",
        "negative_decelerating": f"{series_id} is deteriorating but the pace of deterioration is slowing — a potential bottoming signal.",
        "negative_accelerating": f"{series_id} is deteriorating and the rate of deterioration is increasing — a bearish signal.",
        "near_zero_velocity": f"{series_id} is essentially flat with minimal directional movement.",
        "indeterminate": f"{series_id} shows mixed signals — velocity and acceleration are near zero.",
    }

    base = labels.get(classification, "Mixed signals.")
    detail = f" The current period-over-period change is {velocity:+.3f} (or {pct_velocity:+.1f}%), with acceleration of {acceleration:+.4f}."

    if abs(trend_slope) > 0.0001:
        if trend_slope > 0:
            momentum = " Over the past 6 months, acceleration itself has been trending positive — building momentum."
        else:
            momentum = " Over the past 6 months, acceleration has been declining — fading momentum."
    else:
        momentum = " Acceleration has been roughly stable over the past 6 months."

    return base + detail + momentum


def chart_acceleration(result: dict, output_path: str, title: str = ""):
    """Two-panel: level + velocity, and acceleration (second derivative)."""
    plt.rcParams.update(STYLE_DEFAULTS)

    if "error" in result:
        print(f"Cannot chart: {result['error']}", file=sys.stderr)
        return

    raw_s = pd.Series(result["raw_series"])
    raw_s.index = pd.to_datetime(raw_s.index)
    vel_s = pd.Series(result["velocity_series"])
    vel_s.index = pd.to_datetime(vel_s.index)
    accel_s = pd.Series(result["acceleration_smooth_series"])
    accel_s.index = pd.to_datetime(accel_s.index)

    fig, axes = plt.subplots(3, 1, figsize=(12, 11),
                              gridspec_kw={"height_ratios": [2, 1.5, 1.5]})

    # Panel 1: Raw level
    ax1 = axes[0]
    ax1.plot(raw_s.index, raw_s.values, color=COLORS[0], linewidth=2)
    ax1.set_title(title or f"Acceleration Analysis: {result['series_id']}", fontweight="bold")
    ax1.set_ylabel("Level")
    _format_date_axis(ax1, len(raw_s))

    # Panel 2: Velocity (first derivative)
    ax2 = axes[1]
    vel_vals = vel_s.values
    ax2.fill_between(vel_s.index, vel_vals, 0,
                     where=(vel_vals >= 0), color=COLORS[2], alpha=0.45, label="Positive change")
    ax2.fill_between(vel_s.index, vel_vals, 0,
                     where=(vel_vals < 0), color=COLORS[1], alpha=0.45, label="Negative change")
    ax2.plot(vel_s.index, vel_vals, color="black", linewidth=1.2)
    ax2.axhline(0, color="black", linewidth=1.0, linestyle="--")
    ax2.set_ylabel("Rate of Change\n(Velocity)")
    ax2.legend(loc="best", framealpha=0.9, fontsize=9)
    _format_date_axis(ax2, len(vel_s))

    # Panel 3: Acceleration (second derivative)
    ax3 = axes[2]
    accel_vals = accel_s.values
    ax3.fill_between(accel_s.index, accel_vals, 0,
                     where=(accel_vals >= 0), color=COLORS[2], alpha=0.45,
                     label="Accelerating (↑ rate of change)")
    ax3.fill_between(accel_s.index, accel_vals, 0,
                     where=(accel_vals < 0), color=COLORS[1], alpha=0.45,
                     label="Decelerating (↓ rate of change)")
    ax3.plot(accel_s.index, accel_vals, color="black", linewidth=1.2)
    ax3.axhline(0, color="black", linewidth=1.0, linestyle="--")
    ax3.set_ylabel("Acceleration\n(2nd Derivative)")
    ax3.legend(loc="best", framealpha=0.9, fontsize=9)
    _format_date_axis(ax3, len(accel_s))

    # Annotate current classification
    classification = result["acceleration_classification"]
    color_map = {
        "positive_accelerating": COLORS[2],
        "positive_decelerating": "#f0a500",
        "negative_decelerating": "#f0a500",
        "negative_accelerating": COLORS[1],
    }
    label_map = {
        "positive_accelerating": "✓ Improving & Accelerating",
        "positive_decelerating": "→ Improving but Slowing",
        "negative_decelerating": "→ Worsening but Slowing",
        "negative_accelerating": "✗ Worsening & Accelerating",
        "near_zero_velocity": "≈ Near Flat",
        "indeterminate": "? Mixed",
    }
    ax3.text(
        0.02, 0.92,
        label_map.get(classification, classification),
        transform=ax3.transAxes, fontsize=10, fontweight="bold",
        color=color_map.get(classification, "gray"), va="top",
    )

    fig.text(
        0.99, 0.005,
        f"Source: FRED ({result['series_id']}) | {datetime.now().strftime('%b %d, %Y')}",
        fontsize=8, color="gray", ha="right",
    )

    plt.tight_layout()
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)
    print(f"Acceleration chart saved: {output_path}")

# ── Volatility Analysis ───────────────────────────────────────────────────────

def volatility_analysis(series: pd.Series, series_id: str,
                         window: int = 12, full_history_window: int = 120) -> dict:
    """
    Rolling standard deviation with historical percentile rank.

    Answers: "Is the current volatility unusually high or low compared to history?"

    Returns:
    - Current rolling volatility
    - Historical percentile rank (0-100)
    - Regime classification: low / normal / elevated / high
    """
    if len(series) < window * 2:
        return {"error": f"Too few observations — need at least {window * 2}"}

    # Use first differences for volatility (not level)
    changes = series.diff()
    rolling_vol = changes.rolling(window).std()
    current_vol = float(rolling_vol.dropna().iloc[-1])

    # Historical distribution for percentile
    hist = rolling_vol.dropna().iloc[-full_history_window:] if len(rolling_vol.dropna()) > full_history_window else rolling_vol.dropna()
    pct_rank = float((hist < current_vol).mean() * 100)

    # Z-score of current volatility vs historical
    hist_mean = float(hist.mean())
    hist_std = float(hist.std())
    z_score = (current_vol - hist_mean) / hist_std if hist_std > 0 else 0.0

    # Regime
    if pct_rank >= 90:
        regime = "high"
        regime_label = "High volatility — well above historical norms"
    elif pct_rank >= 70:
        regime = "elevated"
        regime_label = "Elevated volatility — above average"
    elif pct_rank >= 30:
        regime = "normal"
        regime_label = "Normal volatility — within typical range"
    else:
        regime = "low"
        regime_label = "Low volatility — below historical norms"

    interpretation = (
        f"{series_id} is currently showing {regime} volatility. "
        f"The rolling {window}-month standard deviation of changes is {current_vol:.4f}, "
        f"which ranks at the {pct_rank:.0f}th percentile of the past {len(hist)} months "
        f"(z-score: {z_score:+.1f}). {regime_label}."
    )

    return {
        "analysis_type": "volatility",
        "series_id": series_id,
        "rolling_window_months": window,
        "current_rolling_volatility": round(current_vol, 6),
        "historical_mean_volatility": round(hist_mean, 6),
        "percentile_rank": round(pct_rank, 1),
        "z_score": round(z_score, 2),
        "regime": regime,
        "regime_label": regime_label,
        "interpretation": interpretation,
        "as_of": str(series.index[-1].date()),
        "n_observations": len(series),
        "volatility_series": {
            str(d.date()): round(v, 6)
            for d, v in rolling_vol.dropna().items()
        },
    }


def chart_volatility(result: dict, output_path: str, title: str = ""):
    """Volatility chart with historical percentile bands."""
    plt.rcParams.update(STYLE_DEFAULTS)

    if "error" in result:
        print(f"Cannot chart: {result['error']}", file=sys.stderr)
        return

    vol_s = pd.Series(result["volatility_series"])
    vol_s.index = pd.to_datetime(vol_s.index)

    fig, ax = plt.subplots()

    # Percentile bands (25th, 75th, 90th of vol series itself)
    p25 = float(vol_s.quantile(0.25))
    p75 = float(vol_s.quantile(0.75))
    p90 = float(vol_s.quantile(0.90))

    ax.fill_between(vol_s.index, 0, p25, color=COLORS[2], alpha=0.12, label="Low (< 25th pct)")
    ax.fill_between(vol_s.index, p25, p75, color="#d4e6f1", alpha=0.5, label="Normal (25-75th pct)")
    ax.fill_between(vol_s.index, p75, p90, color="#f9e79f", alpha=0.6, label="Elevated (75-90th pct)")
    ax.fill_between(vol_s.index, p90, vol_s.max() * 1.1, color=COLORS[1], alpha=0.2,
                    label="High (> 90th pct)")

    ax.plot(vol_s.index, vol_s.values, color=COLORS[0], linewidth=2)

    # Mark current level
    current = result["current_rolling_volatility"]
    ax.axhline(current, color=COLORS[1], linewidth=1.5, linestyle=":", alpha=0.8)
    ax.text(
        vol_s.index[-1], current, f"  {current:.4f}\n  ({result['percentile_rank']:.0f}th pct)",
        va="center", fontsize=9, color=COLORS[1], fontweight="bold",
    )

    regime_colors = {"low": COLORS[2], "normal": "#1f77b4", "elevated": "#f0a500", "high": COLORS[1]}
    ax.set_title(
        title or f"Volatility Regime: {result['series_id']}\n({result['regime_label']})",
        fontweight="bold", color=regime_colors.get(result["regime"], "black")
    )
    ax.set_ylabel(f"Rolling {result['rolling_window_months']}-Month Std Dev of Changes")
    ax.legend(loc="upper left", framealpha=0.9, fontsize=9)
    _format_date_axis(ax, len(vol_s))

    ax.text(
        0.99, 0.01,
        f"Source: FRED ({result['series_id']}) | {datetime.now().strftime('%b %d, %Y')}",
        transform=ax.transAxes, fontsize=8, color="gray", ha="right", va="bottom",
    )

    plt.tight_layout()
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)
    print(f"Volatility chart saved: {output_path}")

# ── Chart Helpers ─────────────────────────────────────────────────────────────

def _format_date_axis(ax, n_points: int):
    """Auto-format date axis based on number of data points (monthly assumption)."""
    if n_points > 120:  # 10+ years
        ax.xaxis.set_major_locator(mdates.YearLocator(2))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    elif n_points > 60:  # 5-10 years
        ax.xaxis.set_major_locator(mdates.YearLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    else:  # < 5 years
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha="right")

# ── CLI Entry Point ───────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Statistical time series analysis for FRED economic data",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Analysis types:
  correlation  Rolling correlation matrix between 2+ series (use --series A B C ...)
  trend        HP-filter trend/cycle decomposition for a single series
  acceleration Second-derivative analysis: is this accelerating or decelerating?
  volatility   Rolling volatility with historical percentile ranking

Examples:
  python ts_analysis.py --data /tmp/fred.json --analysis correlation --series UNRATE CPIAUCSL
  python ts_analysis.py --data /tmp/fred.json --analysis trend --series CPIAUCSL --chart /tmp/trend.png
  python ts_analysis.py --data /tmp/fred.json --analysis acceleration --series PAYEMS --output /tmp/accel.json
  python ts_analysis.py --data /tmp/fred.json --analysis volatility --series UNRATE --chart /tmp/vol.png
        """
    )
    parser.add_argument("--data", required=True,
                        help="Path to JSON output from fred_fetch.py")
    parser.add_argument("--analysis", required=True,
                        choices=["correlation", "trend", "acceleration", "volatility"],
                        help="Analysis type to run")
    parser.add_argument("--series", nargs="+", required=True,
                        help="FRED series ID(s). Correlation needs 2+; others take 1.")
    parser.add_argument("--output", default=None,
                        help="Path for JSON output (default: print to stdout)")
    parser.add_argument("--chart", default=None,
                        help="Path for PNG chart output (optional)")
    parser.add_argument("--window", type=int, default=12,
                        help="Rolling window in months (default: 12)")
    parser.add_argument("--hp-lambda", type=float, default=HP_LAMBDA_MONTHLY,
                        help=f"HP filter lambda (default: {HP_LAMBDA_MONTHLY} for monthly data)")
    parser.add_argument("--freq", default="MS",
                        help="Resample frequency: MS=month-start, QS=quarter-start (default: MS)")
    parser.add_argument("--quiet", action="store_true",
                        help="Suppress print output (write JSON to --output only)")

    args = parser.parse_args()

    # Load data
    try:
        data = load_fred_data(args.data)
    except FileNotFoundError:
        print(f"Error: data file not found: {args.data}", file=sys.stderr)
        sys.exit(1)

    result = None

    # Run the requested analysis
    if args.analysis == "correlation":
        if len(args.series) < 2:
            parser.error("Correlation analysis requires at least 2 --series arguments")
        df = align_series(data, args.series, freq=args.freq)
        if df.empty:
            print("Error: Could not align series (no overlapping dates)", file=sys.stderr)
            sys.exit(1)
        result = rolling_correlation(df, window=args.window)
        if args.chart:
            chart_correlation(result, args.chart)

    elif args.analysis == "trend":
        if len(args.series) != 1:
            parser.error("Trend analysis takes exactly 1 --series")
        series = series_to_series(data["series"][args.series[0]], freq=args.freq)
        if series.empty:
            print(f"Error: No data for {args.series[0]}", file=sys.stderr)
            sys.exit(1)
        result = trend_analysis(series, args.series[0], lam=args.hp_lambda)
        if args.chart:
            chart_trend(result, args.chart)

    elif args.analysis == "acceleration":
        if len(args.series) != 1:
            parser.error("Acceleration analysis takes exactly 1 --series")
        series = series_to_series(data["series"][args.series[0]], freq=args.freq)
        if series.empty:
            print(f"Error: No data for {args.series[0]}", file=sys.stderr)
            sys.exit(1)
        result = acceleration_analysis(series, args.series[0])
        if args.chart:
            chart_acceleration(result, args.chart)

    elif args.analysis == "volatility":
        if len(args.series) != 1:
            parser.error("Volatility analysis takes exactly 1 --series")
        series = series_to_series(data["series"][args.series[0]], freq=args.freq)
        if series.empty:
            print(f"Error: No data for {args.series[0]}", file=sys.stderr)
            sys.exit(1)
        result = volatility_analysis(series, args.series[0], window=args.window)
        if args.chart:
            chart_volatility(result, args.chart)

    if result is None:
        print("No result generated", file=sys.stderr)
        sys.exit(1)

    # Output result
    output_str = json.dumps(result, indent=2, default=str)
    if args.output:
        with open(args.output, "w") as f:
            f.write(output_str)
        if not args.quiet:
            print(f"Analysis saved: {args.output}")
    else:
        print(output_str)


if __name__ == "__main__":
    main()
